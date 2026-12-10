bl_info = {
    "name": "Force Unleashed II (Wii) Level Importer",
    "author": "domin + Claude",
    "version": (0, 3, 0),
    "blender": (3, 6, 0),
    "location": "File > Import > Force Unleashed II Wii ...",
    "description": "Imports TFU2 Wii levels (.lvl + .sec + .bst sets) and models (.smf/.smb)",
    "category": "Import-Export",
}

# ---------------------------------------------------------------------------
# How a TFU2 Wii level is put together (from COMMON.POD / WIISET.POD):
#
#   world\<level>_wii.lvl   text. "set-filename = Kamino1_2.pst" names the
#                           geometry set; <section-list> names the .sec
#                           files; it also holds actors itself.
#   world\<section>.sec     text actor lists: name = Class, then per actor
#                           pos = x, y, z / orient = yaw, pitch, roll (deg)
#                           and e.g. modelInstance = Kamino\\Foo.smf (CProp,
#                           CPlatform, ...) or definitionName = ...phys2
#                           (CPhysicsObject -> physics\...phys2b -> model).
#   sets\<set>.bst          material table, skybox models, and draw records
#                           (material, world bbox, vertex count, block size).
#   sets\<set>_NNNN.bst     the static geometry: GX blocks in world space, in
#                           the same order as the draw records (verified for
#                           all 91,659 records of every set in WIISET.POD).
#   models\...\*.smb        prop models in local space; .sec paths say .smf.
#
# Coordinates are Y-up; they are converted to Blender's Z-up.
# Yaw is a rotation about the vertical axis (checked against static geometry);
# the order used for pitch and roll (Ry * Rx * Rz) is an assumption.
# ---------------------------------------------------------------------------

import glob
import math
import os
import re
import struct

import numpy as np

try:
    import bpy
    from bpy.props import BoolProperty, StringProperty, FloatProperty
    from bpy_extras.io_utils import ImportHelper
    from mathutils import Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

GX_PRIMS = (0x80, 0x88, 0x90, 0x98, 0xA0, 0xA8, 0xB0, 0xB8)
TEX_EXTS = (".tga", ".png", ".dds", ".tex")
MAT_EXTS = (".mtl", ".mtb")
MDL_EXTS = (".smb", ".smf")
MTL_FIXED_SIZE = 2384


def log(msg):
    print("[TFU2] " + msg)


# ============================ GX geometry ===================================

def block_header(d, b):
    if b < 0 or b + 33 > len(d):
        return None
    dl, flags, vbs, stride, pf, uf = struct.unpack_from(">6I", d, b)
    if not (13 <= stride <= 64 and vbs and vbs % stride == 0 and
            0 < dl <= len(d) and pf < 16 and uf < 16):
        return None
    return dl, flags, vbs, stride, pf, uf


def _parse_dl(d, start, end, nv, isz, na):
    dt = ">u2" if isz == 2 else "u1"
    o = start
    out = []
    while o < end:
        op = d[o]
        if op == 0:
            o += 1
            continue
        if (op & 0xF8) not in GX_PRIMS:
            return out if (out and not any(d[o:end])) else None
        if o + 3 > end:
            return None
        cnt = struct.unpack_from(">H", d, o + 1)[0]
        o += 3
        n = cnt * na
        if o + n * isz > end:
            return None
        idx = np.frombuffer(d, dt, n, o).reshape(cnt, na)[:, 0].astype(np.int64)
        o += n * isz
        if cnt and idx.max() >= nv:
            return None
        out.append((op & 0xF8, idx))
    return out or None


def _prims_to_tris(prims):
    tris = []
    for p, idx in prims:
        n = len(idx)
        if p in (0x80, 0x88) and n >= 4:
            q = idx[:n - n % 4].reshape(-1, 4)
            tris.append(q[:, [0, 1, 2]])
            tris.append(q[:, [0, 2, 3]])
        elif p == 0x90 and n >= 3:
            tris.append(idx[:n - n % 3].reshape(-1, 3))
        elif p == 0x98 and n >= 3:
            t = np.stack([idx[:-2], idx[1:-1], idx[2:]], 1)
            t[1::2] = t[1::2][:, [1, 0, 2]]
            tris.append(t)
        elif p == 0xA0 and n >= 3:
            tris.append(np.stack([np.full(n - 2, idx[0]), idx[1:-1], idx[2:]], 1))
    if not tris:
        return np.zeros((0, 3), np.int64)
    t = np.concatenate(tris)
    keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    return t[keep]


def vertex_layout(flags):
    """Sizes of the optional attributes between the normal and tex0.
    0x20000 = colour (RGB565, or RGBA8 together with 0x800), 0x1000 adds a
    2-byte attribute after it; 0x800 alone = 2 bytes; 0x400 = 4 bytes.
    0x20 = second UV set after tex0. Verified on every block in the game."""
    a = []
    if flags & 0x20000:
        a.append(4 if flags & 0x800 else 2)
        if flags & 0x1000:
            a.append(2)
    elif flags & 0x800:
        a.append(2)
    if flags & 0x400:
        a.append(4)
    return a


def decode_block_full(d, b, nv):
    """Decode one GX block -> (pos, nrm, uv, tris, colours or None)."""
    h = block_header(d, b)
    if h is None:
        raise ValueError("bad block header")
    dl, flags, vbs, stride, pf, uf = h
    if vbs // stride != nv:
        raise ValueError("vertex count mismatch")
    vb = b + 32 + dl
    extra = vertex_layout(flags)
    uvofs = 9 + sum(extra)
    tex1 = bool(flags & 0x20)
    na = 3 + len(extra) + (1 if tex1 else 0)
    if uvofs + 4 + (4 if tex1 else 0) != stride:      # unknown layout
        uvofs = max(9, stride - 4 - (4 if tex1 else 0))
    dt = np.dtype({"names": ["p", "n", "t"],
                   "formats": [(">i2", 3), ("i1", 3), (">i2", 2)],
                   "offsets": [0, 6, uvofs], "itemsize": stride})
    v = np.frombuffer(d, dt, nv, vb)
    pos = v["p"].astype(np.float32) / (1 << pf)
    nrm = v["n"].astype(np.float32) / 64.0
    uv = v["t"].astype(np.float32) / (1 << uf)
    col = None
    if flags & 0x20000:
        raw = np.frombuffer(d, np.uint8, nv * stride, vb).reshape(nv, stride)
        if flags & 0x800:                                   # RGBA8
            col = raw[:, 9:13].astype(np.float32) / 255.0
        else:                                               # RGB565
            c = raw[:, 9].astype(np.int32) << 8 | raw[:, 10]
            col = np.ones((nv, 4), np.float32)
            col[:, 0] = ((c >> 11) & 31) / 31.0
            col[:, 1] = ((c >> 5) & 63) / 63.0
            col[:, 2] = (c & 31) / 31.0
    order = [(2, na), (1, na)] if nv > 255 else [(1, na), (2, na)]
    order += [(i, n) for n in (3, 4, 5, 6, 7, 2, 1) for i in (1, 2) if n != na]
    prims = None
    for isz, n in order:
        prims = _parse_dl(d, b + 32, vb, nv, isz, n)
        if prims:
            break
    if not prims:
        raise ValueError("display list not understood")
    return pos, nrm, uv, _prims_to_tris(prims), col


def decode_block(d, b, nv):
    """Decode one GX geometry block -> (pos, nrm, uv, tris) numpy arrays."""
    return decode_block_full(d, b, nv)[:4]


# ============================ .smf / .smb ===================================

def _cstr(d, o):
    e = d.index(b"\0", o)
    return d[o:e].decode("latin-1"), e + 1


def parse_smf(d):
    ver, v2 = struct.unpack_from("<2I", d, 0)
    if ver != 0x13 or v2 != 0x1A:
        raise ValueError("not a TFU2 Wii .smf/.smb")
    nseg, = struct.unpack_from("<I", d, 0x28)
    nmat, = struct.unpack_from("<I", d, 0x34)
    o = 0x40
    mats = []                      # entries: {"name", "textures" or None}
    for i in range(nmat):
        s, o = _cstr(d, o)
        o = (o + 3) & ~3
        if s == "" and o + 4 <= len(d) and struct.unpack_from("<I", d, o)[0] == 0x1A:
            texs, o = parse_mtl(d, o)          # material defined inline
            t = texs[0] if texs else "inline_%d" % i
            mats.append({"name": os.path.splitext(t.replace("/", "\\").split("\\")[-1])[0],
                         "textures": texs, "flags": mtl_flags(d, o)})
        else:
            mats.append({"name": s, "textures": None, "flags": None})
    size = len(d)
    for s in range(o, size - nseg * 140 + 1, 4):
        recs = []
        tot = 0
        ok = True
        for i in range(nseg):
            r = s + i * 140
            if not (0x20 <= d[r] <= 0x7E):
                ok = False
                break
            k8, bsz, k6, nv = struct.unpack_from("<4I", d, r + 112)
            if k8 != 8 or k6 != 6 or not 0 < bsz <= size:
                ok = False
                break
            tot += bsz
            recs.append((r, bsz, nv))
        if not ok or size - tot < s + nseg * 140:
            continue
        b = size - tot
        segs = []
        for r, bsz, nv in recs:
            h = block_header(d, b)
            if h is None or h[2] != nv * h[3]:
                ok = False
                break
            name = d[r:d.index(b"\0", r, r + 80)].decode("latin-1")
            mi, = struct.unpack_from("<I", d, r + 80)
            bb = struct.unpack_from("<6f", d, r + 88)
            segs.append({"name": name, "mat": mi, "ofs": b, "nv": nv, "bbox": bb})
            b += bsz
        if ok:
            return mats, segs
    raise ValueError("segment table not found")


# ============================ materials =====================================

def parse_mtl(d, o=0):
    """Parse an .mtl/.mtb (or inline blob). Returns (textures, end offset)."""
    ver, = struct.unpack_from("<I", d, o)
    if ver != 0x1A:
        raise ValueError("bad material version")
    o += 4
    texs = []
    while o + 17 <= len(d):
        o += 16
        s, o = _cstr(d, o)
        if not s:
            break
        texs.append(s)
    o = (o + 3) & ~3
    if o < len(d) and d[o]:
        slot, _ = _cstr(d, o)
        if not texs:
            texs.append(slot)
    return texs, o + MTL_FIXED_SIZE


def mtl_flags(d, end):
    """Render flags of a material: 0x1 additive glow/reflection,
    0x40 / 0x80000 alpha blended (vertex alpha), 0x80 two-sided."""
    o = end - MTL_FIXED_SIZE + 0x8A0
    return struct.unpack_from("<I", d, o)[0] if 0 <= o <= len(d) - 4 else 0


# ============================ .bst ==========================================

def _printable(b):
    return len(b) >= 2 and all(32 <= c < 127 for c in b)


def parse_bst_materials(d, limit):
    """Find the material table (u32 count + entries) before the draw records."""
    best = None
    for m in re.finditer(rb"[A-Za-z_][\x20-\x7e]{2,}\\", d[:limit]):
        o = m.start() - 4
        if o < 0 or o % 4:
            continue
        n, = struct.unpack_from("<I", d, o)
        if not 1 <= n <= 4096:
            continue
        p = o + 4
        ents = []
        try:
            while len(ents) < n:
                s, e = _cstr(d, p)
                p = (e + 3) & ~3
                if s == "":
                    texs, p = parse_mtl(d, p)
                    ents.append({"name": None, "textures": texs, "flags": mtl_flags(d, p)})
                elif _printable(s.encode("latin-1")):
                    ents.append({"name": s, "textures": None, "flags": None})
                else:
                    raise ValueError
        except (ValueError, struct.error):
            continue
        if best is None or len(ents) > len(best):
            best = ents
    # name inline entries after their texture
    for i, e in enumerate(best or []):
        if e["name"] is None:
            t = e["textures"][0] if e["textures"] else "inline_%d" % i
            e["name"] = os.path.splitext(t.replace("/", "\\").split("\\")[-1])[0]
    return best or []


def parse_bst(d):
    recs = []
    for m in re.finditer(rb"\x08\x00\x00\x00...\x00\x06\x00\x00\x00", d, re.S):
        o = m.start() - 82
        if o < 0:
            continue
        nm = d[o + 2:o + 46].split(b"\0")[0]
        if not _printable(nm):
            continue
        mi, = struct.unpack_from("<H", d, o)
        v = struct.unpack_from("<3I6f7I", d, o + 46)
        if not (0 < v[1] < 16) or v[2] != 2:
            continue
        recs.append({"ofs": o, "name": nm.decode("latin-1"), "mat": mi, "flags": v[0],
                     "bbox": v[3:9], "size": v[10], "nv": v[12], "nt": v[13]})
    # group consecutive records into cells
    cells = []
    for r in recs:
        if cells and r["ofs"] - cells[-1][-1]["ofs"] == 110:
            cells[-1].append(r)
        else:
            cells.append([r])
    first = recs[0]["ofs"] if recs else len(d)
    mats = parse_bst_materials(d, first)
    text = d.decode("latin-1")
    baked = re.findall(r"[\w\\/]+\.baked", text)
    skies = []
    for s in re.findall(r"[\w\\/]+\.sm[fb]", text):
        # name fields hold stale memory, so keep only full folder\\name paths
        if ("\\" in s or "/" in s) and s not in skies:
            skies.append(s)
    return {"cells": cells, "materials": mats,
            "baked": baked[0] if baked else None, "skybox": skies}


# ============================ set geometry ==================================

def set_parts(bst_path):
    base = os.path.splitext(bst_path)[0]
    parts = [p for p in glob.glob(glob.escape(base) + "_*.bst")
             if re.fullmatch(r"\d{4}", os.path.splitext(p)[0][-4:] or "")
             and os.path.splitext(p)[0][-5] == "_"]
    return sorted(parts, key=lambda p: int(os.path.splitext(p)[0][-4:]))


def assign_set_geometry(recs, parts_data):
    """Walk the part files in order, taking one block per draw record.
    Returns {id(rec): (part_index, offset)} and the unplaced records."""
    out = {}
    miss = []
    pi = 0
    cur = 0
    for r in recs:
        placed = False
        for _ in range(3):
            if pi >= len(parts_data):
                break
            h = block_header(parts_data[pi], cur)
            if h and h[2] // h[3] == r["nv"]:
                out[id(r)] = (pi, cur)
                cur += r["size"]
                placed = True
                break
            pi += 1
            cur = 0
        if not placed:
            miss.append(r)
    return out, miss


def breaker_pieces(d, cell_sizes, start):
    """Draw records that belong to breakable objects.

    Each breaker in the .bst lists its pieces as (u16 cell, u16 record index
    within the cell, u16 chunk), ending with an entry whose index has bit 15
    set. A breakable has both states baked into the set: pieces whose record
    flag 0x1000 is clear are the intact object, the others are the debris.
    Returns a set of (cell, index)."""
    refs = set()
    n = len(d)
    ncell = len(cell_sizes)
    p = start
    while p + 12 <= n:
        c, i, k = struct.unpack_from("<3H", d, p)
        if c < ncell and i < cell_sizes[c] and k < 1024:
            q = p
            run = []
            prev = (-1, -1)
            while q + 6 <= n:
                c, i, k = struct.unpack_from("<3H", d, q)
                if c >= ncell or i & 0x8000:
                    break
                if i >= cell_sizes[c] or (c, i) <= prev or k >= 1024:
                    break
                run.append((c, i))
                prev = (c, i)
                q += 6
            if run and len(run) >= 2 and q + 6 <= n:
                c2, i2, _k2 = struct.unpack_from("<3H", d, q)
                if c2 < ncell and i2 & 0x8000:
                    refs.update(run)
                    p = q + 6
                    continue
        p += 2
    return refs


def bbox_ok(pos, bb, tol=0.05):
    mn, mx = pos.min(0), pos.max(0)
    t = tol + 0.01 * max(1.0, float(np.abs(np.array(bb)).max()))
    return (np.all(np.abs(mn - np.array(bb[:3])) <= t) and
            np.all(np.abs(mx - np.array(bb[3:])) <= t))


# ============================ .lvl / .sec ===================================

_ACTOR_RE = re.compile(r"\t<([^/>\r\n][^>\r\n]*)>\r?\n(.*?)\t</\1>", re.S)
_KV_RE = re.compile(r"^\t\t(\w+) = (.*?)\r?$", re.M)


def _block(text, tag):
    i = text.find("<%s>" % tag)
    j = text.find("</%s>" % tag)
    return text[i:j] if i >= 0 and j > i else ""


def parse_actor_file(text):
    classes = dict(re.findall(r"^\t(\w+) = (\w+)\r?$", _block(text, "actor-list"), re.M))
    actors = []
    for name, body in _ACTOR_RE.findall(_block(text, "actors")):
        kv = dict(_KV_RE.findall(body))
        actors.append({"name": name, "class": classes.get(name, ""), "kv": kv})
    return actors


def parse_lvl(text):
    m = re.search(r"^set-filename = (.+?)\r?$", text, re.M)
    setname = os.path.splitext(m.group(1).strip())[0] if m else None
    sections = re.findall(r"^\tSection_\d+ = (.+?)\r?$", _block(text, "section-list"), re.M)
    return setname, [s.strip() for s in sections]


def _vec(s, default=(0.0, 0.0, 0.0)):
    try:
        v = [float(x) for x in s.split(",")]
    except (AttributeError, ValueError):
        return default
    if len(v) == 1:
        return (v[0],) * 3
    return tuple((v + [0.0, 0.0, 0.0])[:3])


MODEL_CLASSES = ("CProp", "CPlatform", "CMultiplayerPlatform", "CSpinner")


def placed_models(actors, index, use_physics=True):
    """-> list of dicts: name, class, model path, pos, orient, scale."""
    out = []
    phys_cache = {}
    for a in actors:
        kv = a["kv"]
        if "pos" not in kv:
            continue
        ref = None
        if a["class"] in MODEL_CLASSES or "modelInstance" in kv:
            ref = kv.get("modelInstance")
            if ref and not ref.lower().endswith((".smf", ".smb")):
                ref = None                              # characters (.dfm) etc.
        if ref is None and use_physics and "definitionName" in kv:
            dn = kv["definitionName"]
            if dn not in phys_cache:
                phys_cache[dn] = None
                pf = find_file(index, dn, (".phys2b",))
                if pf:
                    with open(pf, "rb") as f:
                        m = re.search(rb"models\\[\w\\. ]+?\.sm[fb]", f.read(), re.I)
                    if m:
                        phys_cache[dn] = m.group().decode("latin-1")
            ref = phys_cache[dn]
        if not ref:
            continue
        mp = find_file(index, ref, MDL_EXTS)
        out.append({"name": a["name"], "class": a["class"] or "?", "ref": ref,
                    "path": mp, "pos": _vec(kv["pos"]),
                    "orient": _vec(kv.get("orient", "0,0,0")),
                    "scale": _vec(kv.get("modelScale", "1"), (1.0, 1.0, 1.0))})
    return out


def _rot(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


# game (x, y, z) Y-up  ->  Blender (x, -z, y) Z-up
C3 = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], np.float64)


def actor_matrix(pos, orient, scale, world_scale=1.0):
    """4x4 Blender world matrix for an actor (mesh data already in Blender axes)."""
    yaw, pitch, roll = orient
    R = _rot("y", yaw) @ _rot("x", pitch) @ _rot("z", roll)
    M = np.eye(4)
    M[:3, :3] = C3 @ (R @ np.diag(scale)) @ C3.T
    M[:3, 3] = C3 @ np.array(pos) * world_scale
    return M


def plan_level(lvl_path, root):
    """Everything needed to build a level, without touching Blender."""
    index = build_index(root, force=True)       # files may have changed
    with open(lvl_path, "r", encoding="latin-1") as f:
        text = f.read()
    setname, sections = parse_lvl(text)
    actors = parse_actor_file(text)
    missing_sections = []
    for s in sections:
        p = find_file(index, s, (".sec",))
        if not p:
            missing_sections.append(s)
            continue
        with open(p, "r", encoding="latin-1") as f:
            actors += parse_actor_file(f.read())
    bst = find_file(index, setname, (".bst",)) if setname else None
    return {"index": index, "set": setname, "bst": bst, "sections": sections,
            "missing_sections": missing_sections, "actors": actors}


# ============================ textures ======================================

def _565(c):
    r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4),
                     (b << 3) | (b >> 2)], -1).astype(np.int32)


def _untile(px, w, h, tw, th):
    pw, ph = -(-w // tw) * tw, -(-h // th) * th
    img = px.reshape(ph // th, pw // tw, th, tw, 4).transpose(0, 2, 1, 3, 4)
    return img.reshape(ph, pw, 4)[:h, :w]


def decode_engine_texture(d):
    """Unfixed TFU2 Wii texture (.tex or broken .tga) -> RGBA uint8 (h,w,4)."""
    if len(d) < 0x34 or struct.unpack_from("<I", d, 0)[0] != 7:
        return None
    fmt, w, h = struct.unpack_from("<3I", d, 0x18)
    data = d[0x34:]
    if fmt == 11:                                         # CMPR
        pw, ph = -(-w // 8) * 8, -(-h // 8) * 8
        nb = pw * ph // 16
        raw = np.frombuffer(data, np.uint8, nb * 8).reshape(nb, 8)
        c0 = raw[:, 0].astype(np.int32) << 8 | raw[:, 1]
        c1 = raw[:, 2].astype(np.int32) << 8 | raw[:, 3]
        a, b = _565(c0), _565(c1)
        four = (c0 > c1)[:, None]
        pal = np.zeros((nb, 4, 4), np.int32)
        pal[:, :, 3] = 255
        pal[:, 0, :3], pal[:, 1, :3] = a, b
        pal[:, 2, :3] = np.where(four, (2 * a + b) // 3, (a + b) // 2)
        pal[:, 3, :3] = np.where(four, (a + 2 * b) // 3, 0)
        pal[:, 3, 3] = np.where(four[:, 0], 255, 0)
        idx = (raw[:, 4:8, None] >> np.array([6, 4, 2, 0])) & 3
        px = pal[np.arange(nb)[:, None, None], idx].astype(np.uint8)
        px = px.reshape(-1, 2, 2, 4, 4, 4).transpose(0, 1, 3, 2, 4, 5)
        return _untile(px.reshape(-1, 8, 8, 4), w, h, 8, 8)
    if fmt == 17:                                         # RGBA8
        pw, ph = -(-w // 4) * 4, -(-h // 4) * 4
        t = np.frombuffer(data, np.uint8, pw * ph * 4).reshape(-1, 2, 16, 2)
        px = np.stack([t[:, 0, :, 1], t[:, 1, :, 0], t[:, 1, :, 1],
                       t[:, 0, :, 0]], -1).reshape(-1, 4, 4, 4)
        return _untile(px, w, h, 4, 4)
    return None


# ============================ file index ====================================

_INDEX = {}


MISSING = []          # (kind, path) lookups that failed, for the report


def build_index(root, force=False):
    root = os.path.normcase(os.path.abspath(root))
    if root in _INDEX and not force:
        return _INDEX[root]
    idx = {}
    want = set(TEX_EXTS + MAT_EXTS + MDL_EXTS +
               (".bst", ".sec", ".lvl", ".phys2b"))
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            b, e = os.path.splitext(f)
            e = e.lower()
            if e in want:
                idx.setdefault((b.lower(), e), os.path.join(dp, f))
    # extractor-style numbered copies, e.g. royal_guard_00000004.mtl
    # (long numbers only, so "_01" in a real name is never stripped)
    sfx = {}
    for (k, e), p in idx.items():
        stem, _, tail = k.rpartition("_")
        if stem and tail.isdigit() and len(tail) >= 6:
            sfx.setdefault((stem, e), p)
    _INDEX[root] = (idx, sfx, root)
    log("indexed %d files under %s" % (len(idx), root))
    return _INDEX[root]


def _keys(path):
    p = os.path.splitext(path.replace("/", "\\").lower())[0]
    parts = [x for x in p.split("\\") if x]
    return ["_".join(parts[i:]) for i in range(len(parts) - 1, -1, -1)]


def _lookup(index, keys, exts):
    idx, sfx = index[0], index[1]
    for table in (idx, sfx):
        for k in keys:
            for e in exts:
                p = table.get((k, e))
                if p and os.path.isfile(p):
                    return p
    return None


def find_file(index, path, exts, kind=None):
    keys = _keys(path)
    hit = _lookup(index, keys, exts) if keys else None
    if hit is None and kind:
        MISSING.append((kind, path))
    return hit


def guess_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.basename(d).lower() == "extracted":
            return d
        p = os.path.dirname(d)
        if p == d:
            break
        d = p
    return os.path.dirname(os.path.dirname(os.path.abspath(path)))


# ============================ Blender =======================================

if IN_BLENDER:

    def _image(path):
        name = os.path.basename(path)
        img = bpy.data.images.get(name)
        if img:
            return img
        with open(path, "rb") as f:
            raw = f.read()
        rgba = decode_engine_texture(raw)
        if rgba is None:
            try:
                return bpy.data.images.load(path, check_existing=True)
            except RuntimeError:
                return None
        h, w = rgba.shape[:2]
        img = bpy.data.images.new(name, w, h, alpha=True)
        img.pixels.foreach_set((rgba[::-1].astype(np.float32) / 255.0).ravel())
        img.pack()
        return img

    def _set_blend(mat, mode):
        for attr, val in (("blend_method", mode),
                          ("surface_render_method", "BLENDED" if mode == "BLEND" else "DITHERED")):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
        try:
            mat.shadow_method = "NONE" if mode == "BLEND" else "CLIP"
        except Exception:
            pass

    def make_material(name, textures, index, flags=0):
        mat = bpy.data.materials.get(name)
        if mat and mat.use_nodes and any(
                n.type == "TEX_IMAGE" and n.image for n in mat.node_tree.nodes):
            return mat                  # already textured by an earlier import
        if mat is None:
            mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        diffuse = None
        for t in textures or []:
            low = os.path.splitext(t.lower())[0]
            if low.endswith(("_n", "_nrm", "_spec", "_s", "_r")):
                continue
            diffuse = t
            break
        if diffuse and bsdf:
            p = find_file(index, diffuse, TEX_EXTS, kind="texture")
            img = _image(p) if p else None
            if img:
                tn = nt.nodes.new("ShaderNodeTexImage")
                tn.image = img
                tn.location = (-350, 250)
                flags = flags or 0
                mat["tfu2_flags"] = flags
                if flags & 0x80:
                    mat.use_backface_culling = False
                if flags & 0x1:
                    # additive glow / fake reflection: emission added on top
                    out = nt.nodes.get("Material Output")
                    em = nt.nodes.new("ShaderNodeEmission")
                    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                    add = nt.nodes.new("ShaderNodeAddShader")
                    em.location, tr.location, add.location = (0, 300), (0, 150), (200, 250)
                    nt.links.new(tn.outputs["Color"], em.inputs["Color"])
                    nt.links.new(em.outputs[0], add.inputs[0])
                    nt.links.new(tr.outputs[0], add.inputs[1])
                    if out:
                        nt.links.new(add.outputs[0], out.inputs["Surface"])
                    _set_blend(mat, "BLEND")
                elif flags & (0x40 | 0x80000):
                    # alpha blended, alpha from texture * vertex colour alpha
                    va = nt.nodes.new("ShaderNodeVertexColor")
                    va.layer_name = "Col"
                    va.location = (-350, -50)
                    mul = nt.nodes.new("ShaderNodeMath")
                    mul.operation = "MULTIPLY"
                    mul.location = (-150, 0)
                    nt.links.new(tn.outputs["Alpha"], mul.inputs[0])
                    nt.links.new(va.outputs["Alpha"], mul.inputs[1])
                    nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
                    nt.links.new(mul.outputs[0], bsdf.inputs["Alpha"])
                    _set_blend(mat, "BLEND")
                else:
                    nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
                    nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
                    _set_blend(mat, "CLIP")
            elif p:
                log("texture could not be loaded: %s" % p)
        return mat

    def material_for(name, inline_textures, index, inline_flags=0):
        short = name.replace("\\", "/").split("/")[-1]
        if inline_textures is not None:
            return make_material(short, inline_textures, index, inline_flags or 0)
        mfile = find_file(index, name, MAT_EXTS, kind="material")
        texs = []
        flags = 0
        if mfile:
            try:
                with open(mfile, "rb") as f:
                    md = f.read()
                texs, end = parse_mtl(md)
                flags = mtl_flags(md, end)
            except Exception:
                texs = []
        if not texs:
            texs = [name if name.lower().endswith((".tga", ".tex")) else name + ".tga"]
        return make_material(short, texs, index, flags)

    def build_mesh_data(name, parts, scale=1.0):
        """parts: list of (pos, nrm, uv, tris, material[, colours]) in game space."""
        verts, norms, uvs, faces, fmat, mats, cols = [], [], [], [], [], [], []
        base = 0
        for part in parts:
            pos, nrm, uv, tris, mat = part[:5]
            col = part[5] if len(part) > 5 else None
            cols.append(col if col is not None else np.ones((len(pos), 4), np.float32))
            if mat not in mats:
                mats.append(mat)
            verts.append(pos)
            norms.append(nrm)
            uvs.append(uv)
            faces.append(tris + base)
            fmat.append(np.full(len(tris), mats.index(mat), np.int32))
            base += len(pos)
        P = np.concatenate(verts).astype(np.float64)
        N = np.concatenate(norms).astype(np.float64)
        U = np.concatenate(uvs).astype(np.float32)
        F = np.concatenate(faces).astype(np.int32)
        M = np.concatenate(fmat)
        P = (P @ C3.T) * scale
        N = N @ C3.T
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(P))
        me.vertices.foreach_set("co", P.astype(np.float32).ravel())
        me.loops.add(len(F) * 3)
        me.loops.foreach_set("vertex_index", F.ravel())
        me.polygons.add(len(F))
        me.polygons.foreach_set("loop_start", np.arange(0, len(F) * 3, 3, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(F), 3, np.int32))
        me.polygons.foreach_set("material_index", M)
        me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        uvl = me.uv_layers.new(name="UVMap")
        lu = U[F.ravel()].copy()
        lu[:, 1] = 1.0 - lu[:, 1]
        uvl.data.foreach_set("uv", lu.ravel())
        try:
            ca = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
            ca.data.foreach_set("color", np.concatenate(cols).astype(np.float32).ravel())
        except Exception as e:
            log("vertex colours skipped: %s" % e)
        for m in mats:
            me.materials.append(m)
        me.update()
        try:
            if hasattr(me, "use_auto_smooth"):
                me.use_auto_smooth = True
            me.normals_split_custom_set_from_vertices([tuple(n) for n in N])
        except Exception as e:
            log("custom normals skipped: %s" % e)
        return me

    def _collection(name, parent):
        c = bpy.data.collections.new(name)
        parent.children.link(c)
        return c

    def _hide_collection(coll):
        """Exclude a collection from the view layer (tick it to show it)."""
        def find(lc):
            if lc.collection == coll:
                return lc
            for ch in lc.children:
                r = find(ch)
                if r:
                    return r
            return None
        try:
            lc = find(bpy.context.view_layer.layer_collection)
            if lc:
                lc.exclude = True
        except Exception:
            coll.hide_viewport = True

    _MODEL_MESH = {}

    def model_mesh(path, index, scale=1.0):
        """Mesh data for a .smf/.smb, shared between all its instances."""
        key = (os.path.normcase(path), scale)
        me = _MODEL_MESH.get(key)
        if me is not None:
            try:
                me.name                       # still alive?
                return me
            except ReferenceError:
                pass
        with open(path, "rb") as f:
            d = f.read()
        mats, segs = parse_smf(d)
        bmats = [material_for(m["name"], m["textures"], index, m.get("flags")) for m in mats]
        parts = []
        for s in segs:
            try:
                pos, nrm, uv, tris, col = decode_block_full(d, s["ofs"], s["nv"])
            except ValueError as e:
                log("%s: skipped segment %s (%s)" % (os.path.basename(path), s["name"], e))
                continue
            if len(tris):
                parts.append((pos, nrm, uv, tris,
                              bmats[s["mat"]] if s["mat"] < len(bmats) else None, col))
        if not parts:
            return None
        me = build_mesh_data(os.path.splitext(os.path.basename(path))[0], parts, scale)
        _MODEL_MESH[key] = me
        return me

    def import_model(path, index, collection, scale=1.0):
        me = model_mesh(path, index, scale)
        if me is None:
            return None
        ob = bpy.data.objects.new(me.name, me)
        collection.objects.link(ob)
        return ob

    def import_set(bst_path, index, parent, scale, split_records, import_sky):
        with open(bst_path, "rb") as f:
            d = f.read()
        info = parse_bst(d)
        setname = os.path.splitext(os.path.basename(bst_path))[0]
        recs = sorted([r for c in info["cells"] for r in c], key=lambda r: r["ofs"])
        if import_sky and info["skybox"]:
            sky = _collection(setname + "_skybox", parent)
            for ref in info["skybox"]:
                p = find_file(index, ref, MDL_EXTS)
                if p:
                    try:
                        import_model(p, index, sky, scale)
                    except Exception as e:
                        log("skybox %s failed: %s" % (ref, e))
                else:
                    log("skybox model not found: %s" % ref)
        paths = set_parts(bst_path)
        if not paths:
            log("no %s_NNNN.bst geometry parts next to %s" % (setname, bst_path))
            return 0, len(recs)
        parts_data = []
        for p in paths:
            with open(p, "rb") as f:
                parts_data.append(f.read())
        where, miss = assign_set_geometry(recs, parts_data)
        mats = info["materials"]
        bmats = {}

        def mat_of(i):
            if i not in bmats:
                if i < len(mats):
                    e = mats[i]
                    bmats[i] = material_for(e["name"], e["textures"], index, e.get("flags"))
                else:
                    bmats[i] = None
            return bmats[i]

        # breakables: both states are baked in; keep the debris hidden
        counts = {}
        slot = {}
        for r in recs:
            w_ = where.get(id(r))
            if w_ is None:
                continue
            k = counts.get(w_[0], 0)
            slot[id(r)] = (w_[0], k)
            counts[w_[0]] = k + 1
        pieces = breaker_pieces(d, [counts.get(i, 0) for i in range(len(parts_data))],
                                recs[-1]["ofs"] + 110 if recs else 0)
        static = _collection(setname + "_static", parent)
        debris = _collection(setname + "_broken_state", parent)
        by_part = {}
        ok = 0
        for r in recs:
            w = where.get(id(r))
            if w is None:
                continue
            pi, o = w
            try:
                pos, nrm, uv, tris, col = decode_block_full(parts_data[pi], o, r["nv"])
            except ValueError as e:
                log("record %s: %s" % (r["name"], e))
                continue
            if not len(tris):
                continue
            ok += 1
            part = (pos, nrm, uv, tris, mat_of(r["mat"]), col)
            broken = (slot[id(r)] in pieces) and bool(r["flags"] & 0x1000)
            target = debris if broken else static
            if split_records:
                me = build_mesh_data(r["name"], [part], scale)
                ob = bpy.data.objects.new(r["name"], me)
                target.objects.link(ob)
            else:
                by_part.setdefault((pi, broken), []).append(part)
        for (pi, broken) in sorted(by_part):
            nm = os.path.splitext(os.path.basename(paths[pi]))[0] + ("_broken" if broken else "")
            me = build_mesh_data(nm, by_part[(pi, broken)], scale)
            (debris if broken else static).objects.link(bpy.data.objects.new(nm, me))
        _hide_collection(debris)
        if miss:
            log("%s: %d draw records had no geometry block" % (setname, len(miss)))
        return ok, len(recs)

    def report_missing(title, root):
        """Console + a Blender text block listing failed lookups."""
        uniq = []
        for k, p in MISSING:
            if (k, p) not in uniq:
                uniq.append((k, p))
        if not uniq:
            return ""
        lines = ["%s - searched under %s" % (title, root), ""]
        lines += ["%-9s %s" % (k, p) for k, p in uniq]
        for l in lines:
            log(l)
        try:
            t = bpy.data.texts.get("TFU2 import report") or bpy.data.texts.new("TFU2 import report")
            t.clear()
            t.write("\n".join(lines) + "\n")
        except Exception:
            pass
        nt = sum(1 for k, _ in uniq if k == "texture")
        nm = sum(1 for k, _ in uniq if k == "material")
        return ", %d textures / %d materials not found (see Text Editor: TFU2 import report)" % (nt, nm)

    def import_level(context, lvl_path, root, scale, split_records, import_sky,
                     import_static, import_props, use_physics):
        del MISSING[:]
        plan = plan_level(lvl_path, root)
        index = plan["index"]
        lname = os.path.splitext(os.path.basename(lvl_path))[0]
        top = _collection(lname, context.scene.collection)
        msg = []
        for s in plan["missing_sections"]:
            log("section file not found: %s.sec" % s)
        if import_static or import_sky:
            if plan["bst"]:
                if import_static:
                    ok, tot = import_set(plan["bst"], index, top, scale,
                                         split_records, import_sky)
                    msg.append("%d/%d static pieces" % (ok, tot))
                else:
                    import_set_skybox_only(plan["bst"], index, top, scale)
            else:
                log("set %s.bst not found" % plan["set"])
                msg.append("set %s not found" % plan["set"])
        if import_props:
            props = placed_models(plan["actors"], index, use_physics)
            cols = {}
            placed = missing = 0
            for p in props:
                if not p["path"]:
                    missing += 1
                    log("model not found: %s (%s)" % (p["ref"], p["name"]))
                    continue
                try:
                    me = model_mesh(p["path"], index, 1.0)
                except Exception as e:
                    log("model %s failed: %s" % (p["ref"], e))
                    missing += 1
                    continue
                if me is None:
                    continue
                cname = {"CProp": "props", "CPlatform": "platforms",
                         "CMultiplayerPlatform": "platforms", "CSpinner": "props",
                         "CPhysicsObject": "physics"}.get(p["class"], "other")
                if cname not in cols:
                    cols[cname] = _collection("%s_%s" % (lname, cname), top)
                ob = bpy.data.objects.new(p["name"], me)
                M = actor_matrix(p["pos"], p["orient"], p["scale"], scale)
                if scale != 1.0:
                    M[:3, :3] = M[:3, :3] * scale
                ob.matrix_world = Matrix(M.tolist())
                ob["tfu2_class"] = p["class"]
                ob["tfu2_model"] = p["ref"]
                cols[cname].objects.link(ob)
                placed += 1
            msg.append("%d placed models" % placed)
            if missing:
                msg.append("%d models not found" % missing)
        text = "%s: %s" % (lname, ", ".join(msg) or "nothing imported")
        text += report_missing(lname, root)
        log(text)
        return text

    def import_set_skybox_only(bst_path, index, parent, scale):
        with open(bst_path, "rb") as f:
            info = parse_bst(f.read())
        sky = _collection(os.path.splitext(os.path.basename(bst_path))[0] + "_skybox", parent)
        for ref in info["skybox"]:
            p = find_file(index, ref, MDL_EXTS)
            if p:
                import_model(p, index, sky, scale)

    # ------------------------------------------------------------ operators

    class IMPORT_OT_tfu2_lvl(bpy.types.Operator, ImportHelper):
        """Import a whole Force Unleashed II (Wii) level"""
        bl_idname = "import_scene.tfu2_wii_lvl"
        bl_label = "Import TFU2 Wii Level"
        bl_options = {"REGISTER", "UNDO"}
        filename_ext = ".lvl"
        filter_glob: StringProperty(default="*.lvl", options={"HIDDEN"})
        root: StringProperty(name="Extracted folder",
                             description="Leave empty to detect the 'Extracted' folder",
                             default="", subtype="DIR_PATH")
        scale: FloatProperty(name="Scale", default=1.0, min=0.0001)
        import_static: BoolProperty(name="Static geometry", default=True)
        import_props: BoolProperty(name="Placed models (props, platforms)", default=True)
        use_physics: BoolProperty(name="Physics objects (crates, breakables)", default=True)
        import_sky: BoolProperty(name="Skybox", default=True)
        split_records: BoolProperty(name="Split static into pieces",
                                    description="One object per draw record (slow)",
                                    default=False)

        def execute(self, context):
            root = bpy.path.abspath(self.root) if self.root else guess_root(self.filepath)
            msg = import_level(context, self.filepath, root, self.scale,
                               self.split_records, self.import_sky,
                               self.import_static, self.import_props, self.use_physics)
            self.report({"INFO"}, msg)
            return {"FINISHED"}

    class IMPORT_OT_tfu2_bst(bpy.types.Operator, ImportHelper):
        """Import a Force Unleashed II (Wii) geometry set (.bst + parts)"""
        bl_idname = "import_scene.tfu2_wii_bst"
        bl_label = "Import TFU2 Wii Set"
        bl_options = {"REGISTER", "UNDO"}
        filename_ext = ".bst"
        filter_glob: StringProperty(default="*.bst", options={"HIDDEN"})
        root: StringProperty(name="Extracted folder", default="", subtype="DIR_PATH")
        scale: FloatProperty(name="Scale", default=1.0, min=0.0001)
        split_records: BoolProperty(name="Split into pieces", default=False)
        import_sky: BoolProperty(name="Skybox", default=True)

        def execute(self, context):
            root = bpy.path.abspath(self.root) if self.root else guess_root(self.filepath)
            index = build_index(root, force=True)
            name = os.path.splitext(os.path.basename(self.filepath))[0]
            top = _collection(name, context.scene.collection)
            del MISSING[:]
            ok, tot = import_set(self.filepath, index, top, self.scale,
                                 self.split_records, self.import_sky)
            self.report({"INFO"}, "%s: %d/%d static pieces%s"
                        % (name, ok, tot, report_missing(name, root)))
            return {"FINISHED"}

    class IMPORT_OT_tfu2_model(bpy.types.Operator, ImportHelper):
        """Import Force Unleashed II (Wii) .smf/.smb models"""
        bl_idname = "import_scene.tfu2_wii_model"
        bl_label = "Import TFU2 Wii Model"
        bl_options = {"REGISTER", "UNDO"}
        filename_ext = ".smb"
        filter_glob: StringProperty(default="*.smf;*.smb", options={"HIDDEN"})
        files: bpy.props.CollectionProperty(type=bpy.types.OperatorFileListElement)
        directory: StringProperty(subtype="DIR_PATH")
        root: StringProperty(name="Extracted folder", default="", subtype="DIR_PATH")
        scale: FloatProperty(name="Scale", default=1.0, min=0.0001)

        def execute(self, context):
            names = [f.name for f in self.files] or [os.path.basename(self.filepath)]
            folder = self.directory or os.path.dirname(self.filepath)
            for n in names:
                p = os.path.join(folder, n)
                root = bpy.path.abspath(self.root) if self.root else guess_root(p)
                try:
                    import_model(p, build_index(root, force=True),
                                 context.scene.collection, self.scale)
                except Exception as e:
                    self.report({"WARNING"}, "%s: %s" % (n, e))
            return {"FINISHED"}

    _CLASSES = (IMPORT_OT_tfu2_lvl, IMPORT_OT_tfu2_bst, IMPORT_OT_tfu2_model)

    def _menu(self, context):
        self.layout.operator(IMPORT_OT_tfu2_lvl.bl_idname,
                             text="Force Unleashed II Wii Level (.lvl)")
        self.layout.operator(IMPORT_OT_tfu2_bst.bl_idname,
                             text="Force Unleashed II Wii Set (.bst)")
        self.layout.operator(IMPORT_OT_tfu2_model.bl_idname,
                             text="Force Unleashed II Wii Model (.smf/.smb)")

    def register():
        for c in _CLASSES:
            bpy.utils.register_class(c)
        bpy.types.TOPBAR_MT_file_import.append(_menu)

    def unregister():
        bpy.types.TOPBAR_MT_file_import.remove(_menu)
        for c in reversed(_CLASSES):
            bpy.utils.unregister_class(c)

    if __name__ == "__main__":
        register()
