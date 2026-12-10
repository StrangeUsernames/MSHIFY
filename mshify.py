#!/usr/bin/env python3
"""
mshify.py - MSHIFY: game models and levels to SWBF .msh / .odf / .wld, and .msh beautifying

Run by MSHIFY.bat (keep both files in the same folder), or directly:

  MSH editor: mshify_editor.html (open it in Chrome / Edge) - view, select / delete triangles, scale, save
  Scale a whole world (models and the object positions in its .wld / .lyr together):
    python mshify.py scale-world "<Worlds\\ABC>" 1.5
  Scale the .msh files of a folder (models only, each about its own origin):
    python mshify.py scale-msh "<folder>" 1.5 [--recursive 1]

  Beautify .msh files (materials, textures, incans, collision / sv / LOD copies):
    python mshify.py beautify-scan "<file or folder>"
    python mshify.py beautify "<file or folder>" [--out <folder> | --overwrite] [--platform PC]

  Jedi Outcast / Jedi Academy maps (.bsp, or the .pk3 / .zip / .rar / .7z they came in; jk_bsp.py):
    python mshify.py scene "<map archive or folder>" "<output folder>" --colors 1
  world geometry (lightmaps as vertex colours), curved patches, doors / brush models, md3 props, shaders
  (alpha, additive, two-sided, scrolling, glow, sky / nodraw / water), the sky box as a dome, lights / sun,
  fx_runner effects (.efx -> .fx), spawn / flag / pickup markers. The installed games' base pk3s are read
  for everything the map reuses.

  Force Unleashed (Xbox 360) player costumes -> SWBF2 soldier msh on the stock skeleton (tfu360_chars.py):
    python mshify.py tfu-players "<LevelPacks or player folder>" --list
    python mshify.py tfu-players "<LevelPacks or player folder>" "<side folder>" [--files 1,3]

  The Force Unleashed (Wii) levels, straight from the game files:
    python mshify.py list    "<PropData folder>"
    python mshify.py convert "<PropData folder>" "<output folder>" --levels A

  Model / scene files - FBX (binary or ASCII 7.x), glTF / GLB, OBJ, GTO - such
  as the FBX levels made for Jedi Alliance (DS), Lethal Alliance (DS), LEGO
  Star Wars III (PSP) and Republic Heroes (Wii), or anything from Blender:
    python mshify.py scan  "<file or folder>"
    python mshify.py scene "<file or folder>" "<output folder>" --mode level
    python mshify.py dump  model.gto          (writes model_gto.txt)

  Characters - rigged models to skinned msh with the game's skeleton:
    python mshify.py chars-scan "<file or folder>"
    python mshify.py chars "<file or folder>" "<output folder>"
  Found automatically: TFU Wii .mdl with a skeleton section (bone names and
  hierarchy from a matching .anm next to it), glTF with a skin, FBX with Skin /
  Cluster deformers (Autodesk and Blender cluster conventions). Each msh has a
  DummyRoot, the bones (hidden BONE models with their bind transforms) and the
  SKIN model with up to 4 weights per vertex (WGHT) and its envelope (ENVL).

TFU Wii levels: for every level (the chunk files CC_chunk_01_lv3.bni, ... of
one level code such as CC) it
  * reads the chunks' placement files (.lv3.bni) to find which models the level
    uses and where they go, resolving each object type to its model through
    global.model.bni (and <level>.model.bni) when they are in the folder
  * reads the models straight from the .BPK archives in the folder
  * includes each chunk's level geometry - every overlay mesh the game's levels.ini lists
    for the level's chunks (*_Viz_* meshes, alpha overlays, cut-scene sets), found in any
    archive (also the shared *_Sh archives); without levels.ini the *_Viz_* meshes in each
    chunk's own archive (already in world
    space) as objects at the origin
  * TFU Wii levels come out mirrored, so by default the whole level is mirrored on
    X, Y and Z and turned 180 degrees around X (= mirrored left/right, right way up):
    --mirror xyz --rotate x:180; any axes / turns can be given, --mirror none --rotate none
    keeps the game's own space
  * TFU game space (Y up) is the same as .msh space; only the units change
    (centimetres -> metres, --scale 0.01)

Model / scene files:
  * --mode level: one world per file. Every mesh node is placed in a .wld;
    nodes that use the same mesh (or identical geometry) share one msh/odf
  * --mode model: one msh per file, all nodes baked into it (props, characters)
  * a file converts as if it was imported into Blender and exported with the
    SWBF-msh-Blender-IO add-on: axes and units are read from the file (FBX
    GlobalSettings; glTF and OBJ are Y up), --up y / z overrides that
  * node hierarchies, FBX pivots / pre- and post-rotations, glTF matrices or
    TRS, instancing and mirrored nodes are handled
  * textures: found next to the file, by name in its folder tree, or in
    --textures folders; PNG / TGA (and JPG / DDS / BMP / TIFF with Pillow)
    are written as .tga. glTF alpha modes, double-sided materials and normal
    maps are kept; other alpha is judged from the texture (1-bit = hard-edged,
    smooth = blended)
  * GTO: standard Tweak GTO polygon objects, and TFU PlatformGeometry blocks
    on a best-effort basis; 'dump' writes a file's layout for checking

Both:
  * writes, under <output>\\<LEVEL or file>\\:
        msh\\<model>.msh  + .tga textures   one per model (and per scale used)
        odf\\<model>.odf                    a prop ODF for each msh
        world1\\<name>.wld                  every placement, ready for ZeroEditor /
                                           WorldEdit (positions in metres)
        <name>_placements.json             the same placements with the source values
  * .wld rotations/positions are written exactly as WorldEdit writes them
  * SWBF objects cannot be scaled, so a prop placed with a scale gets its own
    msh/odf with the scale baked in (e.g. P0411_CC_Crate06_s150)
  * at most 32767 vertices per msh segment; larger meshes are split into
    several segments
  * optional hidden copies in each msh, like MSH Prepare: collision_<name>,
    <name>_lod2 / <name>_lod3 (55% / 33% of the triangles, quadric-error edge
    collapse that keeps borders, material borders and UV seams) and
    sv_<name> shadow volumes (closed meshes only, or all)
  * normal maps go in the second texture slot with the SWBF2 Normalmapped
    render type when asked
  * warns when a world has more than 1200 named objects (SWBF2 limit)
  * --world <Worlds\\ABC> puts everything into an existing world instead: msh / odf into
    its msh / odf folders and the placements merged into its .wld (--merge wld, objects
    from an earlier merge are replaced) or written as a new layer <world>_<level>.lyr
    that is added to the .ldx and the world .req (--merge layer); backups *.mshify.bak

Needs Python 3.6+. Pillow (pip install pillow) is only needed for JPG, DDS,
BMP and TIFF textures.
"""
import math
import os
import re
import struct
# --------------------------------------------------------------------------
# TFU Wii readers (models, textures, .bni, RKV2 archives, model definitions),
# taken unchanged from the io_scene_tfu Blender add-on (Blender-free parts).
# --------------------------------------------------------------------------
import math
import os
import re
import struct


TEX_EXTS = (".png", ".dds", ".tga", ".bmp", ".jpg", ".tpl", ".tex")


def _cstr(buf, off):
    if not 0 <= off < len(buf):
        return ""
    end = buf.find(b"\0", off)
    return buf[off:end if end >= 0 else len(buf)].decode("latin-1")


class Submesh(object):
    def __init__(self):
        self.name = ""
        self.material = ""
        self.record = None
        self.index = 0
        self.offset = 0
        self.positions = []   # [(x,y,z)] world/bind space
        self.weights = []     # per position: ((bone,...), (w,...)) or None
        self.uvs = []         # [(u,v)] origin top-left
        self.colors = []      # [(r,g,b,a)] 0..1
        self.normals = []     # referenced by corners
        self.tangents = []    # parallel to normals for 15-byte vertices: (tx,ty,tz,bx,by,bz)
        self.vstride = 0
        self.tris = []        # [(corner,corner,corner)], corner=(pos,nrm,col,uv)
        self.bbox_min = (0.0, 0.0, 0.0)


class Model(object):
    def __init__(self):
        self.platform = "?"
        self.materials = []
        self.records = []     # [(name, bbox_min)]
        self.bones = []       # [(row0,row1,row2,translation)]
        self.submeshes = []
        self.notes = []


def _finish(sm):
    if sm.positions:
        sm.bbox_min = tuple(min(v[k] for v in sm.positions) for k in range(3))


def _compute_normals(sm):
    """Smooth normals from faces (used where the file has none we can read)."""
    acc = {}

    def key(p):
        return (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    for tri in sm.tris:
        a, b, c = [sm.positions[k[0]] for k in tri]
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        for k in tri:
            s = acc.setdefault(key(sm.positions[k[0]]), [0.0, 0.0, 0.0])
            s[0] += n[0]; s[1] += n[1]; s[2] += n[2]
    sm.normals = []
    nidx = {}
    new_tris = []
    for tri in sm.tris:
        nt = []
        for (pi, ni, ci, ui) in tri:
            k = key(sm.positions[pi])
            if k not in nidx:
                s = acc[k]
                l = math.sqrt(s[0] * s[0] + s[1] * s[1] + s[2] * s[2]) or 1.0
                nidx[k] = len(sm.normals)
                sm.normals.append((s[0] / l, s[1] / l, s[2] / l))
            nt.append((pi, nidx[k], ci, ui))
        new_tris.append(tuple(nt))
    sm.tris = new_tris


_GX_TRI_OPS = (0x80, 0x90, 0x98, 0xA0)


_GX_ALL_OPS = _GX_TRI_OPS + (0xA8, 0xB0, 0xB8)


def _gx_stride(mdg, base, dl_size, nprims):
    """Vertex size depends on the GX vertex format. Known layouts:
    9 bytes  = pos16, normal s8x3, colour16, uv16
    15 bytes = pos16, normal+tangent+binormal s8x3x3, colour16, uv16
    Anything else is found by testing which size parses the list cleanly."""
    order = [9, 15] + [s for s in range(4, 41) if s not in (9, 15)]
    end = base + dl_size
    for st in order:
        q, ok = base, True
        for _ in range(nprims):
            if q + 3 > end or (mdg[q] & 0xF8) not in _GX_ALL_OPS:
                ok = False
                break
            q += 3 + struct.unpack_from(">H", mdg, q + 1)[0] * st
        if ok and end - 32 < q <= end and not any(bytearray(mdg[q:end])):
            return st
    raise ValueError("could not determine GX vertex layout")


def _gx_tris(op, n):
    if op == 0x98:
        for i in range(2, n):
            yield (i - 2, i - 1, i) if i % 2 == 0 else (i - 1, i - 2, i)
    elif op == 0x90:
        for i in range(0, n - 2, 3):
            yield (i, i + 1, i + 2)
    elif op == 0xA0:
        for i in range(2, n):
            yield (0, i - 1, i)
    elif op == 0x80:
        for i in range(0, n - 3, 4):
            yield (i, i + 1, i + 2)
            yield (i, i + 2, i + 3)


def _read_wii_submesh(mdg, p, nbones):
    (_, _, _, nprims, vfmt, _, _,
     dl_size, col_size, pos_size, uv_size) = struct.unpack_from(">hhhhhhiiiii", mdg, p)
    if min(dl_size, col_size, pos_size, uv_size) < 0 or p + 32 + dl_size > len(mdg):
        raise ValueError("bad submesh header at 0x%x" % p)
    base = p + 32
    end = base + dl_size + col_size + pos_size + uv_size
    sm = Submesh()
    sm.offset = p

    stride = 12 if vfmt == -1 else 16
    po = base + dl_size + col_size
    for i in range(pos_size // stride):
        o = po + i * stride
        sm.positions.append(struct.unpack_from(">3f", mdg, o))
        w = None
        if stride == 16 and nbones:
            b0, b1, wa = bytearray(mdg[o + 12:o + 15])
            if b0 < nbones and b1 < nbones:
                wa = wa / 255.0
                w = ((b0,), (1.0,)) if b0 == b1 or wa >= 1.0 else ((b0, b1), (wa, 1.0 - wa))
        sm.weights.append(w)

    co = base + dl_size
    for i in range(col_size // 4):
        r, g, b, a = bytearray(mdg[co + i * 4: co + i * 4 + 4])
        sm.colors.append((r / 255.0, g / 255.0, b / 255.0, a / 255.0))

    uo = po + pos_size
    for i in range(uv_size // 4):
        u, v = struct.unpack_from(">hh", mdg, uo + i * 4)
        sm.uvs.append((u / 4096.0, v / 4096.0))

    vstride = _gx_stride(mdg, base, dl_size, nprims)
    sm.vstride = vstride
    known = vstride in (9, 15)
    npos, ncol, nuv = len(sm.positions), max(len(sm.colors) - 1, 0), max(len(sm.uvs) - 1, 0)
    q = base
    for _ in range(nprims):
        op = mdg[q] & 0xF8
        n = struct.unpack_from(">H", mdg, q + 1)[0]
        q += 3
        verts = []
        for _ in range(n):
            pi = struct.unpack_from(">H", mdg, q)[0]
            if known:
                nx, ny, nz = struct.unpack_from(">3b", mdg, q + 2)
                sm.normals.append((nx / 64.0, ny / 64.0, nz / 64.0))
                if vstride == 15:
                    t = struct.unpack_from(">6b", mdg, q + 5)
                    sm.tangents.append(tuple(v / 64.0 for v in t))
            else:
                sm.normals.append((0.0, 0.0, 0.0))
            ci, ui = struct.unpack_from(">HH", mdg, q + vstride - 4) if vstride >= 6 else (0, 0)
            verts.append((min(pi, npos - 1), len(sm.normals) - 1, min(ci, ncol), min(ui, nuv)))
            q += vstride
        if op in _GX_TRI_OPS:
            for a, b, c in _gx_tris(op, n):
                ta, tb, tc = verts[a], verts[b], verts[c]
                if ta[0] != tb[0] and tb[0] != tc[0] and tc[0] != ta[0]:
                    sm.tris.append((ta, tb, tc))
    if not known:
        _compute_normals(sm)
    # the position table is padded to 32 bytes and the padding is not always
    # zeroed: drop trailing entries no triangle uses
    used = max((c[0] for t in sm.tris for c in t), default=-1) + 1
    del sm.positions[used:]
    del sm.weights[used:]
    _finish(sm)
    return sm, end


def _read_wii_cloth(mdl, off, count):
    """Cloth sections (type 2) in a Wii MDL; logic from force_unleashed_wii.exe."""
    out = []
    for _ in range(count):
        (nverts, voff, nrender, roff, _, _, nstrips, soff, _, foff, _, _) = \
            struct.unpack_from(">12i", mdl, off)
        name = _cstr(mdl, off + 48)
        off += 48 + 32 + 8
        sm = Submesh()
        sm.name = sm.material = "cloth_" + (name or str(len(out)))
        pos = [struct.unpack_from(">3f", mdl, voff + i * 32) for i in range(nverts)]
        for i in range(nrender):
            o = roff + i * 64
            pi = struct.unpack_from(">I", mdl, o + 32)[0]
            sm.positions.append(pos[pi] if pi < len(pos) else (0.0, 0.0, 0.0))
            sm.weights.append(None)
            sm.uvs.append(struct.unpack_from(">2f", mdl, o + 40))
        counts = [struct.unpack_from(">iihhi", mdl, soff + i * 16)[2] for i in range(nstrips)]
        q = foff
        for n in counts:
            idx = [struct.unpack_from(">H", mdl, q + j * 4 + 2)[0] for j in range(n)]
            q += n * 4
            for i in range(2, n):
                a, b, c = idx[i - 2], idx[i - 1], idx[i]
                if a == b or b == c or c == a or max(a, b, c) >= nrender:
                    continue
                tri = (c, b, a) if i % 2 == 0 else (a, b, c)
                sm.tris.append(tuple((k, 0, 0, k) for k in tri))
        _compute_normals(sm)
        _finish(sm)
        out.append(sm)
    return out


def _read_ps2_submesh(mdg, p):
    total = struct.unpack_from("<h", mdg, p)[0]
    if total <= 0:
        raise ValueError("bad PS2 submesh header at 0x%x" % p)
    sm = Submesh()
    sm.offset = p
    q = p + 24
    done = 0
    while done < total:
        n = struct.unpack_from("<i", mdg, q + 4)[0]
        if n <= 0 or q + 44 + n * 16 > len(mdg):
            raise ValueError("bad PS2 vertex packet at 0x%x" % q)
        done += n
        q += 44
        base = len(sm.positions)
        flags = []
        for i in range(n):
            x, y, z, f, w = struct.unpack_from("<3fhh", mdg, q + i * 16)
            sm.positions.append((x, y, z))
            sm.weights.append(None)
            flags.append((f, w))
        q += n * 16 + 4 + 4 * n + 4
        for i in range(n):
            u, v = struct.unpack_from("<hh", mdg, q + i * 8)
            sm.uvs.append((u / 4096.0, v / 4096.0))
        q += n * 8 + 4 + 4 * n + 8
        for j in range(2, n):
            f, w = flags[j]
            if f != 0:
                continue                      # strip restart (ADC bit)
            tri = (j - 2, j - 1, j) if w == 16256 else (j, j - 1, j - 2)
            sm.tris.append(tuple((base + k, 0, 0, base + k) for k in tri))
    _compute_normals(sm)
    _finish(sm)
    return sm, (q + 15) & ~15


def _detect_platform(mdl, mdg):
    if mdl is not None and len(mdl) >= 0x70:
        for e, plat in ((">", "Wii"), ("<", "PS2")):
            rec = struct.unpack_from(e + "I", mdl, 0x50)[0]
            if 0x60 <= rec < len(mdl):
                return e, plat
    if mdg[4:32] == b"\xff" * 28:
        return ">", "Wii"
    return "<", "PS2"


def _read_mdl(m, mdl, E):
    def u16(o):
        return struct.unpack_from(E + "H", mdl, o)[0]

    def u32(o):
        return struct.unpack_from(E + "I", mdl, o)[0]
    nrec, nmat = u16(4), u16(6)
    nsections, nsub = u16(12), u16(14)
    rec_tab, mat_tab, sec_tab, draw_tab = u32(0x50), u32(0x54), u32(0x60), u32(0x68)

    for i in range(nmat):
        try:
            m.materials.append(_cstr(mdl, u32(mat_tab + i * 4)) or "material%d" % i)
        except struct.error:
            m.materials.append("material%d" % i)
    for r in range(nrec):
        o = rec_tab + r * 64
        try:
            m.records.append((_cstr(mdl, u32(o + 0x30)),
                              struct.unpack_from(E + "3f", mdl, o)))
        except struct.error:
            break

    cloth = []
    for s in range(nsections):
        o = sec_tab + s * 16
        try:
            stype, soff, scount = u16(o), u32(o + 4), u32(o + 8)
        except struct.error:
            break
        if stype == 9:
            bones = []
            try:
                for b in range(scount):
                    bo = soff + b * 192
                    rows = [struct.unpack_from(E + "3f", mdl, bo + 0x80 + k * 16) for k in range(3)]
                    t = struct.unpack_from(E + "3f", mdl, bo + 0xB0)
                    if any(abs(sum(c * c for c in r) - 1.0) > 0.1 for r in rows) or \
                            any(not math.isfinite(c) or abs(c) > 1e6 for c in t):
                        raise ValueError
                    bones.append((rows[0], rows[1], rows[2], t))
                m.bones = bones
            except (ValueError, struct.error):
                m.notes.append("skeleton not recognised on this platform; skipped")
        elif stype == 2:
            cloth.append((soff, scount))

    slots = []
    if draw_tab:
        try:
            slots = [u32(draw_tab + i * 4) for i in range(nrec * nmat)]
        except struct.error:
            slots = []
    return nsub, nrec, slots, cloth


def parse_model(mdl, mdg):
    """mdl may be None (MDG only): geometry is read with generic names."""
    m = Model()
    E, m.platform = _detect_platform(mdl, mdg)
    nsub, nrec, slots, cloth = (None, 0, [], [])
    if mdl is not None:
        nsub, nrec, slots, cloth = _read_mdl(m, mdl, E)

    p = 32 if m.platform == "Wii" else 16
    i = 0
    while (nsub is None and p + 32 <= len(mdg)) or (nsub is not None and i < nsub):
        try:
            if m.platform == "Wii":
                sm, p = _read_wii_submesh(mdg, p, len(m.bones))
            else:
                sm, p = _read_ps2_submesh(mdg, p)
        except Exception as e:
            if nsub is not None:
                m.notes.append("submesh %d: %s - stopped reading here" % (i, e))
            break
        sm.index = i
        m.submeshes.append(sm)
        i += 1

    # material/record from the draw table ([material][record] grid of MDG
    # offsets); if the offsets don't match exactly, fall back to file order.
    nz = sorted((v, k) for k, v in enumerate(slots) if v)
    for sm in m.submeshes:
        if sm.offset in slots:
            slot = slots.index(sm.offset)
        elif sm.index < len(nz):
            slot = nz[sm.index][1]
        else:
            slot = -1
        if slot >= 0 and nrec:
            mi, ri = slot // nrec, slot % nrec
            sm.material = m.materials[mi] if mi < len(m.materials) else "material%d" % mi
            sm.record = m.records[ri][0] if ri < len(m.records) else None
        else:
            sm.material = "submesh%d" % sm.index

    render = [r for r in m.records if r[0] and not r[0].upper().startswith("C_")]
    used = {}
    for sm in m.submeshes:
        if len(m.records) > 1 and sm.record:
            base = sm.record
        elif len(render) > 1:
            base = min(render, key=lambda r: sum((a - b) ** 2 for a, b in zip(r[1], sm.bbox_min)))[0]
        else:
            base = sm.material
        n = used.get(base, 0) + 1
        used[base] = n
        sm.name = base if n == 1 else "%s_%d" % (base, n)

    for off, count in cloth:
        if m.platform != "Wii":
            m.notes.append("PS2 cloth sections are not supported yet; skipped")
            continue
        try:
            m.submeshes.extend(_read_wii_cloth(mdl, off, count))
        except Exception as e:
            m.notes.append("cloth section skipped: %s" % e)
    return m


TEX_RGBA8, TEX_NORMAL, TEX_CMPR = 0, 75, 76


_TEX_BLOCK = {TEX_RGBA8: (4, 4, 64), TEX_NORMAL: (4, 4, 32), TEX_CMPR: (8, 8, 32)}


def parse_tex_header(data):
    """Returns (format, width, height, mips, alpha) or None if not a Wii TEX."""
    if len(data) < 32:
        return None
    fmt, w, h, size, z0, mips, alpha, z1 = struct.unpack_from(">8I", data, 0)
    if fmt not in _TEX_BLOCK or not (0 < w <= 8192 and 0 < h <= 8192):
        return None
    if size + 32 != len(data) or z0 or z1 or alpha > 1 or mips & 0xFFFF:
        return None
    return fmt, w, h, (mips >> 16) + 1, alpha


def _pad(v, n):
    return (v + n - 1) // n * n


def _crop(rgba, pw, w, h):
    if pw == w:
        return bytes(rgba[:w * h * 4])
    return b"".join(bytes(rgba[y * pw * 4:(y * pw + w) * 4]) for y in range(h))


_REV2 = bytes(((b & 3) << 6) | ((b >> 2 & 3) << 4) | ((b >> 4 & 3) << 2) | (b >> 6)
              for b in range(256))


def tex_cmpr_to_dxt1(src, w, h):
    """GX CMPR (8x8 tiles of four big-endian DXT1 blocks) -> linear DXT1 at
    the padded size (multiples of 8)."""
    pw, ph = _pad(w, 8), _pad(h, 8)
    bw = pw // 4
    out = bytearray(pw * ph // 2)
    s = 0
    for ty in range(0, ph // 4, 2):
        for tx in range(0, bw, 2):
            for sy, sx in ((0, 0), (0, 1), (1, 0), (1, 1)):
                d = ((ty + sy) * bw + tx + sx) * 8
                out[d:d + 8] = (src[s + 1:s + 2] + src[s:s + 1] + src[s + 3:s + 4] +
                                src[s + 2:s + 3] + src[s + 4:s + 8].translate(_REV2))
                s += 8
    return bytes(out), pw, ph


def tex_rgba8_to_rgba(src, w, h):
    pw, ph = _pad(w, 4), _pad(h, 4)
    out = bytearray(pw * ph * 4)
    s = 0
    for ty in range(0, ph, 4):
        for tx in range(0, pw, 4):
            ar, gb = src[s:s + 32], src[s + 32:s + 64]
            s += 64
            for y in range(4):
                d = ((ty + y) * pw + tx) * 4
                o = y * 8
                out[d + 0:d + 16:4] = ar[o + 1:o + 8:2]   # R
                out[d + 1:d + 16:4] = gb[o + 0:o + 8:2]   # G
                out[d + 2:d + 16:4] = gb[o + 1:o + 8:2]   # B
                out[d + 3:d + 16:4] = ar[o + 0:o + 8:2]   # A
    return _crop(out, pw, w, h)


_NZ = None


def _normal_z_table():
    """Z (0..255) for every X,Y byte pair, rebuilt from the unit length."""
    global _NZ
    if _NZ is None:
        t = bytearray(65536)
        for x in range(256):
            nx = x / 127.5 - 1.0
            for y in range(256):
                ny = y / 127.5 - 1.0
                nz = math.sqrt(max(0.0, 1.0 - nx * nx - ny * ny))
                t[x * 256 + y] = int(nz * 127.5 + 127.5 + 0.5)
        _NZ = bytes(t)
    return _NZ


def tex_normal_to_rgba(src, w, h):
    pw, ph = _pad(w, 4), _pad(h, 4)
    out = bytearray(pw * ph * 4)
    nz = _normal_z_table()
    s = 0
    for ty in range(0, ph, 4):
        for tx in range(0, pw, 4):
            blk = src[s:s + 32]
            s += 32
            for y in range(4):
                d = ((ty + y) * pw + tx) * 4
                row = blk[y * 8:y * 8 + 8]
                out[d + 0:d + 16:4] = row[0::2]           # X
                out[d + 1:d + 16:4] = row[1::2]           # Y
                out[d + 2:d + 16:4] = bytes(nz[row[i] * 256 + row[i + 1]] for i in range(0, 8, 2))
                out[d + 3:d + 16:4] = b"\xff\xff\xff\xff"
    return _crop(out, pw, w, h)


def dxt1_to_rgba(dxt, w, h):
    """Linear DXT1 (w, h multiples of 4) -> RGBA8 rows, top row first."""
    out = bytearray(w * h * 4)
    bw = w // 4
    for bi in range(len(dxt) // 8):
        c0, c1, bits = struct.unpack_from("<HHI", dxt, bi * 8)
        pal = []
        for c in (c0, c1):
            r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
            pal.append(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2), 255))
        a, b = pal
        if c0 > c1:
            pal.append(tuple((2 * a[k] + b[k]) // 3 for k in range(3)) + (255,))
            pal.append(tuple((a[k] + 2 * b[k]) // 3 for k in range(3)) + (255,))
        else:
            pal.append(tuple((a[k] + b[k]) // 2 for k in range(3)) + (255,))
            pal.append((0, 0, 0, 0))
        bx, by = (bi % bw) * 4, (bi // bw) * 4
        for p in range(16):
            d = ((by + p // 4) * w + bx + p % 4) * 4
            out[d:d + 4] = bytes(pal[(bits >> (2 * p)) & 3])
    return bytes(out)


def decode_tex(data):
    """Wii .tex -> (width, height, rgba bytes top row first, has_alpha, is_normal)
    or None."""
    hdr = parse_tex_header(data)
    if hdr is None:
        return None
    fmt, w, h, mips, alpha = hdr
    src = data[32:]
    if fmt == TEX_CMPR:
        dxt, pw, ph = tex_cmpr_to_dxt1(src, w, h)
        rgba = _crop(dxt1_to_rgba(dxt, pw, ph), pw, w, h)
    elif fmt == TEX_RGBA8:
        rgba = tex_rgba8_to_rgba(src, w, h)
    else:
        rgba = tex_normal_to_rgba(src, w, h)
    return w, h, rgba, bool(alpha), fmt == TEX_NORMAL


class Node(object):
    __slots__ = ("index", "key", "type", "values", "children", "bad")

    def get(self, key):
        for c in self.children:
            if c.key == key:
                return c
        return None


def parse_bni(d):
    if len(d) < 0x48 or struct.unpack_from(">I", d, 0x20)[0] != 100:
        raise ValueError("not a TFU .bni file (version field is not 100)")
    base = 0x44
    count = struct.unpack_from(">I", d, 0x24)[0]
    vals = base + struct.unpack_from(">I", d, 0x30)[0]
    pool = base + struct.unpack_from(">I", d, 0x2C)[0]
    pool_end = base + struct.unpack_from(">I", d, 0x34)[0]
    if not (base + 16 * count <= vals <= pool <= pool_end <= len(d)):
        raise ValueError("unexpected section layout")

    bad = set()
    nvals = (pool - vals) // 2

    def string(i, node):
        if i == 0xFFFF:
            return None
        o = pool + 4 * i
        if not pool <= o < pool_end:
            bad.add(node)
            return None
        e = d.find(b"\0", o)
        return d[o:e if e >= 0 else pool_end].decode("latin-1")

    raw = [struct.unpack_from(">HHHHHHI", d, base + 16 * i) for i in range(count)]
    # A list of records ends at a record whose last field is 0. Some files
    # (RH_chunk_01) leave leftover text in those end records instead of 0, so
    # a record also ends the list when its last field is not the value every
    # real record shares.
    live = collections.Counter(r[6] for r in raw if r[6]).most_common(1)
    live = live[0][0] if live else None

    def is_record(c):
        return c < count and raw[c][6] != 0 and (live is None or raw[c][6] == live)

    # Some level files (RH_chunk_01) have child lists that point back at an
    # ancestor; following those loops for ever made the tool stall. Every
    # record is built once, and a child that is already being built is skipped.
    built = set()

    def build(i, depth=0):
        built.add(i)
        nv, tname, key, vstart, child, flag, ptr = raw[i]
        n = Node()
        n.index, n.key, n.type = i, string(key, i), string(tname, i)
        nv = 0 if nv == 0xFFFF else nv
        if vstart + nv > nvals:
            bad.add(i)
            nv = 0
        n.values = [string(struct.unpack_from(">H", d, vals + 2 * (vstart + k))[0], i)
                    for k in range(nv)]
        n.children = []
        if child != 0xFFFF and child >= count:
            bad.add(i)
        elif child != 0xFFFF and depth < 64:
            c = child
            while is_record(c):
                if c in built:
                    bad.add(i)
                    break
                n.children.append(build(c, depth + 1))
                c += 1
        return n

    root = Node()
    root.index, root.key, root.type, root.values, root.children = -1, None, None, [], []
    i = 0
    while is_record(i):
        if i not in built:
            root.children.append(build(i))
        i += 1
    root.bad = len(bad)
    return root


def tree_lines(n, depth=0, out=None):
    out = [] if out is None else out
    if n.index >= 0:
        label = n.key or ""
        if n.type:
            label += (" " if label else "") + "<%s>" % n.type
        if n.values:
            label += " = " + ", ".join(v if v is not None else "" for v in n.values)
        out.append("  " * depth + label)
        depth += 1
    for c in n.children:
        tree_lines(c, depth, out)
    return out


def _floats(node, n=3, default=0.0):
    if node is None:
        return None
    out = []
    for v in node.values[:n]:
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            out.append(default)
    while len(out) < n:
        out.append(default)
    return out


def rotation_matrix(rx, ry, rz):
    """World rotation for stored angles (column vectors): Rx(-rx) Ry(-ry) Rz(-rz)."""
    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    cx, sx = math.cos(-rx), math.sin(-rx)
    cy, sy = math.cos(-ry), math.sin(-ry)
    cz, sz = math.cos(-rz), math.sin(-rz)
    X = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Y = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Z = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return mul(mul(X, Y), Z)


def placements(root, model_names=None):
    out = []
    for i, obj in enumerate(root.children):
        pos = _floats(obj.get("pos"))
        if pos is None:
            continue
        rot = _floats(obj.get("rot")) or [0.0, 0.0, 0.0]
        scale = _floats(obj.get("scale"), default=1.0) or [1.0, 1.0, 1.0]
        idn = obj.get("ID")
        R = rotation_matrix(*rot)
        m = [[R[r][0] * scale[0], R[r][1] * scale[1], R[r][2] * scale[2], pos[r]] for r in range(3)]
        m.append([0.0, 0.0, 0.0, 1.0])
        typ = obj.type or obj.key or ""
        out.append(dict(index=i, type=typ,
                        has_model=(typ.lower() in model_names) if model_names is not None else None,
                        id=idn.values[0] if idn and idn.values else "",
                        name=idn.values[1] if idn and len(idn.values) > 1 else "",
                        pos=pos, rot=rot, scale=scale, matrix=m))
    return out


class RKV2(object):
    """Krome RKV2 archive, little-endian:
        0x00 "RKV2", u32 file count, u32 name table size, ..., u32 entries offset (0x14)
        entries: 20 bytes each - u32 name offset, u32 0, u32 size, u32 data offset, u32 crc
        the name table follows the entries."""

    def __init__(self, path):
        self.path = path
        self.files = {}                         # lower-case name -> (name, offset, size)
        with open(path, "rb") as f:
            head = f.read(0x20)
            if len(head) < 0x20 or head[:4] != b"RKV2":
                raise ValueError("not an RKV2 archive")
            count, names_size = struct.unpack_from("<II", head, 4)
            entries = struct.unpack_from("<I", head, 0x14)[0]
            f.seek(entries)
            table = f.read(count * 20 + names_size)
        size = os.path.getsize(path)
        names = count * 20
        for i in range(count):
            no, _, length, off, _ = struct.unpack_from("<5I", table, i * 20)
            s = names + no
            e = table.find(b"\0", s)
            if e < 0 or off + length > size:
                continue
            name = table[s:e].decode("latin-1")
            self.files[name.lower()] = (name, off, length)

    def read(self, name):
        hit = self.files.get(name.lower())
        if hit is None:
            return None
        with open(self.path, "rb") as f:
            f.seek(hit[1])
            return f.read(hit[2])


class AssetIndex(object):
    """Finds game files by name in every .BPK of a folder (and, optionally, in
    loose files of other folders). One archive can be preferred, e.g. the
    level chunk's own archive."""

    def __init__(self, folders, loose_folders=()):
        self.archives = []
        self.loose = {}
        self.errors = []
        for folder in folders:
            for f in sorted(os.listdir(folder)):
                p = os.path.join(folder, f)
                if f.lower().endswith(".bpk") and os.path.isfile(p):
                    try:
                        self.archives.append(RKV2(p))
                    except Exception as e:
                        self.errors.append("%s: %s" % (f, e))
                elif os.path.isfile(p):
                    self.loose.setdefault(f.lower(), p)
        for folder in loose_folders:
            for r, _, fs in os.walk(folder):
                for f in fs:
                    self.loose.setdefault(f.lower(), os.path.join(r, f))
        self.prefer = None

    def archive_named(self, stem):
        for a in self.archives:
            if os.path.splitext(os.path.basename(a.path))[0].lower() == stem.lower():
                return a
        return None

    def where(self, name):
        n = name.lower()
        if self.prefer is not None and n in self.prefer.files:
            return self.prefer
        if n in self.loose:
            return self.loose[n]
        for a in self.archives:
            if n in a.files:
                return a
        return None

    def has(self, name):
        return self.where(name) is not None

    def read(self, name):
        w = self.where(name)
        if w is None:
            return None
        if isinstance(w, str):
            with open(w, "rb") as f:
                return f.read()
        return w.read(name)

    def names(self, archive=None):
        if archive is not None:
            return [v[0] for v in archive.files.values()]
        out = set(os.path.basename(p) for p in self.loose.values())
        for a in self.archives:
            out.update(v[0] for v in a.files.values())
        return sorted(out)


_EXTRA_PART = ("f_", "m_boundingbox", "c_")


def _is_extra_part(sm, allow_dmg=False):
    n = (sm.record or sm.name).lower()
    return n.startswith(_EXTRA_PART) or ("dmg" in n and not allow_dmg)


def _part_name(sm):
    return (sm.record or sm.name or "").lower()


class _ModelDefs(object):
    """Object type -> model name, from the game's model definition files
    (<level>.model.bni, then global.model.bni). Each type is a section whose
    keys follow it; 'alias' inherits from another type and 'model = %s' means
    the type's own name. About 200 types use a differently named model, e.g.
    P0091_SmallHealth_R -> P0091_SmallHealth."""

    def __init__(self, index, level_prefix=""):
        self.types = {}
        self.sources = []
        names = ([level_prefix + ".model.bni"] if level_prefix else []) + ["global.model.bni"]
        for n in names:
            for cand in (n, n.replace(".model.bni", "_model.bni")):
                data = index.read(cand)
                if not data:
                    continue
                try:
                    self._load(parse_bni(data))
                    self.sources.append(cand)
                except Exception as e:
                    print("TFU: could not read %s: %s" % (cand, e))
                break

    def _load(self, root):
        cur, raw = None, None
        if not hasattr(self, "sections"):
            self.sections = {}
        for c in root.children:
            if c.type:
                cur = self.types.setdefault(c.type.lower(), {})   # first file wins
                t = c.type.lower()
                raw = self.sections.setdefault(t, []) if t not in self.sections else None
                for k in c.children:
                    if k.key and k.values:
                        cur.setdefault(k.key.lower(), k.values[0])
                    if raw is not None:
                        raw.append(k)
            else:
                if cur is not None and c.key and c.values:
                    cur.setdefault(c.key.lower(), c.values[0])
                if raw is not None:
                    raw.append(c)

    def section(self, typ, key):
        """A type's (or its aliases') sub-section / key node, e.g. 'shatter', or None."""
        t, seen = typ.lower(), set()
        while t and t not in seen:
            seen.add(t)
            for n in getattr(self, "sections", {}).get(t, []):
                if (n.key or "").lower() == key.lower():
                    return n
            t = (self.types.get(t, {}).get("alias") or "").lower()
        return None

    def value(self, typ, key):
        """A key's value for a type, following its aliases."""
        t, seen = typ.lower(), set()
        while t and t not in seen:
            seen.add(t)
            s = self.types.get(t)
            if s is None:
                return None
            if key.lower() in s:
                return s[key.lower()]
            t = (s.get("alias") or "").lower()
        return None

    def model(self, typ):
        """Model name for a type, or None when the type has no model."""
        t, seen = typ.lower(), set()
        while t and t not in seen:
            seen.add(t)
            s = self.types.get(t)
            if s is None:
                return None
            m = s.get("model")
            if m:
                return typ if m.strip() == "%s" else m.strip()
            t = (s.get("alias") or "").lower()
        return None

    def known(self, typ):
        return typ.lower() in self.types


_ASSET_NAME = re.compile(r"^[A-Za-z]\d{3,4}_")


def _model_candidates(typ, defs):
    out = []
    m = defs.model(typ) if defs else None
    for c in (m, typ, typ[:-4] if typ.lower().endswith("_wii") else None):
        if c and c.lower() not in (x.lower() for x in out):
            out.append(c)
    return out


def _find_model(index, typ, defs):
    """(model name or None, candidates tried)."""
    cands = _model_candidates(typ, defs)
    for c in cands:
        if index.has(c + ".mdg"):
            return c, cands
    return None, cands


def _placed_objects(node, depth=0):
    """Objects with a position: typed nodes with a 'pos' child, also inside
    typed group sections."""
    for c in node.children:
        if c.type and c.get("pos") is not None:
            yield c
        elif c.type and c.children and depth < 8:
            for g in _placed_objects(c, depth + 1):
                yield g


def _chunk_name(filename):
    stem = os.path.basename(filename)
    low = stem.lower()
    for tag in ("_lv3", ".lv3"):
        if tag in low:
            return stem[:low.find(tag)]
    return stem.split(".")[0]


def placements_one(obj):
    """Placement of one top-level .bni object (see placements())."""
    holder = Node()
    holder.index, holder.key, holder.type, holder.values, holder.children = -1, None, None, [], [obj]
    return placements(holder)[0]


# ==========================================================================
# Console output
# ==========================================================================
import argparse
import collections
import glob
import gc
import json
import subprocess
import sys
import time

_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if _COLOR and os.name == "nt":
    os.system("")                       # turns on ANSI colours in the Windows console


def _c(code, text):
    return "\x1b[%sm%s\x1b[0m" % (code, text) if _COLOR else text


def cyan(t): return _c("96", t)
def green(t): return _c("92", t)
def yellow(t): return _c("93", t)
def red(t): return _c("91", t)
def grey(t): return _c("90", t)
def bold(t): return _c("1", t)


class Log(object):
    """Prints to the console and keeps a plain-text copy for the log file."""

    def __init__(self):
        self.lines = []

    def __call__(self, text="", plain=None):
        print(text)
        self.lines.append(plain if plain is not None else _strip_ansi(text))

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lines) + "\n")


_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(t):
    return _ANSI.sub("", t)


def progress(done, total, label):
    if not _COLOR:
        return
    width = 28
    fill = int(width * done / max(total, 1))
    bar = "█" * fill + "░" * (width - fill)
    label = (label[:34] + "…") if len(label) > 35 else label
    sys.stdout.write("\r   %s %s %3d%%  %-36s" % (cyan(bar), grey("%d/%d" % (done, total)),
                                                  int(100 * done / max(total, 1)), label))
    sys.stdout.flush()
    if done >= total:
        sys.stdout.write("\r" + " " * 90 + "\r")
        sys.stdout.flush()


# ==========================================================================
# SWBF .msh writer (chunk layout as written by the SWBF-msh-Blender-IO add-on)
# ==========================================================================
# Coordinates: TFU game space (Y up) is the same as .msh space, so positions
# are only scaled (game units are centimetres, SWBF units are metres).

MSH_MAX_VERTS = 32767          # strip indices use bit 15 as the strip-start flag
FLAG_HARDEDGED = 16
RENDER_NORMALMAPPED = 27      # SWBF2 "Normalmapped" (ATRB render type 0x1B)
NAMED_OBJECT_LIMIT = 1200     # SWBF2 limit for named world objects


class _Chunk(object):
    def __init__(self, tag):
        self.tag = tag
        self.parts = []

    def child(self, tag):
        c = _Chunk(tag)
        self.parts.append(c)
        return c

    def raw(self, data):
        self.parts.append(bytes(data))
        return self

    def u32(self, *v): return self.raw(struct.pack("<%dI" % len(v), *v))
    def u16(self, *v): return self.raw(struct.pack("<%dH" % len(v), *v))
    def u8(self, *v): return self.raw(struct.pack("<%dB" % len(v), *v))
    def f32(self, *v): return self.raw(struct.pack("<%df" % len(v), *v))

    def string(self, s):
        return self.raw(s.encode("latin-1", "replace") + b"\0")

    def encode(self):
        body = b"".join(p.encode() if isinstance(p, _Chunk) else p for p in self.parts)
        if len(body) % 4:
            body += b"\0" * (4 - len(body) % 4)
        return self.tag.encode("ascii") + struct.pack("<I", len(body)) + body


class Segment(object):
    """One material's geometry, at most MSH_MAX_VERTS vertices."""

    def __init__(self, material):
        self.material = material
        self.keys = {}
        self.positions, self.normals, self.uvs, self.colors = [], [], [], []
        self.tris = []

    def vertex(self, pos, nrm, uv, col):
        key = (pos, nrm, uv, col)
        i = self.keys.get(key)
        if i is None:
            i = self.keys[key] = len(self.positions)
            self.positions.append(pos)
            self.normals.append(nrm)
            self.uvs.append(uv)
            self.colors.append(col)
        return i


def _stripify(tris):
    """Greedy triangle strips; even triangles (a,b,c), odd triangles (b,a,c)."""
    edge = {}
    for t, (a, b, c) in enumerate(tris):
        for x, y, z in ((a, b, c), (b, c, a), (c, a, b)):
            edge.setdefault((x, y), []).append((t, z))
    used = [False] * len(tris)

    def grow(s):
        taken, taken_set = [], set()
        while True:
            i = len(s)
            key = (s[i - 2], s[i - 1]) if i % 2 == 0 else (s[i - 1], s[i - 2])
            nxt = None
            for t, z in edge.get(key, ()):
                if not used[t] and t not in taken_set and z != s[i - 1] and z != s[i - 2]:
                    nxt = (t, z)
                    break
            if nxt is None:
                return s, taken
            taken.append(nxt[0])
            taken_set.add(nxt[0])
            s.append(nxt[1])

    strips = []
    for t0, (a, b, c) in enumerate(tris):
        if used[t0]:
            continue
        best = None
        for s0 in ((a, b, c), (b, c, a), (c, a, b)):
            used[t0] = True
            s, taken = grow(list(s0))
            used[t0] = False
            if best is None or len(taken) > len(best[1]):
                best = (s, taken)
        used[t0] = True
        for t in best[1]:
            used[t] = True
        strips.append(best[0])
    return strips


def _pack_color(c):
    r, g, b, a = (max(0, min(255, int(v * 255.0 + 0.5))) for v in c)
    return (a << 24) | (r << 16) | (g << 8) | b


def _bbox11(pts):
    """GEOM / SINF BBOX: rotation (identity), centre, half extents, radius - real bounds (editors cull with it)."""
    pts = list(pts)
    if not pts:
        return (0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    e = [(b - a) / 2 for a, b in zip(lo, hi)]
    return (0.0, 0.0, 0.0, 1.0, c[0], c[1], c[2], e[0], e[1], e[2], math.sqrt(sum(x * x for x in e)))


def _write_geometry(modl, segments, mat_index):
    geom = modl.child("GEOM")
    geom.child("BBOX").f32(*_bbox11(p for seg in segments for p in seg.positions))
    for seg in segments:
        segm = geom.child("SEGM")
        segm.child("MATI").u32(mat_index[seg.material])
        posl = segm.child("POSL").u32(len(seg.positions))
        posl.f32(*[c for p in seg.positions for c in p])
        nrml = segm.child("NRML").u32(len(seg.normals))
        nrml.f32(*[c for n in seg.normals for c in n])
        if seg.colors and seg.colors[0] is not None:
            segm.child("CLRL").u32(len(seg.colors), *[_pack_color(c) for c in seg.colors])
        uv0l = segm.child("UV0L").u32(len(seg.uvs))
        uv0l.f32(*[c for uv in seg.uvs for c in uv])
        ndxl = segm.child("NDXL").u32(len(seg.tris))
        for t in seg.tris:
            ndxl.u16(3, *t)
        segm.child("NDXT").u32(len(seg.tris)).u16(*[i for t in seg.tris for i in t])
        strips = _stripify(seg.tris)
        flat = []
        for s in strips:
            flat += [s[0] | 0x8000, s[1] | 0x8000] + s[2:]
        segm.child("STRP").u32(len(flat)).u16(*flat)


def write_msh(path, name, parts, materials):
    """parts: [(model name, parent name, hidden, segments)]; the first part is
    the visible model. materials: {name: {"tex0", "tex1", "flags", "rendertype"}}."""
    order = sorted({s.material for _, _, _, segs in parts for s in segs})
    mat_index = {m: i for i, m in enumerate(order)}
    hedr = _Chunk("HEDR")
    msh2 = hedr.child("MSH2")
    sinf = msh2.child("SINF")
    sinf.child("NAME").string(name)
    sinf.child("FRAM").raw(struct.pack("<iif", 0, 1, 29.97003))
    pts = [p for s in parts[0][3] for p in s.positions] or [(0.0, 0.0, 0.0)]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    ctr = [(a + b) / 2 for a, b in zip(lo, hi)]
    ext = [(b - a) / 2 for a, b in zip(lo, hi)]
    sinf.child("BBOX").f32(0.0, 0.0, 0.0, 1.0, *ctr).f32(*ext).f32(math.sqrt(sum(e * e for e in ext)))

    matl = msh2.child("MATL").u32(len(order))
    for m in order:
        md = materials.get(m) or {"tex0": "white.tga", "tex1": "", "flags": 0, "rendertype": 0}
        matd = matl.child("MATD")
        matd.child("NAME").string(m)
        matd.child("DATA").f32(1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 50.0)
        dat = md.get("data") or (0, 0)
        matd.child("ATRB").u8(md["flags"], md["rendertype"], int(dat[0]), int(dat[1]))
        matd.child("TX0D").string(md["tex0"])
        if md["tex1"]:
            matd.child("TX1D").string(md["tex1"])

    for i, (mname, parent, hidden, segs) in enumerate(parts):
        modl = msh2.child("MODL")
        modl.child("MTYP").u32(4)                       # static mesh
        modl.child("MNDX").u32(i + 1)
        modl.child("NAME").string(mname)
        if parent:
            modl.child("PRNT").string(parent)
        if hidden:
            modl.child("FLGS").u32(1)
        modl.child("TRAN").f32(1, 1, 1, 0, 0, 0, 1, 0, 0, 0)
        _write_geometry(modl, segs, mat_index)
    hedr.child("CL1L")
    with open(path, "wb") as f:
        f.write(hedr.encode())


# ==========================================================================
# LOD meshes: quadric-error edge collapse (like Blender's Decimate > Collapse)
# ==========================================================================
import heapq


def _plane_quadric(n, d, w):
    a, b, c = n
    return [w * a * a, w * a * b, w * a * c, w * a * d,
            w * b * b, w * b * c, w * b * d,
            w * c * c, w * c * d,
            w * d * d]


def _q_add(q, r):
    for i in range(10):
        q[i] += r[i]


def _q_err(q, p):
    x, y, z = p
    return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x
            + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y
            + q[7] * z * z + 2 * q[8] * z + q[9])


def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    l = math.sqrt(_dot(v, v))
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-12 else (0.0, 0.0, 0.0)


def decimate(segments, ratio):
    """New segments with about `ratio` of the triangles. Positions shared by
    several segments are welded so the LOD has no cracks between materials;
    mesh borders, material borders and UV seams are protected."""
    total = sum(len(s.tris) for s in segments)
    target = max(int(total * ratio), 1)
    if total <= 8 or target >= total:
        return segments

    # welded vertices
    wid, P = {}, []
    faces, fseg, fattr = [], [], []
    for si, s in enumerate(segments):
        loc = []
        for p in s.positions:
            k = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
            if k not in wid:
                wid[k] = len(P)
                P.append(p)
            loc.append(wid[k])
        for t in s.tris:
            w = (loc[t[0]], loc[t[1]], loc[t[2]])
            if len(set(w)) < 3:
                continue
            faces.append(list(w))
            fseg.append(si)
            fattr.append(list(t))
    nv = len(P)
    alive = [True] * len(faces)
    vfaces = [set() for _ in range(nv)]
    for f, w in enumerate(faces):
        for v in w:
            vfaces[v].add(f)

    # quadrics from the faces
    Q = [[0.0] * 10 for _ in range(nv)]
    fnorm = []
    scale = 0.0
    for f, (a, b, c) in enumerate(faces):
        n = _cross(_sub(P[b], P[a]), _sub(P[c], P[a]))
        area = math.sqrt(_dot(n, n))
        n = _unit(n)
        fnorm.append(n)
        scale += area
        q = _plane_quadric(n, -_dot(n, P[a]), area)
        for v in (a, b, c):
            _q_add(Q[v], q)
    mean_area = scale / max(len(faces), 1)

    # protect borders, material borders and UV seams with perpendicular planes
    edges = {}
    for f, w in enumerate(faces):
        for i in range(3):
            a, b = w[i], w[(i + 1) % 3]
            edges.setdefault((min(a, b), max(a, b)), []).append(f)

    def attr_at(f, v):
        return fseg[f], fattr[f][faces[f].index(v)]

    for (a, b), fs in edges.items():
        hard = len(fs) != 2
        if not hard:
            f0, f1 = fs
            hard = (fseg[f0] != fseg[f1] or attr_at(f0, a) != attr_at(f1, a)
                    or attr_at(f0, b) != attr_at(f1, b))
        if not hard:
            continue
        e = _sub(P[b], P[a])
        for f in fs:
            n = _unit(_cross(e, fnorm[f]))
            if n == (0.0, 0.0, 0.0):
                continue
            q = _plane_quadric(n, -_dot(n, P[a]), 1000.0 * max(mean_area, 1e-12))
            _q_add(Q[a], q)
            _q_add(Q[b], q)

    def neighbours(v):
        out = set()
        for f in vfaces[v]:
            out.update(faces[f])
        out.discard(v)
        return out

    def cost(v, u):
        """Error of moving v onto u (half-edge collapse), or None if invalid."""
        shared = vfaces[v] & vfaces[u]
        if not shared:
            return None
        # link condition: keeps the mesh manifold (and closed meshes closed)
        common = neighbours(v) & neighbours(u)
        opposite = set()
        for f in shared:
            opposite.update(x for x in faces[f] if x != u and x != v)
        if common != opposite:
            return None
        for f in vfaces[v] - shared:          # faces that move must not flip
            w = [u if x == v else x for x in faces[f]]
            n = _cross(_sub(P[w[1]], P[w[0]]), _sub(P[w[2]], P[w[0]]))
            if _dot(n, n) < 1e-20 or _dot(_unit(n), fnorm[f]) < 0.2:
                return None
        q = list(Q[v])
        _q_add(q, Q[u])
        return _q_err(q, P[u])

    stamp = [0] * nv
    heap = []

    def push(a, b):
        for v, u in ((a, b), (b, a)):
            c = cost(v, u)
            if c is not None:
                heapq.heappush(heap, (c, stamp[v] + stamp[u] * 0, v, u, stamp[v], stamp[u]))

    for a, b in edges:
        push(a, b)

    count = len(faces)
    removed = [False] * nv
    while count > target and heap:
        c, _, v, u, sv, su = heapq.heappop(heap)
        if removed[v] or removed[u] or stamp[v] != sv or stamp[u] != su:
            continue
        c2 = cost(v, u)                         # neighbourhood may have changed
        if c2 is None:
            continue
        if c2 > c + 1e-12:
            heapq.heappush(heap, (c2, 0, v, u, sv, su))
            continue
        shared = vfaces[v] & vfaces[u]
        for f in shared:
            alive[f] = False
            count -= 1
            for x in faces[f]:
                vfaces[x].discard(f)
        for f in list(vfaces[v]):
            i = faces[f].index(v)
            faces[f][i] = u
            seg = fseg[f]
            # the moved corner takes u's attributes in the same material when
            # u has them (nearest UV), so textures stay continuous
            best, best_d = None, None
            uv0 = segments[seg].uvs[fattr[f][i]]
            n0 = segments[seg].normals[fattr[f][i]]
            for g in vfaces[u]:
                if fseg[g] != seg:
                    continue
                a = fattr[g][faces[g].index(u)]
                uv = segments[seg].uvs[a]
                # nearest UV, and a normal on the same side as the corner's own
                d = ((uv[0] - uv0[0]) ** 2 + (uv[1] - uv0[1]) ** 2
                     + 4.0 * (1.0 - _dot(segments[seg].normals[a], n0)))
                if best is None or d < best_d:
                    best, best_d = a, d
            if best is not None:
                fattr[f][i] = best
            vfaces[u].add(f)
            w = faces[f]
            fnorm[f] = _unit(_cross(_sub(P[w[1]], P[w[0]]), _sub(P[w[2]], P[w[0]])))
        vfaces[v] = set()
        removed[v] = True
        _q_add(Q[u], Q[v])
        stamp[u] += 1
        for x in neighbours(u):
            stamp[x] += 1
        for x in neighbours(u):
            push(u, x)

    # rebuild segments from the surviving faces
    out = [Segment(s.material) for s in segments]
    for f in range(len(faces)):
        if not alive[f]:
            continue
        seg = fseg[f]
        s, o = segments[seg], out[seg]
        w = faces[f]
        gn = _unit(_cross(_sub(P[w[1]], P[w[0]]), _sub(P[w[2]], P[w[0]])))
        cn = [sum(s.normals[a][k] for a in fattr[f]) for k in range(3)]
        flat = _dot(gn, cn) <= 0.0          # a few faces across creases: flat-shade them
        ids = []
        for v, a in zip(w, fattr[f]):
            n = tuple(round(c, 5) for c in gn) if flat else s.normals[a]
            ids.append(o.vertex(P[v], n, s.uvs[a], s.colors[a]))
        if len(set(ids)) == 3:
            o.tris.append(tuple(ids))
    return [s for s in out if s.tris]


def is_closed(segments):
    """True when every edge (welded by position) has exactly two faces with
    opposite directions - required for SWBF shadow volumes."""
    wid, use = {}, {}
    for s in segments:
        loc = [wid.setdefault((round(p[0], 5), round(p[1], 5), round(p[2], 5)), len(wid))
               for p in s.positions]
        for t in s.tris:
            w = (loc[t[0]], loc[t[1]], loc[t[2]])
            for i in range(3):
                e = (w[i], w[(i + 1) % 3])
                use[e] = use.get(e, 0) + 1
    if not use:
        return False
    return all(n == 1 and use.get((b, a), 0) == 1 for (a, b), n in use.items())


# ==========================================================================
# Textures -> .tga
# ==========================================================================

def write_tga(path, w, h, rgba, alpha):
    """Uncompressed TGA, bottom-left origin (rows flipped from top-first RGBA)."""
    bpp = 4 if alpha else 3
    out = bytearray(struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, bpp * 8,
                                8 if alpha else 0))
    row = w * 4
    for y in range(h - 1, -1, -1):
        src = rgba[y * row:(y + 1) * row]
        if alpha:
            px = bytearray(src)
            px[0::4], px[2::4] = src[2::4], src[0::4]          # RGBA -> BGRA
        else:
            px = bytearray(w * 3)
            px[0::3], px[1::3], px[2::3] = src[2::4], src[1::4], src[0::4]
        out += px
    with open(path, "wb") as f:
        f.write(bytes(out))


def _has_real_alpha(rgba):
    return any(a < 250 for a in rgba[3::4])


class Textures(object):
    """Converts each texture once per output folder and builds the msh material
    for each TFU material (diffuse, optional normal map, transparency)."""

    def __init__(self, index, folder, log, normalmaps):
        self.index, self.folder, self.log = index, folder, log
        self.normalmaps = normalmaps
        self.converted = {}
        self.alpha_range = {}             # texture -> (lowest alpha, mean alpha)
        self.materials = {}
        self.missing = set()
        self.normal_count = 0

    def _white(self):
        white = os.path.join(self.folder, "white.tga")
        if not os.path.exists(white):          # placeholder the msh can point at
            write_tga(white, 4, 4, b"\xff" * 64, False)
        return "white.tga"

    def convert(self, base, mat):
        """Texture name (no extension) -> (tga name, has alpha) or None."""
        key = base.lower()
        if key in self.converted:
            return self.converted[key]
        src = None
        for ext in TEX_EXTS:
            if self.index.has(base + ext):
                src = base + ext
                break
        result = None
        if src is None:
            self.missing.add("%s (material %s)" % (base, mat))
        else:
            out_name = base + ".tga"
            try:
                data = self.index.read(src)
                if src.lower().endswith(".tex"):
                    w, h, rgba, _, _ = decode_tex(data)
                    alpha = _has_real_alpha(rgba)
                    write_tga(os.path.join(self.folder, out_name), w, h, rgba, alpha)
                    result = (out_name, alpha)
                    if alpha:
                        a = rgba[3::4]
                        self.alpha_range[key] = (min(a), sum(a) / float(len(a)))
                elif src.lower().endswith(".tga"):
                    with open(os.path.join(self.folder, out_name), "wb") as f:
                        f.write(data)
                    result = (out_name, False)
                else:
                    try:
                        from PIL import Image
                        import io as _io
                        im = Image.open(_io.BytesIO(data)).convert("RGBA")
                        rgba = im.tobytes()
                        alpha = _has_real_alpha(rgba)
                        write_tga(os.path.join(self.folder, out_name), im.width, im.height, rgba, alpha)
                        result = (out_name, alpha)
                    except ImportError:
                        self.missing.add("%s (%s needs Pillow: pip install pillow)" % (base, src))
            except Exception as e:
                self.missing.add("%s (could not convert: %s)" % (src, e))
        self.converted[key] = result
        return result

    def for_material(self, mat):
        """msh material for a TFU material: textures named by its .min file."""
        key = mat.lower()
        if key in self.materials:
            return self.materials[key]
        b = self.index.read(mat + ".min")
        diffuse, normal = mat, ""
        if b and len(b) >= 0x1C0:
            n = _cstr(b, 0xE8)
            if n and not n.lower().startswith("magic_"):
                diffuse = n
            n = _cstr(b, 0xA0)
            if n and not n.lower().startswith("magic_"):
                normal = n
        md = {"tex0": "", "tex1": "", "flags": 0, "rendertype": 0, "alpha": None}
        d = self.convert(diffuse, mat)
        if d is None:
            md["tex0"] = self._white()
        else:
            md["tex0"] = d[0]
            if d[1]:
                md["flags"] |= FLAG_HARDEDGED
                md["alpha"] = self.alpha_range.get(diffuse.lower())
        if self.normalmaps and normal:
            nm = self.convert(normal, mat)
            if nm is not None:
                md["tex1"] = nm[0]
                md["rendertype"] = RENDER_NORMALMAPPED
                self.normal_count += 1
        self.materials[key] = md
        return md


# ==========================================================================
# Levels
# ==========================================================================

def _is_lv3(name):
    low = name.lower()
    return low.endswith(".bni") and ("_lv3" in low or ".lv3" in low)


def find_levels(folder, index):
    """{LEVEL: [(chunk name, reader)]} from loose *.lv3.bni files (and any inside
    the archives). A level is the part of the chunk name before the first '_'."""
    found = {}
    seen = set()

    def add(name, reader):
        chunk = _chunk_name(name)
        if chunk.lower() in seen:
            return
        seen.add(chunk.lower())
        level = chunk.split("_")[0].upper()
        found.setdefault(level, []).append((chunk, reader))

    for f in sorted(os.listdir(folder)):
        if _is_lv3(f) and os.path.isfile(os.path.join(folder, f)):
            p = os.path.join(folder, f)
            add(f, (lambda p=p: open(p, "rb").read()))
    for a in index.archives:
        for entry in sorted(a.files.values()):
            if _is_lv3(entry[0]):
                add(entry[0], (lambda a=a, n=entry[0]: a.read(n)))
    for level in found:
        found[level].sort(key=lambda c: c[0].lower())
    return found


def _quat_from_matrix(R):
    """Unit quaternion (w, x, y, z) of a rotation matrix (column vectors)."""
    m00, m01, m02 = R[0]
    m10, m11, m12 = R[1]
    m20, m21, m22 = R[2]
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w, x, y, z = 0.25 * s, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2
        w, x, y, z = (m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2
        w, x, y, z = (m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2
        w, x, y, z = (m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    return (w / n, x / n, y / n, z / n)


def wld_location(R, pos, unit):
    """ChildRotation / ChildPosition values for a ZeroEditor .wld, exactly as
    WorldEdit writes them (its flip_rotation / flip_position)."""
    w, x, y, z = _quat_from_matrix(R)
    rot = (y, -z, w, -x)
    p = (pos[0] * unit, pos[1] * unit, -pos[2] * unit)
    return rot, p


_BAD_CHARS = re.compile(r"[^A-Za-z0-9_\-]")


def _scale_suffix(scale):
    if all(abs(s - 1.0) < 1e-3 for s in scale):
        return ""
    vals = ["m%d" % int(round(-s * 100)) if s < 0 else "%d" % int(round(s * 100)) for s in scale]
    return "_s" + (vals[0] if len(set(vals)) == 1 else "x".join(vals))


def build_segments(model, scale, unit, colors, mirror=(1, 1, 1), only=None):
    """Segments for a parsed TFU model, scale baked in. Damaged versions,
    destruction fragments, bounding boxes and collision parts are left out.
    mirror: (+-1, +-1, +-1) per axis, applied to the model (see level_transform)."""
    sx, sy, sz = scale[0] * mirror[0], scale[1] * mirror[1], scale[2] * mirror[2]
    flip = sx * sy * sz < 0
    inv = (1.0 / sx if sx else 0.0, 1.0 / sy if sy else 0.0, 1.0 / sz if sz else 0.0)
    current, segments = {}, []
    if only is not None:            # these parts by name (destructible pieces), whatever their prefix
        use = [sm for sm in model.submeshes if sm.tris and _part_name(sm) in only]
    else:
        use = [sm for sm in model.submeshes if sm.tris and not _is_extra_part(sm)]
        if not use:                 # a damaged variant (P0166_TCVertEmpt_Dmgd): all its parts are "Dmgd"
            use = [sm for sm in model.submeshes if sm.tris and not _is_extra_part(sm, allow_dmg=True)]
    for sm in use:
        mat = sm.material or sm.name
        for tri in sm.tris:
            seg = current.get(mat)
            if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                seg = current[mat] = Segment(mat)
                segments.append(seg)
            ids = []
            for pi, ni, ci, ui in tri:
                p = sm.positions[pi]
                pos = (round(p[0] * sx * unit, 6), round(p[1] * sy * unit, 6), round(p[2] * sz * unit, 6))
                n = sm.normals[ni] if ni < len(sm.normals) else (0.0, 1.0, 0.0)
                n = (n[0] * inv[0], n[1] * inv[1], n[2] * inv[2])
                ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
                nrm = (round(n[0] / ln, 5), round(n[1] / ln, 5), round(n[2] / ln, 5)) if ln > 1e-9 else (0.0, 1.0, 0.0)
                u, v = sm.uvs[ui] if sm.uvs and ui < len(sm.uvs) else (0.0, 0.0)
                uv = (round(u, 6), round(1.0 - v, 6))
                col = None
                if colors and sm.colors and ci < len(sm.colors):
                    col = tuple(round(c, 4) for c in sm.colors[ci])
                ids.append(seg.vertex(pos, nrm, uv, col))
            if len(set(ids)) < 3:
                continue
            seg.tris.append((ids[0], ids[2], ids[1]) if flip else tuple(ids))
    if colors:                            # a segment must have colours for all or none
        for seg in segments:
            if any(c is None for c in seg.colors):
                seg.colors = [c if c is not None else (1.0, 1.0, 1.0, 1.0) for c in seg.colors]
    return [s for s in segments if s.tris]


def write_odf(path, name):
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write('[GameObjectClass]\nClassLabel      = "prop"\nGeometryName    = "%s.msh"\n\n'
                '[Properties]\nGeometryName    = "%s"\n' % (name, name))


def write_wld(path, world, objects):
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write('Version(3);\nSaveType(0);\n\n')
        f.write('TerrainName("%s.ter");\nSkyName("%s.sky");\n\n' % (world, world))
        f.write('NextSequence(%d);\n\n' % len(objects))
        for seq, (name, cls, rot, pos) in enumerate(objects):
            f.write('Object("%s", "%s", %d)\n{\n' % (name, cls, seq))
            f.write('\tChildRotation(%f, %f, %f, %f);\n' % rot)
            f.write('\tChildPosition(%f, %f, %f);\n' % pos)
            f.write('\tTeam(0);\n\tNetworkId(-1);\n}\n\n')



# ==========================================================================
# Existing SWBF world: put the converted props into its .wld or a new layer
# ==========================================================================
_OBJ_RE = re.compile(r'^Object\("([^"]*)",\s*"([^"]*)",\s*(-?\d+)\)\s*\{.*?^\}[ \t]*\r?\n?', re.M | re.S)


def find_world(path):
    """A SWBF world from its folder (Worlds\\ABC), a world folder (world1) or its .wld:
    dict(root, wld, wld_dir, name) or None."""
    path = os.path.abspath(path.strip('"'))
    if os.path.isfile(path) and path.lower().endswith(".wld"):
        wld = path
    elif os.path.isdir(path):
        cands = []
        for dp, dns, fns in os.walk(path):
            dns[:] = [d for d in dns if d.lower() not in ("msh", "odf", "effects", "munged", "_toolkit_backup",
                                                          "modes", "reqs", "pc")]
            if dp.count(os.sep) - path.count(os.sep) > 2:
                dns[:] = []
            cands += [os.path.join(dp, f) for f in fns if f.lower().endswith(".wld")]
        if not cands:
            return None
        base = os.path.basename(path.rstrip("\\/")).lower()
        cands.sort(key=lambda f: (os.path.splitext(os.path.basename(f))[0].lower() != base,
                                  os.path.dirname(f).lower().endswith("world1") is False, len(f)))
        wld = cands[0]
    else:
        return None
    wdir = os.path.dirname(wld)
    root = wdir
    parent = os.path.dirname(wdir)
    if any(os.path.isdir(os.path.join(parent, d)) for d in ("msh", "odf")) or \
            re.match(r"world\d*$", os.path.basename(wdir), re.I):
        root = parent
    return dict(root=root, wld=wld, wld_dir=wdir, name=os.path.splitext(os.path.basename(wld))[0])


def _read(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), "latin-1"


def _write(path, text, enc="cp1252"):
    with open(path, "w", encoding=enc, errors="replace", newline="\r\n") as f:
        f.write(text.replace("\r\n", "\n"))


def _backup(path):
    if os.path.exists(path):
        bak = path + ".mshify.bak"
        if not os.path.exists(bak):
            import shutil as _sh
            _sh.copy2(path, bak)
        return bak
    return None


def _object_text(name, cls, seq, rot, pos):
    return ('Object("%s", "%s", %d)\n{\n\tChildRotation(%f, %f, %f, %f);\n\tChildPosition(%f, %f, %f);\n'
            '\tTeam(0);\n\tNetworkId(-1);\n}\n\n' % ((name, cls, seq) + tuple(rot) + tuple(pos)))


def _next_seq(text):
    m = re.search(r"NextSequence\((\d+)\)", text)
    seqs = [int(x.group(3)) for x in _OBJ_RE.finditer(text)]
    return max([int(m.group(1)) if m else 0] + [x + 1 for x in seqs])


def merge_into_wld(world, objects, log):
    """Add the objects to the world's .wld. Objects with the same names (from an earlier merge) are replaced;
    everything else in the .wld stays. Returns (added, replaced)."""
    text, enc = _read(world["wld"])
    names = {n.lower() for n, c, r, p in objects}
    replaced = 0

    def drop(m):
        nonlocal replaced
        if m.group(1).lower() in names:
            replaced += 1
            return ""
        return m.group(0)
    text = _OBJ_RE.sub(drop, text)
    seq = _next_seq(text)
    if not text.endswith("\n"):
        text += "\n"
    if not text.endswith("\n\n"):
        text += "\n"
    text += "".join(_object_text(n, c, seq + i, r, p) for i, (n, c, r, p) in enumerate(objects))
    nxt = seq + len(objects)
    if re.search(r"NextSequence\(\d+\)", text):
        text = re.sub(r"NextSequence\(\d+\)", "NextSequence(%d)" % nxt, text, count=1)
    _backup(world["wld"])
    _write(world["wld"], text, enc)
    return len(objects), replaced


def add_layer(world, layer, objects, log):
    """Write the objects as <world>_<layer>.lyr, list the layer in the .ldx (loaded in every mode, like the
    base layer) and in the world .req. Returns (layer file, added to ldx, added to req)."""
    w, wdir = world["name"], world["wld_dir"]
    lyr = os.path.join(wdir, "%s_%s.lyr" % (w, layer))
    wtext, wenc = _read(world["wld"])
    seq = _next_seq(wtext)
    body = 'Version(3);\nSaveType(0);\n\n' + "".join(
        _object_text(n, c, seq + i, r, p) for i, (n, c, r, p) in enumerate(objects))
    _backup(lyr)
    _write(lyr, body)
    # keep the object numbers unique across the world
    if re.search(r"NextSequence\(\d+\)", wtext):
        _backup(world["wld"])
        _write(world["wld"], re.sub(r"NextSequence\(\d+\)", "NextSequence(%d)" % (seq + len(objects)), wtext,
                                    count=1), wenc)
    # .ldx
    ldx = None
    for f in os.listdir(wdir):
        if f.lower() == (w + ".ldx").lower():
            ldx = os.path.join(wdir, f)
    in_ldx = False
    if ldx:
        t, enc = _read(ldx)
        if not re.search(r'Layer\("%s"' % re.escape(layer), t, re.I):
            ids = [int(x) for x in re.findall(r'Layer\("[^"]*",\s*(\d+)', t)]
            idx = max(ids + [0]) + 1
            block = 'Layer("%s", %d, 0)\n{\n\tDescription("MSHIFY: converted props");\n}\n\n' % (layer, idx)
            g = re.search(r'^GameMode\(', t, re.M)
            t = t[:g.start()] + block + t[g.start():] if g else t.rstrip() + "\n\n" + block
            t = re.sub(r'(GameMode\("Common"\)\s*\{[^}]*?)(\})',
                       lambda m: m.group(1).rstrip() + "\n\tLayer(%d);\n" % idx + m.group(2), t, count=1, flags=re.I)
            mm = re.search(r"NextID\((\d+)\)", t)
            if mm and int(mm.group(1)) <= idx:
                t = t[:mm.start()] + "NextID(%d)" % (idx + 1) + t[mm.end():]
            _backup(ldx)
            _write(ldx, t, enc)
        in_ldx = True
    # world .req: the "world" section lists the base world and its common layers
    in_req = False
    req = None
    for dp in (wdir, os.path.join(wdir, "REQs"), os.path.join(wdir, "reqs")):
        if os.path.isdir(dp):
            for f in os.listdir(dp):
                if f.lower() == (w + ".req").lower():
                    req = os.path.join(dp, f)
    if req:
        t, enc = _read(req)
        entry = "%s_%s" % (w, layer)
        m = re.search(r'REQN\s*\{\s*"world"(.*?)\}', t, re.S | re.I)
        if m and ('"%s"' % entry.lower()) not in m.group(1).lower():
            names_ = re.findall(r'"[^"]*"', m.group(1))
            ind = re.search(r'\n([ \t]*)"', m.group(0))
            ind = ind.group(1) if ind else "\t\t"
            ins_at = m.start(1) + len(m.group(1).rstrip())
            t = t[:ins_at] + '\n%s"%s"' % (ind, entry) + t[ins_at:]
            _backup(req)
            _write(req, t, enc)
        in_req = bool(m)
    return lyr, in_ldx, in_req


def place_into_world(world, layer, objects, mode, log):
    if mode == "layer":
        lyr, in_ldx, in_req = add_layer(world, layer, objects, log)
        log("   %s %d objects written to layer %s (%s)%s%s" % (
            green("✔"), len(objects), layer, os.path.basename(lyr),
            "" if in_ldx else yellow("  - no %s.ldx: add the layer in ZeroEditor" % world["name"]),
            "" if in_req else yellow("  - add \"%s_%s\" to the \"world\" section of %s.req" % (
                world["name"], layer, world["name"]))))
    else:
        added, replaced = merge_into_wld(world, objects, log)
        log("   %s %d objects merged into %s%s  %s" % (
            green("✔"), added, os.path.basename(world["wld"]),
            (" (%d from an earlier merge replaced)" % replaced) if replaced else "",
            grey("(backup: %s.mshify.bak)" % os.path.basename(world["wld"]))))
    try:
        t, _ = _read(world["wld"])
        n = len(_OBJ_RE.findall(t))
        if mode == "layer":
            n += len(objects)
        if n > NAMED_OBJECT_LIMIT:
            log("   %s the world now has about %d objects - over SWBF2's limit of %d named objects"
                % (yellow("!"), n, NAMED_OBJECT_LIMIT))
    except OSError:
        pass


def cmd_world_check(a):
    w = find_world(a.world)
    if not w:
        print("No .wld file found in %s" % a.world)
        return 2
    print("%s  (%s)" % (w["name"], w["wld"]))
    return 0




def level_transform(mirror="", rotate=""):
    """The whole level mirrored on the given axes ("xyz", "x" ...) and then turned ("x:180", "y:-90" ...).
    Returns (mirror signs for the models, T, S): every placement R, p becomes T R S, T p and every model
    is stored mirrored by S, so props and level geometry stay together (T = turn * mirror)."""
    sgn = tuple(-1 if a in (mirror or "").lower() else 1 for a in "xyz")
    S = [[sgn[0], 0, 0], [0, sgn[1], 0], [0, 0, sgn[2]]]
    Rt = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    for part in re.split(r"[,;\s]+", (rotate or "").strip()):
        if not part:
            continue
        m = re.match(r"^([xyzXYZ])\s*[:=]?\s*(-?\d+(?:\.\d+)?)$", part)
        if not m:
            raise ValueError("--rotate: use axis:degrees, e.g. x:180 or y:-90 (got %r)" % part)
        ax, deg = m.group(1).upper(), float(m.group(2))
        c, s_ = round(math.cos(math.radians(deg)), 12), round(math.sin(math.radians(deg)), 12)
        Rax = {"X": [[1, 0, 0], [0, c, -s_], [0, s_, c]], "Y": [[c, 0, s_], [0, 1, 0], [-s_, 0, c]],
               "Z": [[c, -s_, 0], [s_, c, 0], [0, 0, 1]]}[ax]
        Rt = m3_mul(Rax, Rt)
    T = m3_mul(Rt, S)
    return sgn, T, S

def level_layout(index, level):
    """[(chunk, [overlay mesh names])] for a level from the game's levels.ini (levels.ini.bni in the World
    archive), or None when it is not there. The overlays are the level geometry (*_Viz_*, alpha overlays,
    cut-scene sets) the game shows for each chunk."""
    try:
        d = index.read("levels.ini.bni")
        root = parse_bni(d) if d else None
    except Exception:
        root = None
    if root is None:
        return None
    for node in root.children:
        if (node.key or "").lower() == "level" and node.values and (node.values[0] or "").upper() == level.upper():
            out = []
            for c in node.children:
                if (c.key or "").lower() == "chunk" and c.values:
                    ov = [x.values[0] for x in c.children
                          if (x.key or "").lower() == "overlay" and x.values and x.values[0]]
                    out.append((c.values[0], ov))
            return out
    return None

FLAG_SPECULAR = 128


def reflective_floors(segs, mats):
    """TFU draws a mirrored copy of a room (<mesh>_Reflect) under the floor, and the floor texture's alpha
    (no holes, 60-95% opaque) says how much of that mirror shows through. Such floor materials become
    blended + specular instead of cutout, so the reflection shows in SWBF2 too. Returns (mats, count)."""
    up, tot = {}, {}
    for sg in segs:
        for t in sg.tris:
            a, b, c = (sg.positions[i] for i in t)
            n = _cross(_sub(b, a), _sub(c, a))
            ln = math.sqrt(_dot(n, n))
            if ln <= 0:
                continue
            tot[sg.material] = tot.get(sg.material, 0.0) + ln
            if abs(n[1]) / ln > 0.9:
                up[sg.material] = up.get(sg.material, 0.0) + ln
    out, n = dict(mats), 0
    for mat, md in mats.items():
        rng = md.get("alpha") if md else None
        if not rng or not tot.get(mat):
            continue
        lo, mean = rng
        if lo >= 48 and mean < 250 and up.get(mat, 0.0) / tot[mat] >= 0.6:
            md = dict(md)
            md["flags"] = (md["flags"] & ~FLAG_HARDEDGED) | FLAG_BLENDED | FLAG_SPECULAR
            out[mat] = md
            n += 1
    return out, n


def convert_level(level, chunks, index, out_root, opts, log):
    world = find_world(opts.world) if getattr(opts, "world", "") else None
    if world:
        out = world["root"]
        dirs = {"msh": os.path.join(out, "msh"), "odf": os.path.join(out, "odf")}
    else:
        out = os.path.join(out_root, level)
        dirs = {k: os.path.join(out, k) for k in ("msh", "odf", "world1")}
    for d in dirs.values():
        os.makedirs(d, exist_ok=True)
    defs = _ModelDefs(index, level)
    textures = Textures(index, dirs["msh"], log, opts.normalmaps)
    shadows_made = shadows_open = 0
    unit = opts.scale

    # ---- 1. what is placed where
    layout = level_layout(index, level) if opts.geometry else None
    mirror, T, S = level_transform(getattr(opts, "mirror", ""), getattr(opts, "rotate", ""))
    if mirror != (1, 1, 1) or T != [[1, 0, 0], [0, 1, 0], [0, 0, 1]]:
        log(grey("   Mirror %s, turn %s" % ("".join(a for a, m in zip("XYZ", mirror) if m < 0) or "none",
                                          getattr(opts, "rotate", "") or "none")))
    wanted = {}                   # class name -> (model name, scale)
    placed = []                   # (class, rotation matrix, position, chunk, type, id)
    missing, skipped_logic = set(), 0
    for chunk, read in chunks:
        try:
            root = parse_bni(read())
        except Exception as e:
            log("   " + red("x") + " %s: could not read the level file (%s)" % (chunk, e))
            continue
        index.prefer = index.archive_named(chunk)
        count = 0
        for obj in _placed_objects(root):
            typ = obj.type or obj.key or ""
            model, tried = _find_model(index, typ, defs)
            if model is None:
                m = defs.model(typ)
                if (m and m.lower() != typ.lower()) or _ASSET_NAME.match(typ):
                    missing.add(typ if tried == [typ] else "%s (model %s)" % (typ, tried[0]))
                else:
                    skipped_logic += 1
                continue
            p = placements_one(obj)
            scale = tuple(p["scale"])
            cls = _BAD_CHARS.sub("_", model + _scale_suffix(scale))
            wanted.setdefault(cls.lower(), (cls, model, scale))
            idn = obj.get("ID")
            placed.append((wanted[cls.lower()][0], rotation_matrix(*p["rot"]), p["pos"], chunk, typ,
                           idn.values[0] if idn and idn.values else "", list(scale)))
            count += 1
        geo = 0
        if opts.geometry and layout is None and index.prefer is not None:
            # no levels.ini: the *_Viz_* meshes in the chunk's own archive
            for n in sorted(index.names(index.prefer)):
                if n.lower().endswith(".mdl") and "_viz_" in n.lower():
                    cls = _BAD_CHARS.sub("_", n[:-4])
                    wanted.setdefault(cls.lower(), (cls, n[:-4], (1.0, 1.0, 1.0)))
                    placed.append((cls, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0.0, 0.0, 0.0], chunk,
                                   "level geometry", "", [1.0, 1.0, 1.0]))
                    geo += 1
        log("   %s %-24s %s" % (cyan("•"), chunk, grey("%d props" % count + (
            ", %d level meshes" % geo if layout is None and opts.geometry else ""))))
    if opts.geometry and layout is not None:
        # the level's own list (levels.ini): every chunk's overlay meshes, wherever they are stored -
        # a chunk's archive, its shared _Sh archive, or chunks with no placement file (intro cut-scene)
        geo_missing = []
        for chunk, overlays in layout:
            got = []
            for ov in overlays:
                if "portal" in ov.lower():
                    continue
                if not index.has(ov + ".mdl"):
                    geo_missing.append("%s (%s)" % (ov, chunk))
                    continue
                cls = _BAD_CHARS.sub("_", ov)
                if cls.lower() in wanted:
                    continue
                wanted[cls.lower()] = (cls, ov, (1.0, 1.0, 1.0))
                placed.append((cls, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0.0, 0.0, 0.0], chunk,
                               "level geometry", "", [1.0, 1.0, 1.0]))
                got.append(cls)
            if got:
                log("   %s %-24s %s" % (cyan("•"), chunk, grey("%d level mesh(es): %s" % (
                    len(got), ", ".join(got[:8]) + (" ..." if len(got) > 8 else "")))))
        if geo_missing:
            log("   %s %d level mesh(es) listed in levels.ini but not in any archive: %s" % (
                yellow("!"), len(geo_missing), ", ".join(geo_missing[:10])))

    # ---- 2. one .msh + .odf per model (and scale)
    built, failed, reflect_floors = {}, [], {}
    items = sorted(wanted.values(), key=lambda v: v[0].lower())
    t0 = time.time()
    for i, (cls, model, scale) in enumerate(items):
        progress(i, len(items), cls)
        try:
            index.prefer = None
            mdl, mdg = index.read(model + ".mdl"), index.read(model + ".mdg")
            if mdg is None:
                raise ValueError("geometry file %s.mdg not found" % model)
            segs = build_segments(parse_model(mdl, mdg), scale, unit, opts.colors, mirror)
            if not segs:
                raise ValueError("no visible geometry")
            mats = {s.material: textures.for_material(s.material) for s in segs}
            if (cls + "_reflect").lower() in wanted:
                mats, n_refl = reflective_floors(segs, mats)
                if n_refl:
                    reflect_floors[cls] = n_refl
            parts = [(cls, "", False, segs)]
            if opts.lods:
                parts.append((cls + "_lod2", cls, True, decimate(segs, 0.55)))
                parts.append((cls + "_lod3", cls, True, decimate(segs, 0.33)))
            mirror_copy = cls.lower().endswith("_reflect")      # only seen through the floor above it
            if opts.shadows != "none" and not mirror_copy:
                if opts.shadows == "all" or is_closed(segs):
                    parts.append(("sv_" + cls, cls, True, segs))
                    shadows_made += 1
                else:
                    shadows_open += 1
            if opts.collision and not mirror_copy:
                parts.append(("collision_" + cls, cls, True, segs))
            write_msh(os.path.join(dirs["msh"], cls + ".msh"), cls, parts, mats)
            if mirror_copy:
                with open(os.path.join(dirs["msh"], cls + ".msh.option"), "w") as f:
                    f.write("-nocollision")
            write_odf(os.path.join(dirs["odf"], cls + ".odf"), cls)
            built[cls] = sum(len(s.positions) for s in segs)
        except Exception as e:
            failed.append("%s: %s" % (cls, e))
    progress(len(items), len(items), "")

    # ---- 3. the world file
    objects, counter, records = [], {}, []
    for cls, R, pos, chunk, typ, idn, scale in placed:
        if cls not in built:
            continue
        counter[cls] = counter.get(cls, 0) + 1
        name = "%s_%d" % (cls, counter[cls])
        R, pos = m3_mul(m3_mul(T, R), S), m3_vec(T, pos)       # whole level mirrored / turned
        rot, p = wld_location(R, pos, unit)
        objects.append((name, cls, rot, p))
        records.append(dict(name=name, odf=cls, chunk=chunk, type=typ, id=idn,
                            game_position=list(pos), game_rotation_matrix=R, game_scale=scale,
                            wld_rotation=list(rot), wld_position=list(p)))
    with open(os.path.join(out, level + "_placements.json"), "w", encoding="utf-8") as f:
        json.dump(records, f, indent=1)
    if getattr(opts, "destruct", 1):
        try:
            index.prefer = None
            make_destructibles(out, records, index, defs, unit, mirror, log, opts.colors)
        except Exception as e:
            log("   %s destructible props: %s" % (yellow("!"), e))
    gone = [c for c in built if not os.path.exists(os.path.join(dirs["msh"], c + ".msh"))]
    if gone:
        log("   %s %d msh written a moment ago are no longer in %s - something removed them (a sync "
            "program, antivirus?): %s" % (red("x"), len(gone), dirs["msh"], ", ".join(sorted(gone)[:12])))
    if world:
        log("   %s %d msh / odf written to %s  %s" % (green("✔"), len(built), out, grey("(%.0fs)" % (time.time() - t0))))
        place_into_world(world, level, objects, opts.merge, log)
    else:
        write_wld(os.path.join(dirs["world1"], level + ".wld"), level, objects)
        log("   %s %d msh / odf written, %d objects placed in world1\\%s.wld  %s" % (
            green("✔"), len(built), len(objects), level, grey("(%.0fs)" % (time.time() - t0))))
    if opts.shadows == "closed" and (shadows_made or shadows_open):
        log("   %s shadow volumes: %d closed models got sv_; %d open models were skipped "
            "(SWBF shadow volumes need closed meshes)" % (grey("i"), shadows_made, shadows_open))
    if textures.normal_count:
        log("   %s %d materials use the game's normal map (Normalmapped render type)"
            % (grey("i"), textures.normal_count))
    if reflect_floors:
        log("   %s reflective floors (see-through onto the mirrored *_Reflect mesh, like the game): %s" % (
            grey("i"), ", ".join("%s (%d)" % kv for kv in sorted(reflect_floors.items()))))
    _auto_merge(world if world else find_world(dirs["world1"]), opts, log)
    big = [c for c, v in built.items() if v > MSH_MAX_VERTS]
    if big:
        log("   %s %d msh have more than %d vertices; they were split into several "
            "segments, which is fine for munging" % (grey("i"), len(big), MSH_MAX_VERTS))
    for title, items_ in (("models not found in the archives", sorted(missing)),
                          ("models that could not be converted", failed),
                          ("textures not found or not converted", sorted(textures.missing))):
        if items_:
            log("   %s %d %s:" % (yellow("!"), len(items_), title))
            for s in items_[:12]:
                log("       " + grey(s))
            if len(items_) > 12:
                log("       " + grey("... and %d more (all listed in the log)" % (len(items_) - 12)),
                    plain="\n".join("       " + s for s in items_[12:]))
    if not defs.sources:
        log("   %s global.model.bni not found: props whose model has a different name "
            "were skipped" % yellow("!"))
    return dict(msh=len(built), objects=len(objects), missing=len(missing), failed=len(failed),
                textures=len(textures.missing))


# ==========================================================================
# Command line (used by TFU_Wii_to_MSH.bat)
# ==========================================================================

def _select(levels, sel):
    names = sorted(levels)
    if sel.strip().upper() in ("A", "ALL", "*", ""):
        return names
    out = []
    for part in re.split(r"[,\s]+", sel.strip()):
        if not part:
            continue
        if part.isdigit() and 1 <= int(part) <= len(names):
            out.append(names[int(part) - 1])
        elif part.upper() in levels:
            out.append(part.upper())
        else:
            raise ValueError(part)
    return list(dict.fromkeys(out))


def cmd_list(a):
    index = AssetIndex([a.props], [a.extra] if a.extra else [])
    levels = find_levels(a.props, index)
    if not levels:
        print(red("   No level files (*_lv3.bni / *.lv3.bni) were found in this folder."))
        return 3
    print("   %s  %s" % (bold("#   Level"), grey("chunks")))
    for i, name in enumerate(sorted(levels), 1):
        chunks = [c for c, _ in levels[name]]
        shown = ", ".join(c[len(name) + 1:] if c.upper().startswith(name + "_") else c for c in chunks[:8])
        print("   %s %-7s %s" % (cyan("%2d" % i), bold(name), grey("%d: %s%s" % (
            len(chunks), shown, " ..." if len(chunks) > 8 else ""))))
    print("   %s %d archive(s) in the folder" % (grey("•"), len(index.archives)))
    return 0


def cmd_pick(a):
    """Check a level selection; prints the chosen level codes (used by the .bat)."""
    index = AssetIndex([a.props], [a.extra] if a.extra else [])
    levels = find_levels(a.props, index)
    try:
        chosen = _select(levels, a.levels)
    except ValueError as e:
        print("'%s' is not a level number or code from the list." % e)
        return 2
    if not chosen:
        print("No levels selected.")
        return 2
    print(", ".join(chosen))
    return 0


def cmd_convert(a):
    log = Log()
    index = AssetIndex([a.props], [a.extra] if a.extra else [])
    levels = find_levels(a.props, index)
    try:
        chosen = _select(levels, a.levels)
    except ValueError as e:
        print(red("   '%s' is not a level number or name from the list." % e))
        return 2
    if not chosen:
        print(red("   No levels selected."))
        return 2
    os.makedirs(a.out, exist_ok=True)
    opts = a
    if (a.mirror or "").lower() == "none":
        a.mirror = ""
    if (a.rotate or "").lower() == "none":
        a.rotate = ""
    try:
        level_transform(a.mirror, a.rotate)
    except ValueError as e:
        print(red("   %s" % e))
        return 2
    log(grey("   Source: %s" % a.props))
    log(grey("   Output: %s" % a.out))
    yn = lambda v: "yes" if v else "no"
    log(grey("   Scale %.4g, collision %s, LODs %s, shadow volumes %s, normal maps %s, "
             "level geometry %s, vertex colours %s" % (
                 a.scale, yn(a.collision), yn(a.lods), a.shadows, yn(a.normalmaps),
                 yn(a.geometry), yn(a.colors))))
    totals = dict(msh=0, objects=0, missing=0, failed=0, textures=0)
    for n, level in enumerate(chosen, 1):
        log("")
        log(bold(cyan(" ▶ Level %s" % level)) + grey("  (%d of %d)" % (n, len(chosen))))
        r = convert_level(level, levels[level], index, a.out, opts, log)
        for k in totals:
            totals[k] += r[k]
    log("")
    log(bold(green(" ✔ Done: %d level(s), %d msh, %d objects placed" % (
        len(chosen), totals["msh"], totals["objects"]))))
    if totals["missing"] or totals["failed"] or totals["textures"]:
        log(yellow("   %d missing model(s), %d failed, %d texture problem(s) - see the list above" % (
            totals["missing"], totals["failed"], totals["textures"])))
    log_path = os.path.join(a.out, "TFU_Wii_to_MSH_log.txt")
    log.save(log_path)
    print(grey("   Log saved to %s" % log_path))
    return 0




# ==========================================================================
# Model / scene files: FBX, glTF / GLB, OBJ, GTO  ->  .msh / .odf / .wld
# ==========================================================================
# Every reader returns a Scene in the file's own space plus the matrix that
# turns that space into Blender's (what Blender's own importer does). From
# there the msh conventions of the SWBF-msh-Blender-IO add-on apply, so a
# file converts exactly as if it was imported into Blender and exported with
# that add-on: msh = (-x, z, y) of Blender's (x, y, z), msh UVs = Blender UVs.
import gzip
import zlib
from urllib.parse import unquote

SCENE_EXTS = (".fbx", ".gltf", ".glb", ".obj", ".gto", ".blend", ".gsc", ".ctm")
FLAG_BLENDED = 4
FLAG_DOUBLESIDED = 8

_BLEND_TO_MSH = [[-1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]]
_Y_UP = [[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]]     # Y up -> Blender (x, -z, y)
_Z_UP = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


# ---- small matrix helpers (row-major lists, column vectors) ---------------

def m4_ident():
    return [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]


def m4_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def m3_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def m3_vec(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def m3_det(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def m3_inv(m):
    d = m3_det(m)
    if abs(d) < 1e-30:
        return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    a, b, c = m[0]
    e, f, g = m[1]
    h, i, j = m[2]
    return [[(f * j - g * i) / d, (c * i - b * j) / d, (b * g - c * f) / d],
            [(g * h - e * j) / d, (a * j - c * h) / d, (c * e - a * g) / d],
            [(e * i - f * h) / d, (b * h - a * i) / d, (a * f - b * e) / d]]


def m3_T(m):
    return [[m[c][r] for c in range(3)] for r in range(3)]


def m4_lin(m):
    return [row[:3] for row in m[:3]]


def m4_from(lin, t):
    return [lin[0] + [t[0]], lin[1] + [t[1]], lin[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def m4_trans(t):
    return m4_from([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], t)


def m4_scale(s):
    return m4_from([[s[0], 0.0, 0.0], [0.0, s[1], 0.0], [0.0, 0.0, s[2]]], (0.0, 0.0, 0.0))


def m4_inv(m):
    li = m3_inv(m4_lin(m))
    t = m3_vec(li, (m[0][3], m[1][3], m[2][3]))
    return m4_from(li, (-t[0], -t[1], -t[2]))


def _axis_rot(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == "X":
        return [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]
    if axis == "Y":
        return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def euler_m4(deg, order="XYZ"):
    """Rotation for Euler angles in degrees; order "XYZ" turns about X first."""
    m = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    vals = dict(zip("XYZ", deg))
    for axis in order:
        m = m3_mul(_axis_rot(axis, vals[axis]), m)
    return m4_from(m, (0.0, 0.0, 0.0))


def quat_m4(q):
    """glTF quaternion (x, y, z, w)."""
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return m4_from([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]],
                   (0.0, 0.0, 0.0))


def decompose(lin):
    """lin = R * S with R a rotation and S = diag(scale); a mirror goes into scale x."""
    cols = [[lin[r][c] for r in range(3)] for c in range(3)]
    s = [math.sqrt(sum(v * v for v in col)) for col in cols]
    if m3_det(lin) < 0:
        s[0] = -s[0]
    R = [[lin[r][c] / s[c] if abs(s[c]) > 1e-12 else (1.0 if r == c else 0.0) for c in range(3)]
         for r in range(3)]
    # re-orthonormalise (removes small shear / rounding)
    x = _unit((R[0][0], R[1][0], R[2][0]))
    y = (R[0][1], R[1][1], R[2][1])
    y = _unit(_sub(y, tuple(_dot(y, x) * k for k in x)))
    z = _cross(x, y)
    R = [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]]
    return R, s


# ---- scene structure -------------------------------------------------------

class SceneMesh(object):
    """Triangles grouped by material; each corner is (pos, normal, uv, colour),
    normal / uv / colour may be None."""

    def __init__(self, name, key):
        self.name, self.key = name, key
        self.parts = {}              # material -> [(c0, c1, c2)]

    def add(self, material, tri):
        self.parts.setdefault(material, []).append(tri)

    def count(self):
        return sum(len(t) for t in self.parts.values())


class SceneMaterial(object):
    def __init__(self, name):
        self.name = name
        self.diffuse = None          # path / ("embedded", name, bytes)
        self.normal = None
        self.alpha = "auto"          # auto | opaque | mask | blend
        self.double = False


class Scene(object):
    def __init__(self, path):
        self.path = path
        self.folder = os.path.dirname(os.path.abspath(path))
        self.nodes = []              # (node name, 4x4 world matrix in file space, SceneMesh)
        self.materials = {}          # name -> SceneMaterial
        self.to_blender = _Y_UP      # 3x3 file space -> Blender space
        self.unit = 1.0              # file units -> metres
        self.uv_flip = False         # True when v runs top-down (glTF, DirectX)
        self.notes = []

    def material(self, name):
        m = self.materials.get(name)
        if m is None:
            m = self.materials[name] = SceneMaterial(name)
        return m


def _face_normal(a, b, c):
    return _unit(_cross(_sub(b, a), _sub(c, a)))


# ---- OBJ -------------------------------------------------------------------

def _mtl_path(tokens):
    """Texture file from a map_* line: skips options such as -bm 1.0 / -s 1 1 1."""
    args = {"-bm": 1, "-blendu": 1, "-blendv": 1, "-boost": 1, "-cc": 1, "-clamp": 1,
            "-imfchan": 1, "-mm": 2, "-o": 3, "-s": 3, "-t": 3, "-texres": 1, "-type": 1}
    i = 0
    while i < len(tokens) and tokens[i].startswith("-") and tokens[i] in args:
        n = args[tokens[i]]
        i += 1
        k = 0
        while k < n and i < len(tokens) and re.match(r"^-?[\d.]+$|^on$|^off$|^[rgbmlz]$", tokens[i]):
            i += 1
            k += 1
    return " ".join(tokens[i:]) or None


def read_mtl(path, scene):
    try:
        lines = open(path, encoding="latin-1").read().splitlines()
    except OSError:
        scene.notes.append("material library %s not found" % os.path.basename(path))
        return
    base = os.path.dirname(path)
    cur = None
    for line in lines:
        t = line.strip().split()
        if not t or t[0].startswith("#"):
            continue
        k = t[0].lower()
        if k == "newmtl":
            cur = scene.material(" ".join(t[1:]))
        elif cur is None:
            continue
        elif k == "map_kd":
            p = _mtl_path(t[1:])
            if p:
                cur.diffuse = os.path.join(base, p)
        elif k in ("map_bump", "bump", "norm", "map_kn"):
            p = _mtl_path(t[1:])
            if p:
                cur.normal = os.path.join(base, p)
        elif k == "d" and len(t) > 1:
            try:
                if float(t[1]) < 0.99:
                    cur.alpha = "blend"
            except ValueError:
                pass
        elif k == "tr" and len(t) > 1:
            try:
                if float(t[1]) > 0.01:
                    cur.alpha = "blend"
            except ValueError:
                pass


def read_obj(path):
    sc = Scene(path)
    sc.to_blender = _Y_UP              # Blender's OBJ default: Y up, -Z forward
    V, VT, VN, VC = [], [], [], []
    meshes = []
    cur_mat = "default"
    mesh = None

    def start(name):
        m = SceneMesh(name, ("obj", len(meshes)))
        meshes.append(m)
        return m

    for line in open(path, encoding="latin-1"):
        if not line or line[0] == "#":
            continue
        t = line.split()
        if not t:
            continue
        k = t[0]
        if k == "v":
            V.append((float(t[1]), float(t[2]), float(t[3])))
            if len(t) >= 7:
                VC.append((float(t[4]), float(t[5]), float(t[6]), 1.0))
            else:
                VC.append(None)
        elif k == "vt":
            VT.append((float(t[1]), float(t[2]) if len(t) > 2 else 0.0))
        elif k == "vn":
            VN.append((float(t[1]), float(t[2]), float(t[3])))
        elif k == "o":
            mesh = start(" ".join(t[1:]) or "object")
        elif k == "usemtl":
            cur_mat = " ".join(t[1:]) or "default"
            sc.material(cur_mat)
        elif k == "mtllib":
            read_mtl(os.path.join(sc.folder, " ".join(t[1:])), sc)
        elif k == "f":
            if mesh is None:
                mesh = start(os.path.splitext(os.path.basename(path))[0])
            corners = []
            for c in t[1:]:
                ids = c.split("/")
                vi = int(ids[0])
                vi = vi - 1 if vi > 0 else len(V) + vi
                ti = int(ids[1]) if len(ids) > 1 and ids[1] else 0
                ti = (ti - 1 if ti > 0 else len(VT) + ti) if ti else None
                ni = int(ids[2]) if len(ids) > 2 and ids[2] else 0
                ni = (ni - 1 if ni > 0 else len(VN) + ni) if ni else None
                corners.append((V[vi], VN[ni] if ni is not None else None,
                                VT[ti] if ti is not None else None, VC[vi]))
            for i in range(1, len(corners) - 1):
                mesh.add(cur_mat, (corners[0], corners[i], corners[i + 1]))
    sc.material("default")
    for m in meshes:
        if m.parts:
            sc.nodes.append((m.name, m4_ident(), m))
    return sc


# ---- glTF 2.0 / GLB -----------------------------------------------------------

_GL_COMP = {5120: ("b", 1, 127.0), 5121: ("B", 1, 255.0), 5122: ("h", 2, 32767.0),
            5123: ("H", 2, 65535.0), 5125: ("I", 4, None), 5126: ("f", 4, None)}
_GL_TYPE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_gltf(path):
    sc = Scene(path)
    sc.to_blender = _Y_UP
    sc.uv_flip = True
    raw = open(path, "rb").read()
    bin_chunk = None
    if raw[:4] == b"glTF":
        length = struct.unpack_from("<I", raw, 8)[0]
        o, doc = 12, None
        while o + 8 <= min(length, len(raw)):
            n, kind = struct.unpack_from("<II", raw, o)
            data = raw[o + 8:o + 8 + n]
            if kind == 0x4E4F534A:
                doc = json.loads(data.decode("utf-8"))
            elif kind == 0x004E4942:
                bin_chunk = data
            o += 8 + n
        if doc is None:
            raise ValueError("GLB file without a JSON chunk")
    else:
        doc = json.loads(raw.decode("utf-8-sig"))
    if "extensionsRequired" in doc:
        for e in doc["extensionsRequired"]:
            if e in ("KHR_draco_mesh_compression", "EXT_meshopt_compression"):
                raise ValueError("compressed glTF (%s) is not supported - re-export without "
                                 "compression" % e)

    buffers = []
    for b in doc.get("buffers", []):
        uri = b.get("uri")
        if uri is None:
            buffers.append(bin_chunk or b"")
        elif uri.startswith("data:"):
            import base64
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            buffers.append(open(os.path.join(sc.folder, unquote(uri)), "rb").read())

    def view_bytes(vi):
        v = doc["bufferViews"][vi]
        b = buffers[v["buffer"]]
        o = v.get("byteOffset", 0)
        return b, o, v.get("byteLength", 0), v.get("byteStride")

    def accessor(ai):
        a = doc["accessors"][ai]
        fmt, size, norm = _GL_COMP[a["componentType"]]
        n = _GL_TYPE[a["type"]]
        count = a["count"]
        if "bufferView" not in a:
            out = [(0.0,) * n] * count
        else:
            b, o, _, stride = view_bytes(a["bufferView"])
            o += a.get("byteOffset", 0)
            stride = stride or size * n
            row = struct.Struct("<%d%s" % (n, fmt))
            out = [row.unpack_from(b, o + i * stride) for i in range(count)]
        if a.get("normalized") and norm:
            out = [tuple(max(c / norm, -1.0) for c in v) for v in out]
        if "sparse" in a:
            sp = a["sparse"]
            ia, va = sp["indices"], sp["values"]
            ifmt, isz, _ = _GL_COMP[ia["componentType"]]
            b, o, _, _ = view_bytes(ia["bufferView"])
            idx = struct.unpack_from("<%d%s" % (sp["count"], ifmt), b, o + ia.get("byteOffset", 0))
            b, o, _, _ = view_bytes(va["bufferView"])
            o += va.get("byteOffset", 0)
            row = struct.Struct("<%d%s" % (n, fmt))
            out = list(out)
            for k, i in enumerate(idx):
                v = row.unpack_from(b, o + k * size * n)
                out[i] = tuple(max(c / norm, -1.0) for c in v) if (a.get("normalized") and norm) else v
        return out

    def image_ref(ti):
        if ti is None:
            return None
        tex = doc.get("textures", [])[ti["index"]]
        src = tex.get("source")
        if src is None:
            for e in tex.get("extensions", {}).values():
                src = e.get("source", src)
        if src is None:
            return None
        img = doc["images"][src]
        name = img.get("name") or "image_%d" % src
        if "uri" in img:
            uri = img["uri"]
            if uri.startswith("data:"):
                import base64
                return ("embedded", name, base64.b64decode(uri.split(",", 1)[1]))
            return os.path.join(sc.folder, unquote(uri))
        if "bufferView" in img:
            b, o, n, _ = view_bytes(img["bufferView"])
            return ("embedded", name, b[o:o + n])
        return None

    mat_names = []
    for i, m in enumerate(doc.get("materials", [])):
        name = m.get("name") or "material_%d" % i
        if name in mat_names:
            name = "%s_%d" % (name, i)
        mat_names.append(name)
        sm = sc.material(name)
        pbr = m.get("pbrMetallicRoughness", {})
        sm.diffuse = image_ref(pbr.get("baseColorTexture"))
        sg = m.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness")
        if sm.diffuse is None and sg:
            sm.diffuse = image_ref(sg.get("diffuseTexture"))
        sm.normal = image_ref(m.get("normalTexture"))
        mode = m.get("alphaMode", "OPAQUE")
        sm.alpha = {"MASK": "mask", "BLEND": "blend"}.get(mode, "opaque")
        sm.double = bool(m.get("doubleSided"))

    meshes = {}

    def mesh(mi):
        if mi in meshes:
            return meshes[mi]
        gm = doc["meshes"][mi]
        sm = SceneMesh(gm.get("name") or "mesh_%d" % mi, ("gltf", mi))
        for prim in gm.get("primitives", []):
            mode = prim.get("mode", 4)
            if mode not in (4, 5, 6):
                continue
            at = prim.get("attributes", {})
            if "POSITION" not in at:
                continue
            P = accessor(at["POSITION"])
            N = accessor(at["NORMAL"]) if "NORMAL" in at else None
            T = accessor(at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
            C = accessor(at["COLOR_0"]) if "COLOR_0" in at else None
            if C is not None:
                C = [tuple(c) + (1.0,) * (4 - len(c)) for c in C]
            idx = [i[0] for i in accessor(prim["indices"])] if "indices" in prim else list(range(len(P)))
            if mode == 4:
                tris = [(idx[i], idx[i + 1], idx[i + 2]) for i in range(0, len(idx) - 2, 3)]
            elif mode == 5:
                tris = [((idx[i], idx[i + 1], idx[i + 2]) if i % 2 == 0 else (idx[i + 1], idx[i], idx[i + 2]))
                        for i in range(len(idx) - 2)]
            else:
                tris = [(idx[0], idx[i], idx[i + 1]) for i in range(1, len(idx) - 1)]
            mi_ = prim.get("material")
            mat = mat_names[mi_] if mi_ is not None else "default"
            sc.material(mat)
            for t in tris:
                sm.add(mat, tuple((tuple(P[i]), tuple(N[i]) if N else None,
                                   tuple(T[i]) if T else None, C[i] if C else None) for i in t))
        meshes[mi] = sm
        return sm

    def local(n):
        if "matrix" in n:
            m = n["matrix"]
            return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
        t = n.get("translation", (0.0, 0.0, 0.0))
        r = n.get("rotation", (0.0, 0.0, 0.0, 1.0))
        s = n.get("scale", (1.0, 1.0, 1.0))
        return m4_mul(m4_mul(m4_trans(t), quat_m4(r)), m4_scale(s))

    nodes = doc.get("nodes", [])

    def walk(i, parent, depth=0):
        if depth > 256:
            return
        n = nodes[i]
        world = m4_mul(parent, local(n))
        if "mesh" in n:
            m = mesh(n["mesh"])
            if m.parts:
                sc.nodes.append((n.get("name") or m.name, world, m))
        for c in n.get("children", []):
            walk(c, world, depth + 1)

    scenes = doc.get("scenes")
    if scenes:
        roots = scenes[doc.get("scene", 0)].get("nodes", [])
    else:
        child = {c for n in nodes for c in n.get("children", [])}
        roots = [i for i in range(len(nodes)) if i not in child]
    for r in roots:
        walk(r, m4_ident())
    if not nodes:
        for mi in range(len(doc.get("meshes", []))):
            m = mesh(mi)
            sc.nodes.append((m.name, m4_ident(), m))
    return sc


# ---- FBX (binary 7.x and ASCII 7.x) -------------------------------------------

class _FbxNode(object):
    __slots__ = ("name", "props", "children")

    def __init__(self, name, props, children):
        self.name, self.props, self.children = name, props, children

    def find(self, name):
        for c in self.children:
            if c.name == name:
                return c
        return None

    def all(self, name):
        return [c for c in self.children if c.name == name]


_FBX_ARR = {"f": ("f", 4), "d": ("d", 8), "l": ("q", 8), "i": ("i", 4), "b": ("B", 1)}


def _fbx_binary(data):
    version = struct.unpack_from("<I", data, 23)[0]
    wide = version >= 7500
    hdr = struct.Struct("<QQQ" if wide else "<III")

    def prop(o):
        t = chr(data[o])
        o += 1
        if t == "Y":
            return struct.unpack_from("<h", data, o)[0], o + 2
        if t == "C":
            return bool(data[o]), o + 1
        if t == "I":
            return struct.unpack_from("<i", data, o)[0], o + 4
        if t == "F":
            return struct.unpack_from("<f", data, o)[0], o + 4
        if t == "D":
            return struct.unpack_from("<d", data, o)[0], o + 8
        if t == "L":
            return struct.unpack_from("<q", data, o)[0], o + 8
        if t in "SR":
            n = struct.unpack_from("<I", data, o)[0]
            v = data[o + 4:o + 4 + n]
            return (v.decode("utf-8", "replace") if t == "S" else bytes(v)), o + 4 + n
        if t in _FBX_ARR:
            n, enc, clen = struct.unpack_from("<III", data, o)
            o += 12
            raw = data[o:o + clen]
            if enc == 1:
                raw = zlib.decompress(raw)
            fmt, sz = _FBX_ARR[t]
            return list(struct.unpack_from("<%d%s" % (n, fmt), raw)), o + clen
        raise ValueError("unknown FBX property type %r" % t)

    def node(o):
        end, nprops, _ = hdr.unpack_from(data, o)
        o += hdr.size
        nlen = data[o]
        name = data[o + 1:o + 1 + nlen].decode("latin-1")
        o += 1 + nlen
        if end == 0:
            return None, o
        props = []
        for _ in range(nprops):
            v, o = prop(o)
            props.append(v)
        children = []
        while o < end:
            c, o = node(o)
            if c is None:
                break
            children.append(c)
        return _FbxNode(name, props, children), end

    top, o = [], 27
    while o < len(data) - hdr.size:
        n, o = node(o)
        if n is None:
            break
        top.append(n)
    return _FbxNode("", [], top), version


_FBX_TOKEN = re.compile(r'\s*(?:(;[^\n]*)|("(?:[^"]*)")|([A-Za-z_][\w|\-\.]*\s*:)|(\*\d+)|'
                        r'([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|(,)|(\{)|(\})|([A-Za-z_]\w*))')


def _fbx_ascii(text):
    toks = []
    pos = 0
    n = len(text)
    while pos < n:
        m = _FBX_TOKEN.match(text, pos)
        if not m:
            pos += 1
            continue
        pos = m.end()
        if m.group(1):
            continue
        if m.group(2) is not None:
            toks.append(("v", m.group(2)[1:-1]))
        elif m.group(3):
            toks.append(("k", m.group(3)[:-1].strip()))
        elif m.group(4):
            toks.append(("n", m.group(4)))
        elif m.group(5):
            s = m.group(5)
            toks.append(("v", float(s) if any(c in s for c in ".eE") else int(s)))
        elif m.group(6):
            toks.append((",", None))
        elif m.group(7):
            toks.append(("{", None))
        elif m.group(8):
            toks.append(("}", None))
        elif m.group(9):
            toks.append(("v", m.group(9)))       # bare words such as T / Y / W
    i = [0]

    def parse_list():
        out = []
        while i[0] < len(toks):
            kind, val = toks[i[0]]
            if kind == "}":
                i[0] += 1
                return out
            if kind != "k":
                i[0] += 1
                continue
            i[0] += 1
            props = []
            while i[0] < len(toks) and toks[i[0]][0] in ("v", ",", "n"):
                if toks[i[0]][0] == "v":
                    props.append(toks[i[0]][1])
                elif toks[i[0]][0] == "n":
                    props.append(None)
                i[0] += 1
            children = []
            if i[0] < len(toks) and toks[i[0]][0] == "{":
                i[0] += 1
                children = parse_list()
            if props == [None]:                  # array: Vertices: *N { a: ... }
                a = [c for c in children if c.name == "a"]
                props = [a[0].props if a else []]
                children = []
            out.append(_FbxNode(val, props, children))
        return out

    return _FbxNode("", [], parse_list())


def _fbx_name(s):
    if not isinstance(s, str):
        return str(s)
    if "\x00\x01" in s:
        return s.split("\x00\x01")[0]
    if "::" in s:
        return s.split("::", 1)[1]
    return s


def _fbx_props70(node):
    out = {}
    p = node.find("Properties70") if node else None
    if p is None:
        return out
    for c in p.all("P"):
        if c.props:
            out[c.props[0]] = c.props[4:]
    return out


def _vec(props, key, default):
    v = props.get(key)
    if not v or len(v) < 3:
        return default
    try:
        return (float(v[0]), float(v[1]), float(v[2]))
    except (TypeError, ValueError):
        return default


_FBX_ORDER = {0: "XYZ", 1: "XZY", 2: "YZX", 3: "YXZ", 4: "ZXY", 5: "ZYX", 6: "XYZ"}


def _fbx_local(props):
    T = _vec(props, "Lcl Translation", (0.0, 0.0, 0.0))
    Rr = _vec(props, "Lcl Rotation", (0.0, 0.0, 0.0))
    S = _vec(props, "Lcl Scaling", (1.0, 1.0, 1.0))
    pre = _vec(props, "PreRotation", (0.0, 0.0, 0.0))
    post = _vec(props, "PostRotation", (0.0, 0.0, 0.0))
    roff = _vec(props, "RotationOffset", (0.0, 0.0, 0.0))
    rpiv = _vec(props, "RotationPivot", (0.0, 0.0, 0.0))
    soff = _vec(props, "ScalingOffset", (0.0, 0.0, 0.0))
    spiv = _vec(props, "ScalingPivot", (0.0, 0.0, 0.0))
    order = props.get("RotationOrder")
    order = _FBX_ORDER.get(int(order[0]) if order else 0, "XYZ")
    neg = lambda v: (-v[0], -v[1], -v[2])
    m = m4_trans(T)
    for x in (m4_trans(roff), m4_trans(rpiv), euler_m4(pre), euler_m4(Rr, order),
              m4_inv(euler_m4(post)), m4_trans(neg(rpiv)), m4_trans(soff), m4_trans(spiv),
              m4_scale(S), m4_trans(neg(spiv))):
        m = m4_mul(m, x)
    return m


def _fbx_geometric(props):
    return m4_mul(m4_mul(m4_trans(_vec(props, "GeometricTranslation", (0.0, 0.0, 0.0))),
                         euler_m4(_vec(props, "GeometricRotation", (0.0, 0.0, 0.0)))),
                  m4_scale(_vec(props, "GeometricScaling", (1.0, 1.0, 1.0))))


def _fbx_axes(gs):
    """File space -> Blender space, as Blender's FBX importer does it."""
    def get(k, d):
        v = gs.get(k)
        try:
            return int(v[0]) if v else d
        except (TypeError, ValueError):
            return d
    up, up_s = get("UpAxis", 1), get("UpAxisSign", 1)
    fr, fr_s = get("FrontAxis", 2), get("FrontAxisSign", 1)
    if up == fr or not (0 <= up <= 2 and 0 <= fr <= 2):
        return _Y_UP
    u = [0.0, 0.0, 0.0]
    u[up] = 1.0 if up_s >= 0 else -1.0
    f = [0.0, 0.0, 0.0]
    f[fr] = -1.0 if fr_s >= 0 else 1.0         # Blender: file forward = -front
    x = _cross(tuple(f), tuple(u))
    return [list(x), f, u]                       # rows: Blender x, y (forward), z (up)


def _layer_get(layer, data_key, index_key, width):
    if layer is None:
        return None
    d = layer.find(data_key)
    if d is None or not d.props:
        return None
    vals = d.props[0]
    mapping = layer.find("MappingInformationType")
    mapping = mapping.props[0] if mapping and mapping.props else "ByPolygonVertex"
    ref = layer.find("ReferenceInformationType")
    ref = ref.props[0] if ref and ref.props else "Direct"
    idx = None
    if ref in ("IndexToDirect", "Index"):
        for k in index_key:
            n = layer.find(k)
            if n is not None and n.props:
                idx = n.props[0]
                break
    vecs = [tuple(vals[i:i + width]) for i in range(0, len(vals) - width + 1, width)]
    return mapping, idx, vecs


def _layer_value(lay, poly, corner, vert):
    if lay is None:
        return None
    mapping, idx, vecs = lay
    if mapping in ("ByPolygonVertex",):
        i = corner
    elif mapping in ("ByVertice", "ByVertex", "ByControlPoint"):
        i = vert
    elif mapping == "ByPolygon":
        i = poly
    elif mapping == "AllSame":
        i = 0
    else:
        return None
    if idx is not None:
        if i >= len(idx):
            return None
        i = idx[i]
    return vecs[i] if 0 <= i < len(vecs) else None


def read_fbx(path):
    sc = Scene(path)
    data = open(path, "rb").read()
    if data[:18] == b"Kaydara FBX Binary":
        root, version = _fbx_binary(data)
    else:
        root = _fbx_ascii(data.decode("utf-8", "replace"))
        hdr = root.find("FBXHeaderExtension")
        v = hdr.find("FBXVersion") if hdr else None
        version = v.props[0] if v and v.props else 7000
        if version < 7000:
            raise ValueError("ASCII FBX version %s (6.x or older) is not supported - "
                             "save it as binary FBX 2011 or newer" % version)
    gs = _fbx_props70(root.find("GlobalSettings"))
    sc.to_blender = _fbx_axes(gs)
    usf = gs.get("UnitScaleFactor")
    try:
        sc.unit = float(usf[0]) / 100.0 if usf else 0.01
    except (TypeError, ValueError):
        sc.unit = 0.01
    objects = root.find("Objects")
    if objects is None:
        raise ValueError("no Objects section")
    objs = {}
    for o in objects.children:
        if o.props:
            objs[o.props[0]] = o
    links = root.find("Connections")
    children_of, parent_of, op = {}, {}, {}
    for c in (links.all("C") if links else []):
        if len(c.props) < 3:
            continue
        kind, child, parent = c.props[0], c.props[1], c.props[2]
        children_of.setdefault(parent, []).append(child)
        parent_of.setdefault(child, []).append(parent)
        if kind == "OP" and len(c.props) > 3:
            op[(child, parent)] = c.props[3]

    def kids(i, kind):
        return [objs[c] for c in children_of.get(i, []) if c in objs and objs[c].name == kind]

    # ---- materials and textures
    def tex_file(t):
        found = []
        for key in ("RelativeFilename", "FileName"):
            n = t.find(key)
            if n is not None and n.props and isinstance(n.props[0], str) and n.props[0]:
                p = n.props[0].replace("\\", "/")
                found.append(p if os.path.isabs(p) else os.path.join(sc.folder, p))
        for p in found:
            if os.path.isfile(p):
                return p
        for v in kids(t.props[0], "Video"):
            c = v.find("Content")
            if c is not None and c.props and isinstance(c.props[0], bytes) and c.props[0]:
                return ("embedded", os.path.basename(found[-1]) if found else "embedded.png", c.props[0])
        return found[-1] if found else None

    mats = {}
    for i, o in objs.items():
        if o.name != "Material":
            continue
        name = _fbx_name(o.props[1]) if len(o.props) > 1 else "material_%s" % i
        m = sc.material(name)
        mats[i] = name
        props = _fbx_props70(o)
        for c in children_of.get(i, []):
            t = objs.get(c)
            if t is None or t.name != "Texture":
                continue
            slot = (op.get((c, i)) or "").lower()
            f = tex_file(t)
            if f is None:
                continue
            if "normal" in slot or "bump" in slot:
                if m.normal is None:
                    m.normal = f
            elif "transparen" in slot or "opacity" in slot:
                pass                       # alpha comes from the diffuse texture
            elif m.diffuse is None or "diffuse" in slot or "base" in slot:
                m.diffuse = f
        try:
            op_ = props.get("Opacity")
            if op_ and float(op_[0]) < 0.99:
                m.alpha = "blend"
        except (TypeError, ValueError):
            pass

    # ---- geometry
    meshes = {}

    def geometry(gid):
        if gid in meshes:
            return meshes[gid]
        g = objs[gid]
        name = _fbx_name(g.props[1]) if len(g.props) > 1 else "mesh"
        sm = SceneMesh(name, ("fbx", gid))
        meshes[gid] = sm
        vn, pn = g.find("Vertices"), g.find("PolygonVertexIndex")
        if vn is None or pn is None or not vn.props or not pn.props:
            return sm
        vals = vn.props[0]
        V = [(vals[i], vals[i + 1], vals[i + 2]) for i in range(0, len(vals) - 2, 3)]
        PV = pn.props[0]
        nl = _layer_get(g.find("LayerElementNormal"), "Normals", ("NormalsIndex", "NormalIndex"), 3)
        ul = _layer_get(g.find("LayerElementUV"), "UV", ("UVIndex",), 2)
        cl = _layer_get(g.find("LayerElementColor"), "Colors", ("ColorIndex",), 4)
        ml = g.find("LayerElementMaterial")
        mat_map, mat_idx = "AllSame", [0]
        if ml is not None:
            mm = ml.find("MappingInformationType")
            mat_map = mm.props[0] if mm and mm.props else "AllSame"
            mi = ml.find("Materials")
            mat_idx = mi.props[0] if mi is not None and mi.props else [0]
        poly, start = 0, 0
        polys = []
        for k, v in enumerate(PV):
            if v < 0:
                polys.append((start, k + 1))
                start = k + 1
        for poly, (a, b) in enumerate(polys):
            corners = []
            for c in range(a, b):
                vi = PV[c] if PV[c] >= 0 else ~PV[c]
                if vi >= len(V):
                    continue
                n = _layer_value(nl, poly, c, vi)
                uv = _layer_value(ul, poly, c, vi)
                col = _layer_value(cl, poly, c, vi)
                corners.append((V[vi], n, uv, col))
            if mat_map == "AllSame" or not mat_idx:
                slot = mat_idx[0] if mat_idx else 0
            else:
                slot = mat_idx[poly] if poly < len(mat_idx) else 0
            for i in range(1, len(corners) - 1):
                sm.add(slot, (corners[0], corners[i], corners[i + 1]))
        return sm

    # ---- models (nodes)
    models = {i: o for i, o in objs.items() if o.name == "Model"}
    world_cache = {}

    def model_parent(i):
        for p in parent_of.get(i, []):
            if p in models:
                return p
        return None

    def world(i, depth=0):
        if i in world_cache:
            return world_cache[i]
        local = _fbx_local(_fbx_props70(models[i]))
        p = model_parent(i)
        w = m4_mul(world(p, depth + 1), local) if p is not None and depth < 256 else local
        world_cache[i] = w
        return w

    used = 0
    for i, o in models.items():
        geos = [c for c in children_of.get(i, []) if c in objs and objs[c].name == "Geometry"
                and (len(objs[c].props) < 3 or objs[c].props[2] in ("Mesh", ""))]
        if not geos:
            continue
        model_mats = [mats[c] for c in children_of.get(i, []) if c in mats]
        props = _fbx_props70(o)
        w = m4_mul(world(i), _fbx_geometric(props))
        for gid in geos:
            base = geometry(gid)
            if not base.parts:
                continue
            # material slots -> this model's material names (instances may differ)
            key = (gid, tuple(model_mats))
            sm = meshes.get(key)
            if sm is None:
                sm = SceneMesh(base.name, ("fbx", key))
                for slot, tris in base.parts.items():
                    mat = model_mats[slot] if 0 <= slot < len(model_mats) else "default"
                    sc.material(mat)
                    sm.parts.setdefault(mat, []).extend(tris)
                meshes[key] = sm
            sc.nodes.append((_fbx_name(o.props[1]) if len(o.props) > 1 else sm.name, w, sm))
            used += 1
    sc.material("default")
    return sc


# ---- GTO (Tweak Films binary GTO, as used by The Force Unleashed PC / 360) ---

_GTO_TYPES = {0: ("i", 4), 1: ("f", 4), 2: ("d", 8), 3: ("e", 2), 4: ("I", 4), 5: ("B", 1),
              6: ("H", 2), 7: ("B", 1), 8: ("q", 8)}
_GTO_TYPE_NAMES = {0: "int", 1: "float", 2: "double", 3: "half", 4: "string", 5: "bool",
                   6: "short", 7: "byte", 8: "int64"}


class GtoFile(object):
    """objects: [(name, protocol, version, [components])]; a component is
    (name, interpretation, [(prop name, type, width, values or bytes)])."""

    def __init__(self, data):
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        magic = struct.unpack_from("<I", data, 0)[0]
        if magic == 0x29F:
            e = "<"
        elif magic == 0x9F020000:
            e = ">"
        else:
            raise ValueError("not a binary GTO file (magic %08X)" % magic)
        self.endian = e
        nstr, nobj, ver, _ = struct.unpack_from(e + "4I", data, 4)
        self.version = ver
        o = 20
        strings = []
        for _ in range(nstr):
            z = data.index(b"\0", o)
            strings.append(data[o:z].decode("latin-1"))
            o = z + 1
        self.strings = strings
        S = lambda i: strings[i] if 0 <= i < len(strings) else "#%d" % i
        objs = []
        for _ in range(nobj):
            name, proto, pver, ncomp, _pad = struct.unpack_from(e + "5I", data, o)
            o += 20
            objs.append([S(name), S(proto), pver, ncomp, []])
        comps = []
        csize = 12 if ver <= 2 else (16 if ver == 3 else 20)
        for ob in objs:
            for _ in range(ob[3]):
                f = struct.unpack_from(e + "%dI" % (csize // 4), data, o)
                o += csize
                c = [S(f[0]), S(f[3]) if len(f) > 3 else "", f[1], []]
                ob[4].append(c)
                comps.append(c)
        props = []
        for c in comps:
            for _ in range(c[2]):
                if ver <= 2:
                    name, size, typ, width = struct.unpack_from(e + "4I", data, o)
                    o += 16
                    interp = ""
                    elems = width
                elif ver == 3:
                    name, size, typ, width, interp = struct.unpack_from(e + "5I", data, o)
                    o += 20
                    elems, interp = width, S(interp)
                else:
                    name, size, typ, x, y, z, w, interp = struct.unpack_from(e + "8I", data, o)
                    o += 32
                    elems = max(x, 1) * max(y, 1) * max(z, 1) * max(w, 1)
                    interp = S(interp)
                p = [S(name), typ, elems, size, interp, None]
                c[3].append(p)
                props.append(p)
        for p in props:
            fmt, sz = _GTO_TYPES.get(p[1], ("B", 1))
            n = p[3] * p[2]
            if p[1] in (5, 7):                       # bool / byte: keep raw bytes
                p[5] = data[o:o + n]
            else:
                p[5] = list(struct.unpack_from(e + "%d%s" % (n, fmt), data, o))
                if p[1] == 4:
                    p[5] = [S(i) for i in p[5]]
            o += n * sz
        self.objects = [(ob[0], ob[1], ob[2], [(c[0], c[1], [(p[0], p[1], p[2], p[5]) for p in c[3]])
                                               for c in ob[4]]) for ob in objs]

    def dump(self):
        out = ["GTO version %d (%s-endian), %d objects" % (
            self.version, "little" if self.endian == "<" else "big", len(self.objects))]
        for name, proto, pver, comps in self.objects:
            out.append("%s  <%s v%d>" % (name, proto, pver))
            for cname, interp, props in comps:
                out.append("  %s%s" % (cname, " (%s)" % interp if interp else ""))
                for pname, typ, width, vals in props:
                    n = len(vals) // max(width, 1)
                    if isinstance(vals, bytes):
                        show = vals[:24].hex(" ") + (" ..." if len(vals) > 24 else "")
                    else:
                        show = ", ".join(str(v)[:40] for v in vals[:8]) + (" ..." if len(vals) > 8 else "")
                    out.append("    %-28s %s[%d] x %d   %s" % (pname, _GTO_TYPE_NAMES.get(typ, typ),
                                                              width, n, show))
        return "\n".join(out)


def _gto_comp(comps, name):
    for cname, _, props in comps:
        if cname == name:
            return {p[0]: p for p in props}
    return None


def _gto_rows(p, width=None):
    if p is None:
        return None
    w = width or p[2]
    v = p[3]
    return [tuple(v[i:i + w]) for i in range(0, len(v) - w + 1, w)]


# TFU "PlatformGeometry": vertex declaration types / usages (see the project notes)
_DECL_FMT = {1: ("2f", 8), 2: ("3f", 12), 3: ("4f", 16), 4: ("4B", 4), 9: ("2h", 4), 14: ("2e", 4),
             15: ("4e", 8)}


def _gto_platform_mesh(name, comps, e, sm):
    """Best-effort reader for TFU PlatformGeometry (VertexData / IndexData with
    a vertex declaration). Returns True when something was read."""
    flat = {}
    for cname, _, props in comps:
        for p in props:
            flat[cname + "." + p[0]] = p
            flat.setdefault(p[0], p)
    vd = [k for k in flat if k.endswith("VertexData")]
    idx = flat.get("IndexData")
    if not vd or idx is None or not isinstance(idx[3], (bytes, list)) or len(idx[3]) <= 1:
        return False
    ib = bytes(idx[3]) if isinstance(idx[3], bytes) else struct.pack(e + "%dH" % len(idx[3]), *idx[3])
    indices = list(struct.unpack_from(e + "%dH" % (len(ib) // 2), ib))
    usage = flat.get("Usage") or flat.get("DeclUsage")
    dtype = flat.get("Type") or flat.get("DeclType")
    offs = flat.get("Offset") or flat.get("DeclOffset")
    data = flat[vd[0]][3]
    if not (usage and dtype and offs) or not isinstance(data, bytes) or len(data) <= 1:
        return False
    U, T, O = usage[3], dtype[3], offs[3]
    U = list(U) if not isinstance(U, bytes) else list(U)
    T = list(T) if not isinstance(T, bytes) else list(T)
    O = list(O) if not isinstance(O, bytes) else list(O)
    stride = max(O[i] + _DECL_FMT.get(T[i], ("", 4))[1] for i in range(len(O)))
    nv = len(data) // stride
    P, N, UV = [None] * nv, [None] * nv, [None] * nv
    for i in range(len(U)):
        fmt = _DECL_FMT.get(T[i])
        if fmt is None:
            continue
        s = struct.Struct(e + fmt[0])
        for v in range(nv):
            val = s.unpack_from(data, v * stride + O[i])
            if T[i] == 9:
                val = tuple(c / 32767.0 for c in val)
            if U[i] == 1 and P[v] is None:
                P[v] = tuple(val[:3])
            elif U[i] == 8 and N[v] is None and len(val) >= 3:
                N[v] = tuple(val[:3])
            elif U[i] == 32 and UV[v] is None:
                UV[v] = tuple(val[:2])
    if any(p is None for p in P):
        return False
    mat = name
    for i in range(0, len(indices) - 2, 3):
        a, b, c = indices[i:i + 3]
        if max(a, b, c) >= nv:
            continue
        sm.add(mat, tuple((P[k], N[k], UV[k], None) for k in (a, b, c)))
    return bool(sm.parts)


def read_gto(path):
    sc = Scene(path)
    sc.to_blender = _Y_UP
    g = GtoFile(open(path, "rb").read())
    sc.gto = g
    for name, proto, pver, comps in g.objects:
        sm = SceneMesh(name, ("gto", name))
        pts = _gto_comp(comps, "points")
        if pts and "position" in pts:
            # standard polygon protocol
            P = _gto_rows(pts["position"], 3)
            el = _gto_comp(comps, "elements") or {}
            ix = _gto_comp(comps, "indices") or {}
            sizes = el.get("size")
            sizes = list(sizes[3]) if sizes else []
            vtx = list(ix["vertex"][3]) if "vertex" in ix else []
            mp = _gto_comp(comps, "mappings") or {}
            st = _gto_rows(mp.get("st"), 2)
            sti = list(ix["st"][3]) if "st" in ix else None
            nm = _gto_comp(comps, "normals") or {}
            NN = _gto_rows(nm.get("normal"), 3)
            ni = list(ix["normal"][3]) if "normal" in ix else None
            if not sizes:
                sizes = [3] * (len(vtx) // 3)
            o = 0
            for sz in sizes:
                cs = []
                for k in range(o, o + sz):
                    vi = vtx[k]
                    uv = st[sti[k] if sti else vi] if st else None
                    n = NN[ni[k] if ni else vi] if NN else None
                    cs.append((P[vi], n, uv, None))
                for k in range(1, len(cs) - 1):
                    sm.add(name, (cs[0], cs[k], cs[k + 1]))
                o += sz
        elif _gto_platform_mesh(name, comps, g.endian, sm):
            sc.uv_flip = True                   # DirectX vertex buffers: v runs top-down
        if not sm.parts:
            continue
        sc.material(name)
        world = m4_ident()
        ob = _gto_comp(comps, "object")
        if ob and "globalMatrix" in ob and len(ob["globalMatrix"][3]) >= 16:
            v = ob["globalMatrix"][3]
            world = [[float(v[r * 4 + c]) for c in range(4)] for r in range(4)]
            if any(abs(v[k]) > 1e-9 for k in (12, 13, 14)) and all(abs(v[k]) < 1e-9 for k in (3, 7, 11)):
                world = [[float(v[c * 4 + r]) for c in range(4)] for r in range(4)]   # row vectors
        sc.nodes.append((name, world, sm))
    if not sc.nodes:
        raise ValueError("no geometry recognised in this GTO (run 'dump' on it and "
                         "send the text so the layout can be added)")
    return sc



# ---- TFU Xbox 360 (.lp) levels, through the TFU360 Level Exporter's data (manifest.json + meshes.bin) ----------
TFU360_HELPER = ("iblmesh", "_ibl", "collision", "novis", "_col.", "sectorvol", "portal", "occluder", "trigger",
                 "navmesh")
TFU360_ENV = ("skydome", "skyclouds", "sky_dome", "clouds", "foglayer", "fogplane", "moon", "_suna", "_sunb",
              "background", "panorama", "horizon", "skybox", "skysphere")


def _is_tfu360_manifest(path):
    return os.path.basename(path).lower() == "manifest.json" and \
        os.path.exists(os.path.join(os.path.dirname(path), "meshes.bin"))


def read_tfu360(path, sky=False):
    """A level the TFU360 Level Exporter prepared (run with -keep-data or without Blender): every placed actor
    with its decoded mesh, materials from the .material files, textures as .png."""
    import array
    man = json.load(open(path, encoding="utf-8"))
    data_dir = os.path.dirname(os.path.abspath(path))
    sc = Scene(path)
    sc.to_blender = _Y_UP                      # back in the game's Y-up space (msh space, metres)
    sc.uv_flip = False
    sc.stem = _clean_name(re.sub(r"_x360$", "", man.get("pack") or "level"), "level")
    sc.game = "tfu360"
    with open(os.path.join(data_dir, "meshes.bin"), "rb") as f:
        blob = f.read()

    def arr(code, off, n):
        a = array.array(code)
        a.frombytes(blob[off:off + n * a.itemsize])
        if sys.byteorder != "little":
            a.byteswap()
        return a
    texs = man.get("textures") or {}
    tex_dir = os.path.join(data_dir, "textures")

    def tex_path(key):
        t = texs.get((key or "").lower())
        if not t or t.get("error"):
            return None
        p = os.path.join(tex_dir, t["file"])
        return p if os.path.exists(p) else None
    mats = man.get("materials") or {}
    meshes, skipped = {}, collections.Counter({"helpers": 0, "sky / fog": 0, "no mesh": 0})

    def mesh_for(model, slots):
        key = (model, tuple(slots or ()))
        if key in meshes:
            return meshes[key]
        mo = (man.get("models") or {}).get(model)
        if not mo or not mo.get("nverts"):
            meshes[key] = None
            return None
        nv, nt = mo["nverts"], mo["ntris"]
        P = arr("f", mo["off_pos"], nv * 3)
        N = arr("f", mo["off_nrm"], nv * 3) if mo.get("off_nrm", -1) >= 0 else None
        uv_off = None
        for s, off in mo.get("uv") or []:
            if s != mo.get("lightmap_uv", -1):
                uv_off = off
                break
        UV = arr("f", uv_off, nv * 2) if uv_off is not None else None
        T = arr("I", mo["off_tri"], nt * 3)
        MI = arr("H", mo["off_mat"], nt)
        # stored in Blender space (x, -z, y): back to game space (x, y, z)
        pos = [(P[3 * i], P[3 * i + 2], -P[3 * i + 1]) for i in range(nv)]
        nrm = [(N[3 * i], N[3 * i + 2], -N[3 * i + 1]) for i in range(nv)] if N else [None] * nv
        uvs = [(UV[2 * i], UV[2 * i + 1]) for i in range(nv)] if UV else [None] * nv
        sm = SceneMesh(stem_name(model), key)
        names, tiles = [], []
        for k, slot in enumerate(mo.get("slots") or []):
            mk = slots[k] if slots and k < len(slots) else "%s:%s" % (model, slot)
            md = mats.get(mk) or {}
            t = md.get("tile") or [1, 1]
            tiles.append((float(t[0] or 1), float(t[1] or 1)))
            mname = md.get("name") or slot
            m = sc.material(mname)
            if m.diffuse is None:
                m.diffuse = tex_path(md.get("color"))
                nt_ = texs.get((md.get("normal") or "").lower()) or {}
                m.normal = tex_path(md.get("normal")) if md.get("normal") and not nt_.get("gray") else None
                a = (md.get("alpha") or "OPAQUE").upper()
                m.alpha = "blend" if a == "BLEND" or md.get("additive") else "mask" if a == "CLIP" else "opaque"
                m.double = bool(md.get("two_sided"))
            names.append(mname)
        for t in range(nt):
            a, b, c = T[3 * t], T[3 * t + 1], T[3 * t + 2]
            mi = MI[t]
            mname = names[mi] if mi < len(names) else "default"
            tu, tv = tiles[mi] if mi < len(tiles) else (1.0, 1.0)
            if tu != 1.0 or tv != 1.0:              # the material's texture tiling (terrain layers etc.)
                sm.add(mname, tuple((pos[v], nrm[v], (uvs[v][0] * tu, uvs[v][1] * tv) if uvs[v] else None, None)
                                    for v in (a, b, c)))
            else:
                sm.add(mname, tuple((pos[v], nrm[v], uvs[v], None) for v in (a, b, c)))
        meshes[key] = sm
        return sm

    for p in man.get("placements") or []:
        if not p.get("model"):
            continue
        n = ((p.get("model") or "") + " " + (p.get("name") or "") + " " + (p.get("actor") or "")).lower()
        if any(w in n for w in TFU360_HELPER):
            skipped["helpers"] += 1
            continue
        if any(w in n for w in TFU360_ENV) != sky:
            skipped["sky / fog" if not sky else "level"] += 1
            continue
        mo_ = (man.get("models") or {}).get(p["model"]) or {}
        if any("TETSHADER" in (x or "").upper() for x in mo_.get("slots") or []):
            skipped["DMM glass (stored for the DMM simulation, not as a mesh)"] += 1
            continue
        sm = mesh_for(p["model"], p.get("slots"))
        if sm is None or not sm.parts:
            skipped["no mesh"] += 1
            continue
        G = p["matrix"]
        world = [G[0:4], G[4:8], G[8:12], G[12:16]]
        sc.nodes.append((p.get("name") or stem_name(p["model"]), world, sm))
    sc.notes.append("TFU 360 %s: %d objects; skipped %s" % (man.get("pack"), len(sc.nodes), ", ".join(
        "%d %s" % (v, k) for k, v in skipped.items() if v)))
    if not sc.nodes and not sky:
        raise ValueError("no meshes in this export - the level needs its .lp file (the data folder has no "
                         "vertex buffers otherwise)")
    return sc


def stem_name(p):
    return os.path.splitext(os.path.basename((p or "").replace("\\", "/")))[0]


# ---- Star Wars Battlefront (2015) / Battlefront II (2017) - Frostbite, via Frosty Editor --------------------
# The game data (cas / superbundles, Oodle-compressed on BF2) is read by Frosty Editor. Its LevelEditorPlugin
# ("Export all visible instances to XML") writes, under <Frosty folder>\Levels\<level>\:
#     <level>.xml        FrostbiteLevel > WorldLayer > StaticModelInstances / Objects (+ nested SpatialPrefabs),
#                        each with <Blueprint> and <Transform><LinearTransform> right / up / forward / trans
#     Materials.xml      per mesh: Material > Material (section) > VectorParameters / TextureParameters
#     Meshes\<mesh>_mesh.fbx (FBX 2017, metres)   Textures\<texture>.png   TerrainChunks\chunk_<lod>_<n>.ply
#     Lights\<type>_<n>.xml
# MSHIFY reads that folder and builds the world. Frostbite packs several channels into one texture, so the
# textures are rebuilt for SWBF2 first (see frostbite_texture).
FB_GAMES = (("Star Wars Battlefront (2015)", "STAR WARS Battlefront", "starwarsbattlefront.exe"),
            ("Star Wars Battlefront II (2017)", "STAR WARS Battlefront II", "starwarsbattlefrontii.exe"))
FB_COLOR = {"CS", "C", "CA", "CAO", "D", "CT", "CM", "BC", "COLOR", "ALBEDO", "DIFFUSE", "BASECOLOR", "CR", "CG"}
FB_NORMAL = {"NM", "NS", "N", "NRM", "NORMAL", "NAM", "NMS", "NG"}
FB_AO = {"AOSL", "AO", "AOS", "AOM", "AOSM"}
FB_SKIP_WORDS = ("detail", "dirt", "decal", "emiss", "mask", "noise", "damage", "rssss", "dms", "lightmap", "flow",
                 "puddle", "snow", "wet", "fur", "hair", "cubemap", "envmap", "parallax", "height")


def _is_frostbite_xml(path):
    if not path.lower().endswith(".xml") or os.path.basename(path).lower() == "materials.xml":
        return False
    try:
        with open(path, "rb") as f:
            if b"<FrostbiteLevel" in f.read(600):
                return True
    except OSError:
        return False
    return _is_frostbite_bulk(path)


def _fb_text(e, tag, d=""):
    c = e.find(tag) if e is not None else None
    return (c.text or "").strip() if c is not None and c.text is not None else d


def _fb_vec(e):
    v = e.find("Vec3") if e is not None else None
    v = v if v is not None else (e.find("Vec4") if e is not None else None)
    src = v if v is not None else e
    out = []
    for k in ("x", "y", "z", "w"):
        t = _fb_text(src, k, None)
        if t is None:
            break
        try:
            out.append(float(t.replace(",", ".")))
        except ValueError:
            out.append(0.0)
    return out


def _fb_matrix(e):
    """<Transform><LinearTransform> right / up / forward / trans -> 4x4 (columns = right, up, forward)."""
    lt = e.find("Transform/LinearTransform") if e is not None else None
    if lt is None:
        lt = e.find("LinearTransform") if e is not None else None
    if lt is None:
        return m4_ident()
    r, u, f, t = (((_fb_vec(lt.find(k)) or [0.0, 0.0, 0.0]) + [0.0] * 3)[:3] for k in ("right", "up", "forward", "trans"))
    return [[r[0], u[0], f[0], t[0]], [r[1], u[1], f[1], t[1]], [r[2], u[2], f[2], t[2]], [0.0, 0.0, 0.0, 1.0]]


def _fb_np():
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        print(yellow("   Installing numpy + Pillow (needed for Frostbite textures) ..."))
        subprocess.run([sys.executable, "-m", "pip", "install", "numpy", "pillow"])
    import numpy as np
    from PIL import Image
    return np, Image


def _fb_suffix(name):
    parts = re.split(r"[_\-\s]+", os.path.splitext(os.path.basename(name))[0])
    return parts[-1].upper() if len(parts) > 1 else ""


def _fb_role(param, tex):
    """'color' / 'normal' / 'ao' / None for a texture parameter."""
    p = (param or "").lower()
    s = _fb_suffix(tex)
    if any(w in p for w in FB_SKIP_WORDS) or "_detail" in tex.lower() or "array" in p:
        return None
    if "normal" in p or s in FB_NORMAL:
        return "normal"
    if s in FB_AO or "occlusion" in p or p.endswith("ao") or "aosl" in p:
        return "ao"
    if s in FB_COLOR or any(w in p for w in ("color", "albedo", "diffuse", "basecolor", "colour")):
        return "color"
    return None


def frostbite_texture(src, role, out_dir, ao=None, keep_alpha=None, flip_green=False, max_size=2048):
    """One Frostbite texture -> a SWBF2-ready .tga in out_dir (cached), or None.
       color:  _CS = colour + smoothness in alpha (alpha dropped, it is not transparency); _CA / _C keep the
               alpha (cut-outs). The AO map's red channel (_AOSL: R = AO, G = slice) is multiplied in, since
               SWBF2 has no AO map.
       normal: _NM / _NS keep only X in red and Y in green (blue is metal / smoothness); Z is rebuilt so SWBF2's
               normal-mapped shader gets a real tangent-space normal map."""
    np, Image = _fb_np()
    stem = _BAD_CHARS.sub("_", os.path.splitext(os.path.basename(src))[0])
    out = os.path.join(out_dir, stem + ("_ao" if ao else "") + ("" if max_size >= 2048 else "_%d" % max_size) + ".tga")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    os.makedirs(out_dir, exist_ok=True)
    im = Image.open(src)
    im.load()
    im = im.convert("RGBA")
    if max(im.size) > max_size:
        k = max_size / float(max(im.size))
        im = im.resize((max(4, int(im.width * k)), max(4, int(im.height * k))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255.0
    suf = _fb_suffix(src)
    if role == "normal":
        x = a[..., 0] * 2.0 - 1.0
        y = a[..., 1] * 2.0 - 1.0
        if flip_green:
            y = -y
        b = a[..., 2]
        packed = suf in ("NM", "NS", "NAM", "NMS") or float(b.mean()) < 0.75 or float(b.std()) > 0.2
        if packed:
            z = np.sqrt(np.clip(1.0 - x * x - y * y, 0.0, 1.0))
        else:
            z = b * 2.0 - 1.0
        rgb = np.stack([x * 0.5 + 0.5, y * 0.5 + 0.5, z * 0.5 + 0.5], -1)
        o = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,), np.float32)], -1)
    else:
        rgb = a[..., :3]
        if ao is not None:
            try:
                am = Image.open(ao)
                am.load()
                am = am.convert("RGBA").resize(im.size, Image.BILINEAR)
                occ = np.asarray(am).astype(np.float32)[..., 0:1] / 255.0
                rgb = rgb * (0.35 + 0.65 * occ)          # soften: SWBF2's own lighting darkens too
            except Exception:
                pass
        keep = keep_alpha if keep_alpha is not None else suf in ("CA", "A", "CT")
        alpha = a[..., 3:4] if keep else np.ones(rgb.shape[:2] + (1,), np.float32)
        o = np.concatenate([rgb, alpha], -1)
    Image.fromarray(np.clip(o * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(out)
    return out


def frostbite_materials(path):
    """Materials.xml -> {mesh name lower: [(section name, {param: texture}, {param: vec4})]} (also keyed by the
    mesh's short name)."""
    import xml.etree.ElementTree as ET
    out = {}
    if not os.path.exists(path):
        return out
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        txt = open(path, encoding="utf-8", errors="replace").read()
        root = ET.fromstring("<Materials>" + re.sub(r"^\s*<\?xml[^>]*>", "", txt) + "</Materials>")
    groups = [root] if root.tag == "Material" else list(root.iter("Materials")) or [root]
    for g in groups:
        for mesh in g.findall("Material"):
            mname = _fb_text(mesh, "Name")
            secs = []
            for sec in mesh.findall("Material"):
                tex, vec = {}, {}
                for prm in sec.findall("TextureParameters/Parameter"):
                    n, v = _fb_text(prm, "ParameterName"), _fb_text(prm, "Value")
                    if n and v:
                        tex[n] = v
                for prm in sec.findall("VectorParameters/Parameter"):
                    n = _fb_text(prm, "ParameterName")
                    if n:
                        vec[n] = _fb_vec(prm.find("Value"))
                secs.append((_fb_text(sec, "Name"), tex, vec))
            if mname:
                out.setdefault(mname.lower(), secs)
                out.setdefault(stem_name(mname).lower(), secs)
    return out


def _fb_read_ply(path):
    """ascii PLY (the plugin's terrain chunks): ([(x,y,z)], [(nx,ny,nz)], [[layer weights]], [(a,b,c)])."""
    P, N, L, F = [], [], [], []
    with open(path, encoding="ascii", errors="replace") as f:
        props, nv, nf = [], 0, 0
        cur = None
        for line in f:
            t = line.split()
            if not t:
                continue
            if t[0] == "element":
                cur = t[1]
                if cur == "vertex":
                    nv = int(t[2])
                elif cur == "face":
                    nf = int(t[2])
            elif t[0] == "property" and cur == "vertex":
                props.append(t[-1])
            elif t[0] == "end_header":
                break
        ix, iy, iz = props.index("x"), props.index("y"), props.index("z")
        inn = [props.index(k) if k in props else None for k in ("nx", "ny", "nz")]
        il = [i for i, p in enumerate(props) if p.startswith("layer")]
        for _ in range(nv):
            t = [float(v) for v in f.readline().split()]
            P.append((t[ix], t[iy], t[iz]))
            N.append(tuple(t[i] for i in inn) if None not in inn else None)
            L.append([t[i] for i in il])
        for _ in range(nf):
            t = f.readline().split()
            n = int(t[0])
            v = [int(x) for x in t[1:1 + n]]
            for k in range(1, n - 1):
                F.append((v[0], v[k], v[k + 1]))
    return P, N, L, F


FB_LAYER_TINTS = [(0.42, 0.38, 0.30), (0.33, 0.40, 0.24), (0.50, 0.47, 0.42), (0.36, 0.30, 0.24),
                  (0.58, 0.55, 0.48), (0.28, 0.34, 0.22), (0.45, 0.42, 0.36), (0.30, 0.28, 0.26)]


def _fb_terrain(sc, folder, log_notes):
    tdir = os.path.join(folder, "TerrainChunks")
    if not os.path.isdir(tdir):
        return 0
    by_lod = {}
    for f in os.listdir(tdir):
        m = re.match(r"chunk_(-?\d+)_(-?\d+)\.ply$", f, re.I)
        if m:
            by_lod.setdefault(int(m.group(1)), []).append(os.path.join(tdir, f))
    if not by_lod:
        return 0
    # the most detailed level of the terrain quadtree: the one with the most chunks
    lod = max(by_lod, key=lambda k: (len(by_lod[k]), -k))
    mat = sc.material("fb_terrain")
    tdir_out = os.path.join(folder, "_mshify_tga")
    os.makedirs(tdir_out, exist_ok=True)
    tpath = os.path.join(tdir_out, "fb_terrain.tga")
    if not os.path.exists(tpath):
        write_tga(tpath, 4, 4, bytes((118, 108, 88, 255)) * 16, False)
    mat.diffuse = tpath
    n = 0
    for p in sorted(by_lod[lod]):
        try:
            P, N, L, F = _fb_read_ply(p)
        except Exception as e:
            log_notes.append("terrain %s: %s" % (os.path.basename(p), e))
            continue
        if not F:
            continue
        sm = SceneMesh("terrain_" + stem_name(p).replace("chunk_", ""), ("fbterrain", p))
        for a, b, c in F:
            tri = []
            for v in (a, b, c):
                w = L[v]
                if w and sum(w) > 0:
                    s = sum(w)
                    col = tuple(sum(FB_LAYER_TINTS[i % 8][k] * w[i] for i in range(len(w))) / s for k in range(3)) + (1.0,)
                else:
                    col = None
                x, y, z = P[v]
                tri.append((P[v], N[v], (x / 8.0, z / 8.0), col))
            sm.add("fb_terrain", tuple(tri))
        sc.nodes.append((sm.name, m4_ident(), sm))
        n += 1
    log_notes.append("terrain: %d chunk(s) of quadtree level %d (levels exported: %s)" % (
        n, lod, ", ".join(str(k) for k in sorted(by_lod))))
    return n


def frostbite_lights(folder):
    """Lights\\*.xml -> MSHIFY source lights (Frostbite space, metres)."""
    import xml.etree.ElementTree as ET
    out = []
    ldir = os.path.join(folder, "Lights")
    if not os.path.isdir(ldir):
        return out
    for f in sorted(os.listdir(ldir)):
        if not f.lower().endswith(".xml"):
            continue
        try:
            root = ET.parse(os.path.join(ldir, f)).getroot()
        except Exception:
            continue
        kind_s = (root.tag + " " + f).lower()
        if "false" == _fb_text(root, "Enabled", "true").lower():
            continue
        M = _fb_matrix(root)
        col = _fb_vec(root.find("Color")) or [1.0, 1.0, 1.0]
        try:
            inten = float(_fb_text(root, "Intensity", "1") or 1)
        except ValueError:
            inten = 1.0
        try:
            rng = float(_fb_text(root, "AttenuationRadius", "10") or 10)
        except ValueError:
            rng = 10.0
        c = [max(0.0, min(1.0, v * min(inten, 4.0) / 4.0 if inten > 4 else v)) for v in col[:3]]
        fwd = (M[0][2], M[1][2], M[2][2])
        L = dict(name=os.path.splitext(f)[0], pos=(M[0][3], M[1][3], M[2][3]), color=c, range=rng, in_metres=True,
                 dir=fwd)
        if "spot" in kind_s:
            try:
                inner = math.radians(float(_fb_text(root, "InnerAngle", "30") or 30))
                outer = math.radians(float(_fb_text(root, "OuterAngle", "45") or 45))
            except ValueError:
                inner, outer = 0.5, 0.8
            L.update(kind="spot", cone=(inner, outer))
        elif "sun" in kind_s or "directional" in kind_s or "sky" in kind_s:
            L.update(kind="sun", dir=(-M[0][1], -M[1][1], -M[2][1]) if "sky" in kind_s else fwd)
        else:
            L["kind"] = "point"
        out.append(L)
    return out


def read_frostbite(path):
    """A level the Frosty LevelEditorPlugin exported -> Scene in Frostbite space (Y up, metres)."""
    import xml.etree.ElementTree as ET
    folder = os.path.dirname(os.path.abspath(path))
    root = ET.parse(path).getroot()
    sc = Scene(path)
    sc.to_blender = _Y_UP
    sc.unit = 1.0
    sc.uv_flip = False
    sc.game = "frostbite"
    game = _fb_text(root, "Game") or "frostbite"
    sc.stem = _clean_name(_fb_text(root, "Name") or stem_name(path), "level")
    mesh_dir = os.path.join(folder, "Meshes")
    tex_dir = os.path.join(folder, "Textures")
    mats = frostbite_materials(os.path.join(folder, "Materials.xml"))
    flip = os.environ.get("MSHIFY_FB_FLIP_GREEN", "0") == "1"
    mirror = os.environ.get("MSHIFY_FB_MIRROR", "0") == "1"
    fbx_files = {}
    if os.path.isdir(mesh_dir):
        for f in os.listdir(mesh_dir):
            if f.lower().endswith(".fbx"):
                fbx_files[re.sub(r"_mesh$", "", os.path.splitext(f)[0], flags=re.I).lower()] = os.path.join(mesh_dir, f)
    tex_files = {}
    if os.path.isdir(tex_dir):
        for r, _, fs in os.walk(tex_dir):
            for f in fs:
                if f.lower().endswith((".png", ".dds", ".tga")):
                    tex_files.setdefault(os.path.splitext(f)[0].lower(), os.path.join(r, f))
    tga_dir = os.path.join(folder, "_mshify_tga")
    notes = []
    sk = collections.Counter()

    # blueprint -> mesh short name, from the <Sections> the plugin writes next to an instance ("mesh:section")
    sec_mesh = {}
    for e in root.iter():
        bp = _fb_text(e, "Blueprint")
        if bp:
            for s in e.findall("Sections/Section"):
                n = _fb_text(s, "Name")
                if ":" in n:
                    sec_mesh.setdefault(bp.lower(), n.split(":", 1)[0])

    def fbx_for(bp):
        cands = [sec_mesh.get(bp.lower(), ""), stem_name(bp), re.sub(r"(_bp|_blueprint|_ob|_obj)$", "", stem_name(bp), flags=re.I)]
        for c in cands:
            if c and c.lower() in fbx_files:
                return fbx_files[c.lower()], c
        s = stem_name(bp).lower()
        for k, v in fbx_files.items():
            if k.startswith(s) or s.startswith(k):
                return v, k
        return None, None

    def textures_for(mesh_name, fbx_mat, index):
        secs = mats.get(mesh_name.lower()) or []
        pick = None
        fm = (fbx_mat or "").lower()
        for s in secs:
            sn = s[0].lower()
            if sn == fm or sn.split(":")[-1] == fm.split(":")[-1] or fm.endswith(sn.split(":")[-1]):
                pick = s
                break
        if pick is None and 0 <= index < len(secs):
            pick = secs[index]
        return pick

    mat_done = {}

    def make_material(mesh_name, fbx_mat, index):
        key = (mesh_name.lower(), (fbx_mat or "").lower())
        if key in mat_done:
            return mat_done[key]
        sec = textures_for(mesh_name, fbx_mat, index)
        mname = _clean_name("%s_%s" % (mesh_name, (sec[0] if sec else fbx_mat or "mat").split(":")[-1]), "material")
        m = sc.material(mname)
        mat_done[key] = mname
        if not sec:
            sk["materials without Materials.xml entry"] += 1
            return mname
        roles = {}
        for pname, tname in sec[1].items():
            role = _fb_role(pname, tname)
            src = tex_files.get(tname.lower()) or tex_files.get(stem_name(tname).lower())
            if role and src and role not in roles:
                roles[role] = (pname, src)
        try:
            if "color" in roles:
                pn = roles["color"][0].lower()
                keep = True if ("alpha" in pn or "opacity" in pn) else None
                m.diffuse = frostbite_texture(roles["color"][1], "color", tga_dir,
                                              ao=roles.get("ao", (None, None))[1], keep_alpha=keep)
            if "normal" in roles:
                m.normal = frostbite_texture(roles["normal"][1], "normal", tga_dir, flip_green=flip)
        except Exception as ex:
            notes.append("texture for %s: %s" % (mname, ex))
        if m.diffuse is None:
            sk["materials without a colour texture"] += 1
        return mname

    meshes = {}

    def mesh_nodes(bp):
        if bp.lower() in meshes:
            return meshes[bp.lower()]
        fbx, mesh_name = fbx_for(bp)
        res = []
        if fbx:
            try:
                fs = read_fbx(fbx)
            except Exception as ex:
                notes.append("%s: %s" % (os.path.basename(fbx), ex))
                fs = None
            if fs is not None:
                nodes = fs.nodes
                low = [n for n in nodes if re.search(r"lod0", n[0], re.I) or re.search(r"lod0", n[2].name or "", re.I)]
                if low:
                    nodes = low
                elif any(re.search(r"lod[1-9]", n[0], re.I) for n in nodes):
                    nodes = [n for n in nodes if not re.search(r"lod[1-9]", n[0], re.I)]
                nodes = [n for n in nodes if not re.search(r"(^|_)(collision|shadow|sv|occluder)(_|$)", n[0], re.I)]
                # FBX file space -> Frostbite space (Y up, metres)
                A = m3_mul(m3_inv(_Y_UP), fs.to_blender)
                A = [[v * fs.unit for v in row] for row in A]
                A4 = [A[0] + [0.0], A[1] + [0.0], A[2] + [0.0], [0.0, 0.0, 0.0, 1.0]]
                base = re.sub(r"_mesh$", "", stem_name(fbx), flags=re.I)
                for k, (name, W, sm) in enumerate(nodes):
                    slots = list(sm.parts)
                    nm = SceneMesh(base if len(nodes) == 1 else "%s_%d" % (base, k + 1), ("fb", fbx, sm.key))
                    for i, mat in enumerate(slots):
                        nm.parts[make_material(mesh_name, mat, i)] = sm.parts[mat]
                    res.append((m4_mul(A4, W), nm))
        else:
            sk["blueprints without a mesh file"] += 1
        meshes[bp.lower()] = res
        return res

    F = [[-1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]] if mirror else None

    def walk(container, parent, depth=0):
        for e in list(container):
            tag = e.tag
            if tag in ("StaticModelInstances", "Objects", "NestedSpatialPrefabInstances"):
                walk(e, parent, depth)
                continue
            bp = _fb_text(e, "Blueprint")
            if not bp:
                continue
            M = m4_mul(parent, _fb_matrix(e))
            if tag == "SpatialPrefabInstance":
                if depth < 16:
                    nest = e.find("NestedSpatialPrefabInstances")
                    if nest is not None:
                        walk(nest, M, depth + 1)
                sk["spatial prefabs"] += 1
                continue
            for W, sm in mesh_nodes(bp):
                G = m4_mul(M, W)
                if F:
                    G = m4_mul(m4_mul(F, G), F)
                sc.nodes.append((stem_name(bp), G, sm))

    layers = root.findall("WorldLayer") or [root]
    for L in layers:
        walk(L, m4_ident())
    nt = _fb_terrain(sc, folder, notes) if os.environ.get("MSHIFY_FB_TERRAIN", "1") == "1" else 0
    sc.fb_lights = frostbite_lights(folder)
    sc.notes.append("Frostbite (%s) %s: %d objects, %d mesh files, %d terrain chunks, %d lights%s" % (
        game, sc.stem, len(sc.nodes) - nt, len([k for k, v in meshes.items() if v]), nt, len(sc.fb_lights),
        ("; " + ", ".join("%d %s" % (v, k) for k, v in sk.items() if v)) if sk else ""))
    sc.notes += notes[:20]
    if not sc.nodes:
        raise ValueError("no meshes found - export the level again with Meshes (the Meshes folder next to the xml "
                         "has the <mesh>_mesh.fbx files)")
    return sc


# ---- Frosty "Bulk Level Export (XML + FBX)" plugin output -------------------------------------------------
# One XML per Frostbite asset:  <Asset name="levels/..." type="LevelData" guid="..."> then every EBX object as
# <TypeName id="..."> with its members; pointers are text "Type asset/name classguid" or "Internal Type id";
# static model groups are expanded into <ObjectReferenceObjectData synthetic="StaticModelGroup">.
# Placements are any object with a <Blueprint> and a <BlueprintTransform><LinearTransform>; the referenced
# blueprint's own XML is followed (prefabs, sub worlds, layers) down to the mesh. FBX: <mesh>.fbx (and a
# <blueprint>_mesh.fbx copy), textures next to them, mesh_textures.json lists each mesh's textures.
FB_LEVEL_TYPES = ("leveldata", "subworlddata", "layerdata", "worldpartdata", "spatialprefabblueprint", "prefabblueprint",
                  "detachedsubworlddata")


def _fb_asset_head(path):
    try:
        with open(path, "rb") as f:
            head = f.read(700).decode("utf-8", "replace")
    except OSError:
        return None
    m = re.search(r'<Asset\s+name="([^"]*)"\s+type="([^"]*)"', head)
    return (m.group(1), m.group(2)) if m else None


def _is_frostbite_bulk(path, level_only=True):
    if not path.lower().endswith(".xml"):
        return False
    h = _fb_asset_head(path)
    return bool(h) and (not level_only or h[1].lower() in FB_LEVEL_TYPES)


def _fb_ptr(text):
    """'Type asset/name classguid' -> (type, name); 'Internal Type id' / 'null' -> None."""
    t = (text or "").strip()
    if not t or t == "null" or t.startswith(("Internal ", "Unresolved ")):
        return None
    parts = t.split(" ")
    if len(parts) >= 2:
        if len(parts) > 2 and re.match(r"^[0-9a-fA-F\-]{32,36}$", parts[-1]):
            return parts[0], " ".join(parts[1:-1])
        return parts[0], " ".join(parts[1:])
    return None


def _fb_bulk_root(path):
    d = os.path.dirname(os.path.abspath(path))
    best = d
    for _ in range(12):
        if os.path.exists(os.path.join(d, "bulk_export_log.txt")) or os.path.exists(os.path.join(d, "mesh_textures.json")):
            return d
        p = os.path.dirname(d)
        if p == d:
            break
        d = p
    return best


def read_frostbite_bulk(path):
    import xml.etree.ElementTree as ET
    root_dir = _fb_bulk_root(path)
    sc = Scene(path)
    sc.to_blender = _Y_UP
    sc.unit = 1.0
    sc.uv_flip = False
    sc.game = "frostbite"
    head = _fb_asset_head(path) or (stem_name(path), "")
    sc.stem = _clean_name(stem_name(head[0]), "level")
    flip = os.environ.get("MSHIFY_FB_FLIP_GREEN", "0") == "1"
    mirror = os.environ.get("MSHIFY_FB_MIRROR", "0") == "1"
    notes, sk = [], collections.Counter()
    # index the export
    xml_by_name, fbx_by, tex_by = {}, {}, {}
    for dp, dns, fns in os.walk(root_dir):
        dns[:] = [x for x in dns if x.lower() not in ("_mshify_tga",)]
        for f in fns:
            p = os.path.join(dp, f)
            lf = f.lower()
            if lf.endswith(".xml"):
                h = _fb_asset_head(p)
                if h:
                    xml_by_name[h[0].lower()] = p
                    xml_by_name.setdefault(stem_name(h[0]).lower(), p)
            elif lf.endswith(".fbx"):
                s = os.path.splitext(lf)[0]
                rel = os.path.relpath(p, root_dir).replace("\\", "/").lower()[:-4]
                fbx_by.setdefault(rel, p)
                fbx_by.setdefault(s, p)
                fbx_by.setdefault(re.sub(r"_mesh$", "", s), p)
            elif lf.endswith((".png", ".dds", ".tga", ".hdr")):
                tex_by.setdefault(os.path.splitext(lf)[0], p)
    mesh_tex = {}
    mt = os.path.join(root_dir, "mesh_textures.json")
    if os.path.exists(mt):
        try:
            for k, v in json.load(open(mt, encoding="utf-8")).items():
                mesh_tex[stem_name(re.sub(r"_mesh$", "", k)).lower()] = [stem_name(x).lower() for x in v]
        except Exception as e:
            notes.append("mesh_textures.json: %s" % e)
    bp_mesh = {}
    lg = os.path.join(root_dir, "bulk_export_log.txt")
    if os.path.exists(lg):
        sect = None
        for line in open(lg, encoding="utf-8", errors="replace"):
            if line.startswith("=="):
                sect = line.strip()
                continue
            if sect and "primary mesh" in sect and "  ->  " in line:
                a, b = line.strip().split("  ->  ", 1)
                bp_mesh[a.strip().lower()] = b.strip()
    tga_dir = os.path.join(root_dir, "_mshify_tga")

    def fbx_for_mesh(mesh):
        m = mesh.lower()
        for k in (m, stem_name(m), stem_name(m) + "_mesh"):
            if k in fbx_by:
                return fbx_by[k]
        return None

    parsed = {}

    def asset(name):
        p = xml_by_name.get(name.lower()) or xml_by_name.get(stem_name(name).lower())
        if not p:
            return None
        if p not in parsed:
            try:
                parsed[p] = ET.parse(p).getroot()
            except Exception as e:
                notes.append("%s: %s" % (os.path.basename(p), e))
                parsed[p] = None
        return parsed[p]

    def mesh_of_blueprint(name):
        if name.lower() in bp_mesh:
            return bp_mesh[name.lower()]
        a = asset(name)
        if a is None:
            return None
        for e in a.iter():
            if e.tag in ("Mesh", "MeshAsset") and e.text:
                p = _fb_ptr(e.text)
                if p and "mesh" in p[0].lower():
                    return p[1]
        return None

    mat_cache = {}

    def materials_for(mesh_name, fbx_mats):
        """FBX material slot -> SWBF2 material, textures from mesh_textures.json grouped into sets by base name."""
        texs = mesh_tex.get(stem_name(mesh_name).lower(), [])
        sets = collections.OrderedDict()
        for t in texs:
            role = _fb_role("", t)
            if not role or t not in tex_by:
                continue
            base = re.sub(r"[_\-][A-Za-z]{1,5}$", "", t)
            sets.setdefault(base, {}).setdefault(role, tex_by[t])
        out = {}
        for i, fm in enumerate(fbx_mats):
            key = (mesh_name.lower(), fm.lower())
            if key in mat_cache:
                out[fm] = mat_cache[key]
                continue
            mname = _clean_name("%s_%s" % (stem_name(mesh_name), fm.split(":")[-1]), "material")
            m = sc.material(mname)
            pick = None
            if sets:
                toks = set(re.split(r"[_\-\s:]+", fm.lower())) - {"m", "mat", "material", "lambert", ""}
                best = -1
                for k, (base, s) in enumerate(sets.items()):
                    score = len(toks & set(re.split(r"[_\-\s]+", base))) * 10 - (abs(k - i) if len(sets) == len(fbx_mats) else 0)
                    if "color" in s:
                        score += 1
                    if score > best:
                        best, pick = score, s
            if pick:
                try:
                    if "color" in pick:
                        m.diffuse = frostbite_texture(pick["color"], "color", tga_dir, ao=pick.get("ao"))
                    if "normal" in pick:
                        m.normal = frostbite_texture(pick["normal"], "normal", tga_dir, flip_green=flip)
                except Exception as ex:
                    notes.append("texture for %s: %s" % (mname, ex))
            if m.diffuse is None:
                sk["materials without a colour texture"] += 1
            mat_cache[key] = mname
            out[fm] = mname
        return out

    mesh_cache = {}

    def mesh_nodes(mesh):
        if mesh.lower() in mesh_cache:
            return mesh_cache[mesh.lower()]
        res = []
        fbx = fbx_for_mesh(mesh)
        if not fbx:
            sk["meshes without an FBX"] += 1
        else:
            try:
                fs = read_fbx(fbx)
                nodes = fs.nodes
                low = [n for n in nodes if re.search(r"lod0", n[0] + " " + (n[2].name or ""), re.I)]
                if low:
                    nodes = low
                elif any(re.search(r"lod[1-9]", n[0], re.I) for n in nodes):
                    nodes = [n for n in nodes if not re.search(r"lod[1-9]", n[0], re.I)]
                A = m3_mul(m3_inv(_Y_UP), fs.to_blender)
                A = [[v * fs.unit for v in row] for row in A]
                A4 = [A[0] + [0.0], A[1] + [0.0], A[2] + [0.0], [0.0, 0.0, 0.0, 1.0]]
                base = re.sub(r"_mesh$", "", stem_name(fbx), flags=re.I)
                for k, (name, W, sm) in enumerate(nodes):
                    mm = materials_for(mesh, list(sm.parts))
                    nm = SceneMesh(base if len(nodes) == 1 else "%s_%d" % (base, k + 1), ("fbb", fbx, sm.key))
                    for mat, tris in sm.parts.items():
                        nm.parts.setdefault(mm.get(mat, mat), []).extend(tris)
                    res.append((m4_mul(A4, W), nm))
            except Exception as ex:
                notes.append("%s: %s" % (os.path.basename(fbx), ex))
        mesh_cache[mesh.lower()] = res
        return res

    Fm = [[-1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]] if mirror else None
    visiting = []

    def place(ptr, M, label):
        typ, name = ptr
        tl = typ.lower()
        if "mesh" in tl and "asset" in tl:
            mesh = name
        elif tl in ("objectblueprint",) or (asset(name) is not None and
                                              (_fb_asset_head(xml_by_name.get(name.lower(), "")) or ("", ""))[1].lower()
                                              == "objectblueprint"):
            mesh = mesh_of_blueprint(name)
            if not mesh:
                sk["object blueprints without a mesh"] += 1
                return
        else:
            walk_asset(name, M)
            return
        for W, sm in mesh_nodes(mesh):
            G = m4_mul(M, W)
            if Fm:
                G = m4_mul(m4_mul(Fm, G), Fm)
            sc.nodes.append((stem_name(label or name), G, sm))

    def walk_asset(name, M):
        if name.lower() in visiting or len(visiting) > 24:
            sk["recursive references skipped"] += 1
            return
        a = asset(name)
        if a is None:
            sk["blueprints not exported (raise Max reference depth)"] += 1
            return
        visiting.append(name.lower())
        for e in a.iter():
            b = e.find("Blueprint")
            if b is None or not b.text or e is a:
                continue
            ptr = _fb_ptr(b.text)
            if not ptr:
                continue
            en = e.find("Enabled")
            if en is not None and (en.text or "").strip().lower() == "false":
                sk["disabled objects"] += 1
                continue
            bt = e.find("BlueprintTransform")
            T = _fb_matrix(bt) if bt is not None else m4_ident()
            place(ptr, m4_mul(M, T), ptr[1])
        visiting.pop()

    walk_asset(head[0], m4_ident())
    sc.fb_lights = []
    sc.notes.append("Frostbite bulk export %s (%s): %d objects from %d meshes; %d asset XMLs indexed%s" % (
        sc.stem, head[1], len(sc.nodes), len([k for k, v in mesh_cache.items() if v]), len(parsed),
        ("; " + ", ".join("%d %s" % (v, k) for k, v in sk.items() if v)) if sk else ""))
    sc.notes += notes[:20]
    if not sc.nodes:
        raise ValueError("no meshes placed - export with 'Follow references' and 'Export referenced meshes as FBX' "
                         "ticked (the export folder: %s)" % root_dir)
    return sc


def _fb_level_xmls(folder):
    """Level XMLs under a folder: LevelEditorPlugin <FrostbiteLevel> files, and bulk-export LevelData /
    SubWorldData assets (prefab / layer XMLs only when there is no level)."""
    lv, other = [], []
    for dp, dns, fns in os.walk(folder):
        dns[:] = [d for d in dns if d.lower() not in ("meshes", "textures", "terrainchunks", "lights", "_mshify_tga")]
        for f in fns:
            p = os.path.join(dp, f)
            if not f.lower().endswith(".xml") or f.lower() == "materials.xml":
                continue
            h = _fb_asset_head(p)
            if h:
                t = h[1].lower()
                if t in ("leveldata", "subworlddata", "detachedsubworlddata"):
                    lv.append(p)
                elif t in FB_LEVEL_TYPES:
                    other.append(p)
            elif _is_frostbite_xml(p):
                lv.append(p)
    lvl = [p for p in lv if (_fb_asset_head(p) or ("", ""))[1].lower() == "leveldata"]
    return lvl or lv or other


# ---- Battlefront II (2017) via the SWBF2 Map Importer add-on's SWBF2Dump.exe ---------------------------------
# SWBF2Dump (Documents\Blender\swbf2_map_importer\bin) reads the game through a Frosty install's FrostySdk, without
# Frosty's window or viewport, and extracts a level into a cache:
#     <cache>\<level>\<level>.swbf2scene.json   models / meshes / materials / textures / layers / lights
#     instances file: per placement (model, layer, 3x4 matrix, Blender space)
#     .smodel meshes (game space, y up, v down), .smesh terrain (Blender space), textures as .dds / .png
# MSHIFY reads that scene the same way the add-on does, and builds the SWBF2 world.
SWBF2_ADDON_DIRS = [os.path.join(os.path.expanduser("~"), "Documents", "Blender", "swbf2_map_importer"),
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "swbf2_map_importer")]   # MSHIFY's copy
SWBF2_INSTANCE_DTYPE = [("model", "<i4"), ("layer", "<i4"), ("matrix", "<f4", (3, 4))]
SWBF2_BAKE_WORLD_TILE = 8.0        # metres per repeat of a colour baked from a world-projected shader (swbf2_bake)
SWBF2_TOKEN_ROLES = {
    "cs": ("color", "cs"), "ca": ("color", "ca"), "c": ("color", "c"), "d": ("color", "c"), "col": ("color", "c"),
    "color": ("color", "c"), "colour": ("color", "c"), "diffuse": ("color", "c"), "albedo": ("color", "c"),
    "bc": ("color", "c"), "basecolor": ("color", "c"),
    "nam": ("normal", "nam"), "nma": ("normal", "nma"), "nm": ("normal", "nm"), "nao": ("normal", "nao"),
    "noh": ("normal", "nao"), "ns": ("normal", "ns"), "n": ("normal", "n"), "nw": ("normal", "n"), "na": ("normal", "n"),
    "nre": ("normal", "n"), "nmm": ("normal", "n"), "normal": ("normal", "n"), "nrm": ("normal", "n")}
SWBF2_PARAM_ROLES = {
    "cs": ("color", "cs"), "coloursmoothness": ("color", "cs"), "colorsmoothness": ("color", "cs"), "ca": ("color", "ca"),
    "basecolor": ("color", "c"), "basecolour": ("color", "c"), "diffuse": ("color", "c"), "diffusemap": ("color", "c"),
    "color": ("color", "c"), "colour": ("color", "c"), "texture": ("color", "c"),
    "nam": ("normal", "nam"), "nma": ("normal", "nma"), "normalao": ("normal", "nao"), "ns": ("normal", "ns"),
    "normalsmoothness": ("normal", "ns"), "normal": ("normal", "n"), "normals": ("normal", "n"), "normalmap": ("normal", "n"),
    "nm": ("normal", "nm")}
SWBF2_SECONDARY = ("detail", "dirt", "breakup", "weather", "macro", "damage", "destruct", "scorch", "snow", "moss", "noise",
                   "grunge", "leak", "decal", "swatch", "overlay", "rain", "wet", "puddle")
SWBF2_PLACEHOLDER = ("t_base_01", "t_default", "t_defaultnormal", "a_generic", "a_vehiclesgeneric", "t_white", "t_black",
                     "t_tilingnoise", "t_blackbodyramp", "t_weather_", "t_rain_", "t_forest_rain", "t_snowflake",
                     "t_cloudshadows", "t_pilliowater", "t_fogatlas")
SWBF2_CUTOUT = ("alpha", "vegetation", "leaf", "leaves", "branch", "canopy", "foliage", "billboard", "vine", "grass",
                "fern", "bush", "flower", "decal", "transp", "hair", "fence", "cargo_net", "backdrop")
SWBF2_OPTIONAL_PARTS = ("_logic", "livingworld", "waypoints", "cinematic", "_ruins", "lobby")
SWBF2_MODE_STARTS = ("domination", "teamdeathmatch", "heroarena", "herobattle", "blast", "strike", "extraction",
                     "ewokhunt", "skirmish")
SWBF2_LIGHTING = ("cloudy", "sunny", "day", "dawn", "morning", "noon", "overcast", "sunset", "dusk", "evening", "night",
                  "rain", "storm")


def _is_swbf2scene(path):
    return path.lower().endswith(".swbf2scene.json")


def swbf2_addon_dir():
    cands = [os.environ.get("MSHIFY_SWBF2_ADDON", "")] + SWBF2_ADDON_DIRS
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        cands += sorted(glob.glob(os.path.join(appdata, "Blender Foundation", "Blender", "*", "extensions", "*",
                                               "swbf2_map_importer")), reverse=True)
        cands += sorted(glob.glob(os.path.join(appdata, "Blender Foundation", "Blender", "*", "scripts", "addons",
                                               "swbf2_map_importer")), reverse=True)
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "bin", "SWBF2Dump.exe")):
            return c
    return None


def swbf2_game_dir(year=2017):
    """The game folder: Frosty's editor_config.json, else the EA / Origin install folders.
    year 2017 = Battlefront II (starwarsbattlefrontii), 2015 = Battlefront (starwarsbattlefront)."""
    key, folder, exe = ("starwarsbattlefront", "STAR WARS Battlefront", "starwarsbattlefront.exe") if int(year) == 2015 else \
        ("starwarsbattlefrontii", "STAR WARS Battlefront II", "starwarsbattlefrontii.exe")
    try:
        cfg = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Frosty", "editor_config.json")
        with open(cfg, encoding="utf-8-sig") as f:
            d = json.load(f)["Games"][key]["GamePath"]
        if os.path.isfile(os.path.join(d, exe)):
            return d
    except (OSError, KeyError, ValueError):
        pass
    for root in (r"C:\Program Files\EA Games", r"C:\Program Files (x86)\Origin Games", r"C:\Program Files (x86)\EA Games"):
        c = os.path.join(root, folder)
        if os.path.isfile(os.path.join(c, exe)):
            return c
    return None


def swbf2_cache_dir(year=2017):
    """Where SWBF2Dump extracts to. Battlefront II shares the SWBF2 Map Importer add-on's default cache;
    Battlefront (2015) gets its own, so props with the same asset path in both games never mix."""
    if int(year) == 2015:
        return os.environ.get("MSHIFY_SWBF2015_CACHE") or os.path.join(os.path.expanduser("~"), "SWBF2015MapCache")
    return os.environ.get("MSHIFY_SWBF2_CACHE") or os.path.join(os.path.expanduser("~"), "SWBF2MapCache")


def _swbf2_norm_param(name):
    if name.startswith("#"):
        return ""
    name = name.lower().lstrip("_")
    for s in ("_texcoord0", "_texcoord1", "texcoord0", "texcoord1"):
        if name.endswith(s):
            name = name[:-len(s)]
    return name.rstrip("_")


def _swbf2_tokens(texname):
    t = [x for x in texname.rsplit("/", 1)[-1].lower().split("_") if x and not x.isdigit()]
    return t[1:] if t[:1] in (["t"], ["ta"]) else t


def swbf2_roles(textures):
    """[(param, texture name)] -> {role: (texture name, packing)}; the add-on's rules (materials.assign_roles)."""
    best = {}
    for param, name in sorted(textures):
        if name.rsplit("/", 1)[-1].lower().startswith(SWBF2_PLACEHOLDER):
            continue
        p = _swbf2_norm_param(param)
        if "mask" in p:
            continue
        tok = _swbf2_tokens(name)
        if p == "normalao" and tok[-1:] in (["n"], ["nw"]):
            role = ("normal", "nao")
        elif tok and tok[-1] in SWBF2_TOKEN_ROLES:
            role = SWBF2_TOKEN_ROLES[tok[-1]]
        elif p in SWBF2_PARAM_ROLES:
            role = SWBF2_PARAM_ROLES[p]
        elif "normal" in p:
            role = ("normal", "n")
        elif p.endswith(("basecolor", "basecolour", "diffuse")) or p.endswith("cs"):
            role = ("color", "cs" if p.endswith("cs") else "c")
        else:
            continue
        text = p + " " + name.rsplit("/", 1)[-1].lower()
        rank = sum(w in text for w in ("unique", "base", "brick", "main")) - 2 * sum(w in text for w in SWBF2_SECONDARY)
        rank += (10 if p else 0) + (2 if p in SWBF2_PARAM_ROLES else 0)
        if role[0] not in best or rank > best[role[0]][2]:
            best[role[0]] = (name, role[1], rank)
    return {r: (n, k) for r, (n, k, _) in best.items()}


def swbf2_hidden_shader(shader):
    s = (shader or "").lower()
    n = s.rsplit("/", 1)[-1]
    if s.startswith("fx/") or n == "ss_invisible" or "shadowmesh" in n or "_shadow_" in n:
        return True
    return any(w in n for w in ("cloud", "cottonball", "fog", "godray", "lightshaft"))


SWBF2_MODE_PREFERENCE = ("PlanetaryBattles", "Mode1", "Domination", "Blast", "HeroesVersusVillains", "SkirmishBlast")


def swbf2_pick_mode(names, inclusion, counts=None, game_mode=None):
    """The game mode whose layers are kept: the asked one, else the one whose mode-only layers place the most
    (art layers such as Kamino's "Content" are tied to the big modes, not to "Mode1")."""
    modes = collections.Counter()
    for i, inc in enumerate(inclusion or []):
        gm = (inc or {}).get("GameMode")
        if not gm:
            continue
        low = names[i].lower() if i < len(names) else ""
        if any(w in low for w in SWBF2_OPTIONAL_PARTS):
            continue
        n = (counts or {}).get(i, 1)
        for m in gm:
            modes[m] += n
    if game_mode:
        for m in modes:
            if m.lower() == game_mode.lower():
                return m
        return game_mode
    if not modes:
        return None
    best = max(modes.values())
    for m in SWBF2_MODE_PREFERENCE:
        if modes.get(m, -1) >= best * 0.9:
            return m
    return modes.most_common(1)[0][0]


def swbf2_optional_layers(names, inclusion=None, game_mode=None, counts=None):
    """Layer indices left out: other game modes' layers, logic / cinematic / lobby layers and all but one weather
    variant. counts: {layer: placements} - picks the mode and the weather that place the most."""
    exact = bool(inclusion) and len(inclusion) == len(names) and any("GameMode" in (c or {}) for c in inclusion)
    mode = swbf2_pick_mode(names, inclusion, counts, game_mode) if exact else None
    hidden = set()
    weather = collections.defaultdict(int)

    def wkey(part):
        if part in SWBF2_LIGHTING:
            return part
        for w in ("stormy", "rainy", "cloudy", "sunny", "foggy", "snowy"):
            if part.startswith(w):
                return w
        return None

    for i, name in enumerate(names):
        for part in name.lower().split("/"):
            k = wkey(part)
            if k:
                weather[k] += (counts or {}).get(i, 0)
    keep = max(weather, key=lambda k: (weather[k], k)) if weather else None
    for i, name in enumerate(names):
        if exact and mode:
            modes = (inclusion[i] or {}).get("GameMode")
            if modes is not None and mode not in modes:
                hidden.add(i)
        for part in name.lower().split("/"):
            if any(w in part for w in SWBF2_OPTIONAL_PARTS) or part.startswith(("outro", "intro")) or \
                    (not exact and part.startswith(SWBF2_MODE_STARTS)):
                hidden.add(i)
            elif wkey(part) and wkey(part) != keep:
                hidden.add(i)
    return hidden


def swbf2_layer_counts(scene, root, np):
    try:
        rec = np.fromfile(os.path.join(root, scene["instances"]["file"]), dtype=np.dtype(SWBF2_INSTANCE_DTYPE))
        return dict(collections.Counter(rec["layer"].tolist()))
    except Exception:
        return {}


def _swbf2_read_smodel(path, np):
    with open(path, "rb") as f:
        magic, version, nv, nt, ns, na, _lod = struct.unpack("<7I", f.read(28))
        if magic != 0x444D5753 or version not in (2, 3):
            raise ValueError("outdated mesh file (extract the level again): " + os.path.basename(path))
        sections = np.frombuffer(f.read(ns * 16), "<u4").reshape(-1, 4)
        attrs = {}
        for _ in range(na):
            name = f.read(f.read(1)[0]).decode("ascii")
            comp = struct.unpack("<I", f.read(4))[0]
            attrs[name] = np.frombuffer(f.read(nv * comp * 4), "<f4").reshape(nv, comp)
        idx = np.frombuffer(f.read(nt * 12), "<u4").astype(np.int64)
    return sections, attrs, idx


def _swbf2_read_smesh(path, np):
    with open(path, "rb") as f:
        magic, version, nv, nt, ns, flags, _lod = np.fromfile(f, "<u4", 7)
        if magic != 0x314D5753 or version not in (2, 3):
            raise ValueError("outdated terrain file (extract the level again): " + os.path.basename(path))
        nv, nt = int(nv), int(nt)
        sec = np.fromfile(f, "<u4", int(ns) * 4).reshape(-1, 4)[:, :3]
        P = np.fromfile(f, "<f4", nv * 3).reshape(-1, 3)
        N = np.fromfile(f, "<f4", nv * 3).reshape(-1, 3) if flags & 1 else None
        UV = np.fromfile(f, "<f4", nv * 2).reshape(-1, 2) if flags & 2 else None
        if flags & 4:
            np.fromfile(f, "<f4", nv * 2)
        if flags & 8:
            np.fromfile(f, "<f4", nv)
        I = np.fromfile(f, "<u4", nt * 3).astype(np.int64)
    return sec, P, N, UV, I


def frostbite_texture_ch(src, out_dir, role, packing, ao=None, shader="", flip_green=False, max_size=2048):
    """frostbite_texture for the add-on's packings; ao = (texture path, channel) baked into the colour."""
    np, Image = _fb_np()
    stem = _BAD_CHARS.sub("_", os.path.splitext(os.path.basename(src))[0])
    if role == "normal":
        return frostbite_texture(src, "normal", out_dir, flip_green=flip_green, max_size=max_size)
    out = os.path.join(out_dir, stem + ("_ao" if ao else "") + ("" if max_size >= 2048 else "_%d" % max_size) + ".tga")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    os.makedirs(out_dir, exist_ok=True)
    im = Image.open(src)
    im.load()
    im = im.convert("RGBA")
    if max(im.size) > max_size:
        k = float(max_size) / max(im.size)
        im = im.resize((max(4, int(im.width * k)), max(4, int(im.height * k))), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255.0
    rgb = a[..., :3]
    if ao:
        try:
            am = Image.open(ao[0])
            am.load()
            am = am.convert("RGBA").resize(im.size, Image.BILINEAR)
            occ = np.asarray(am).astype(np.float32)[..., ao[1]:ao[1] + 1] / 255.0
            rgb = rgb * (0.35 + 0.65 * occ)
        except Exception:
            pass
    text = (shader.rsplit("/", 1)[-1] + " " + stem).lower()
    keep = packing == "ca" or (packing == "c" and any(w in text for w in SWBF2_CUTOUT))
    alpha = a[..., 3:4] if keep else np.ones(rgb.shape[:2] + (1,), np.float32)
    Image.fromarray(np.clip(np.concatenate([rgb, alpha], -1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(out)
    return out


def read_swbf2scene(path):
    np, _Image = _fb_np()
    with open(path, encoding="utf-8") as f:
        scene = json.load(f)
    if scene.get("version", 1) < 2:
        raise ValueError("extracted by an old SWBF2Dump - extract the level again")
    root = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    sc = Scene(path)
    sc.to_blender = _Z_UP                   # everything is brought into Blender space (x, -z, y of the game)
    sc.unit = 1.0
    sc.uv_flip = True                        # the game's v runs down
    sc.game = "frostbite"
    sc.stem = _clean_name(scene.get("name") or stem_name(path).replace(".swbf2scene", ""), "level")
    flip = os.environ.get("MSHIFY_FB_FLIP_GREEN", "0") == "1"
    all_layers = os.environ.get("MSHIFY_FB_ALL_LAYERS", "0") == "1"
    want_terrain = os.environ.get("MSHIFY_FB_TERRAIN", "1") == "1"
    records = np.fromfile(os.path.join(root, scene["instances"]["file"]), dtype=np.dtype(SWBF2_INSTANCE_DTYPE))
    notes, sk = [], collections.Counter()
    # the add-on's mirror lists (props the game stores mirrored)
    addon = swbf2_addon_dir()
    if addon and os.path.isfile(os.path.join(addon, "mirror.py")):
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("swbf2_mirror", os.path.join(addon, "mirror.py"))
            mm = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mm)
            lists = mm.bundled_lists(scene.get("level"))
            if lists:
                names = [scene["meshes"][m["mesh"]]["name"] if m["mesh"] >= 0 else "" for m in scene["models"]]
                flipped, total = mm.apply_list(records, names, lists)
                notes.append("mirror lists: %d instances mirrored" % len(flipped))
        except Exception as e:
            notes.append("mirror list: %s" % e)
    layers = scene.get("layers") or []
    lcounts = dict(collections.Counter(records["layer"].tolist()))
    mode = os.environ.get("MSHIFY_FB_MODE", "") or None
    hidden = set() if all_layers else swbf2_optional_layers(layers, scene.get("layer_inclusion"), mode, lcounts)
    picked = swbf2_pick_mode(layers, scene.get("layer_inclusion"), lcounts, mode)
    if picked and not all_layers:
        notes.append("game mode %s: %d of %d layers kept" % (picked, len(layers) - len(hidden), len(layers)))
    texs = scene.get("textures") or []
    tga_dir = os.path.join(root, "_mshify_tga")
    bake_on = os.environ.get("MSHIFY_FB_BAKE", "1") == "1"
    bake_max = int(os.environ.get("MSHIFY_FB_BAKE_SIZE", "1024") or 1024)
    tex_max = int(os.environ.get("MSHIFY_FB_TEX_SIZE", "1024") or 1024)
    bake_dir = os.path.join(root, "_mshify_bake")
    uv_domain = {}
    sw2b = images = None
    if bake_on:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import swbf2_bake as sw2b
            if sw2b.translator(addon) is None:
                notes.append("material bake: the add-on's translate.py was not found - texture names are used")
                sw2b = None
            else:
                images = sw2b.Images(root, texs, bake_max)
        except Exception as e:
            notes.append("material bake unavailable: %s" % e)
            sw2b = None

    def tex_path(i):
        t = texs[i] if 0 <= i < len(texs) else {}
        p = os.path.join(root, t["file"]) if t.get("file") else None
        return p if p and os.path.isfile(p) else None

    mat_done = {}

    def material(mi):
        if mi in mat_done:
            return mat_done[mi]
        rec = scene["materials"][mi]
        if swbf2_hidden_shader(rec.get("shader")):
            mat_done[mi] = None
            return None
        named = [(p, (texs[t].get("name") or texs[t].get("file") or "")) for p, t in rec.get("textures", {}).items()
                 if 0 <= t < len(texs)]
        by_name = {(texs[t].get("name") or texs[t].get("file") or ""): t for p, t in rec.get("textures", {}).items()
                   if 0 <= t < len(texs)}
        roles = swbf2_roles(named)
        base = stem_name(rec.get("shader") or "mat")
        cn = roles.get("color")
        mname = _clean_name(stem_name(cn[0]) if cn else base, "material")
        m = sc.material("%s_%d" % (mname, mi))
        if sw2b is not None:
            try:
                tga, dom = sw2b.bake_material(addon, root, scene, rec, images, bake_dir, bake_max, mname)
                if tga:
                    m.diffuse = tga
                    uv_domain[mi] = dom
                    sk["materials baked from their shader"] += 1
                else:
                    sk["materials not baked (%s)" % dom] += 1
            except Exception as e:
                sk["materials not baked (error)"] += 1
                if len(notes) < 30:
                    notes.append("bake %s: %s: %s" % (mname, type(e).__name__, e))
        try:
            ao = None
            if "normal" in roles and uv_domain.get(mi, "TexCoord0") == "TexCoord0":
                npth = tex_path(by_name[roles["normal"][0]])
                pk = roles["normal"][1]
                if npth:
                    m.normal = frostbite_texture_ch(npth, tga_dir, "normal", pk, flip_green=flip, max_size=tex_max)
                    if pk in ("nao",):
                        ao = (npth, 2)
                    elif pk == "nma":
                        ao = (npth, 3)
            if cn and mi not in uv_domain:
                cp = tex_path(by_name[cn[0]])
                if cp:
                    m.diffuse = frostbite_texture_ch(cp, tga_dir, "color", cn[1], ao=ao, shader=rec.get("shader", ""),
                                                     max_size=tex_max)
        except Exception as e:
            notes.append("texture %s: %s" % (mname, e))
        if m.diffuse is None:
            sk["materials without a colour texture"] += 1
        mat_done[mi] = m.name
        return m.name

    meshes = {}

    def model_mesh(mi):
        if mi in meshes:
            return meshes[mi]
        model = scene["models"][mi]
        info = scene["meshes"][model["mesh"]] if model["mesh"] >= 0 else None
        sm = None
        if info and not info.get("terrain"):
            try:
                sections, attrs, idx = _swbf2_read_smodel(os.path.join(root, info["file"]), np)
                P = attrs["Pos"][:, :3]
                P = np.stack((P[:, 0], -P[:, 2], P[:, 1]), 1)
                N = attrs.get("Normal")
                N = np.stack((N[:, 0], -N[:, 2], N[:, 1]), 1) if N is not None and N.shape[1] >= 3 else None
                UV = attrs.get("TexCoord0")
                sm = SceneMesh(info["name"].rsplit("/", 1)[-1], ("swbf2", info["file"], tuple(model["materials"])))
                Pl, Nl = P.tolist(), N.tolist() if N is not None else None
                uv_sets = {}

                def uv_list(dom):
                    if dom not in uv_sets:
                        if dom == "Pos":
                            G = attrs["Pos"][:, :3]
                            T = np.stack((G[:, 0], G[:, 2]), 1) / SWBF2_BAKE_WORLD_TILE
                        else:
                            T = attrs.get(dom if dom in ("TexCoord0", "TexCoord1", "TexCoord2") else "TexCoord0")
                            if T is None:
                                T = UV
                        uv_sets[dom] = T[:, :2].tolist() if T is not None and T.shape[1] >= 2 else None
                    return uv_sets[dom]

                for slot, first, count, _src in sections.tolist():
                    mats = model["materials"]
                    mname = material(mats[slot]) if 0 <= slot < len(mats) else None
                    if mname is None:
                        sk["hidden surfaces (fx / shadow / cloud cards)"] += 1
                        continue
                    UVl = uv_list(uv_domain.get(mats[slot], "TexCoord0"))
                    for t in range(first, first + count):
                        a, b, c = idx[3 * t], idx[3 * t + 1], idx[3 * t + 2]
                        sm.add(mname, tuple((Pl[v], Nl[v] if Nl else None, UVl[v] if UVl else None, None) for v in (a, b, c)))
                if not sm.parts:
                    sm = None
            except Exception as e:
                notes.append("%s: %s" % (info.get("name"), e))
                sm = None
        meshes[mi] = sm
        return sm

    nterr = 0
    for r in records:
        mi, layer = int(r["model"]), int(r["layer"])
        if layer in hidden:
            sk["placements on optional layers (game modes, logic, cinematics)"] += 1
            continue
        model = scene["models"][mi]
        info = scene["meshes"][model["mesh"]] if model["mesh"] >= 0 else None
        if info and info.get("terrain"):
            if want_terrain:
                nterr += _swbf2_terrain(sc, scene, root, info, r, np, tex_path, tga_dir, notes)
            continue
        sm = model_mesh(mi)
        if sm is None:
            continue
        M = r["matrix"].tolist()
        sc.nodes.append((sm.name, [M[0], M[1], M[2], [0.0, 0.0, 0.0, 1.0]], sm))
    sc.fb_lights = swbf2_lights(scene, hidden)
    sc.notes.append("SWBF2Dump level %s: %d placements -> %d objects from %d meshes, %d terrain pieces, %d lights%s" % (
        sc.stem, len(records), len(sc.nodes) - nterr, len([v for v in meshes.values() if v]), nterr, len(sc.fb_lights),
        ("; " + ", ".join("%d %s" % (v, k) for k, v in sk.items() if v)) if sk else ""))
    sc.notes += notes[:20]
    if not sc.nodes:
        raise ValueError("nothing to place")
    return sc


def _swbf2_terrain(sc, scene, root, info, rec, np, tex_path, tga_dir, notes, cell=128.0):
    """The terrain (one big mesh) cut into cell x cell metre pieces, textured with its base ground layer."""
    try:
        sec, P, N, UV, I = _swbf2_read_smesh(os.path.join(root, info["file"]), np)
    except Exception as e:
        notes.append("terrain: %s" % e)
        return 0
    M = rec["matrix"].astype(np.float64)
    P = P @ M[:, :3].T + M[:, 3]
    if N is not None:
        N = N @ M[:, :3].T
    mat = sc.material("terrain_" + stem_name(info["name"]))
    ground = info.get("ground") or {}
    lays = ground.get("layers") or []
    if lays and tex_path(lays[0].get("color", -1)):
        try:
            mat.diffuse = frostbite_texture_ch(tex_path(lays[0]["color"]), tga_dir, "color", "cs")
        except Exception as e:
            notes.append("terrain texture: %s" % e)
    if mat.diffuse is None:
        t = os.path.join(tga_dir, "fb_terrain.tga")
        os.makedirs(tga_dir, exist_ok=True)
        if not os.path.exists(t):
            write_tga(t, 4, 4, bytes((118, 108, 88, 255)) * 16, False)
        mat.diffuse = t
    tris = I.reshape(-1, 3)
    cen = P[tris].mean(1)
    keys = np.floor(cen[:, :2] / cell).astype(np.int64)
    order = np.lexsort((keys[:, 1], keys[:, 0]))
    Pl = P.tolist()
    Nl = N.tolist() if N is not None else None
    n = 0
    cur, sm = None, None
    for t in order.tolist():
        k = (int(keys[t, 0]), int(keys[t, 1]))
        if k != cur:
            cur = k
            sm = SceneMesh("terrain_%d_%d" % (k[0] + 500, k[1] + 500), ("swbf2terrain", info["file"], k))
            sc.nodes.append((sm.name, m4_ident(), sm))
            n += 1
        sm.add(mat.name, tuple((Pl[v], Nl[v] if Nl else None, (Pl[v][0] / 4.0, Pl[v][1] / 4.0), None) for v in tris[t]))
    return n


def swbf2_lights(scene, hidden=()):
    out = []
    for i, r in enumerate(scene.get("lights") or []):
        if int(r.get("layer", 0)) in hidden:
            continue
        m = r["matrix"]
        col = [float(c) for c in r.get("color", (1, 1, 1))]
        pk = max(max(col), 1e-6)
        typ = r.get("type", "")
        L = dict(name="%s_%d" % (typ.replace("Pbr", "").replace("LightEntityData", "") or "Light", i),
                 pos=(m[3], m[7], m[11]), color=[max(0.0, c / pk) for c in col], range=float(r.get("radius") or 10.0),
                 in_metres=True, dir=(m[1], m[5], m[9]))
        if "Spot" in typ:
            o = min(max(float(r.get("outer") or 45.0), 1.0), 179.0)
            L.update(kind="spot", cone=(math.radians(min(float(r.get("inner") or o * 0.6), o)) / 2, math.radians(o) / 2))
        elif "Sun" in typ or "Directional" in typ or "Sky" in typ:
            L["kind"] = "sun"
        else:
            L["kind"] = "point"
        out.append(L)
    return out


def swbf2_dump_command(frosty, game, *args):
    addon = swbf2_addon_dir()
    if not addon:
        raise ValueError("SWBF2 Map Importer (with bin\\SWBF2Dump.exe) not found - set MSHIFY_SWBF2_ADDON")
    return [os.path.join(addon, "bin", "SWBF2Dump.exe"), "--frosty", frosty, "--game", game] + [str(a) for a in args]


def _swbf2_dump_needs_107():
    """True when the add-on's SWBF2Dump.exe is the Frosty 1.0.7 build (FrostySdk.FileSystemManager)."""
    addon = swbf2_addon_dir()
    try:
        return b"FileSystemManager" in open(os.path.join(addon, "bin", "SWBF2Dump.exe"), "rb").read()
    except (OSError, TypeError):
        return False


def swbf2_frosty_candidates():
    """[(Frosty folder, usable)]: usable when its FrostySdk is the version SWBF2Dump.exe was built for
    (1.0.7 = FileSystemManager, 1.0.6 = FileSystem). The installed Frosty Editor comes first."""
    want107 = _swbf2_dump_needs_107()
    roots = [os.environ.get("MSHIFY_FROSTY_DUMP", ""), os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                                                                    "FrostyEditor")]
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
                 "C:\\", os.path.join(os.path.expanduser("~"), "Documents"), os.path.join(os.path.expanduser("~"), "Desktop"),
                 r"C:\BF2_ModTools"):
        if base and os.path.isdir(base):
            roots += glob.glob(os.path.join(base, "Frosty*")) + glob.glob(os.path.join(base, "*", "Frosty*"))
    out, seen = [], set()
    for r in roots:
        sdk = os.path.join(r, "FrostySdk.dll") if r else ""
        if not sdk or not os.path.isfile(sdk) or os.path.normcase(r) in seen:
            continue
        seen.add(os.path.normcase(r))
        try:
            is107 = b"FileSystemManager\x00" in open(sdk, "rb").read()
        except OSError:
            continue
        out.append((r, is107 == want107, "1.0.7" if is107 else "1.0.6"))
    return out


def cmd_swbf2(a):
    """SWBF2 (2017) levels via SWBF2Dump: --list, --export N (from the list) or scene files -> SWBF2 worlds."""
    os.environ["MSHIFY_FB_FLIP_GREEN"] = "1" if a.flip_green else "0"
    os.environ["MSHIFY_FB_TERRAIN"] = "1" if a.terrain else "0"
    os.environ["MSHIFY_FB_ALL_LAYERS"] = "1" if a.all_layers else "0"
    os.environ["MSHIFY_FB_MODE"] = a.mode or ""
    os.environ["MSHIFY_FB_BAKE"] = "1" if a.bake else "0"
    os.environ["MSHIFY_FB_BAKE_SIZE"] = str(a.bake_size)
    os.environ["MSHIFY_FB_TEX_SIZE"] = str(a.tex_size)
    year = 2015 if str(a.year) == "2015" else 2017
    gname = "Battlefront (2015)" if year == 2015 else "Battlefront II (2017)"
    game = a.game or swbf2_game_dir(year)
    cache = a.cache or swbf2_cache_dir(year)
    fr = a.frosty
    if not fr:
        c = swbf2_frosty_candidates()
        good = [p for p, ok, _v in c if ok]
        fr = good[0] if good else ""
    listfile = os.path.join(os.environ.get("TEMP", "."), "mshify_swbf2_levels_%d.txt" % year)
    if a.status:
        addon = swbf2_addon_dir()
        print("   %s %-28s %s" % (green("✔") if addon else red("x"), "SWBF2 Map Importer", grey(addon or "not found")))
        for y, label in ((2017, "Battlefront II (2017)"), (2015, "Battlefront (2015)")):
            g = swbf2_game_dir(y)
            print("   %s %-28s %s" % (green("✔") if g else grey("-"), label, grey(g or "not found")))
        cands = swbf2_frosty_candidates()
        want = "1.0.7" if _swbf2_dump_needs_107() else "1.0.6"
        print("   %s %-28s %s" % (grey("i"), "SWBF2Dump.exe", grey("built for Frosty %s" % want)))
        for p, ok, v in cands:
            print("   %s %-28s %s" % (green("✔") if ok else yellow("!"), "Frosty %s%s" % (v, "" if ok else " (not used)"),
                                     grey(p)))
        if not any(ok for _, ok, _v in cands):
            print(yellow("   No Frosty %s folder found - set MSHIFY_FROSTY_DUMP to the Frosty folder SWBF2Dump should use." % want))
        print()
        scenes = []
        for y in (2017, 2015):
            scenes += sorted(glob.glob(os.path.join(swbf2_cache_dir(y), "*", "*.swbf2scene.json")), key=os.path.getmtime,
                             reverse=True)
        print()
        print(bold("   Levels already extracted") + grey("  (%s, %s)" % (swbf2_cache_dir(2017), swbf2_cache_dir(2015))))
        for i, sp in enumerate(scenes, 1):
            yr = "2015" if os.path.normcase(sp).startswith(os.path.normcase(swbf2_cache_dir(2015))) else "2017"
            print("   %s  %-40s %s" % (bold("S%d" % i), stem_name(sp).replace(".swbf2scene", ""), grey(yr)))
        if not scenes:
            print(grey("   none yet"))
        with open(os.path.join(os.environ.get("TEMP", "."), "mshify_swbf2_scenes.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(scenes))
        return 0
    if a.list:
        if not (fr and game):
            print(red("   Needs a matching Frosty folder and the %s folder (see the status above)." % gname))
            return 2
        print(cyan("   Asking SWBF2Dump for the %s levels (Frosty loads its cache - the first time for a game this "
                   "can take several minutes) ..." % gname))
        r = subprocess.run(swbf2_dump_command(fr, game, "list-levels"), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        levels = [l[6:].strip() for l in r.stdout.splitlines() if l.startswith("LEVEL ")]
        if r.returncode != 0 or not levels:
            print(red("   SWBF2Dump: %s" % ("\n".join((r.stderr or r.stdout).strip().splitlines()[-6:]) or "no levels")))
            return 2
        with open(listfile, "w", encoding="utf-8") as f:
            f.write("\n".join(levels))
        for i, l in enumerate(levels, 1):
            print("   %s  %s" % (bold("%3d" % i), l))
        return 0
    scenes = [s.strip().strip('"') for s in (a.scenes or "").split(";") if s.strip()]
    if a.pick_scene:
        try:
            listed = open(os.path.join(os.environ.get("TEMP", "."), "mshify_swbf2_scenes.txt"), encoding="utf-8").read().split("\n")
        except OSError:
            listed = []
        scenes += [listed[i - 1] for i in _parse_numbers(a.pick_scene.replace("S", "").replace("s", ""), len(listed))]
    if a.export:
        if not (fr and game):
            print(red("   Needs a matching Frosty folder and the game folder."))
            return 2
        try:
            levels = open(listfile, encoding="utf-8").read().split("\n")
        except OSError:
            levels = []
        for i in _parse_numbers(a.export, len(levels)):
            lv = levels[i - 1]
            print(cyan("   Extracting %s (%s) with SWBF2Dump into %s ..." % (lv, gname, cache)))
            args = ["export", "--level", lv, "--out", cache, "--lod", 0, "--maxtex", a.maxtex,
                    "--terrain-step", 4] + (["--include", a.include] if a.include else []) + \
                   (["--exclude", a.exclude] if a.exclude else [])
            if year == 2015:
                # the shader databases are Battlefront II's format; MSHIFY picks textures by name anyway
                args.append("--no-shaders")
            p = subprocess.Popen(swbf2_dump_command(fr, game, *args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", errors="replace")
            got, tail = None, []
            for line in p.stdout:
                line = line.rstrip()
                if line.startswith("PROGRESS "):
                    pr = line.split()
                    try:
                        progress(int(pr[2]), int(pr[3]), pr[1])
                    except (ValueError, IndexError):
                        pass
                elif line.startswith("SCENE "):
                    got = line[6:].strip()
                else:
                    tail.append(line)
            p.wait()
            print()
            if got and os.path.exists(got):
                scenes.append(got)
            else:
                print(red("   SWBF2Dump failed: %s" % "\n".join(tail[-6:])))
    if not scenes:
        print(red("   No level to convert."))
        return 2
    if not a.out:
        print(red("   No output folder."))
        return 2
    a.input, a.files, a.mode = scenes[0], "A", "level"
    a.textures = []
    log = Log()
    os.makedirs(a.out, exist_ok=True)
    for s in scenes:
        log(bold(cyan(" ▶ %s" % stem_name(s).replace(".swbf2scene", ""))))
        res = convert_scene_file(s, a.out, a, log)
        if res.get("failed") and not res.get("msh"):
            continue
        try:
            with open(s, encoding="utf-8") as f:
                sj = json.load(f)
            stem = _clean_name(sj.get("name") or stem_name(s).replace(".swbf2scene", ""), "level")
            src = json.load(open(os.path.join(a.out, stem, stem + "_source.json"), encoding="utf-8"))
            np_, _I = _fb_np()
            cnt = swbf2_layer_counts(sj, os.path.dirname(os.path.dirname(os.path.abspath(s))), np_)
            hid = set() if a.all_layers else swbf2_optional_layers(sj.get("layers") or [], sj.get("layer_inclusion"),
                                                                    a.mode or None, cnt)
            L = swbf2_lights(sj, hid)
            if L:
                write_source_lights(os.path.join(a.out, stem, "world1", stem + ".LGT"), L, src["C"], 1.0, log)
        except Exception as ex:
            log(grey("   lights: %s" % ex))
    log.save(os.path.join(a.out, "MSHIFY_log.txt"))
    return 0


def frostbite_find():
    """(games [(label, folder, found)], frosty folder or None, plugin installed, [level xml])."""
    pf = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")] + [r"C:\Program Files"]
    pf = [p for p in dict.fromkeys(pf) if p]
    games = []
    for label, folder, exe in FB_GAMES:
        found = None
        for root in pf + [r"D:\Program Files", r"C:\Program Files (x86)\Origin Games", r"C:\Program Files\EA Games"]:
            for c in (os.path.join(root, "EA Games", folder), os.path.join(root, folder)):
                if os.path.isfile(os.path.join(c, exe)) or os.path.isdir(os.path.join(c, "Data")):
                    found = c
                    break
            if found:
                break
        games.append((label, found or os.path.join(r"C:\Program Files\EA Games", folder), bool(found)))
    frosty = None
    for root in pf:
        for c in sorted(glob.glob(os.path.join(root, "Frosty*")), reverse=True) + [os.path.join(root, "FrostyEditor")]:
            if os.path.isfile(os.path.join(c, "FrostyEditor.exe")):
                frosty = c
                break
        if frosty:
            break
    for c in (os.environ.get("MSHIFY_FROSTY", ""),):
        if c and os.path.isfile(os.path.join(c, "FrostyEditor.exe")):
            frosty = c
    plugin = bool(frosty and glob.glob(os.path.join(frosty, "Plugins", "LevelEditorPlugin*.dll")))
    roots = [os.path.join(frosty, "Levels")] if frosty else []
    roots += [os.path.join(os.path.expanduser("~"), "Game Assets", "Battlefront EA", "Frosty"), os.path.join(os.path.expanduser("~"), "Documents", "Frosty")]
    xmls = []
    for r in roots:
        if os.path.isdir(r):
            xmls += _fb_level_xmls(r)
    return games, frosty, plugin, sorted(set(xmls), key=lambda p: os.path.getmtime(p), reverse=True)


def cmd_frostbite_scan(a):
    games, frosty, plugin, xmls = frostbite_find()
    extra = [x for x in (a.input or "").split(";") if x.strip()]
    for e in extra:
        e = e.strip().strip('"')
        if os.path.isfile(e) and _is_frostbite_xml(e):
            xmls.insert(0, e)
        elif os.path.isdir(e):
            xmls = _fb_level_xmls(e) + xmls
    xmls = list(dict.fromkeys(xmls))
    for label, folder, ok in games:
        print("   %s %-34s %s" % (green("✔") if ok else grey("-"), label, grey(folder if ok else "not found at " + folder)))
    print("   %s %-34s %s" % (green("✔") if frosty else red("x"), "Frosty Editor",
                             grey(frosty or "not found in Program Files (set MSHIFY_FROSTY)")))
    if frosty:
        print("   %s %-34s %s" % (green("✔") if plugin else yellow("!"), "LevelEditorPlugin",
                                 grey("installed" if plugin else "not in Frosty's Plugins folder - press I")))
    print()
    if not xmls:
        print(grey("   No exported levels yet."))
    else:
        print(bold("   Exported levels:"))
        for i, x in enumerate(xmls, 1):
            h = _fb_asset_head(x)
            if h:
                label, kind = h[0], "%s, Bulk Level Export" % h[1]
            else:
                label, kind = os.path.basename(os.path.dirname(x)) + "\\" + os.path.basename(x), "LevelEditorPlugin"
            print("   %s  %-46s %s" % (bold("%3d" % i), label, grey("%s  %s" % (kind, time.strftime(
                "%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(x)))))))
    with open(os.path.join(os.environ.get("TEMP", "."), "mshify_frostbite_list.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(xmls))
    return 0


def install_frosty_plugin(frosty, dll):
    dst = os.path.join(frosty, "Plugins", "LevelEditorPlugin.dll")
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        import shutil as _sh
        _sh.copy2(dll, dst)
        return True, dst
    except PermissionError:
        # Program Files: ask Windows for admin rights for the copy only
        cmd = "Copy-Item -LiteralPath '%s' -Destination '%s' -Force" % (dll.replace("'", "''"), dst.replace("'", "''"))
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile','-Command',\"%s\"" %
                            cmd.replace('"', '`"')])
        return os.path.exists(dst), dst
    except OSError as e:
        return False, str(e)


def cmd_frostbite(a):
    """Frosty LevelEditorPlugin exports (Battlefront 2015 / II 2017) -> SWBF2 worlds."""
    if a.install_plugin:
        _, frosty, _, _ = frostbite_find()
        here = os.path.dirname(os.path.abspath(__file__))
        # the copy patched for HarGabt's Frosty 1.0.7 fork first (its ToolbarItem / TextureExporter calls changed)
        dll = a.plugin or next(iter(glob.glob(os.path.join(here, "frostbite", "LevelEditorPlugin_HarGabt.dll")) +
                                    glob.glob(os.path.join(here, "frostbite", "LevelEditorPlugin*.dll")) +
                                    glob.glob(os.path.join(here, "LevelEditorPlugin*.dll"))), None)
        if not frosty or not dll:
            print(red("   %s not found" % ("Frosty Editor" if not frosty else "LevelEditorPlugin.dll next to MSHIFY")))
            return 2
        ok, dst = install_frosty_plugin(frosty, dll)
        print(("   " + green("✔") + " installed: %s" % dst) if ok else red("   could not copy the plugin: %s" % dst))
        return 0 if ok else 2
    os.environ["MSHIFY_FB_FLIP_GREEN"] = "1" if a.flip_green else "0"
    os.environ["MSHIFY_FB_MIRROR"] = "1" if a.mirror else "0"
    os.environ["MSHIFY_FB_TERRAIN"] = "1" if a.terrain else "0"
    srcs = []
    for s in a.levels.split(";"):
        s = s.strip().strip('"')
        if not s:
            continue
        if os.path.isdir(s):
            srcs += _fb_level_xmls(s)
        elif os.path.isfile(s):
            srcs.append(s)
    if a.pick:
        try:
            listed = open(os.path.join(os.environ.get("TEMP", "."), "mshify_frostbite_list.txt"), encoding="utf-8").read().split("\n")
        except OSError:
            listed = []
        for i in _parse_numbers(a.pick, len(listed)):
            srcs.append(listed[i - 1])
    if not srcs:
        print(red("   No exported level found (a LevelData .xml from Bulk Level Export, or a LevelEditorPlugin .xml)."))
        return 2
    a.input, a.files, a.mode = srcs[0], "A", "level"
    a.textures = []
    log = Log()
    os.makedirs(a.out, exist_ok=True)
    for x in srcs:
        log(bold(cyan(" ▶ %s" % os.path.basename(os.path.dirname(x)))))
        res = convert_scene_file(x, a.out, a, log)
        if res.get("failed") and not res.get("msh"):
            continue
        sc_l = frostbite_lights(os.path.dirname(os.path.abspath(x)))
        if not sc_l:
            continue
        try:
            stem = _clean_name(_fb_xml_name(x), "level")
            src = json.load(open(os.path.join(a.out, stem, stem + "_source.json"), encoding="utf-8"))
            if sc_l:
                write_source_lights(os.path.join(a.out, stem, "world1", stem + ".LGT"), sc_l, src["C"], 1.0, log)
        except Exception as ex:
            log(grey("   lights: %s" % ex))
    log.save(os.path.join(a.out, "MSHIFY_log.txt"))
    return 0


def _fb_xml_name(path):
    try:
        import xml.etree.ElementTree as ET
        for ev, e in ET.iterparse(path, events=("end",)):
            if e.tag == "Name":
                return (e.text or "").strip() or stem_name(path)
    except Exception:
        pass
    return stem_name(path)


def _parse_numbers(s, n):
    out = []
    for part in re.split(r"[,\s]+", s.strip()):
        if not part:
            continue
        if part.upper() == "A":
            return list(range(1, n + 1))
        m = re.match(r"^(\d+)-(\d+)$", part)
        if m:
            out += [i for i in range(int(m.group(1)), int(m.group(2)) + 1) if 1 <= i <= n]
        elif part.isdigit() and 1 <= int(part) <= n:
            out.append(int(part))
    return list(dict.fromkeys(out))


# where the TFU PC / Xbox 360 game files may live (newest location first)
TFU_PC_XBOX_ROOTS = [os.path.join(os.path.expanduser("~"), "Game Assets", "Force Unleashed PC_XBOX")]


def find_tfu360_exporter(hint=""):
    """The TFU360 Level Exporter; the newest version wins (v0.2+ also reads Force Unleashed II .lp.wad packs
    and loose DLC folders)."""
    cands = []
    if hint:
        cands.append(hint)
    here = os.path.dirname(os.path.abspath(__file__))

    def ver(p):
        m = re.search(r"v(\d+)[._](\d+)[._](\d+)", p)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)
    for root in [here, os.path.dirname(here)] + TFU_PC_XBOX_ROOTS:
        cands += sorted(glob.glob(os.path.join(root, "TFU360*", "TFU360 Level Exporter.exe")), key=ver, reverse=True)
        cands.append(os.path.join(root, "TFU360 Level Exporter.exe"))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def _x360_roots(src):
    """Folders to scan for level packs: the picked folder, its disc root (so ExternalPacks - where the Ultimate
    Sith Edition keeps Tatooine / Hoth / Jedi Temple - is included) and the other discs of the same game
    ("... (Disc 1).iso_rebuilt" -> "... (Disc 2).iso_rebuilt")."""
    roots = []

    def add(p):
        if p and os.path.isdir(p) and os.path.normcase(os.path.abspath(p)) not in [os.path.normcase(os.path.abspath(r))
                                                                                  for r in roots]:
            roots.append(p)
    disc = src
    if os.path.basename(os.path.normpath(src)).lower() in ("levelpacks", "externalpacks"):
        up = os.path.dirname(os.path.normpath(src))
        # only a disc folder (default.xex / ExternalPacks / "... (Disc N)") - not a game-assets folder that also
        # holds Models, Animations and Textures (scanning those takes minutes and finds no packs)
        try:
            kids = {k.lower() for k in os.listdir(up)}
        except OSError:
            kids = set()
        if "default.xex" in kids or "externalpacks" in kids or re.search(r"\(Disc \d+\)|iso", os.path.basename(up), re.I):
            disc = up
    add(disc if disc != src else src)
    name, parent = os.path.basename(os.path.normpath(disc)), os.path.dirname(os.path.normpath(disc))
    m = re.search(r"\(Disc (\d+)\)", name, re.I)
    if m and os.path.isdir(parent):
        for d in sorted(os.listdir(parent)):
            if d != name and re.sub(r"\(Disc \d+\)", "", d, flags=re.I) == re.sub(r"\(Disc \d+\)", "", name, flags=re.I):
                add(os.path.join(parent, d))
    return roots or [src]


def _x360_root_for(roots, level):
    want = {level.lower() + ".lp", level.lower() + ".lp.wad", level.lower() + "_x360.lp", level.lower() + "_x360.lp.wad"}
    for r in roots:
        for dp, dns, fns in os.walk(r):
            dns[:] = [d for d in dns if d.lower() not in ("fmv", "$systemupdate", "extracted")]
            if any(f.lower() in want for f in fns):
                return r
    return roots[0]


def cmd_x360(a):
    """TFU Xbox 360 .lp level packs -> SWBF2 worlds (the exporter decodes the packs, MSHIFY builds the world)."""
    exe = find_tfu360_exporter(a.exporter)
    src = a.game.strip('"')
    manifests = []
    if os.path.isfile(src) and src.lower().endswith(".json"):
        manifests = [src]
    elif os.path.isdir(src) and _is_tfu360_manifest(os.path.join(src, "manifest.json")):
        manifests = [os.path.join(src, "manifest.json")]
    else:
        if not exe:
            print(red("   TFU360 Level Exporter.exe not found - give --exporter"))
            return 2
        roots = _x360_roots(src)
        if a.list or not a.levels:
            seen, lines = set(), []
            for root in roots:
                r = subprocess.run([exe, "-game", root, "-list"], capture_output=True, text=True)
                for ln in (r.stdout or r.stderr or "").splitlines():
                    parts = ln.split()
                    if ln.startswith("  ") and parts:
                        if parts[0].lower() in seen:
                            continue
                        seen.add(parts[0].lower())
                        lines.append(ln)
            print("%d levels:" % len(lines))
            print("\n".join(lines))
            if len(roots) > 1:
                print("   (searched: %s)" % "; ".join(roots))
            return 0
        work = os.path.join(a.out, "_tfu360_data")
        os.makedirs(work, exist_ok=True)
        for lv in [x.strip() for x in a.levels.split(",") if x.strip()]:
            print(cyan("   Decoding %s with the TFU360 Level Exporter ..." % lv))
            # a blank Blender path: the exporter writes only the data files (meshes.bin kept)
            subprocess.run([exe, "-game", _x360_root_for(roots, lv), "-level", lv, "-out", work, "-blender", " ",
                            "-keep-data"])
            for d in sorted(os.listdir(work)):
                mp = os.path.join(work, d, "manifest.json")
                if d.lower().startswith(lv.lower()) and _is_tfu360_manifest(mp) and mp not in manifests:
                    manifests.append(mp)
        if not manifests:
            print(red("   The exporter made no level data - check the LevelPacks folder and the level name."))
            return 2
    a.input, a.files, a.mode = src, "A", "level"
    log = Log()
    os.makedirs(a.out, exist_ok=True)
    a.textures = []
    for mp in manifests:
        log(bold(cyan(" ▶ %s" % os.path.basename(os.path.dirname(mp)))))
        convert_scene_file(mp, a.out, a, log)
    log.save(os.path.join(a.out, "MSHIFY_log.txt"))
    return 0


# ---- LEGO Star Wars: The Skywalker Saga (PC): the LSWTSS Level Exporter reads GAME.DAT, Blender builds a .blend ----
# Step 1 (exporter --prepare): archives -> manifests + decoded meshes / textures (cached, several GB the first time).
# Step 2 (Blender + the exporter's build_blend.py): manifests -> <level>.blend with materials, sky and lights.
# Step 3 (MSHIFY): the .blend -> SWBF2 world (the material graphs are reduced to colour / normal / glow images and
# the lights go to the .LGT - see _BLEND_EXPORT).
LSWTSS_GAME_DIRS = ("LEGOStarWarsSkywalkerSaga", "LEGO Star Wars - The Skywalker Saga", "LEGO Star Wars The Skywalker Saga")


LSWTSS_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "MSHIFY_lswtss_log.txt")


def _lsw_log(msg, new=False):
    """Everything option S does goes to MSHIFY_lswtss_log.txt next to MSHIFY (for when something is not found)."""
    try:
        with open(LSWTSS_LOG, "w" if new else "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def _documents_dir():
    """The real Documents folder (it can be moved, e.g. to OneDrive or another drive)."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
            return buf.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def find_lswtss_exporter(hint=""):
    """(folder, exe, ArchiveReader.exe, build_blend.py) of the newest LSWTSS Level Exporter, or None."""
    here = os.path.dirname(os.path.abspath(__file__))
    docs = _documents_dir()

    def ver(p):
        m = re.search(r"v(\d+)[._](\d+)[._](\d+)", p)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)
    cands = [hint.strip('"')] if hint else []
    if not glob.glob(os.path.join(here, "LSWTSS Level Exporter*", "LSWTSS Level Exporter.exe")):
        zips = sorted(glob.glob(os.path.join(here, "LSWTSS_Level_Exporter*.zip")), key=ver, reverse=True)
        if zips:                                   # the copy that ships with MSHIFY: unpacked once, next to MSHIFY
            import zipfile
            print(grey("   Unpacking %s (once) ..." % os.path.basename(zips[0])))
            try:
                with zipfile.ZipFile(zips[0]) as z:
                    z.extractall(here)
            except Exception as e:
                print(yellow("   ! could not unpack it: %s" % e))
    for root in (here, os.path.dirname(here), os.path.join(docs, "Blender"), docs):
        cands += sorted(glob.glob(os.path.join(root, "LSWTSS Level Exporter*")), key=ver, reverse=True)
    for c in cands:
        if c and os.path.isfile(c):
            c = os.path.dirname(c)
        exe = os.path.join(c or "", "LSWTSS Level Exporter.exe")
        reader = os.path.join(c or "", "_internal", "ArchiveReader", "ArchiveReader.exe")
        build = os.path.join(c or "", "_internal", "build_blend.py")
        if c and os.path.isfile(exe) and os.path.isfile(reader) and os.path.isfile(build):
            return dict(folder=c, exe=exe, reader=reader, build=build, internal=os.path.join(c, "_internal"))
    return None


def _lswtss_settings():
    p = os.path.join(os.environ.get("APPDATA", ""), "LSWTSS Level Exporter", "settings.json")
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _steam_libraries():
    libs = []
    roots = [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    try:
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    for name in ("SteamPath", "InstallPath"):
                        try:
                            roots.append(winreg.QueryValueEx(k, name)[0])
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass
    for r in roots:
        libs.append(r)
        vdf = os.path.join(r, "steamapps", "libraryfolders.vdf")
        try:
            libs += re.findall(r'"path"\s+"([^"]+)"', open(vdf, encoding="utf-8", errors="ignore").read())
        except OSError:
            pass
    libs += ["%s:\\SteamLibrary" % d for d in "CDEFGHIJ"]
    out = []
    for l in libs:
        l = l.replace("\\\\", "\\")
        if l and os.path.normcase(l) not in [os.path.normcase(x) for x in out]:
            out.append(l)
    return out


def _is_lswtss_game(d):
    """The install folder: it holds GAME.DAT (or GAME1.DAT ... - any GAME*.DAT)."""
    try:
        return bool(d) and os.path.isdir(d) and any(
            f.upper().startswith("GAME") and f.upper().endswith(".DAT") for f in os.listdir(d))
    except OSError:
        return False


def _lswtss_game_up(d):
    """A folder the user gave (the install, or LEVELS / any folder inside it) -> the install folder, or None."""
    d = (d or "").strip().strip('"').rstrip("\\/")
    for _ in range(4):
        if not d:
            break
        if _is_lswtss_game(d):
            return d
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    return None


def find_lswtss_game(hint=""):
    if hint:
        g = _lswtss_game_up(hint)
        if g:
            return g
    cands = [_lswtss_settings().get("game", "")]
    for lib in _steam_libraries():
        cands += [os.path.join(lib, "steamapps", "common", n) for n in LSWTSS_GAME_DIRS]
    roots = [os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")]
    for drv in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        d = "%s:\\" % drv
        if not os.path.isdir(d):
            continue
        roots += [os.path.join(d, "Games", "LucasArts"), os.path.join(d, "Games"), os.path.join(d, "LucasArts"),
                  os.path.join(d, "Program Files (x86)"), os.path.join(d, "Program Files"), d,
                  os.path.join(d, "SteamLibrary", "steamapps", "common"),
                  os.path.join(d, "Epic Games"), os.path.join(d, "GOG Games")]
    for root in roots:
        if root:
            cands += [os.path.join(root, n) for n in LSWTSS_GAME_DIRS]
    for c in cands:
        g = _lswtss_game_up(c)
        if g:
            return g
    return None


def _lswtss_exports():
    """The exporter's output folder (its settings, else Documents\\LSWTSS Exports): the .blend files and the shared
    archive cache (_cache - the slow first indexing of GAME.DAT happens once for the exporter and MSHIFY)."""
    root = _lswtss_settings().get("output", "")
    if not root or not os.path.isdir(root):
        root = os.path.join(_documents_dir(), "LSWTSS Exports")
    return root


def _lswtss_prepare_cmd(ex, args):
    """The exporter's prepare step. MSHIFY runs its prepare_level.py through lswtss_prepare.py (your Python), which
    also reads LOOSE game files (installs that keep LEVELS\\... outside GAME*.DAT); else the exporter's own exe."""
    wrap = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lswtss_prepare.py")
    if os.path.isfile(wrap) and os.path.isfile(os.path.join(ex["internal"], "prepare_level.py")):
        _need_module("PIL", "pillow")
        return [sys.executable, wrap, "--internal", ex["internal"]] + args
    return [ex["exe"], "--prepare"] + args


def _lswtss_levels(ex, game, cache, work):
    """Every exportable level folder (levels/...), from the exporter (cached in the work folder)."""
    os.makedirs(work, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    lst = os.path.join(cache, "_mshify_levels.json")
    try:
        if os.path.getmtime(lst) >= os.path.getmtime(os.path.join(cache, "archive_index.json")):
            with open(lst, encoding="utf-8") as fh:
                cached = json.load(fh)
            if cached and os.path.exists(os.path.join(cache, "_mshify_loose_index.json")):
                return cached
    except Exception:
        pass
    print(grey("   Reading the level list (the first time indexes GAME.DAT - a few minutes) ..."))
    cmd = _lswtss_prepare_cmd(ex, ["--game", game, "--archive-reader", ex["reader"], "--level", "levels",
                                   "--list-levels", "--output", work, "--cache-dir", cache])
    _lsw_log("run: %s" % cmd)
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    _lsw_log("exit %s\nSTDOUT (end):\n%s\nSTDERR (end):\n%s" % (r.returncode, (r.stdout or "")[-3000:],
                                                                (r.stderr or "")[-6000:]))
    for ln in (r.stderr or "").splitlines():
        if ln.startswith("MSHIFY:"):
            print(grey("   " + ln[7:].strip()))
    levels = None
    for ln in reversed((r.stdout or "").splitlines()):
        ln = ln.strip()
        if ln.startswith("["):
            try:
                levels = json.loads(ln)
                break
            except ValueError:
                pass
    if not levels:
        raise ValueError("the exporter found no levels (code %s): %s" % (
            r.returncode, (r.stderr or r.stdout or "no output")[-700:]))
    try:
        with open(lst, "w", encoding="utf-8") as fh:
            json.dump(levels, fh)
    except Exception:
        pass
    return levels


def _lswtss_name(folder):
    parts = [p for p in folder.replace("\\", "/").split("/") if p and p.lower() not in ("levels", "planets", "story")]
    return _clean_name("_".join(parts[-2:]) if len(parts) > 1 else (parts[-1] if parts else "level"), "level")


def cmd_lswtss(a):
    _lsw_log("MSHIFY option S  python %s  args %s" % (sys.version.split()[0], vars(a)), new=bool(a.list))
    srch = (a.search or "").strip().strip('"')
    if srch and (":" in srch or "\\" in srch or "/" in srch and os.path.isdir(srch)):
        g = _lswtss_game_up(srch)               # a folder typed at the search question: it is the game folder
        if g:
            a.game = g
        print(grey("   (that is a folder, not part of a level name - showing every level)"))
        a.search = ""
    ex = find_lswtss_exporter(a.exporter)
    _lsw_log("exporter: %s" % ex)
    if not ex:
        print(red("   LSWTSS Level Exporter not found - put its folder next to MSHIFY (or in Documents\\Blender), "
                  "or give --exporter"))
        return 2
    game = find_lswtss_game(a.game)
    _lsw_log("game given %r -> found %r" % (a.game, game))
    if a.game and not game:
        try:
            g = a.game.strip().strip('"')
            _lsw_log("  exists %s, isdir %s, contents: %s" % (os.path.exists(g), os.path.isdir(g),
                                                               sorted(os.listdir(g))[:60] if os.path.isdir(g) else "-"))
        except Exception as e:
            _lsw_log("  could not look inside: %r" % e)
    if not game:
        print(grey("   (details: %s)" % LSWTSS_LOG))
        if a.game:
            print(red("   No GAME*.DAT in %s or the folders above it - pick the Skywalker Saga install folder "
                      "(the one with GAME.DAT, oo2core_8_win64.dll and LEVELS)" % a.game))
        else:
            print(red("   The Skywalker Saga install was not found automatically."))
        return 4
    print(grey("   Game: %s" % game))
    out = os.path.abspath(a.out) if a.out else ""
    exports = _lswtss_exports()
    cache = a.cache or os.path.join(exports, "_cache")
    work = exports
    _lsw_log("exports / cache: %s | %s" % (exports, cache))
    try:
        levels = _lswtss_levels(ex, game, cache, work)
    except Exception as e:
        _lsw_log("level list failed: %s" % e)
        print(red("   %s" % e))
        print(grey("   Details: %s" % LSWTSS_LOG))
        return 2
    _lsw_log("%d levels" % len(levels))
    q = (a.search or "").lower().strip()
    shown = [l for l in levels if not q or q in l.lower()]
    if a.list or not a.levels:
        print(grey("   Exporter: %s" % ex["folder"]))
        last = None
        for i, l in enumerate(levels, 1):
            if l not in shown:
                continue
            grp = "/".join(l.split("/")[1:3])
            if grp != last:
                print("   " + cyan(grp))
                last = grp
            print("     %s %s" % (bold("%4d" % i), l))
        print(grey("   %d of %d levels%s" % (len(shown), len(levels), (" matching '%s'" % q) if q else "")))
        return 0 if shown else 3
    try:
        chosen = _pick_files(levels, a.levels)
    except ValueError as e:
        print(red("   '%s' is not a level number from the list." % e))
        return 2
    if not out:
        print(red("   Give the output folder"))
        return 2
    blender = find_blender(a.blender or _lswtss_settings().get("blender", ""))
    if not blender:
        print(red("   Blender (4.2 or newer) not found - install it from blender.org or give --blender"))
        return 2
    read_blend.blender = blender
    os.makedirs(out, exist_ok=True)
    a.input, a.files, a.mode = game, "A", "level"
    a.textures = [t for t in (a.textures or "").split(";") if t] if isinstance(a.textures, str) else a.textures
    log = Log()
    log(grey("   Game %s" % game))
    log(grey("   .blend files and the archive cache: %s" % exports))
    for lv in chosen:
        name = _lswtss_name(lv)
        wdir = os.path.join(work, name + "_mshify")
        blend = os.path.join(wdir, name + ".blend")
        log(bold(cyan(" ▶ %s" % lv)) + grey("  -> %s" % name))
        if not os.path.exists(blend) or a.rebuild:
            os.makedirs(wdir, exist_ok=True)
            print(cyan("   Step 1 of 3: reading and decoding the game data (exporter) ..."))
            r = subprocess.run(_lswtss_prepare_cmd(ex, ["--game", game, "--archive-reader", ex["reader"], "--level", lv,
                                                        "--output", wdir, "--cache-dir", cache]))
            hm = os.path.join(wdir, "hierarchy_manifest.json")
            mm = os.path.join(wdir, "material_texture_manifest.json")
            if r.returncode or not os.path.exists(hm):
                log("   %s the exporter could not prepare %s (code %s)" % (red("x"), lv, r.returncode))
                continue
            print(cyan("   Step 2 of 3: building the .blend in Blender (big hubs take 10-30 minutes) ..."))
            r = subprocess.run([blender, "-b", "--factory-startup", "--python", ex["build"], "--", hm, mm, blend])
            if not os.path.exists(blend):
                log("   %s Blender could not build %s (code %s)" % (red("x"), name, r.returncode))
                continue
        else:
            log(grey("   using the .blend made before (%s) - --rebuild makes it again" % blend))
        print(cyan("   Step 3 of 3: .blend -> SWBF2 world ..."))
        try:
            convert_scene_file(blend, out, a, log)
        except Exception as e:
            log("   %s %s: %s: %s" % (red("x"), name, type(e).__name__, e))
    log.save(os.path.join(out, "MSHIFY_log.txt"))
    return 0


# ---- .blend files (LEGO, Republic Commando, TFU 2 ... levels imported into Blender) ---------------------------
def find_blender(hint=""):
    cands = [hint] if hint else []
    cands.append(os.environ.get("MSHIFY_BLENDER", ""))
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root:
            cands += sorted(glob.glob(os.path.join(root, "Blender Foundation", "*", "blender.exe")), reverse=True)
            cands += glob.glob(os.path.join(root, "Programs", "Blender Foundation", "*", "blender.exe"))
            cands.append(os.path.join(root, "Steam", "steamapps", "common", "Blender", "blender.exe"))
    import shutil as _sh
    cands.append(_sh.which("blender") or "")
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


_BLEND_EXPORT = r'''
import bpy, sys, json, math
out = sys.argv[sys.argv.index("--") + 1]


def _lswtss_scene():
    return any(m.get("lswtss_shader_graph") or m.get("lswtss_render_state") for m in bpy.data.materials) or \
        any(o.get("lswtss_record_guid") or o.get("lswtss_light_guid") for o in bpy.data.objects)


def _upstream_images(sock):
    """TexImage nodes feeding a socket (breadth first, through any nodes / groups' outer links)."""
    seen, found, todo = set(), [], [l.from_node for l in sock.links]
    while todo:
        n = todo.pop(0)
        if n is None or n.as_pointer() in seen:
            continue
        seen.add(n.as_pointer())
        if n.type == "TEX_IMAGE" and n.image is not None:
            found.append(n)
            continue
        for i in n.inputs:
            todo += [l.from_node for l in i.links]
    return found


def _flipped(tex):
    """The exporter samples at (u, 1 - v): a Math SUBTRACT from 1 on the way into the image's Vector."""
    v = tex.inputs.get("Vector")
    if v is None or not v.is_linked:
        return False
    seen, todo = set(), [v.links[0].from_node]
    while todo:
        n = todo.pop()
        if n.as_pointer() in seen:
            continue
        seen.add(n.as_pointer())
        if n.type == "MATH" and n.operation == "SUBTRACT" and not n.inputs[0].is_linked and abs(n.inputs[0].default_value - 1) < 1e-6:
            return True
        for i in n.inputs:
            todo += [l.from_node for l in i.links]
    return False


_COLOUR_HINT = ("diff", "albedo", "col", "tpage", "basecolor", "base_color", "_d")
_NOT_COLOUR = ("nrm", "nml", "normal", "mask", "rough", "metal", "_ao", "spec", "_n.", "_n_")


def _pick_colour(imgs):
    def score(t):
        n = (t.image.name or "").lower()
        s = 0
        if t.image.colorspace_settings.name.lower().startswith("srgb"):
            s += 2
        if any(h in n for h in _COLOUR_HINT):
            s += 2
        if any(h in n for h in _NOT_COLOUR):
            s -= 4
        return s
    return max(imgs, key=score) if imgs else None


def simplify_lswtss():
    """Bake the exporter's shader graphs down to what glTF (and SWBF2) can use: one colour image (+ alpha),
    a normal map and an emissive image straight into a Principled BSDF; UVs the graph flipped are flipped in the mesh."""
    flip, report = set(), {"materials": 0, "textured": 0, "flipped": 0}
    for m in bpy.data.materials:
        if not m.use_nodes or not m.node_tree:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        outn = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if outn is None:
            continue
        report["materials"] += 1
        src = bsdf.inputs["Base Color"] if bsdf else outn.inputs["Surface"]
        imgs = _upstream_images(src)
        if not imgs and bsdf is not None and bsdf.inputs["Emission Color"].is_linked:
            imgs = _upstream_images(bsdf.inputs["Emission Color"])
        if not imgs:
            imgs = [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image is not None and
                    not any(h in (n.image.name or "").lower() for h in _NOT_COLOUR)]
        col = _pick_colour(imgs)
        nrm = None
        if bsdf is not None and bsdf.inputs["Normal"].is_linked:
            ni = _upstream_images(bsdf.inputs["Normal"])
            nrm = ni[0] if ni else None
        emi = None
        if bsdf is not None and bsdf.inputs["Emission Color"].is_linked:
            ei = [t for t in _upstream_images(bsdf.inputs["Emission Color"]) if col is None or t.image != col.image]
            emi = ei[0] if ei else None
        alpha_used = bool(bsdf is not None and bsdf.inputs["Alpha"].is_linked) or m.surface_render_method == "BLENDED"
        flipped = any(_flipped(t) for t in (col, nrm, emi) if t is not None)
        base_val = tuple(bsdf.inputs["Base Color"].default_value) if bsdf is not None else (0.8, 0.8, 0.8, 1)
        if col is None and nrm is None and emi is None:
            continue
        ci, ni_, ei_ = (col.image if col else None), (nrm.image if nrm else None), (emi.image if emi else None)
        nt.nodes.clear()
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs["BSDF"], o.inputs["Surface"])
        b.inputs["Base Color"].default_value = base_val
        b.inputs["Roughness"].default_value = 0.6
        if ci is not None:
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = ci
            nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
            if alpha_used:
                nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
            report["textured"] += 1
        if ni_ is not None:
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = ni_
            try:
                ni_.colorspace_settings.name = "Non-Color"
            except Exception:
                pass
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        if ei_ is not None:
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = ei_
            nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0
        if flipped:
            flip.add(m.name)
    done = set()
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.data is None or ob.data.as_pointer() in done:
            continue
        me = ob.data
        slots = [(s.material.name if s.material else "") for s in ob.material_slots]
        idx = {i for i, n in enumerate(slots) if n in flip}
        if not idx or not me.uv_layers:
            continue
        done.add(me.as_pointer())
        report["flipped"] += 1
        for uvl in me.uv_layers:
            d = uvl.data
            for p in me.polygons:
                if p.material_index in idx:
                    for li in p.loop_indices:
                        u, v = d[li].uv
                        d[li].uv = (u, 1.0 - v)
    return report


def lswtss_lights():
    """The level's placed lights in glTF space (x, z, -y of Blender's), with what SWBF2 needs."""
    rows = []
    for ob in bpy.data.objects:
        if ob.type != "LIGHT" or ob.hide_render:
            continue
        L = ob.data
        M = ob.matrix_world
        p = M.translation
        d = (M.to_3x3() @ __import__("mathutils").Vector((0, 0, -1))).normalized()
        if L.type == "SUN":
            inten = L.energy / math.pi
        else:
            inten = L.energy / (4 * math.pi * math.pi)
        kind = {"SUN": "sun", "SPOT": "spot"}.get(L.type, "point")
        rng = float(getattr(L, "cutoff_distance", 0) or 0) or max(2.0, math.sqrt(max(inten, 0.01)) * 6)
        cone = getattr(L, "spot_size", 1.0)
        rows.append(dict(name=ob.name, kind=kind, pos=(p.x, p.z, -p.y), dir=(d.x, d.z, -d.y),
                         color=[max(0.0, c) * min(1.5, max(0.3, inten)) for c in L.color], intensity=inten, in_metres=True, range=rng,
                         cone=(cone * (1 - getattr(L, "spot_blend", 0.15)), cone)))
    return rows


info = {}
if _lswtss_scene():
    info = dict(game="lswtss", materials=simplify_lswtss(), lights=lswtss_lights())
for ob in list(bpy.data.objects):
    if ob.hide_render:                     # helpers the level importer hid (collision, portals, lighting)
        bpy.data.objects.remove(ob, do_unlink=True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_visible=False, export_apply=True,
                          export_materials="EXPORT", export_image_format="AUTO", export_extras=False,
                          export_cameras=False, export_lights=False, export_animations=False)
with open(out + ".info.json", "w") as fh:
    json.dump(info, fh)
'''


def read_blend(path):
    """A .blend: Blender (in the background) writes it as .glb next to a cache, then the glTF reader takes it."""
    cache = os.path.join(os.path.dirname(os.path.abspath(path)), "_mshify_glb")
    os.makedirs(cache, exist_ok=True)
    glb = os.path.join(cache, os.path.splitext(os.path.basename(path))[0] + ".glb")
    if not os.path.exists(glb) or os.path.getmtime(glb) < os.path.getmtime(path) or not os.path.exists(glb + ".info.json"):
        exe = find_blender(getattr(read_blend, "blender", ""))
        if not exe:
            raise ValueError("Blender not found - install Blender or set MSHIFY_BLENDER to blender.exe")
        script = os.path.join(cache, "_export_glb.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(_BLEND_EXPORT)
        r = subprocess.run([exe, "-b", "--factory-startup", path, "--python", script, "--", glb], capture_output=True,
                           text=True, errors="replace")
        if not os.path.exists(glb):
            raise ValueError("Blender could not export it: %s" % (r.stderr or r.stdout)[-400:])
    sc = read_gltf(glb)
    sc.stem = _clean_name(os.path.splitext(os.path.basename(path))[0], "scene")
    sc.game = "blend"
    try:
        with open(glb + ".info.json", encoding="utf-8") as fh:
            info = json.load(fh)
    except Exception:
        info = {}
    if info.get("game") == "lswtss":            # a .blend the LSWTSS Level Exporter made
        sc.game = "lswtss"
        sc.lswtss = info
        sc.post = _lswtss_post
        mi = info.get("materials") or {}
        sc.notes = list(getattr(sc, "notes", []) or []) + [
            "LEGO Skywalker Saga: %d of %d materials textured, %d meshes had their UVs flipped, %d lights" % (
                mi.get("textured", 0), mi.get("materials", 0), mi.get("flipped", 0), len(info.get("lights") or []))]
    return sc


def _lswtss_post(scene, out, dirs, C, opts, log):
    """After an LSWTSS .blend is converted: the level's placed lights -> the world's .LGT."""
    world = find_world(dirs["world1"]) if "world1" in dirs else find_world(getattr(opts, "world", "") or "")
    lights = (getattr(scene, "lswtss", None) or {}).get("lights") or []
    if not world:
        return
    src = os.path.join(out, scene.stem + "_source.json")
    try:                                       # the generic writer called it "blend"
        with open(src, encoding="utf-8") as fh:
            d = json.load(fh)
        d["game"] = "lswtss"
        with open(src, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=1)
    except Exception:
        pass
    if lights:
        lgt = [x for x in os.listdir(world["wld_dir"]) if x.lower() == world["name"].lower() + ".lgt"]
        write_source_lights(os.path.join(world["wld_dir"], lgt[0] if lgt else world["name"] + ".LGT"), lights, C, 1.0, log)
    else:
        log(grey("   the level has no placed lights"))



# ---- Force Unleashed II (Wii): world\<level>_wii.lvl + .sec actors + sets\<set>.bst geometry ------------------
# The format work is in the TFU2 Wii Blender add-on (io_import_tfu2_wii_world.py); MSHIFY loads its Blender-free
# readers (.lvl / .sec / .bst / .smf / .mtl / textures) and builds the world itself. numpy is needed.
def _is_tfu2_lvl(path):
    if not path.lower().endswith(".lvl"):
        return False
    try:
        with open(path, "rb") as f:
            return f.read(10).startswith(b"version =")
    except OSError:
        return False


def _tfu2_module():
    mod = getattr(_tfu2_module, "mod", None)
    if mod is not None:
        return mod
    try:
        import numpy  # noqa: F401
    except ImportError:
        print(yellow("   Installing numpy (needed for Force Unleashed II Wii) ..."))
        subprocess.run([sys.executable, "-m", "pip", "install", "numpy"])
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.path.join(here, n) for n in ("tfu2_wii_world.py", "io_import_tfu2_wii_world.py")]
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        cands += sorted(glob.glob(os.path.join(appdata, "Blender Foundation", "Blender", "*", "scripts", "addons",
                                               "io_import_tfu2_wii_world.py")), reverse=True)
    for c in cands:
        if os.path.isfile(c):
            spec = importlib.util.spec_from_file_location("tfu2_wii_world", c)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _tfu2_module.mod = mod
            return mod
    raise ValueError("tfu2_wii_world.py (the TFU2 Wii Blender add-on's reader) not found next to mshify.py")


def _tfu2_materials(w, d, limit):
    """The set's material table. Tries the add-on's search and a table that starts with an inline material."""
    best = w.parse_bst_materials(d, limit)
    for m in re.finditer(rb"\x00\x00\x00\x00\x1a\x00\x00\x00", d[:limit]):
        o = m.start() - 4
        if o < 0 or o % 4:
            continue
        n = struct.unpack_from("<I", d, o)[0]
        if not 1 <= n <= 4096 or n <= len(best):
            continue
        p, ents = o + 4, []
        try:
            while len(ents) < n:
                s, e = w._cstr(d, p)
                p = (e + 3) & ~3
                if s == "":
                    texs, p = w.parse_mtl(d, p)
                    t = texs[0] if texs else "inline_%d" % len(ents)
                    ents.append({"name": os.path.splitext(t.replace("/", "\\").split("\\")[-1])[0],
                                 "textures": texs, "flags": w.mtl_flags(d, p)})
                elif w._printable(s.encode("latin-1")):
                    ents.append({"name": s, "textures": None, "flags": None})
                else:
                    raise ValueError
        except (ValueError, struct.error):
            continue
        best = ents
    return best


def _tga_bytes(rgba):
    """RGBA uint8 (h, w, 4) top-down -> uncompressed 32-bit TGA bytes."""
    h, w_ = rgba.shape[:2]
    bgra = rgba[::-1][:, :, [2, 1, 0, 3]]
    return struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w_, h, 32, 8) + bgra.tobytes()


def read_tfu2_lvl(path, sky=False):
    w = _tfu2_module()
    import numpy as np
    root = w.guess_root(path)
    plan = w.plan_level(path, root)
    index = plan["index"]
    sc = Scene(path)
    sc.to_blender = _Y_UP
    sc.uv_flip = True                           # GX texture coordinates run top-down
    sc.stem = _clean_name(re.sub(r"_wii$", "", os.path.splitext(os.path.basename(path))[0], flags=re.I), "level")
    sc.game = "tfu2wii"
    tex_cache = {}

    def texture(ref):
        p = w.find_file(index, ref, w.TEX_EXTS)
        if not p:
            return None
        if p not in tex_cache:
            with open(p, "rb") as f:
                raw = f.read()
            rgba = None
            try:
                rgba = w.decode_engine_texture(raw)
            except Exception:
                rgba = None
            if rgba is not None:
                name = os.path.splitext(os.path.basename(p))[0] + ".tga"
                tex_cache[p] = ("embedded", name, _tga_bytes(np.ascontiguousarray(rgba)))
            else:
                tex_cache[p] = p
        return tex_cache[p]

    def material(name, inline, flags):
        short = (name or "material").replace("\\", "/").split("/")[-1]
        short = _clean_name(os.path.splitext(short)[0], "material")
        m = sc.materials.get(short)
        if m is not None:
            return short
        texs = inline
        if texs is None:
            texs, flags = [], 0
            mfile = w.find_file(index, name, w.MAT_EXTS)
            if mfile:
                try:
                    with open(mfile, "rb") as f:
                        md = f.read()
                    texs, end = w.parse_mtl(md)
                    flags = w.mtl_flags(md, end)
                except Exception:
                    texs = []
            if not texs:
                texs = [name if name.lower().endswith((".tga", ".tex")) else name + ".tga"]
        m = sc.material(short)
        for t in texs or []:
            if os.path.splitext(t.lower())[0].endswith(("_n", "_nrm", "_spec", "_s", "_r")) or \
                    "\\lightmap\\" in t.lower():
                continue
            m.diffuse = texture(t)
            if m.diffuse:
                break
        for t in texs or []:
            if os.path.splitext(t.lower())[0].endswith(("_n", "_nrm")):
                m.normal = texture(t)
                break
        flags = flags or 0
        m.double = bool(flags & 0x80)
        m.alpha = "blend" if flags & (0x1 | 0x40 | 0x80000) else "auto"
        return short

    def add_block(sm, data, ofs, nv, mname):
        pos, nrm, uv, tris, col = w.decode_block_full(data, ofs, nv)
        P = [tuple(float(c) for c in p) for p in pos]
        N = [tuple(float(c) for c in n) for n in nrm]
        U = [(float(t[0]), float(t[1])) for t in uv]
        for a, b, c in tris:
            sm.add(mname, ((P[a], N[a], U[a], None), (P[b], N[b], U[b], None), (P[c], N[c], U[c], None)))
        return len(tris)

    notes = []
    if sky:                                     # only the set's skybox models (for option 8's sky dome)
        if plan["bst"]:
            with open(plan["bst"], "rb") as f:
                info = w.parse_bst(f.read())
            for ref in info["skybox"]:
                mp = w.find_file(index, ref, w.MDL_EXTS)
                if not mp:
                    notes.append("skybox model not found: %s" % ref)
                    continue
                sm = SceneMesh(os.path.splitext(os.path.basename(mp))[0], ("tfu2", mp))
                try:
                    with open(mp, "rb") as f:
                        md = f.read()
                    mmats, segs = w.parse_smf(md)
                    for s_ in segs:
                        e = mmats[s_["mat"]] if s_["mat"] < len(mmats) else {"name": "mat", "textures": [], "flags": 0}
                        try:
                            add_block(sm, md, s_["ofs"], s_["nv"], material(e["name"], e["textures"], e.get("flags")))
                        except ValueError:
                            pass
                except Exception as ex:
                    notes.append("skybox %s: %s" % (ref, ex))
                if sm.parts:
                    sc.nodes.append((sm.name, m4_ident(), sm))
        sc.notes += notes
        return sc
    # ---- the set: static geometry in world space, one object per cell
    if plan["bst"]:
        with open(plan["bst"], "rb") as f:
            d = f.read()
        info = w.parse_bst(d)
        cells = info["cells"]
        recs = sorted([r for c in cells for r in c], key=lambda r: r["ofs"])
        cell_of = {id(r): ci for ci, c in enumerate(cells) for r in c}
        first = recs[0]["ofs"] if recs else len(d)
        mats = _tfu2_materials(w, d, first)
        parts = []
        for p in w.set_parts(plan["bst"]):
            with open(p, "rb") as f:
                parts.append(f.read())
        where, miss = w.assign_set_geometry(recs, parts)
        counts, slot = {}, {}
        for r in recs:
            wr = where.get(id(r))
            if wr is not None:
                k = counts.get(wr[0], 0)
                slot[id(r)] = (wr[0], k)
                counts[wr[0]] = k + 1
        pieces = w.breaker_pieces(d, [counts.get(i, 0) for i in range(len(parts))],
                                  recs[-1]["ofs"] + 110 if recs else 0)
        by_cell, n_static, n_broken = {}, 0, 0
        for r in recs:
            wr = where.get(id(r))
            if wr is None:
                continue
            if slot[id(r)] in pieces and r["flags"] & 0x1000:
                n_broken += 1                       # the broken state of breakables
                continue
            e = mats[r["mat"]] if r["mat"] < len(mats) else {"name": "mat_%d" % r["mat"], "textures": [],
                                                            "flags": 0}
            mname = material(e["name"], e["textures"], e.get("flags"))
            ci = cell_of[id(r)]
            sm = by_cell.get(ci)
            if sm is None:
                sm = by_cell[ci] = SceneMesh("%s_%02d" % (sc.stem, ci), ("tfu2set", plan["bst"], ci))
            try:
                if add_block(sm, parts[wr[0]], wr[1], r["nv"], mname):
                    n_static += 1
            except ValueError:
                pass
        for ci in sorted(by_cell):
            if by_cell[ci].parts:
                sc.nodes.append((by_cell[ci].name, m4_ident(), by_cell[ci]))
        notes.append("set %s: %d static pieces in %d cells (%d broken-state pieces and the sky left out)"
                     % (plan["set"], n_static, len(by_cell), n_broken))
    else:
        notes.append("set %s.bst not found under %s" % (plan["set"], root))
    # ---- placed models (props, platforms, physics objects)
    meshes, missing = {}, set()
    placed = 0
    for p in w.placed_models(plan["actors"], index, True):
        if not p["path"]:
            missing.add(p["ref"])
            continue
        sm = meshes.get(p["path"])
        if sm is None:
            sm = SceneMesh(os.path.splitext(os.path.basename(p["path"]))[0], ("tfu2", p["path"]))
            try:
                with open(p["path"], "rb") as f:
                    md = f.read()
                mmats, segs = w.parse_smf(md)
                for s in segs:
                    e = mmats[s["mat"]] if s["mat"] < len(mmats) else {"name": "mat", "textures": [], "flags": 0}
                    try:
                        add_block(sm, md, s["ofs"], s["nv"], material(e["name"], e["textures"], e.get("flags")))
                    except ValueError:
                        pass
            except Exception:
                sm = None
            meshes[p["path"]] = sm
        if sm is None or not sm.parts:
            continue
        yaw, pitch, roll = p["orient"]
        R = w._rot("y", yaw) @ w._rot("x", pitch) @ w._rot("z", roll) @ np.diag(p["scale"])
        world = [[float(R[r][0]), float(R[r][1]), float(R[r][2]), float(p["pos"][r])] for r in range(3)]
        world.append([0.0, 0.0, 0.0, 1.0])
        sc.nodes.append((p["name"], world, sm))
        placed += 1
    notes.append("%d placed models%s" % (placed, ", %d model files not found" % len(missing) if missing else ""))
    if plan["missing_sections"]:
        notes.append("section files not found: %s" % ", ".join(plan["missing_sections"][:8]))
    sc.notes += notes
    if not sc.nodes:
        raise ValueError("nothing to build - " + "; ".join(notes))
    return sc



# ---- readers from your Blender add-ons (their Blender-free parts), loaded from next to mshify.py or %APPDATA% ----
def _need_module(name, pip_name=None):
    try:
        __import__(name)
    except ImportError:
        print(yellow("   Installing %s ..." % (pip_name or name)))
        subprocess.run([sys.executable, "-m", "pip", "install", pip_name or name])


def _addon_module(key, filenames):
    cache = _addon_module.__dict__.setdefault("cache", {})
    if key in cache:
        return cache[key]
    _need_module("numpy")
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.path.join(here, n) for n in filenames]
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        for n in filenames:
            cands += sorted(glob.glob(os.path.join(appdata, "Blender Foundation", "Blender", "*", "scripts",
                                                   "addons", n)), reverse=True)
    for c in cands:
        if os.path.isfile(c):
            spec = importlib.util.spec_from_file_location(key, c)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            cache[key] = mod
            return mod
    raise ValueError("%s not found next to mshify.py" % filenames[0])


def _dds_ref(name, data):
    _need_module("PIL", "pillow")
    return ("embedded", name + ".dds", bytes(data))


def _np_corners(sm, mname, pos, nrm, uvs, tris, flip_v):
    P = [tuple(float(c) for c in p) for p in pos]
    N = [tuple(float(c) for c in n) for n in nrm] if nrm is not None else [None] * len(P)
    if uvs is not None:
        U = [(float(u), (1.0 - float(v)) if flip_v else float(v)) for u, v in uvs]
    else:
        U = [None] * len(P)
    for a, b, c in tris:
        a, b, c = int(a), int(b), int(c)
        sm.add(mname, ((P[a], N[a], U[a], None), (P[b], N[b], U[b], None), (P[c], N[c], U[c], None)))


# LEGO Star Wars: The Complete Saga (PC) .gsc - add-on import_lego_tcs_gsc.py
def _read_tcs_gsc(path):
    L = _addon_module("lego_tcs_gsc", ("lego_tcs_gsc.py", "import_lego_tcs_gsc.py"))
    g = L.TCSScene(path)
    sc = Scene(path)
    sc.to_blender = _Y_UP
    sc.uv_flip = False
    base = _clean_name(os.path.splitext(os.path.basename(path))[0], "level")
    sc.stem = base
    sc.game = "lego_tcs"

    def mat_name(mi):
        if mi is None:
            return "default"
        n = "%s_mat%03d" % (base, mi)
        if n not in sc.materials:
            m = sc.material(n)
            ti = g.materials[mi]["tex"]
            if 0 <= ti < len(g.textures) and g.textures[ti][:4] == b"DDS ":
                m.diffuse = _dds_ref("%s_tex%03d" % (base, ti), g.textures[ti])
                m.alpha = "mask" if L.texture_has_alpha(g.textures[ti]) else "opaque"
        return n
    meshes, fails = {}, 0
    for n, (mi, mtx, prel) in enumerate(g.draws):
        key = (prel, mi)
        if key not in meshes:
            sm = None
            try:
                m = g.build_mesh(g.primitive(prel), mi)
                m["tris"] = L.auto_winding(m["pos"], m.get("nrm"), m["tris"])
                if len(m["tris"]):
                    sm = SceneMesh("%s_prim%05x" % (base, prel), ("tcs", path, prel, mi))
                    _np_corners(sm, mat_name(mi), m["pos"], m.get("nrm"), m["uvs"][0] if m["uvs"] else None,
                                m["tris"], True)
            except Exception:
                fails += 1
            meshes[key] = sm
        sm = meshes[key]
        if sm is None:
            continue
        if mtx:
            world = [[mtx[c * 4 + r] for c in range(4)] for r in range(4)]   # row vectors -> columns
        else:
            world = m4_ident()
        sc.nodes.append((sm.name, world, sm))
    sc.notes.append("LEGO TCS: %d draws, %d textures%s" % (len(g.draws), len(g.textures),
                                                            ", %d failed" % fails if fails else ""))
    return sc


# LEGO Star Wars III: The Clone Wars (PC / NXG) .gsc - add-on import_lego_clonewars_gsc.py
def _read_cw_gsc(path):
    import numpy as np
    L = _addon_module("lego_cw_gsc", ("lego_cw_gsc.py", "import_lego_clonewars_gsc.py"))
    g = L.CWScene(path)
    sc = Scene(path)
    sc.to_blender = _Y_UP
    sc.uv_flip = False
    base = _clean_name(os.path.splitext(os.path.basename(path))[0], "level")
    sc.stem = base
    sc.game = "lego_cw"

    def mat_name(mi):
        if mi is None:
            return "default"
        n = "%s_mat%03d" % (base, mi)
        if n not in sc.materials:
            m = sc.material(n)
            ti = g.mat_tex[mi] if mi < len(g.mat_tex) else None
            if ti is not None and 0 <= ti < len(g.textures):
                m.diffuse = _dds_ref("%s_tex%03d" % (base, ti), g.textures[ti])
                m.alpha = "mask" if g.textures[ti][84:88] in (b"DXT3", b"DXT5") else "opaque"
        return n
    meshes = {}

    def mesh_for(li, mi):
        key = (li, mi)
        if key not in meshes:
            sm = None
            try:
                m = g.build_part(g.long_parts[li])
                m["tris"] = L.auto_winding(m["pos"], m.get("nrm"), m["tris"])
                if len(m["tris"]):
                    sm = SceneMesh("%s_part%03d" % (base, li), ("cw", path, li, mi))
                    _np_corners(sm, mat_name(mi), m["pos"], m.get("nrm"), m["uvs"][0] if m["uvs"] else None,
                                m["tris"], True)
            except Exception:
                sm = None
            meshes[key] = sm
        return meshes[key]
    drawn = set()
    if g.matrices is not None and g.draws:
        for n, (mi, xi, li) in enumerate(g.draws):
            if li is None or li >= len(g.long_parts):
                continue
            drawn.add(li)
            mt = g.matrices[xi] if xi is not None and xi < len(g.matrices) else None
            if mt is not None and abs(np.linalg.det(mt[:9].reshape(3, 3))) < 1e-8:
                continue                                    # collapsed (hidden) instance
            sm = mesh_for(li, mi)
            if sm is None:
                continue
            if mt is not None:
                r = [float(x) for x in mt]
                world = [[r[0], r[3], r[6], r[9]], [r[1], r[4], r[7], r[10]], [r[2], r[5], r[8], r[11]],
                         [0.0, 0.0, 0.0, 1.0]]
            else:
                world = m4_ident()
            sc.nodes.append(("%s_draw%04d" % (base, n), world, sm))
    for li in range(len(g.long_parts)):
        if li in drawn:
            continue
        sm = mesh_for(li, g.part_mat.get(li))
        if sm is not None:
            sc.nodes.append((sm.name, m4_ident(), sm))
    sc.notes.append("LEGO Clone Wars: %d objects, %d textures%s" % (
        len(sc.nodes), len(g.textures), " (mesh read stopped early: %s)" % g.mesh_error if g.mesh_error else ""))
    return sc


def read_gsc(path):
    with open(path, "rb") as f:
        head = f.read(16)
    if head[8:12] == b"02UN":
        return _read_cw_gsc(path)
    return _read_tcs_gsc(path)


# Star Wars Republic Commando .ctm maps - add-on io_import_rc_ctm.py (packages read natively)
RC_SCALE = 0.02                       # Unreal units -> metres (the add-on's default)


def read_ctm(path):
    import numpy as np
    R = _addon_module("rc_ctm", ("rc_ctm.py", "io_import_rc_ctm.py"))
    g = RC_SCALE
    pkg = R.UPackage(path)
    assets = R.GameAssets(R.find_game_asset_dirs(path, ""), pkg)
    assets.loaded[pkg.pkg_name.lower()] = pkg
    log = []
    resolver = R.MaterialResolver(assets, log)
    sc = Scene(path)
    sc.to_blender = _Z_UP                 # everything below is built in Blender space (Y mirrored, metres)
    sc.uv_flip = False
    sc.stem = _clean_name(os.path.splitext(os.path.basename(path))[0], "map")
    sc.game = "rc"
    tex_refs, mat_cache, sizes = {}, {}, {}

    def first_tex(expr):
        if not expr:
            return None
        if expr[0] == "tex":
            return expr
        for e in expr[1:]:
            if isinstance(e, tuple):
                t = first_tex(e)
                if t:
                    return t
        return None

    def texture(expr):
        t = first_tex(expr)
        if not t:
            return None
        texkey = t[1]
        if texkey[0] == "file":
            return None
        P, i = texkey
        k = (P.path, i)
        if k not in tex_refs:
            res = None
            try:
                tex = R.read_texture(P, i)
                fmt, w, h = tex["format"], tex["width"], tex["height"]
                name = _clean_name("%s_%s" % (P.pkg_name, P.exports[i]["name"]), "tex")
                if fmt in ("DXT1", "DXT3", "DXT5"):
                    lin = len(tex["data"])
                    head = b"DDS " + struct.pack("<7I", 124, 0x81007, h, w, lin, 0, 0) + b"\0" * 44
                    head += struct.pack("<2I4s5I", 32, 4, fmt.encode(), 0, 0, 0, 0, 0)
                    head += struct.pack("<5I", 0x1000, 0, 0, 0, 0)
                    res = _dds_ref(name, head + tex["data"])
                else:
                    pal = None
                    if fmt == "P8" and tex["palette"]:
                        PP, pi = assets.resolve(P, tex["palette"])
                        if PP is not None:
                            pal = R.read_palette(PP, pi)
                    px = np.asarray(R.decode_uncompressed(tex, pal), np.float32).reshape(h, w, 4)[::-1]
                    rgba = np.clip(px * 255.0 + 0.5, 0, 255).astype(np.uint8)
                    res = ("embedded", name + ".tga", _tga_bytes(np.ascontiguousarray(rgba)))
                sizes[k] = (w, h)
            except Exception as ex:
                log.append("texture %s: %s" % (P.exports[i]["name"], ex))
            tex_refs[k] = res
        return tex_refs[k]

    def material(P, ref, hint_flags=0):
        """-> (material name, texture size)"""
        if not ref:
            return "RC_Default", (256, 256)
        name = _clean_name(P.obj_name(ref), "material")
        key = (P.path, ref)
        if key in mat_cache:
            return mat_cache[key]
        PP, i = assets.resolve(P, ref)
        info = resolver.info_export(PP, i) if PP is not None else None
        m = sc.material(name)
        size = (256, 256)
        if info:
            m.diffuse = texture(info.get("color"))
            if info.get("normal"):
                m.normal = texture(info.get("normal"))
            t = first_tex(info.get("color"))
            if t and t[1][0] != "file":
                size = sizes.get((t[1][0].path, t[1][1])) or info.get("size") or size
            mode = info.get("blend")
            if mode is None:
                mode = "clip" if hint_flags & R.PF_Masked else "blend" if hint_flags & \
                    (R.PF_Translucent | R.PF_Modulated) else None
            m.alpha = {"clip": "mask", "blend": "blend", "add": "blend", "mod": "blend"}.get(mode, "auto")
            m.double = bool(info.get("two_sided")) or bool(hint_flags & R.PF_TwoSided)
        mat_cache[key] = (name, size)
        return mat_cache[key]

    def to_bl(v):
        return (v[0] * g, -v[1] * g, v[2] * g)

    # ---- BSP world geometry (the largest Model export)
    models = [i for i, e in enumerate(pkg.exports) if pkg.export_class(i) == "Model"]
    n_bsp = 0
    if models:
        mdl = R.read_model(pkg, max(models, key=lambda i: pkg.exports[i]["size"]))
        skip = R.PF_Portal | R.PF_Invisible | R.PF_FakeBackdrop
        flags_per_mat = collections.defaultdict(int)
        for s in mdl.surfs:
            flags_per_mat[s["mat"]] |= s["flags"]
        bsp = SceneMesh(sc.stem + "_BSP", ("rcbsp", path))
        for plane, nflags, vpool, si, nv in mdl.nodes:
            if nv < 3 or not (0 <= si < len(mdl.surfs)):
                continue
            s = mdl.surfs[si]
            if s["flags"] & skip:
                continue
            ids = []
            for k in range(nv):
                pi = mdl.verts[vpool + k][0]
                if not ids or ids[-1] != pi:
                    ids.append(pi)
            if len(ids) > 1 and ids[0] == ids[-1]:
                ids.pop()
            if len(set(ids)) < 3:
                continue
            ids.reverse()                       # mirrored Y -> flip winding
            mname, (tw, th) = material(pkg, s["mat"], flags_per_mat[s["mat"]])
            base, tu, tv = mdl.points[s["base"]], mdl.vectors[s["u"]], mdl.vectors[s["v"]]
            cs = []
            for pi in ids:
                Pp = mdl.points[pi]
                dx = (Pp[0] - base[0], Pp[1] - base[1], Pp[2] - base[2])
                u = (dx[0] * tu[0] + dx[1] * tu[1] + dx[2] * tu[2]) / max(tw, 1)
                v = (dx[0] * tv[0] + dx[1] * tv[1] + dx[2] * tv[2]) / max(th, 1)
                cs.append((to_bl(Pp), None, (u, -v), None))
            for k in range(1, len(cs) - 1):
                bsp.add(mname, (cs[0], cs[k], cs[k + 1]))
            n_bsp += 1
        if bsp.parts:
            sc.nodes.append((bsp.name, m4_ident(), bsp))
    # ---- static mesh actors
    meshes = {}

    def static_mesh(ref):
        PP, i = assets.resolve(pkg, ref)
        if PP is None:
            return None
        k = (PP.path, i)
        if k in meshes:
            return meshes[k]
        sm = None
        try:
            e = PP.exports[i]
            props, p = PP.object_props(i)
            raw = R.parse_static_mesh_binary(PP.data, p, e["offset"] + e["size"])
            if raw is not None:
                verts, nrms = raw["verts"], raw["normals"]
                tris = R.sm_triangles(raw)
                agree = 0 if nrms else 1
                for a, b, c, _ in (tris[:4000] if nrms else []):
                    A, B, C = verts[a], verts[b], verts[c]
                    u = (B[0] - A[0], B[1] - A[1], B[2] - A[2])
                    v = (C[0] - A[0], C[1] - A[1], C[2] - A[2])
                    cr = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                    nn = [nrms[a][q] + nrms[b][q] + nrms[c][q] for q in range(3)]
                    dp = cr[0] * nn[0] + cr[1] * nn[1] + cr[2] * nn[2]
                    agree += 1 if dp > 0 else (-1 if dp < 0 else 0)
                reverse = agree >= 0
                refs = R.sm_material_refs(PP, props)
                nsec = max(1, len(raw["sections"]))
                mnames = []
                for si in range(nsec):
                    r_ = refs[si] if si < len(refs) else 0
                    mnames.append(material(PP, r_)[0] if r_ else "%s_Section%d" % (e["name"], si))
                uv = raw["uvs"][0] if raw["uvs"] else None
                V = [to_bl(x) for x in verts]
                Nn = [(n[0], -n[1], n[2]) for n in nrms] if nrms else [None] * len(V)
                Uu = [(uv[2 * q], 1.0 - uv[2 * q + 1]) for q in range(len(V))] if uv else [None] * len(V)
                sm = SceneMesh(e["name"], ("rcsm", PP.path, i))
                seen = set()
                for a, b, c, si in tris:
                    if a == b or b == c or a == c:
                        continue
                    f = (a, c, b) if reverse else (a, b, c)
                    kk = tuple(sorted(f)) + (f[(f.index(min(f)) + 1) % 3],)
                    if kk in seen:
                        continue
                    seen.add(kk)
                    sm.add(mnames[min(si, nsec - 1)], tuple((V[q], Nn[q], Uu[q], None) for q in f))
                if not sm.parts:
                    sm = None
        except Exception as ex:
            log.append("static mesh %s: %s" % (PP.exports[i]["name"], ex))
            sm = None
        meshes[k] = sm
        return sm
    n_act = n_miss = 0
    for i, e in enumerate(pkg.exports):
        if not (e["flags"] & R.RF_HasStack) or e["size"] <= 0:
            continue
        props, _ = pkg.object_props(i)
        ref = R.ref_of(R.prop(props, "StaticMesh"))
        if not ref or R.prop(props, "bHidden"):
            continue
        sm = static_mesh(ref)
        if sm is None:
            n_miss += 1
            continue
        loc = R.prop(props, "Location", (0.0, 0.0, 0.0))
        rot = R.prop(props, "Rotation", (0, 0, 0))
        pp = R.prop(props, "PrePivot", (0.0, 0.0, 0.0))
        ds = R.prop(props, "DrawScale", 1.0)
        s = ds if isinstance(ds, float) else 1.0
        d3 = R.prop(props, "DrawScale3D", (1.0, 1.0, 1.0))
        s3 = d3 if isinstance(d3, tuple) and len(d3) == 3 and isinstance(d3[0], float) else (1.0, 1.0, 1.0)
        world = R.actor_matrix(loc, rot, (s * s3[0], s * s3[1], s * s3[2]), pp, g)
        sc.nodes.append((e["name"], world, sm))
        n_act += 1
    sc.notes.append("Republic Commando %s: %d BSP faces, %d static mesh actors%s; asset folders: %s" % (
        sc.stem, n_bsp, n_act, ", %d meshes not found / unreadable" % n_miss if n_miss else "",
        ", ".join(os.path.basename(d) for d in assets.dirs) if hasattr(assets, "dirs") else "?"))
    if not sc.nodes:
        raise ValueError("nothing readable in this map")
    return sc



# Star Wars Episode III: Revenge of the Sith (Xbox) res_*.pak levels - add-on rots_import (rots_pak.py)
ROTS_SCALE = 0.025                     # game units -> metres (the add-on's default)
ROTS_ALPHA = ("glass", "window", "win0", "chamwin", "cloud", "traffic", "lightning", "bldg", "dome", "smoke", "fire",
              "flame", "glow", "halo", "spark", "shock", "explo", "blastmark", "scorch", "decal", "font", "hud")


def _is_rots_pak(path):
    n = os.path.basename(path).lower()
    return n.endswith(".pak") and n.startswith("res_") and not re.search(r"_seg\d+\.pak$", n) and n != "res_null.pak"


def _rots_conv_matrix(m12, s, extra=1.0):
    sw = (0, 2, 1)
    A, t = [m12[0:3], m12[3:6], m12[6:9]], m12[9:12]
    rows = [[A[sw[j]][sw[i]] * extra for j in range(3)] + [t[sw[i]] * s] for i in range(3)]
    rows.append([0.0, 0.0, 0.0, 1.0])
    return rows


def read_rots_pak(path):
    P = _addon_module("rots_pak", ("rots_pak.py",))
    s = ROTS_SCALE
    lib = P.PakLibrary(path)
    pak = lib.primary
    stem = os.path.basename(path)[:-4]
    sc = Scene(path)
    sc.to_blender = _Z_UP                 # built in Blender space (Y / Z swapped, metres), like the add-on
    sc.uv_flip = False
    sc.stem = _clean_name(re.sub(r"^res_", "", stem, flags=re.I), "level")
    sc.game = "rots"
    tex_cache = {}

    def material(tex_name, lit):
        nm = _clean_name(tex_name or "untextured", "untextured")
        if nm not in sc.materials:
            m = sc.material(nm)
            if tex_name:
                if tex_name not in tex_cache:
                    rec = lib.find_texture(tex_name)
                    tex_cache[tex_name] = P.stx_to_dds(rec.data()) if rec else None
                res = tex_cache[tex_name]
                if res:
                    m.diffuse = _dds_ref(nm, res[0])
                    m.alpha = "mask" if res[3] == "DXT5" and any(k in tex_name.lower() for k in ROTS_ALPHA) \
                        else "opaque"
        return nm
    meshes = {}

    def mesh(key, name, payload, lit=False):
        if key in meshes:
            return meshes[key]
        sm = None
        try:
            bufs = P.parse_msh(payload)
            decls = P._find_vertex_buffers(payload)
            tex_names = P.parse_msh_textures(payload)
            sm = SceneMesh(name, ("rots", key))
            for vb, decl in zip(bufs, decls):
                if not vb.uvs:
                    continue                      # shadow / collision hulls carry no UVs
                tris = [t for _, ts in vb.groups for t in ts]
                if not tris:
                    continue
                mname = material(P.buffer_texture(payload, decl[0], tex_names), lit)
                V = [(v[0] * s, v[2] * s, v[1] * s) for v in vb.positions]
                N = [(n[0], n[2], n[1]) for n in vb.normals] if vb.normals else [None] * vb.count
                U = [(float(u[0]), float(u[1])) for u in vb.uvs]
                for a, b, c in tris:
                    if max(a, b, c) >= len(V):
                        continue
                    sm.add(mname, tuple((V[q], N[q], U[q], None) for q in (a, b, c)))
            if not sm.parts:
                sm = None
        except Exception:
            sm = None
        meshes[key] = sm
        return sm
    objects, statics = [], []
    for lv in pak.by_ext("slp"):
        o, st = P.parse_level(lv.data())
        objects += o
        statics += st
    n_geo = n_prop = n_miss = 0
    for fp in lib.search:                             # the level's own _segNN geometry
        pk = lib._open(fp)
        if not pk or not pk.is_segment or not pk.geometry:
            continue
        if not os.path.basename(fp).lower().startswith(stem.lower() + "_seg"):
            continue
        nm = os.path.basename(fp)[:-4]
        sm = mesh("geom:" + fp.lower(), _clean_name(nm, "geometry"), pk.geometry, True)
        if sm:
            sc.nodes.append((nm, m4_ident(), sm))
            n_geo += 1

    def place(mpath, name, M):
        nonlocal n_prop, n_miss
        rec = lib.find(mpath) if mpath else None
        sm = mesh(rec.path.lower(), _clean_name(rec.name, "prop"), rec.data()) if rec else None
        if sm is None:
            n_miss += 1
            return
        sc.nodes.append((name, M, sm))
        n_prop += 1
    for st in statics:
        place(st.mesh_path, os.path.basename(st.mesh_path or "static")[:-4],
              _rots_conv_matrix(st.matrix, s, st.scale))
    for ob in objects:
        if ob.mesh_path and "\\chars\\" not in (ob.mesh_path or "").lower():
            place(ob.mesh_path, ob.name, _rots_conv_matrix(ob.matrix, s))
    sc.notes.append("Revenge of the Sith %s: %d geometry segments, %d props%s" % (
        stem, n_geo, n_prop, ", %d meshes not found" % n_miss if n_miss else ""))
    if not sc.nodes:
        raise ValueError("nothing readable in this pak")
    return sc


def _rots_lights(path):
    P = _addon_module("rots_pak", ("rots_pak.py",))
    lib = P.PakLibrary(path)
    out = []
    for lv in lib.primary.by_ext("slp"):
        objects, _ = P.parse_level(lv.data())
        for ob in objects:
            if ob.cls != "ILight":
                continue
            ls = P.light_settings(ob)
            M = _rots_conv_matrix(ob.matrix, ROTS_SCALE)
            col = [max(0.0, c) * max(0.2, min(2.0, ls["intensity"])) for c in ls["color"]]
            out.append(dict(name=ob.name or "Light", kind="sun" if "direct" in str(ls["type"]).lower() else "point",
                            pos=(M[0][3], M[1][3], M[2][3]), dir=(-M[0][2], -M[1][2], -M[2][2]), color=col,
                            range=(ls["range"] or 400.0) * ROTS_SCALE, in_metres=True))
    return out


# ==========================================================================
# Star Wars Jedi Knight II: Jedi Outcast / Jedi Academy - .bsp maps in .pk3 / .zip / .rar / .7z (jk_bsp.py)
# ==========================================================================
JK_SCALE = 0.028                     # game units -> metres (a player is ~64 units tall)
JK_OVERBRIGHT = 1.0                  # lightmap brightness (the games default to r_mapOverBrightBits 0)
JK_SUBDIV = 96.0                     # lightmapped triangles longer than this (game units) are split where the
JK_SUBDIV_MAX_TRIS = 450000          # lighting changes, so the vertex colours keep the shadows
JK_CHUNK = 1024.0                    # world geometry is cut into chunks this size (culling, collision)
JK_ARCHIVES = (".pk3", ".zip", ".rar", ".7z")
JK_PROP_CLASSES = ("misc_model_static", "misc_model_breakable", "misc_model", "misc_model_ghoul", "misc_model_gun_rack",
                   "misc_model_ammo_rack", "misc_model_shield_power_converter", "misc_model_ammo_power_converter",
                   "misc_model_health_power_converter", "misc_model_cargo_small", "misc_model_welder",
                   "misc_model_jabba_cam", "misc_model_beacon", "misc_ammo_floor_unit", "misc_shield_floor_unit",
                   "misc_turret", "misc_turretG2", "misc_ion_cannon", "misc_maglock", "misc_bsp")
_JK_VFS = {}


def _jk_split(path):
    """'archive::maps/x.bsp' -> (archive, 'maps/x.bsp'); a plain path -> (path, None)."""
    if "::" in path:
        a, b = path.split("::", 1)
        return a, b
    return path, None


def _scene_path_exists(p):
    return bool(p) and os.path.exists(_jk_split(p)[0])


def _scene_file_size(p):
    try:
        return os.path.getsize(_jk_split(p)[0])
    except OSError:
        return 0


def _jk_module():
    return _addon_module("jk_bsp", ("jk_bsp.py",))


def _jk_base_hits(J, src, bsp):
    n = 0
    for name, sf, cf in bsp.shaders[:120]:
        k = J._norm(name)
        if any(k + e in src.files for e in (".tga", ".jpg", ".png")):
            n += 1
    return n


def jk_vfs(container, bsp_key=None, log=None):
    """(vfs, bsp key list) for a map archive / bsp / folder, with the installed games' base pk3s under it."""
    J = _jk_module()
    key = (os.path.abspath(container).lower(), bsp_key)
    if key in _JK_VFS:
        return _JK_VFS[key]
    own = J.VFS()
    own.mount(container)
    maps = own.list("maps/", ".bsp")
    if bsp_key:
        maps = [m for m in maps if m == J._norm(bsp_key)] or maps
    bases = []
    for folder in J.find_base_folders(getattr(jk_vfs, "extra_bases", ())):
        srcs = []
        for f in sorted(os.listdir(folder), key=lambda x: x.lower()):
            if f.lower().endswith((".pk3", ".zip")):
                try:
                    srcs.append(J.ZipSource(os.path.join(folder, f), os.path.join(folder, f)))
                except Exception:
                    pass
        if srcs:
            bases.append((folder, srcs))
    vfs = J.VFS()
    if bases and maps:
        try:
            bsp = J.BSP(own.read(maps[0]))
            score = []
            for folder, srcs in bases:
                hit = sum(_jk_base_hits(J, s, bsp) for s in srcs)
                score.append((hit, folder, srcs))
            score.sort(key=lambda x: x[0])               # the best match is mounted last (it wins)
            bases = [(f, s) for _, f, s in score]
        except Exception:
            pass
    for folder, srcs in bases:
        for s in srcs:
            vfs._add(s)
    for s in own.sources:
        vfs._add(s)
    vfs.base_folders = [f for f, _ in bases]
    _JK_VFS[key] = (vfs, maps)
    return vfs, maps


def _jk_files_in(path):
    """Map entries for find_scene_files: 'archive::maps/x.bsp' for every map inside an archive."""
    try:
        J = _jk_module()
        v = J.VFS()
        v.mount(path)
        maps = v.list("maps/", ".bsp")
    except Exception:
        return []
    return ["%s::%s" % (path, m) for m in maps]


def _jk_material_name(shader):
    s = re.sub(r"^(textures|models/map_objects|models)/", "", shader.replace("\\", "/"), flags=re.I)
    return _clean_name(s.replace("/", "_"), "jk_material")


class _JKMats(object):
    """Shaders -> scene materials (texture bytes from the archives)."""

    def __init__(self, sc, vfs, shaders):
        self.sc, self.vfs, self.shaders, self.done = sc, vfs, shaders, {}
        self.missing = []

    def shader(self, name):
        return self.shaders.get(name.lower().replace("\\", "/")) or \
            self.shaders.get(re.sub(r"\.(tga|jpg|png)$", "", name.lower().replace("\\", "/")))

    def get(self, name):
        name = name.replace("\\", "/")
        if name.lower() in self.done:
            return self.done[name.lower()]
        sh = self.shader(name)
        img = None
        if sh is not None:
            for cand in (sh.image(), sh.editor, name):
                if cand and not cand.startswith("$"):
                    k, data = self.vfs.find_image(cand)
                    if data:
                        img = (k, data)
                        break
        else:
            k, data = self.vfs.find_image(name)
            if data:
                img = (k, data)
        mname = _jk_material_name(name)
        m = self.sc.material(mname)
        if img:
            m.diffuse = ("embedded", os.path.basename(img[0]), img[1])
        else:
            self.missing.append(name)
        m.jk = sh
        if sh is not None:
            if sh.blend == "add":
                m.alpha = "blend"
                m.extra_flags = F_ADD
            elif sh.blend == "blend":
                m.alpha = "blend"
            elif sh.alpha_test:
                m.alpha = "mask"
            m.double = sh.two_sided or sh.blend is not None
            if sh.glow:
                m.extra_flags = getattr(m, "extra_flags", 0) | F_GLOW
            if sh.scroll and any(abs(v) > 1e-4 for v in sh.scroll):
                m.rendertype = RT["SCROLLING"]
                m.data = tuple(max(0, min(255, int(round(abs(v) * 50)))) for v in sh.scroll)
            m.nocollide = sh.nonsolid
        self.done[name.lower()] = mname
        return mname


def _jk_vertex_color(bsp, v, lm_num, lit):
    if not lit:
        return (1.0, 1.0, 1.0, 1.0)
    s = bsp.lightmap_sample(lm_num, v[2]) if lm_num >= 0 else None
    if s is None:
        c = v[4]
        return tuple(min(1.0, c[i] / 255.0 * JK_OVERBRIGHT) for i in range(3)) + (1.0,)
    return tuple(min(1.0, s[i] / 255.0 * JK_OVERBRIGHT) for i in range(3)) + (1.0,)


def read_jk(path, sky=False):
    """A Jedi Outcast / Jedi Academy map: the .bsp (in a .pk3 / .zip / .rar / .7z, or loose) -> Scene."""
    J = _jk_module()
    container, inner = _jk_split(path)
    vfs, maps = jk_vfs(container, inner)
    if not maps:
        raise ValueError("no maps/*.bsp in %s" % os.path.basename(container))
    key = maps[0]
    bsp = J.BSP(vfs.read(key))
    shaders = J.load_shaders(vfs)
    stem = os.path.splitext(os.path.basename(key))[0]
    sc = Scene(container)
    sc.folder = os.path.dirname(os.path.abspath(container))
    sc.to_blender = _Z_UP
    sc.unit = JK_SCALE
    sc.uv_flip = True
    sc.stem = _clean_name(stem, "jkmap")
    sc.game = "jk"
    sc.jk = dict(vfs=vfs, bsp=bsp, shaders=shaders, key=key, container=container)
    mats = _JKMats(sc, vfs, shaders)
    if sky:
        return _jk_sky_scene(sc, J, bsp, shaders, mats)
    n_tris = [0]
    budget = [JK_SUBDIV_MAX_TRIS]

    def lm_diff(a, b):
        return max(abs(a[i] - b[i]) for i in range(3))

    def emit(sm, mname, corners, lm_num, lit, sub, orient=True):
        """corners: 3 x (pos, nrm, st, lmst, vcol). Splits long edges where the lightmap changes."""
        if orient:
            fn = _cross(_sub(corners[1][0], corners[0][0]), _sub(corners[2][0], corners[0][0]))
            vn = tuple(sum(c[1][q] for c in corners) for q in range(3))
            if _dot(fn, vn) < 0:
                corners = (corners[0], corners[2], corners[1])
        if sub and lm_num >= 0 and budget[0] > 0:
            el = [math.sqrt(sum((corners[i][0][k] - corners[(i + 1) % 3][0][k]) ** 2 for k in range(3)))
                  for i in range(3)]
            i = max(range(3), key=lambda q: el[q])
            if el[i] > JK_SUBDIV:
                a, b = corners[i], corners[(i + 1) % 3]
                mid = tuple(tuple((x + y) / 2.0 for x, y in zip(a[k], b[k])) for k in range(5))
                ca = bsp.lightmap_sample(lm_num, a[3]) or (0, 0, 0)
                cb = bsp.lightmap_sample(lm_num, b[3]) or (0, 0, 0)
                cm = bsp.lightmap_sample(lm_num, mid[3]) or (0, 0, 0)
                lerp = tuple((x + y) / 2.0 for x, y in zip(ca, cb))
                if lm_diff(cm, lerp) > 6 or el[i] > JK_SUBDIV * 4:
                    budget[0] -= 1
                    c = corners[(i + 2) % 3]
                    emit(sm, mname, (a, mid, c), lm_num, lit, sub, False)
                    emit(sm, mname, (mid, b, c), lm_num, lit, sub, False)
                    return
        out = []
        for p, nrm, st, lmst, vc in corners:
            col = _jk_vertex_color(bsp, (p, st, lmst, nrm, vc), lm_num, lit)
            n = _unit(nrm)
            out.append((tuple(p), n if n != (0.0, 0.0, 0.0) else None, (st[0], st[1]), col))
        sm.add(mname, tuple(out))
        n_tris[0] += 1

    def surface_tris(s):
        vs = bsp.verts[s.first_vert:s.first_vert + s.num_verts]
        if s.type == J.MST_PATCH and s.patch_w >= 3 and s.patch_h >= 3:
            ctrl = [v[0] + v[1] + v[2] + v[3] + tuple(float(c) for c in v[4]) for v in vs]
            span = max(math.sqrt(sum((ctrl[0][k] - ctrl[-1][k]) ** 2 for k in range(3))), 1.0)
            level = max(2, min(10, int(span / 48.0) + 2))
            grid, rows, cols = J.tessellate_patch(ctrl, s.patch_w, s.patch_h, level)

            def cv(g):
                return (g[0:3], g[7:10], g[3:5], g[5:7], g[10:14])
            for r in range(rows - 1):
                for c in range(cols - 1):
                    a, b, cc, d = grid[r][c], grid[r][c + 1], grid[r + 1][c], grid[r + 1][c + 1]
                    yield (cv(a), cv(cc), cv(b))
                    yield (cv(b), cv(cc), cv(d))
            return
        idx = bsp.indexes[s.first_index:s.first_index + s.num_indexes]
        for t in range(0, len(idx) - 2, 3):
            tri = []
            for q in (idx[t], idx[t + 2], idx[t + 1]):          # Quake winding -> counter-clockwise
                if q >= len(vs):
                    break
                v = vs[q]
                tri.append((v[0], v[3], v[1], v[2], v[4]))
            if len(tri) == 3:
                yield tuple(tri)

    # brush model -> entity
    model_ent = {}
    for e in bsp.entities:
        m = e.get("model", "")
        if m.startswith("*"):
            try:
                model_ent[int(m[1:])] = e
            except ValueError:
                pass
    chunks = {}
    models = {}
    skipped = 0
    for s in bsp.surfaces:
        if s.type == J.MST_FLARE or s.shader < 0 or s.shader >= len(bsp.shaders):
            continue
        sname, sflags, _cf = bsp.shaders[s.shader]
        sh = mats.shader(sname)
        if (sflags & (J.SURF_NODRAW | J.SURF_SKY)) or (sh is not None and sh.nodraw) or \
                sname.lower() in ("noshader", "textures/system/caulk", "textures/system/nodraw"):
            skipped += 1
            continue
        mname = mats.get(sname)
        lit = not (sh is not None and (sh.blend == "add" or (not sh.lightmapped and sh.params & {"nolightmap"})))
        sub = s.type != J.MST_PATCH
        if s.model == 0:
            vs = bsp.verts[s.first_vert:s.first_vert + max(1, s.num_verts)]
            cx = sum(v[0][0] for v in vs) / len(vs)
            cy = sum(v[0][1] for v in vs) / len(vs)
            ck = (int(math.floor(cx / JK_CHUNK)), int(math.floor(cy / JK_CHUNK)))
            sm = chunks.get(ck)
            if sm is None:
                sm = chunks[ck] = SceneMesh("%s_%d_%d" % (sc.stem, ck[0] + 50, ck[1] + 50), ("jkw", ck))
        else:
            sm = models.get(s.model)
            if sm is None:
                ent = model_ent.get(s.model, {})
                nm = ent.get("classname", "bmodel")
                if ent.get("targetname"):
                    nm += "_" + ent["targetname"]
                sm = models[s.model] = SceneMesh(_clean_name("%s_%d" % (nm, s.model), "bmodel"), ("jkm", s.model))
        for tri in surface_tris(s):
            emit(sm, mname, tri, s.lm_num, lit, sub)
    for ck, sm in sorted(chunks.items()):
        if sm.parts:
            sc.nodes.append((sm.name, m4_ident(), sm))
    for mi, sm in sorted(models.items()):
        if sm.parts:
            ent = model_ent.get(mi, {})
            sc.nodes.append((sm.name, m4_ident(), sm))
    # props: md3 models placed by entities
    md3_cache, n_prop, n_glm, prop_missing = {}, 0, 0, set()
    for e in bsp.entities:
        mdl = (e.get("model") or "").replace("\\", "/")
        cls = e.get("classname", "")
        if not mdl or mdl.startswith("*") or not (cls in JK_PROP_CLASSES or cls.startswith("misc_")):
            continue
        if mdl.lower().endswith(".glm"):
            n_glm += 1
            continue
        if not mdl.lower().endswith(".md3"):
            mdl += ".md3"
        ck = (mdl.lower(), e.get("skin", ""))
        if ck not in md3_cache:
            data = vfs.read(mdl)
            sm = None
            if data:
                try:
                    skin = J.md3_skin_shaders(vfs, mdl, e.get("skin"))
                    sm = SceneMesh(_clean_name(os.path.splitext(os.path.basename(mdl))[0], "model"), ("jkmd3",) + ck)
                    for surf_shader, P, N, UV, T in J.read_md3(data):
                        mname = mats.get(skin.get(surf_shader.lower(), surf_shader) or surf_shader)
                        for a, b, c in T:
                            if max(a, b, c) >= len(P):
                                continue
                            o = (a, c, b)
                            fn = _cross(_sub(P[o[1]], P[o[0]]), _sub(P[o[2]], P[o[0]]))
                            if _dot(fn, tuple(N[a][q] + N[b][q] + N[c][q] for q in range(3))) < 0:
                                o = (a, b, c)
                            sm.add(mname, tuple((P[q], N[q], UV[q], None) for q in o))
                    if not sm.parts:
                        sm = None
                except Exception:
                    sm = None
            if sm is None:
                prop_missing.add(mdl)
            md3_cache[ck] = sm
        sm = md3_cache[ck]
        if sm is None:
            continue
        R = J.angles_matrix(e)
        sc_ = J.vec(e.get("modelscale_vec", ""), None) if e.get("modelscale_vec") else None
        if sc_ is None:
            try:
                k = float(e.get("modelscale", "1"))
            except ValueError:
                k = 1.0
            sc_ = (k, k, k)
        lin = [[R[r][c] * sc_[c] for c in range(3)] for r in range(3)]
        sc.nodes.append((_clean_name(e.get("targetname") or sm.name, "prop"), m4_from(lin, J.vec(e.get("origin", ""))), sm))
        n_prop += 1
    # effects: one tiny carrier per fx file (the .fx and the AttachEffect are added after the conversion)
    fx = []
    for e in bsp.entities:
        if e.get("classname") == "fx_runner" and e.get("fxfile"):
            fx.append(e)
    carriers = {}
    for e in fx:
        f = e["fxfile"].replace("\\", "/").lower()
        f = re.sub(r"^effects/", "", re.sub(r"\.efx$", "", f))
        cls = _clean_name("jkfx_" + f.replace("/", "_"), "jkfx")[:60]
        if cls not in carriers:
            m = sc.material("jkfx_clear")
            m.diffuse = ("embedded", "jkfx_clear.tga", _JK_CLEAR_TGA)
            m.alpha = "mask"
            m.nocollide = True
            sm = SceneMesh(cls, ("jkfx", cls))
            sm.add("jkfx_clear", (((0.0, 0.0, 0.0), None, (0.0, 0.0), None), ((0.5, 0.0, 0.0), None, (1.0, 0.0), None),
                                  ((0.0, 0.5, 0.0), None, (0.0, 1.0), None)))
            carriers[cls] = (sm, f)
        R = J.angles_matrix(e)
        sc.nodes.append((cls, m4_from(R, J.vec(e.get("origin", ""))), carriers[cls][0]))
    sc.jk["fx"] = {cls: f for cls, (_, f) in carriers.items()}
    sc.jk["fx_delay"] = {}
    for e in fx:
        try:
            f = re.sub(r"^effects/", "", re.sub(r"\.efx$", "", e["fxfile"].replace("\\", "/").lower()))
            sc.jk["fx_delay"].setdefault(f, float(e.get("delay", "0")) / 1000.0)
        except ValueError:
            pass
    sc.notes.append("Jedi Knight map %s (%s): %d world chunks, %d brush models, %d md3 props, %d effects, %d triangles%s" % (
        stem, os.path.basename(container), len([c for c in chunks.values() if c.parts]),
        len([m for m in models.values() if m.parts]), n_prop, len(fx), n_tris[0],
        "" if not getattr(vfs, "base_folders", None) else " (base: %s)" % "; ".join(vfs.base_folders)))
    if not getattr(vfs, "base_folders", None):
        sc.notes.append("Jedi Outcast / Jedi Academy were not found - textures the map reuses from the game are missing")
    if mats.missing:
        sc.notes.append("%d shaders without a texture: %s" % (len(set(mats.missing)), ", ".join(sorted(set(mats.missing))[:8])))
    if prop_missing:
        sc.notes.append("%d md3 models not found: %s" % (len(prop_missing), ", ".join(sorted(prop_missing)[:6])))
    if n_glm:
        sc.notes.append("%d Ghoul2 (.glm) models skipped" % n_glm)
    sc.post = _jk_post
    if not sc.nodes:
        raise ValueError("no visible geometry in %s" % key)
    return sc


_JK_CLEAR_TGA = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, 4, 4, 32, 8) + b"\0" * 64


def _jk_sky_box(bsp, shaders):
    for name, sf, cf in bsp.shaders:
        sh = shaders.get(name.lower())
        if sh is not None and sh.sky_box:
            return sh
    return None


def _jk_sky_scene(sc, J, bsp, shaders, mats):
    """The sky box (skyParms env/<name> _rt _bk _lf _ft _up _dn) as six inward quads around the origin."""
    sh = _jk_sky_box(bsp, shaders)
    if sh is None:
        sc.notes.append("no sky box (skyParms) in the map's shaders")
        return sc
    sm = SceneMesh("jk_sky", ("jksky",))
    r = 1000.0
    faces = {   # suffix: (centre, u axis, v axis) - Quake sky box layout (Z up)
        "ft": ((r, 0, 0), (0, 1, 0), (0, 0, -1)), "bk": ((-r, 0, 0), (0, -1, 0), (0, 0, -1)),
        "lf": ((0, r, 0), (-1, 0, 0), (0, 0, -1)), "rt": ((0, -r, 0), (1, 0, 0), (0, 0, -1)),
        "up": ((0, 0, r), (0, 1, 0), (1, 0, 0)), "dn": ((0, 0, -r), (0, 1, 0), (-1, 0, 0))}
    n = 0
    for suf, (c, u, v) in faces.items():
        k, data = sc.jk["vfs"].find_image("%s_%s" % (sh.sky_box, suf))
        if not data:
            continue
        mname = _clean_name("sky_%s_%s" % (os.path.basename(sh.sky_box), suf), "sky")
        m = sc.material(mname)
        m.diffuse = ("embedded", os.path.basename(k), data)
        m.alpha = "opaque"
        P = [tuple(c[i] + (a * u[i] + b * v[i]) * r for i in range(3)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        UV = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for tri in ((0, 1, 2), (0, 2, 3)):
            sm.add(mname, tuple((P[q], None, UV[q], None) for q in tri))
        n += 1
    if n:
        sc.nodes.append(("jk_sky", m4_ident(), sm))
        sc.notes.append("sky box %s (%d of 6 sides)" % (sh.sky_box, n))
    return sc


def _jk_lights(path):
    """Lights of a JK map in game units: light entities, the sky shader's sun, fx Light primitives."""
    J = _jk_module()
    container, inner = _jk_split(path)
    vfs, maps = jk_vfs(container, inner)
    bsp = J.BSP(vfs.read(maps[0]))
    shaders = J.load_shaders(vfs)
    out = []
    for i, e in enumerate(bsp.entities):
        cls = e.get("classname", "")
        if cls not in ("light", "lightjunior"):
            continue
        try:
            inten = float(e.get("light", "300"))
        except ValueError:
            inten = 300.0
        col = J.vec(e.get("_color", "1 1 1"), (1.0, 1.0, 1.0))
        mx = max(col) or 1.0
        col = [c / mx * min(2.0, max(0.3, inten / 300.0)) for c in col]
        spot = e.get("target") is not None
        d = (0.0, 0.0, -1.0)
        if spot:
            tgt = next((x for x in bsp.entities if x.get("targetname") == e.get("target")), None)
            if tgt:
                a, b = J.vec(e.get("origin", "")), J.vec(tgt.get("origin", ""))
                d = tuple(b[k] - a[k] for k in range(3))
        out.append(dict(name=e.get("targetname") or "light_%d" % i, kind="spot" if spot else "point",
                        pos=J.vec(e.get("origin", "")), dir=d, color=col, range=max(64.0, inten),
                        cone=(math.radians(30), math.radians(45))))
    sky = _jk_sky_box(bsp, shaders) or next((shaders.get(n.lower()) for n, sf, cf in bsp.shaders
                                            if shaders.get(n.lower()) is not None and shaders[n.lower()].sun), None)
    sun = None
    for n_, sf, cf in bsp.shaders:
        s = shaders.get(n_.lower())
        if s is not None and s.sun:
            sun = s.sun
            break
    if sun:
        (r, g, b), inten, deg, elev = sun
        az, el = math.radians(deg), math.radians(elev)
        to_sun = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
        mx = max(r, g, b) or 1.0
        out.append(dict(name="sun", kind="sun", pos=(0.0, 0.0, 0.0), dir=tuple(-v for v in to_sun),
                        color=[c / mx * min(1.5, max(0.5, inten / 100.0)) for c in (r, g, b)], range=1e5))
    return out


# ---- effects: .efx -> SWBF2 .fx (Particle / OrientedParticle primitives), on a carrier prop's hardpoint
def _hsv255(rgb):
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(*[max(0.0, min(1.0, c)) for c in rgb])
    return h * 255.0, s * 255.0, v * 255.0


def _jk_efx_to_fx(J, efx, C, k, tex_for, delay):
    """SWBF2 .fx text for a parsed .efx; C = 3x3 game -> msh rotation, k = units -> metres."""
    blocks = []
    rep = efx["repeat"] / 1000.0 if efx["repeat"] else 0.0
    for p in efx["primitives"]:
        if p["kind"] not in ("particle", "orientedparticle", "tail", "emitter"):
            continue
        shaders = p.get("shaders") or p.get("shader") or []
        if isinstance(shaders, dict) or not shaders:
            continue
        tex, blend = tex_for(shaders[0])
        if not tex:
            continue
        cnt = J.efx_range(p, "count", 1, ([1.0], [1.0]))
        life = J.efx_range(p, "life", 1, ([1000.0], [1000.0]))
        org = J.efx_range(p, "origin", 3, ([0.0] * 3, [0.0] * 3))
        vel = J.efx_range(p, "velocity", 3, ([0.0] * 3, [0.0] * 3))
        grav = J.efx_range(p, "gravity", 1, ([0.0], [0.0]))
        rot = J.efx_range(p, "rotation", 1, ([0.0], [360.0]))
        rotd = J.efx_range(p, "rotationdelta", 1, ([0.0], [0.0]))
        size = J.efx_startend(p, "size", 1, ((4.0,), (4.0,)))
        rgb = J.efx_startend(p, "rgb", 3, ((1.0, 1.0, 1.0), (1.0, 1.0, 1.0)))
        alpha = J.efx_startend(p, "alpha", 1, ((1.0,), (1.0,)))

        def tr(lo, hi):
            pts = [m3_vec(C, (x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            return [min(q[i] for q in pts) * k for i in range(3)], [max(q[i] for q in pts) * k for i in range(3)]
        olo, ohi = tr(*org)
        vlo, vhi = tr(*vel)
        lt = max(0.05, (life[0][0] + life[1][0]) / 2000.0)
        burst = max(0.05, delay or rep or 0.2)
        h0, s0, v0 = _hsv255(rgb[0])
        h1, s1, v1 = _hsv255(rgb[1])
        a0, a1 = alpha[0][0] * 255.0, alpha[1][0] * 255.0
        sz0 = max(0.02, size[0][0] * k)
        scl = (size[1][0] / size[0][0]) if size[0][0] > 1e-4 else 1.0
        acc = m3_vec(C, (0.0, 0.0, (grav[0][0] + grav[1][0]) / 2.0))     # efx gravity: + is up
        acc = tuple(v * k for v in acc)
        name = _clean_name(os.path.splitext(tex)[0], "fx")
        blocks.append("""ParticleEmitter("%(name)s")
{
	MaxParticles(-1.0000,-1.0000);
	StartDelay(0.0000,0.0000);
	BurstDelay(%(burst).4f, %(burst).4f);
	BurstCount(%(c0).4f,%(c1).4f);
	MaxLodDist(120.0000);
	MinLodDist(30.0000);
	BoundingRadius(%(rad).4f);
	SoundName("")
	Size(1.0000, 1.0000);
	Hue(255.0000, 255.0000);
	Saturation(255.0000, 255.0000);
	Value(255.0000, 255.0000);
	Alpha(255.0000, 255.0000);
	Spawner()
	{
		Spread()
		{
			PositionX(%(vx0).4f,%(vx1).4f);
			PositionY(%(vy0).4f,%(vy1).4f);
			PositionZ(%(vz0).4f,%(vz1).4f);
		}
		Offset()
		{
			PositionX(%(ox0).4f,%(ox1).4f);
			PositionY(%(oy0).4f,%(oy1).4f);
			PositionZ(%(oz0).4f,%(oz1).4f);
		}
		PositionScale(0.0000,0.0000);
		VelocityScale(1.0000,1.0000);
		InheritVelocityFactor(0.0000,0.0000);
		Size(0, %(sz0).4f, %(sz1).4f);
		Hue(0, %(h0).4f, %(h0).4f);
		Saturation(0, %(s0).4f, %(s0).4f);
		Value(0, %(v0).4f, %(v0).4f);
		Alpha(0, %(a0).4f, %(a0).4f);
		StartRotation(0, %(r0).4f, %(r1).4f);
		RotationVelocity(0, %(rv0).4f, %(rv1).4f);
		FadeInTime(0.0000);
	}
	Transformer()
	{
		LifeTime(%(lt).4f);
		Position()
		{
			LifeTime(%(lt).4f)
			Accelerate(%(ax).4f, %(ay).4f, %(az).4f);
		}
		Size(0)
		{
			LifeTime(%(lt).4f)
			Scale(%(scl).4f);
		}
		Color(0)
		{
			LifeTime(%(lt).4f)
			Move(%(dh).4f,%(ds).4f,%(dv).4f,%(da).4f);
		}
	}
	Geometry()
	{
		BlendMode("%(blend)s");
		Type("PARTICLE");
		Texture("%(tex)s");
	}
}
""" % dict(name=name, burst=burst, c0=cnt[0][0], c1=cnt[1][0], rad=max(1.0, max(abs(v) for v in vlo + vhi) * lt + 1.0),
           vx0=vlo[0], vx1=vhi[0], vy0=vlo[1], vy1=vhi[1], vz0=vlo[2], vz1=vhi[2],
           ox0=olo[0], ox1=ohi[0], oy0=olo[1], oy1=ohi[1], oz0=olo[2], oz1=ohi[2],
           sz0=sz0, sz1=sz0, h0=h0, s0=s0, v0=v0, a0=a0, r0=rot[0][0], r1=rot[1][0], rv0=rotd[0][0], rv1=rotd[1][0],
           lt=lt, ax=acc[0], ay=acc[1], az=acc[2], scl=max(0.01, scl), dh=h1 - h0, ds=s1 - s0, dv=v1 - v0, da=a1 - a0,
           blend="ADDITIVE" if blend == "add" else "NORMAL", tex=os.path.splitext(tex)[0]))
    return "".join(blocks)


def _jk_add_hardpoint(msh_path):
    """A hp_fx null at the carrier msh's origin (kept if there)."""
    rt = M.parse_bytes(open(msh_path, "rb").read())
    m2 = M.msh2(rt)
    if any(c.find(b"NAME") is not None and c.find(b"NAME").string() == "hp_fx" for c in m2.find_all(b"MODL")):
        return
    mods = [c for c in m2.find_all(b"MODL")]
    parent = mods[0].find(b"NAME").string() if mods and mods[0].find(b"NAME") is not None else ""
    mndx = max([struct.unpack("<I", c.find(b"MNDX").data[:4])[0] for c in mods if c.find(b"MNDX") is not None] or [0])
    ch = [M.Chunk(b"MTYP", struct.pack("<I", 0)), M.Chunk(b"MNDX", struct.pack("<I", mndx + 1)),
          M.Chunk(b"NAME", M.pad4(b"hp_fx\0")), M.Chunk(b"PRNT", M.pad4(parent.encode() + b"\0")),
          M.Chunk(b"FLGS", struct.pack("<I", 1)), M.Chunk(b"TRAN", struct.pack("<10f", 1, 1, 1, 0, 0, 0, 1, 0, 0, 0))]
    idx = max(i for i, c in enumerate(m2.children) if c.tag == b"MODL") + 1
    m2.children.insert(idx, M.Chunk(b"MODL", None, ch))
    M.save(rt, msh_path)


def _jk_post(scene, out, dirs, C, opts, log):
    """After a JK map is converted: effects (.fx + carrier hardpoints), the sky box dome, the lights and the
    game's spawn / flag / pickup markers (jk_markers.json)."""
    J = _jk_module()
    info = scene.jk
    vfs, shaders = info["vfs"], info["shaders"]
    world = find_world(dirs["world1"]) if "world1" in dirs else None
    k = math.sqrt(sum(C[r][0] ** 2 for r in range(3)))
    Cn = [[v / k for v in row] for row in C]
    # --- effects
    if info.get("fx") and world:
        fx_dir = os.path.join(world["root"], "effects")
        os.makedirs(fx_dir, exist_ok=True)
        tex_done = {}

        def tex_for(shader_name):
            nm = shader_name.replace("\\", "/")
            if nm.lower() in tex_done:
                return tex_done[nm.lower()]
            sh = shaders.get(nm.lower()) or shaders.get(re.sub(r"\.(tga|jpg|png)$", "", nm.lower()))
            blend = "add"
            cand = nm
            if sh is not None:
                cand = sh.image() or nm
                blend = sh.blend or ("add" if sh.blend is None and not sh.alpha_test else "blend")
            key_, data = vfs.find_image(cand)
            res = (None, blend)
            if data:
                try:
                    w, h, rgba = load_image(data, key_)
                    tn = _clean_name(os.path.splitext(os.path.basename(key_))[0], "fxtex") + ".tga"
                    write_tga(os.path.join(fx_dir, tn), w, h, rgba, True)
                    res = (tn, blend)
                except Exception:
                    pass
            tex_done[nm.lower()] = res
            return res
        made, failed = [], []
        for cls, f in sorted(info["fx"].items()):
            data = vfs.read("effects/%s.efx" % f)
            fx_text = ""
            if data:
                try:
                    efx = J.parse_efx(data.decode("latin-1"))
                    fx_text = _jk_efx_to_fx(J, efx, Cn, k, tex_for, info["fx_delay"].get(f, 0.0))
                except Exception as e:
                    failed.append("%s (%s)" % (f, e))
            if not fx_text:
                failed.append(f)
                continue
            fx_name = cls
            with open(os.path.join(fx_dir, fx_name + ".fx"), "w", newline="\r\n") as fh:
                fh.write(fx_text)
            mp = os.path.join(dirs["msh"], cls + ".msh")
            odf = os.path.join(dirs["odf"], cls + ".odf")
            if os.path.exists(mp) and os.path.exists(odf):
                _jk_add_hardpoint(mp)
                with open(mp + ".option", "w") as fh:
                    fh.write("-nocollision")
                text, enc = _read(odf)
                if "AttachEffect" not in text:
                    text = text.rstrip() + '\n// mshify fx\nAttachEffect      = "%s"\nAttachToHardPoint = "hp_fx"\n' % fx_name
                    _write(odf, text, enc if enc != "utf-8" else "cp1252")
                made.append(f)
        if made:
            log("   %s %d effects -> %s (.fx from the map's .efx files)" % (green("✔"), len(made), fx_dir))
        if failed:
            log("   %s effects not converted: %s" % (yellow("!"), ", ".join(failed[:8])))
    # --- source link for option 8 (lights / dome) + do them now
    if world:
        src = dict(game="jk", source=os.path.abspath(info["container"]) + "::" + info["key"], stem=scene.stem,
                   C=C, up=opts.up, scale=opts.scale)
        with open(os.path.join(out, scene.stem + "_source.json"), "w", encoding="utf-8") as fh:
            json.dump(src, fh, indent=1)
        try:
            lights = _jk_lights(src["source"])
            if lights:
                lgt = os.path.join(world["wld_dir"], world["name"] + ".LGT")
                write_source_lights(lgt, lights, C, 1.0, log)
        except Exception as e:
            log("   %s lights: %s" % (yellow("!"), e))
        try:
            build_source_dome(world, "jk", src, 1.0, log)
        except Exception as e:
            log("   %s sky box: %s" % (yellow("!"), e))
    # --- gameplay markers (spawns, flags, pickups) for building command posts / spawn paths later
    marks = []
    for e in info["bsp"].entities:
        cls = e.get("classname", "")
        if re.match(r"info_player|team_ctf|team_ctf_|item_|weapon_|ammo_", cls, re.I):
            p = m3_vec(C, J.vec(e.get("origin", "")))
            rot, wp = wld_location([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], p, 1.0)
            marks.append(dict(classname=cls, msh_position=list(p), wld_position=list(wp),
                              angle=e.get("angle") or e.get("angles")))
    if marks:
        with open(os.path.join(out, scene.stem + "_jk_markers.json"), "w", encoding="utf-8") as fh:
            json.dump(marks, fh, indent=1)
        kinds = {}
        for m_ in marks:
            kk = re.sub(r"_(red|blue).*", "", m_["classname"].lower())
            kk = "spawns" if kk.startswith("info_player") or kk in ("team_ctf",) else \
                "pickups" if kk.startswith(("item_", "weapon_", "ammo_")) else kk
            kinds[kk] = kinds.get(kk, 0) + 1
        log(grey("   game markers -> %s_jk_markers.json (%s)" % (
            scene.stem, ", ".join("%d %s" % (n, kk) for kk, n in sorted(kinds.items())))))


READERS = {".swbf2scene.json": read_swbf2scene, ".xml": lambda p: read_frostbite_bulk(p) if _fb_asset_head(p) else read_frostbite(p), ".obj": read_obj, ".gltf": read_gltf, ".glb": read_gltf, ".fbx": read_fbx,
           ".gto": read_gto, ".blend": read_blend, ".json": read_tfu360, ".lvl": read_tfu2_lvl, ".gsc": read_gsc, ".ctm": read_ctm, ".pak": read_rots_pak}


def read_scene(path):
    if "::" in path or path.lower().endswith(".bsp") or path.lower().endswith(JK_ARCHIVES):
        return read_jk(path)
    if _is_swbf2scene(path):
        return read_swbf2scene(path)
    return READERS[os.path.splitext(path)[1].lower()](path)


# ---- images -------------------------------------------------------------------

def _png_decode(b):
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    o, idat, plte, trns = 8, [], None, None
    w = h = depth = ctype = inter = 0
    while o < len(b):
        n = struct.unpack_from(">I", b, o)[0]
        t = b[o + 4:o + 8]
        d = b[o + 8:o + 8 + n]
        if t == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", d)
        elif t == b"PLTE":
            plte = d
        elif t == b"tRNS":
            trns = d
        elif t == b"IDAT":
            idat.append(d)
        elif t == b"IEND":
            break
        o += 12 + n
    if inter:
        raise ValueError("interlaced PNG (needs Pillow: pip install pillow)")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    bpp = max(1, ch * depth // 8)
    stride = (w * ch * depth + 7) // 8
    raw = zlib.decompress(b"".join(idat))
    rows, prev, o = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[o]
        line = bytearray(raw[o + 1:o + 1 + stride])
        o += 1 + stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                line[i] = (line[i] + (((line[i - bpp] if i >= bpp else 0) + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                p = a + prev[i] - c
                pa, pb, pc = abs(p - a), abs(p - prev[i]), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else (prev[i] if pb <= pc else c))) & 255
        rows.append(line)
        prev = line
    out = bytearray(w * h * 4)
    for y, line in enumerate(rows):
        for x in range(w):
            if depth == 16:
                px = [line[(x * ch + k) * 2] for k in range(ch)]
            elif depth < 8:
                bit = x * depth
                v = (line[bit // 8] >> (8 - depth - bit % 8)) & ((1 << depth) - 1)
                px = [v if ctype == 3 else v * 255 // ((1 << depth) - 1)]
            else:
                px = list(line[x * ch:(x + 1) * ch])
            if ctype == 3:
                i = px[0]
                r, g, bb = plte[i * 3:i * 3 + 3]
                a = trns[i] if trns and i < len(trns) else 255
            elif ctype == 0:
                r = g = bb = px[0]
                a = 255
            elif ctype == 4:
                r = g = bb = px[0]
                a = px[1]
            elif ctype == 2:
                r, g, bb = px
                a = 255
            else:
                r, g, bb, a = px
            k = (y * w + x) * 4
            out[k:k + 4] = bytes((r, g, bb, a))
    return w, h, bytes(out)


def _tga_decode(b):
    idl, cmt, it, _, _, _, _, _, w, h, bpp, desc = struct.unpack_from("<BBBHHBHHHHBB", b, 0)
    if it not in (2, 3, 10, 11) or bpp not in (8, 24, 32):
        raise ValueError("unsupported TGA type %d / %d bit" % (it, bpp))
    o = 18 + idl
    step = bpp // 8
    n = w * h
    px = bytearray()
    if it in (2, 3):
        px = bytearray(b[o:o + n * step])
    else:
        while len(px) < n * step:
            c = b[o]
            o += 1
            k = (c & 0x7F) + 1
            if c & 0x80:
                px += b[o:o + step] * k
                o += step
            else:
                px += b[o:o + step * k]
                o += step * k
    out = bytearray(n * 4)
    for i in range(n):
        if step == 1:
            r = g = bb = px[i]
            a = 255
        else:
            bb, g, r = px[i * step:i * step + 3]
            a = px[i * step + 3] if step == 4 else 255
        out[i * 4:i * 4 + 4] = bytes((r, g, bb, a))
    if not desc & 0x20:                          # bottom-left origin -> top-first rows
        row = w * 4
        out = b"".join(bytes(out[y * row:(y + 1) * row]) for y in range(h - 1, -1, -1))
    return w, h, bytes(out)


def load_image(data, hint=""):
    """(w, h, rgba with the top row first) from image file bytes."""
    try:
        from PIL import Image
        import io as _io
        im = Image.open(_io.BytesIO(data)).convert("RGBA")
        return im.width, im.height, im.tobytes()
    except ImportError:
        pass
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return _png_decode(data)
    if hint.lower().endswith(".tga"):
        return _tga_decode(data)
    raise ValueError("needs Pillow for this image type (pip install pillow)")


def _alpha_kind(rgba):
    a = rgba[3::4]
    low = sum(1 for v in a if v < 250)
    if not low:
        return None
    mid = sum(1 for v in a if 16 < v < 240)
    return "blend" if mid > 0.05 * low else "mask"


class SceneTextures(object):
    """Finds, converts (to .tga) and names the textures of scene materials."""

    def __init__(self, folder, search, normalmaps):
        self.folder = folder
        self.search = [s for s in search if s and os.path.isdir(s)]
        self.normalmaps = normalmaps
        self.by_name = None
        self.converted = {}
        self.materials = {}
        self.missing = set()
        self.normal_count = 0

    def _index(self):
        if self.by_name is None:
            self.by_name = {}
            for root in self.search:
                for r, _, fs in os.walk(root):
                    for f in fs:
                        stem, ext = os.path.splitext(f)
                        if ext.lower() in (".tga", ".png", ".jpg", ".jpeg", ".bmp", ".dds", ".tif",
                                           ".tiff", ".tex"):
                            self.by_name.setdefault(stem.lower(), []).append(os.path.join(r, f))
        return self.by_name

    def locate(self, ref):
        if ref is None:
            return None
        if isinstance(ref, tuple):
            return ref
        if os.path.isfile(ref):
            return ref
        stem = os.path.splitext(os.path.basename(ref.replace("\\", "/")))[0]
        hits = self._index().get(stem.lower())
        if hits:
            ext = os.path.splitext(ref)[1].lower()
            same = [h for h in hits if h.lower().endswith(ext)]
            tga = [h for h in hits if h.lower().endswith(".tga")]
            return (tga or same or hits)[0]
        return None

    def white(self):
        p = os.path.join(self.folder, "white.tga")
        if not os.path.exists(p):
            write_tga(p, 4, 4, b"\xff" * 64, False)
        return "white.tga"

    def convert(self, ref, mat):
        src = self.locate(ref)
        if src is None:
            if ref is not None:
                self.missing.add("%s (material %s)" % (ref if isinstance(ref, str) else ref[1], mat))
            return None
        key = src[1].lower() if isinstance(src, tuple) else os.path.abspath(src).lower()
        if key in self.converted:
            return self.converted[key]
        result = None
        try:
            if isinstance(src, tuple):
                name, data = src[1], src[2]
            else:
                name, data = os.path.basename(src), open(src, "rb").read()
            stem = _BAD_CHARS.sub("_", os.path.splitext(name)[0]) or "texture"
            out = stem + ".tga"
            if name.lower().endswith(".tex"):
                w, h, rgba, _, _ = decode_tex(data)
            else:
                w, h, rgba = load_image(data, name)
            kind = _alpha_kind(rgba)
            write_tga(os.path.join(self.folder, out), w, h, rgba, kind is not None)
            result = (out, kind)
        except Exception as e:
            self.missing.add("%s (could not convert: %s)" % (ref if isinstance(ref, str) else ref[1], e))
        self.converted[key] = result
        return result

    def for_material(self, sm):
        if sm.name in self.materials:
            return self.materials[sm.name]
        md = {"tex0": "", "tex1": "", "flags": 0, "rendertype": 0}
        d = self.convert(sm.diffuse, sm.name)
        if d is None:
            md["tex0"] = self.white()
        else:
            md["tex0"] = d[0]
            kind = sm.alpha if sm.alpha in ("mask", "blend") else (None if sm.alpha == "opaque" else d[1])
            if kind == "mask":
                md["flags"] |= FLAG_HARDEDGED
            elif kind == "blend":
                md["flags"] |= FLAG_BLENDED
        if sm.double:
            md["flags"] |= FLAG_DOUBLESIDED
        md["flags"] |= getattr(sm, "extra_flags", 0)
        if getattr(sm, "rendertype", 0):
            md["rendertype"] = sm.rendertype
            md["data"] = getattr(sm, "data", (0, 0))
        if getattr(sm, "nocollide", False):
            _NOCOLLIDE.add(_clean_name(str(sm.name), "material"))
        if self.normalmaps and sm.normal is not None:
            nm = self.convert(sm.normal, sm.name)
            if nm is not None:
                md["tex1"] = nm[0]
                md["rendertype"] = RENDER_NORMALMAPPED
                self.normal_count += 1
        self.materials[sm.name] = md
        return md


# ---- scene -> segments ----------------------------------------------------------

def scene_segments(mesh, lin, offset, uv_flip, colors, mat_names):
    """Segments of a SceneMesh with the 3x3 `lin` (file space -> msh metres, with
    any baked scale) and `offset` applied."""
    flip = m3_det(lin) < 0
    nmat = m3_T(m3_inv(lin))
    segments, current = [], {}
    for mat in sorted(mesh.parts, key=str):
        mname = mat_names[mat]
        for tri in mesh.parts[mat]:
            seg = current.get(mname)
            if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                seg = current[mname] = Segment(mname)
                segments.append(seg)
            ps = [m3_vec(lin, c[0]) for c in tri]
            ps = [(p[0] + offset[0], p[1] + offset[1], p[2] + offset[2]) for p in ps]
            fn = _face_normal(*ps)
            if flip:
                fn = (-fn[0], -fn[1], -fn[2])
            ids = []
            for c, p in zip(tri, ps):
                pos = (round(p[0], 6), round(p[1], 6), round(p[2], 6))
                if c[1] is not None:
                    n = _unit(m3_vec(nmat, c[1]))
                    if n == (0.0, 0.0, 0.0):
                        n = fn
                else:
                    n = fn
                nrm = (round(n[0], 5), round(n[1], 5), round(n[2], 5))
                if c[2] is not None:
                    u, v = c[2][0], c[2][1]
                    uv = (round(u, 6), round(1.0 - v if uv_flip else v, 6))
                else:
                    uv = (0.0, 0.0)
                col = None
                if colors and c[3] is not None:
                    col = tuple(round(min(max(float(x), 0.0), 1.0), 4) for x in c[3][:4])
                ids.append(seg.vertex(pos, nrm, uv, col))
            if len(set(ids)) < 3:
                continue
            seg.tris.append((ids[0], ids[2], ids[1]) if flip else tuple(ids))
    for seg in segments:
        if any(c is not None for c in seg.colors):
            seg.colors = [c if c is not None else (1.0, 1.0, 1.0, 1.0) for c in seg.colors]
        else:
            seg.colors = [None] * len(seg.positions)
    return [s for s in segments if s.tris]


def _mesh_parts(cls, segs, opts, stats):
    parts = [(cls, "", False, segs)]
    if opts.lods:
        parts.append((cls + "_lod2", cls, True, decimate(segs, 0.55)))
        parts.append((cls + "_lod3", cls, True, decimate(segs, 0.33)))
    if opts.shadows != "none":
        if opts.shadows == "all" or is_closed(segs):
            parts.append(("sv_" + cls, cls, True, segs))
            stats["sv"] += 1
        else:
            stats["open"] += 1
    if opts.collision:
        solid = [s for s in segs if s.material not in _NOCOLLIDE]
        if solid:
            parts.append(("collision_" + cls, cls, True, solid))
    return parts


_NOCOLLIDE = set()          # material names (as in the msh) that get no collision (water, foliage, effects)


def _geom_hash(segs):
    h = zlib.crc32(b"")
    for s in segs:
        h = zlib.crc32(s.material.encode("latin-1", "replace"), h)
        h = zlib.crc32(struct.pack("<%df" % (3 * len(s.positions)), *[c for p in s.positions for c in p]), h)
        h = zlib.crc32(struct.pack("<%dH" % (3 * len(s.tris)), *[i for t in s.tris for i in t]), h)
        h = zlib.crc32(struct.pack("<%df" % (2 * len(s.uvs)), *[c for p in s.uvs for c in p]), h)
    return h


def _clean_name(s, fallback="object"):
    s = re.sub(r"\.\d{3}$", "", s or "")          # Blender duplicates: Crate.001
    s = _BAD_CHARS.sub("_", s).strip("_")
    return s or fallback


def scene_axes(scene, up):
    if up == "y":
        return _Y_UP
    if up == "z":
        return _Z_UP
    return scene.to_blender


def convert_scene_file(path, out_root, opts, log):
    """One model / scene file. mode 'level': one msh per distinct mesh (+ scale),
    every node placed in a .wld; mode 'model': everything baked into one msh."""
    t0 = time.time()
    try:
        scene = read_scene(path)
    except Exception as e:
        log("   " + red("x") + " could not read %s: %s" % (os.path.basename(path), e))
        return dict(msh=0, objects=0, missing=0, failed=1, textures=0)
    stem = getattr(scene, "stem", None) or _clean_name(os.path.splitext(os.path.basename(path))[0], "scene")
    for note in scene.notes:
        log(grey("   " + note))
    B = scene_axes(scene, opts.up)
    k = scene.unit * opts.scale
    C = [[v * k for v in row] for row in m3_mul(_BLEND_TO_MSH, B)]     # file -> msh metres
    Ci = m3_inv(C)
    stats = dict(sv=0, open=0)
    mat_names = {}
    for m in scene.materials:
        mat_names[m] = _clean_name(str(m), "material")
    if opts.mode == "model":
        out = out_root
        dirs = {"msh": os.path.join(out, "msh"), "odf": os.path.join(out, "odf")}
    elif getattr(opts, "world", "") and find_world(opts.world):
        world = find_world(opts.world)
        out = world["root"]
        dirs = {"msh": os.path.join(out, "msh"), "odf": os.path.join(out, "odf")}
    else:
        out = os.path.join(out_root, stem)
        dirs = {k_: os.path.join(out, k_) for k_ in ("msh", "odf", "world1")}
    for d in dirs.values():
        os.makedirs(d, exist_ok=True)
    tex = SceneTextures(dirs["msh"], [scene.folder] + list(opts.textures or []), opts.normalmaps)
    failed, built = [], {}

    def materials_for(segs):
        return {s.material: tex.for_material(scene.materials.get(_orig[s.material]) or
                                             SceneMaterial(s.material)) for s in segs}

    _orig = {v: k_ for k_, v in mat_names.items()}

    if opts.mode == "model":
        segs = []
        for name, world, mesh in scene.nodes:
            lin = m3_mul(m3_mul(C, m4_lin(world)), m3_inv(C))
            t = m3_vec(C, (world[0][3], world[1][3], world[2][3]))
            segs += scene_segments(mesh, m3_mul(lin, C), t, scene.uv_flip, opts.colors, mat_names)
        if not segs:
            log("   " + red("x") + " %s: no geometry" % os.path.basename(path))
            return dict(msh=0, objects=0, missing=0, failed=1, textures=0)
        # merge segments per material where they fit
        merged = {}
        final = []
        for s in segs:
            m = merged.get(s.material)
            if m is not None and len(m.positions) + len(s.positions) <= MSH_MAX_VERTS:
                remap = [m.vertex(s.positions[i], s.normals[i], s.uvs[i], s.colors[i])
                         for i in range(len(s.positions))]
                m.tris += [(remap[a], remap[b], remap[c]) for a, b, c in s.tris]
            else:
                merged[s.material] = s
                final.append(s)
        for s in final:
            if any(c is not None for c in s.colors):
                s.colors = [c if c is not None else (1.0, 1.0, 1.0, 1.0) for c in s.colors]
        write_msh(os.path.join(dirs["msh"], stem + ".msh"), stem, _mesh_parts(stem, final, opts, stats),
                  materials_for(final))
        write_odf(os.path.join(dirs["odf"], stem + ".odf"), stem)
        log("   %s %-32s %s" % (green("✔"), stem + ".msh", grey("%d nodes, %d triangles  (%.1fs)" % (
            len(scene.nodes), sum(len(s.tris) for s in final), time.time() - t0))))
        _report_textures(tex, log, stats, opts)
        return dict(msh=1, objects=0, missing=0, failed=0, textures=len(tex.missing))

    # ---- level mode
    classes = {}          # (mesh key, scale) -> class
    by_hash = {}
    names_used = {}
    placed = []
    nodes = scene.nodes
    for i, (name, world, mesh) in enumerate(nodes):
        progress(i, len(nodes), name)
        lin = m3_mul(m3_mul(C, m4_lin(world)), Ci)        # node rotation/scale in msh space
        pos = m3_vec(C, (world[0][3], world[1][3], world[2][3]))
        R, s = decompose(lin)
        s = tuple(round(v, 3) for v in s)
        key = (mesh.key, s)
        cls = classes.get(key)
        if cls is None:
            S = [[s[0], 0.0, 0.0], [0.0, s[1], 0.0], [0.0, 0.0, s[2]]]
            try:
                segs = scene_segments(mesh, m3_mul(S, C), (0.0, 0.0, 0.0), scene.uv_flip, opts.colors,
                                      mat_names)
            except Exception as e:
                failed.append("%s: %s" % (name, e))
                classes[key] = False
                continue
            if not segs:
                classes[key] = False
                continue
            h = _geom_hash(segs)
            if h in by_hash:                    # identical mesh under another name
                cls = by_hash[h]
            else:
                base = _clean_name(mesh.name or name) + _scale_suffix(s)
                cls = base
                n = 2
                while cls.lower() in names_used:
                    cls = "%s_%d" % (base, n)
                    n += 1
                names_used[cls.lower()] = True
                try:
                    write_msh(os.path.join(dirs["msh"], cls + ".msh"), cls,
                              _mesh_parts(cls, segs, opts, stats), materials_for(segs))
                    write_odf(os.path.join(dirs["odf"], cls + ".odf"), cls)
                    built[cls] = sum(len(sg.positions) for sg in segs)
                except Exception as e:
                    failed.append("%s: %s" % (cls, e))
                    cls = False
                by_hash[h] = cls
            classes[key] = cls
        if cls:
            placed.append((name, cls, R, pos, s))
    progress(len(nodes), len(nodes), "")

    objects, counter, records = [], {}, []
    for name, cls, R, pos, s in placed:
        counter[cls] = counter.get(cls, 0) + 1
        oname = "%s_%d" % (cls, counter[cls])
        rot, p = wld_location(R, pos, 1.0)
        objects.append((oname, cls, rot, p))
        records.append(dict(name=oname, odf=cls, node=name, msh_rotation_matrix=R,
                            msh_position=list(pos), scale=list(s), wld_rotation=list(rot),
                            wld_position=list(p)))
    with open(os.path.join(out, stem + "_placements.json"), "w", encoding="utf-8") as f:
        json.dump(records, f, indent=1)
    with open(os.path.join(out, stem + "_source.json"), "w", encoding="utf-8") as f:   # for option 8
        json.dump(dict(game=getattr(scene, "game", None) or os.path.splitext(path)[1].lower().lstrip(".") or "scene",
                       source=os.path.abspath(path), stem=stem, C=C, up=opts.up, scale=opts.scale), f, indent=1)
    if "world1" in dirs:
        write_wld(os.path.join(dirs["world1"], stem + ".wld"), stem, objects)
        log("   %s %-28s %s" % (green("✔"), stem, grey("%d nodes -> %d msh, %d objects in world1\\%s.wld  (%.0fs)" % (
            len(nodes), len(built), len(objects), stem, time.time() - t0))))
    else:
        log("   %s %-28s %s" % (green("✔"), stem, grey("%d nodes -> %d msh in %s  (%.0fs)" % (
            len(nodes), len(built), out, time.time() - t0))))
        place_into_world(find_world(opts.world), _clean_name(stem, "scene"), objects, opts.merge, log)
    if getattr(scene, "post", None):
        try:
            scene.post(scene, out, dirs, C, opts, log)
        except Exception as e:
            log("   %s %s: %s" % (yellow("!"), type(e).__name__, e))
    _auto_merge(find_world(dirs["world1"]) if "world1" in dirs else find_world(opts.world), opts, log)
    for f_ in failed[:12]:
        log("       " + grey(f_))
    _report_textures(tex, log, stats, opts)
    return dict(msh=len(built), objects=len(objects), missing=0, failed=len(failed),
                textures=len(tex.missing))


def _report_textures(tex, log, stats, opts):
    if opts.shadows == "closed" and stats["open"]:
        log("   %s shadow volumes: %d closed meshes got sv_, %d open meshes were skipped"
            % (grey("i"), stats["sv"], stats["open"]))
    if tex.normal_count:
        log("   %s %d materials use a normal map (Normalmapped render type)" % (grey("i"), tex.normal_count))
    if tex.missing:
        items = sorted(tex.missing)
        log("   %s %d textures not found or not converted:" % (yellow("!"), len(items)))
        for s in items[:8]:
            log("       " + grey(s))
        if len(items) > 8:
            log("       " + grey("... and %d more (all listed in the log)" % (len(items) - 8)),
                plain="\n".join("       " + s for s in items[8:]))


def find_scene_files(paths):
    out = []
    for p in paths:
        if os.path.isfile(p):
            if p.lower().endswith(".bsp"):
                out.append(p)
            elif p.lower().endswith(JK_ARCHIVES):
                out += _jk_files_in(p)
            elif p.lower().endswith(SCENE_EXTS) or _is_tfu360_manifest(p) or _is_tfu2_lvl(p) or _is_rots_pak(p) or \
                    _is_frostbite_xml(p):
                out.append(p)
        elif os.path.isdir(p):
            for r, ds, fs in os.walk(p):
                ds[:] = [d for d in ds if d.lower() not in ("msh", "odf", "world1", "_mshify_glb")]
                for f in sorted(fs):
                    if f.lower().endswith(".bsp"):
                        out.append(os.path.join(r, f))
                        continue
                    if f.lower().endswith(JK_ARCHIVES):
                        out += _jk_files_in(os.path.join(r, f))
                        continue
                    if f.lower().endswith(SCENE_EXTS) or _is_tfu360_manifest(os.path.join(r, f)) or \
                            _is_tfu2_lvl(os.path.join(r, f)) or _is_rots_pak(os.path.join(r, f)):
                        out.append(os.path.join(r, f))
    # a .gltf next to a .glb of the same name, etc.: keep both, sorted
    return sorted(dict.fromkeys(out), key=lambda s: s.lower())


# ==========================================================================
# Characters: rigged models -> skinned .msh (game skeleton)
# ==========================================================================
# A character is a model with a skeleton and weighted vertices: TFU Wii .mdl
# files with a type-9 skeleton section, glTF files with a skin, FBX files with
# Skin / Cluster deformers. The msh layout follows the SWBF-msh-Blender-IO
# add-on: a DummyRoot null, hidden BONE models (MTYP 3) for the skeleton, and
# a SKIN model (MTYP 1) whose segments carry WGHT (4 x envelope index + weight
# per vertex) and whose GEOM ends with ENVL (the MNDX of each envelope bone).

MTYP_NULL, MTYP_SKIN, MTYP_BONE = 0, 1, 3


class Rig(object):
    """Bones in msh space (metres): names, parents (-1 = top), world bind
    positions and world bind rotations (3x3, column vectors)."""

    def __init__(self):
        self.names, self.parents, self.pos, self.rot = [], [], [], []


class SkinSegment(Segment):
    def __init__(self, material):
        Segment.__init__(self, material)
        self.weights = []

    def vertex(self, pos, nrm, uv, col, w=()):
        key = (pos, nrm, uv, col, w)
        i = self.keys.get(key)
        if i is None:
            i = self.keys[key] = len(self.positions)
            self.positions.append(pos)
            self.normals.append(nrm)
            self.uvs.append(uv)
            self.colors.append(col)
            self.weights.append(w)
        return i


class Character(object):
    def __init__(self, name):
        self.name = name
        self.rig = Rig()
        self.segments = []          # SkinSegments; weights are ((bone, weight), ...) by rig index
        self.materials = {}         # segment material -> msh material dict
        self.notes = []


def _quat_xyzw(R):
    w, x, y, z = _quat_from_matrix(R)
    return (x, y, z, w)


def _orthonormal(R):
    x = _unit((R[0][0], R[1][0], R[2][0]))
    y = (R[0][1], R[1][1], R[2][1])
    y = _unit(_sub(y, tuple(_dot(y, x) * k for k in x)))
    if y == (0.0, 0.0, 0.0) or x == (0.0, 0.0, 0.0):
        return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    z = _cross(x, y)
    return [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]]


def _norm_weights(w, limit=4):
    acc = {}
    for b, v in w:
        if v > 1e-4:
            acc[b] = acc.get(b, 0.0) + v
    items = sorted(acc.items(), key=lambda kv: -kv[1])[:limit]
    tot = sum(v for _, v in items)
    if tot <= 0:
        return ()
    return tuple((b, round(v / tot, 4)) for b, v in items)


def write_skinned_msh(path, ch):
    """Skinned msh: DummyRoot, bones, then the skin model."""
    rig = ch.rig
    used = sorted({b for s in ch.segments for w in s.weights for b, _ in w})
    env_index = {b: i for i, b in enumerate(used)}
    rigid = getattr(ch, "rigid", None) or []
    order = sorted({s.material for s in ch.segments} | {s.material for _, _, ss in rigid for s in ss})
    mat_index = {m: i for i, m in enumerate(order)}

    hedr = _Chunk("HEDR")
    msh2 = hedr.child("MSH2")
    sinf = msh2.child("SINF")
    sinf.child("NAME").string(ch.name)
    sinf.child("FRAM").raw(struct.pack("<iif", 0, 1, 29.97003))
    pts = [p for s in ch.segments for p in s.positions] or [(0.0, 0.0, 0.0)]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    ctr = [(a + b) / 2 for a, b in zip(lo, hi)]
    ext = [(b - a) / 2 for a, b in zip(lo, hi)]
    sinf.child("BBOX").f32(0.0, 0.0, 0.0, 1.0, *ctr).f32(*ext).f32(math.sqrt(sum(e * e for e in ext)))
    matl = msh2.child("MATL").u32(len(order))
    for m in order:
        md = ch.materials.get(m) or {"tex0": "white.tga", "tex1": "", "flags": 0, "rendertype": 0}
        matd = matl.child("MATD")
        matd.child("NAME").string(m)
        matd.child("DATA").f32(1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 50.0)
        dat = md.get("data") or (0, 0)
        matd.child("ATRB").u8(md["flags"], md["rendertype"], int(dat[0]), int(dat[1]))
        matd.child("TX0D").string(md["tex0"])
        if md["tex1"]:
            matd.child("TX1D").string(md["tex1"])

    mndx = {}
    models = [("DummyRoot", MTYP_NULL, "", False, None)]
    types = getattr(rig, "types", None)
    for i, n in enumerate(rig.names):
        models.append((n, types[i] if types else MTYP_BONE,
                       rig.names[rig.parents[i]] if rig.parents[i] >= 0 else "DummyRoot", True, i))
    skin_name = ch.name if ch.name not in rig.names and ch.name != "DummyRoot" else ch.name + "_skin"
    models.append((skin_name, MTYP_SKIN, "DummyRoot", False, "skin"))
    for rname, bone, _ in rigid:
        models.append((rname, 4, rig.names[bone], False, ("rigid", len(models))))
    rigid_by = {r[0]: r for r in rigid}
    for k, m in enumerate(models):
        mndx[m[0]] = k + 1

    for k, (name, mtyp, parent, hidden, ref) in enumerate(models):
        modl = msh2.child("MODL")
        modl.child("MTYP").u32(mtyp)
        modl.child("MNDX").u32(k + 1)
        modl.child("NAME").string(name)
        if parent:
            modl.child("PRNT").string(parent)
        if hidden:
            modl.child("FLGS").u32(1)
        if isinstance(ref, int):
            # local bind transform relative to the parent bone
            p = rig.parents[ref]
            R = rig.rot[ref]
            t = rig.pos[ref]
            if p >= 0:
                Pi = m3_T(rig.rot[p])                       # inverse of a rotation
                R = m3_mul(Pi, R)
                t = m3_vec(Pi, _sub(t, rig.pos[p]))
            x, y, z, w = _quat_xyzw(R)
            modl.child("TRAN").f32(1, 1, 1, x, y, z, w, *t)
        else:
            modl.child("TRAN").f32(1, 1, 1, 0, 0, 0, 1, 0, 0, 0)
        if isinstance(ref, tuple) and ref[0] == "rigid":
            _, bone, rsegs = rigid_by[name]
            Rt, tw = m3_T(rig.rot[bone]), rig.pos[bone]
            local = []
            for sg in rsegs:
                ls = Segment(sg.material)
                ls.positions = [tuple(round(c, 6) for c in m3_vec(Rt, _sub(p, tw))) for p in sg.positions]
                ls.normals = [tuple(round(c, 5) for c in m3_vec(Rt, n)) for n in sg.normals]
                ls.uvs, ls.colors, ls.tris = list(sg.uvs), [None] * len(sg.positions), list(sg.tris)
                local.append(ls)
            _write_geometry(modl, local, mat_index)
            continue
        if ref != "skin":
            continue
        geom = modl.child("GEOM")
        geom.child("BBOX").f32(*_bbox11(p for seg in ch.segments for p in seg.positions))
        for seg in ch.segments:
            segm = geom.child("SEGM")
            segm.child("MATI").u32(mat_index[seg.material])
            segm.child("POSL").u32(len(seg.positions)).f32(*[c for p in seg.positions for c in p])
            wg = segm.child("WGHT").u32(len(seg.weights))
            for w in seg.weights:
                w = list(w)[:4] + [(None, 0.0)] * (4 - min(len(w), 4))
                for b, v in w:
                    wg.raw(struct.pack("<if", env_index[b] if b is not None else 0, v))
            segm.child("NRML").u32(len(seg.normals)).f32(*[c for n in seg.normals for c in n])
            if seg.colors and seg.colors[0] is not None:
                segm.child("CLRL").u32(len(seg.colors), *[_pack_color(c) for c in seg.colors])
            segm.child("UV0L").u32(len(seg.uvs)).f32(*[c for uv in seg.uvs for c in uv])
            ndxl = segm.child("NDXL").u32(len(seg.tris))
            for t in seg.tris:
                ndxl.u16(3, *t)
            segm.child("NDXT").u32(len(seg.tris)).u16(*[i for t in seg.tris for i in t])
            flat = []
            for s in _stripify(seg.tris):
                flat += [s[0] | 0x8000, s[1] | 0x8000] + s[2:]
            segm.child("STRP").u32(len(flat)).u16(*flat)
        geom.child("ENVL").u32(len(used), *[mndx[rig.names[b]] for b in used])
    hedr.child("CL1L")
    with open(path, "wb") as f:
        f.write(hedr.encode())
    return len(used)


# ---- TFU Wii characters --------------------------------------------------------

def tfu_bone_names(model, folder, index=None):
    """Names and parents from an .anm whose skeleton matches the model (same
    bone count, bind positions within 1 unit), searched in the model's folder
    (and the archives of an AssetIndex)."""
    n = len(model.bones)
    cands = []
    for d in {folder, os.path.dirname(folder)}:
        try:
            cands += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(".anm")]
        except OSError:
            pass
    for f in cands:
        try:
            data = open(f, "rb").read()
            if len(data) < 0x40 or data[:4] not in (b"3MNA", b"ANM3") or data[4] != n:
                continue
            names, parents, ok = [], [], True
            for b in range(n):
                o = 0x20 + b * 32
                pos = struct.unpack_from(">3f", data, o)
                if math.sqrt(sum((p - q) ** 2 for p, q in zip(pos, model.bones[b][3]))) > 1.0:
                    ok = False
                    break
                names.append(_cstr(data, struct.unpack_from(">I", data, o + 0x10)[0]) or "bone%02d" % b)
                par = data[o + 0x16]
                parents.append(-1 if par == 0xFF or par >= n else par)
            if ok:
                return names, parents, os.path.basename(f)
        except (OSError, struct.error):
            continue
    # no animation file: nearest earlier bone as parent (keeps a usable tree)
    return ["bone%02d" % i for i in range(n)], [-1] + [0] * (n - 1), None


def tfu_character(mdl_path, mdg_path, textures, unit, colors):
    model = parse_model(open(mdl_path, "rb").read() if mdl_path else None, open(mdg_path, "rb").read())
    if not model.bones:
        return None
    name = _clean_name(os.path.splitext(os.path.basename(mdg_path))[0], "character")
    ch = Character(name)
    names, parents, src = tfu_bone_names(model, os.path.dirname(mdg_path))
    if src is None:
        ch.notes.append("no matching .anm found next to the model: bones are named bone00.. and "
                        "hang off the first bone")
    else:
        ch.notes.append("bone names from %s" % src)
    rig = ch.rig
    rig.names = [_clean_name(n, "bone%02d" % i) for i, n in enumerate(names)]
    rig.parents = parents
    # TFU bind convention (as in the .anm): identity rotations at the bind positions
    rig.pos = [tuple(c * unit for c in b[3]) for b in model.bones]
    rig.rot = [[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]] for _ in model.bones]
    current = {}
    for sm in model.submeshes:
        if not sm.tris or _is_extra_part(sm):
            continue
        mat = sm.material or sm.name
        for tri in sm.tris:
            seg = current.get(mat)
            if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                seg = current[mat] = SkinSegment(mat)
                ch.segments.append(seg)
            ids = []
            for pi, ni, ci, ui in tri:
                p = sm.positions[pi]
                pos = (round(p[0] * unit, 6), round(p[1] * unit, 6), round(p[2] * unit, 6))
                n = sm.normals[ni] if ni < len(sm.normals) else (0.0, 1.0, 0.0)
                n = _unit(n)
                nrm = (round(n[0], 5), round(n[1], 5), round(n[2], 5)) if n != (0.0, 0.0, 0.0) else (0.0, 1.0, 0.0)
                u, v = sm.uvs[ui] if sm.uvs and ui < len(sm.uvs) else (0.0, 0.0)
                col = tuple(round(c, 4) for c in sm.colors[ci]) if colors and sm.colors and ci < len(sm.colors) else None
                w = sm.weights[pi] if pi < len(sm.weights) else None
                w = _norm_weights(zip(*w)) if w else ((0, 1.0),)
                ids.append(seg.vertex(pos, nrm, (round(u, 6), round(1.0 - v, 6)), col, w))
            if len(set(ids)) == 3:
                seg.tris.append(tuple(ids))
    ch.segments = [s for s in ch.segments if s.tris]
    for s in ch.segments:
        if any(c is not None for c in s.colors):
            s.colors = [c if c is not None else (1.0, 1.0, 1.0, 1.0) for c in s.colors]
        else:
            s.colors = [None] * len(s.positions)
    for s in ch.segments:
        ch.materials[s.material] = textures.for_material(s.material)
    return ch


def is_tfu_character(mdl_path):
    """Quick check: does this .mdl have a skeleton section (type 9)?"""
    try:
        mdg = os.path.splitext(mdl_path)[0] + ".mdg"
        for cand in (mdg, mdg[:-4] + ".MDG"):
            if os.path.exists(cand):
                return bool(parse_model(open(mdl_path, "rb").read(), open(cand, "rb").read()).bones)
    except Exception:
        pass
    return False


# ---- rigged glTF / FBX ------------------------------------------------------------

def _rig_from_world(names, parents, worlds, C):
    """Rig from file-space bone world matrices (4x4) through the 3x3 C."""
    rig = Rig()
    Ci = m3_inv(C)
    rig.names = [_clean_name(n, "bone%02d" % i) for i, n in enumerate(names)]
    seen = {}
    for i, n in enumerate(rig.names):           # bone names must be unique
        if n.lower() in seen:
            rig.names[i] = "%s_%d" % (n, i)
        seen[rig.names[i].lower()] = True
    rig.parents = parents
    for W in worlds:
        rig.pos.append(m3_vec(C, (W[0][3], W[1][3], W[2][3])))
        rig.rot.append(_orthonormal(m3_mul(m3_mul(C, m4_lin(W)), Ci)))
    return rig


def _skinned_segments(ch, corners_by_mat, C, uv_flip, colors, mat_names):
    """corners: (pos, nrm, uv, col, weights) in file space (bind pose)."""
    flip = m3_det(C) < 0
    nmat = m3_T(m3_inv(C))
    current = {}
    for mat in sorted(corners_by_mat, key=str):
        mname = mat_names.get(mat, _clean_name(str(mat), "material"))
        for tri in corners_by_mat[mat]:
            seg = current.get(mname)
            if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                seg = current[mname] = SkinSegment(mname)
                ch.segments.append(seg)
            ps = [m3_vec(C, c[0]) for c in tri]
            fn = _face_normal(*ps)
            ids = []
            for c, p in zip(tri, ps):
                n = _unit(m3_vec(nmat, c[1])) if c[1] is not None else fn
                if n == (0.0, 0.0, 0.0):
                    n = fn
                uv = (0.0, 0.0)
                if c[2] is not None:
                    uv = (round(c[2][0], 6), round(1.0 - c[2][1] if uv_flip else c[2][1], 6))
                col = tuple(round(min(max(float(x), 0.0), 1.0), 4) for x in c[3][:4]) if colors and c[3] else None
                ids.append(seg.vertex(tuple(round(v, 6) for v in p), tuple(round(v, 5) for v in n), uv, col,
                                      _norm_weights(c[4]) or ((0, 1.0),)))
            if len(set(ids)) == 3:
                seg.tris.append((ids[0], ids[2], ids[1]) if flip else tuple(ids))
    ch.segments = [s for s in ch.segments if s.tris]
    for s in ch.segments:
        if any(c is not None for c in s.colors):
            s.colors = [c if c is not None else (1.0, 1.0, 1.0, 1.0) for c in s.colors]
        else:
            s.colors = [None] * len(s.positions)


def gltf_characters(path, opts):
    """Rigged meshes of a glTF / GLB file: [(name, rig_world, corners_by_mat, joints)]."""
    sc = read_gltf(path)               # materials, axes
    raw = open(path, "rb").read()
    bin_chunk = None
    if raw[:4] == b"glTF":
        o, doc = 12, None
        while o + 8 <= len(raw):
            n, kind = struct.unpack_from("<II", raw, o)
            if kind == 0x4E4F534A:
                doc = json.loads(raw[o + 8:o + 8 + n].decode("utf-8"))
            elif kind == 0x004E4942:
                bin_chunk = raw[o + 8:o + 8 + n]
            o += 8 + n
    else:
        doc = json.loads(raw.decode("utf-8-sig"))
    if not doc.get("skins"):
        return sc, []
    buffers = []
    for b in doc.get("buffers", []):
        uri = b.get("uri")
        if uri is None:
            buffers.append(bin_chunk or b"")
        elif uri.startswith("data:"):
            import base64
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            buffers.append(open(os.path.join(sc.folder, unquote(uri)), "rb").read())

    def acc(ai):
        a = doc["accessors"][ai]
        fmt, size, norm = _GL_COMP[a["componentType"]]
        n = _GL_TYPE[a["type"]]
        v = doc["bufferViews"][a["bufferView"]]
        b = buffers[v["buffer"]]
        o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride") or size * n
        row = struct.Struct("<%d%s" % (n, fmt))
        out = [row.unpack_from(b, o + i * stride) for i in range(a["count"])]
        if a.get("normalized") and norm:
            out = [tuple(c / norm for c in r) for r in out]
        return out

    nodes = doc.get("nodes", [])
    parent_of = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent_of[c] = i
    mat_names = []
    for i, m in enumerate(doc.get("materials", [])):
        name = m.get("name") or "material_%d" % i
        if name in mat_names:
            name = "%s_%d" % (name, i)
        mat_names.append(name)
    out = []
    for ni, n in enumerate(nodes):
        if "skin" not in n or "mesh" not in n:
            continue
        skin = doc["skins"][n["skin"]]
        joints = skin["joints"]
        if "inverseBindMatrices" in skin:
            ibm = [[[m[c * 4 + r] for c in range(4)] for r in range(4)] for m in acc(skin["inverseBindMatrices"])]
        else:
            ibm = [m4_ident() for _ in joints]
        worlds = [m4_inv(m) for m in ibm]
        jset = {j: k for k, j in enumerate(joints)}
        parents = []
        for j in joints:
            p = parent_of.get(j)
            while p is not None and p not in jset:
                p = parent_of.get(p)
            parents.append(jset[p] if p is not None else -1)
        names = [nodes[j].get("name") or "joint%d" % k for k, j in enumerate(joints)]
        by_mat = {}
        for prim in doc["meshes"][n["mesh"]].get("primitives", []):
            at = prim.get("attributes", {})
            if prim.get("mode", 4) != 4 or "POSITION" not in at:
                continue
            P = acc(at["POSITION"])
            N = acc(at["NORMAL"]) if "NORMAL" in at else None
            T = acc(at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
            Cl = acc(at["COLOR_0"]) if "COLOR_0" in at else None
            J = acc(at["JOINTS_0"]) if "JOINTS_0" in at else None
            Wt = acc(at["WEIGHTS_0"]) if "WEIGHTS_0" in at else None
            if J and "JOINTS_1" in at:
                J = [a + b for a, b in zip(J, acc(at["JOINTS_1"]))]
                Wt = [a + b for a, b in zip(Wt, acc(at["WEIGHTS_1"]))]
            idx = [i[0] for i in acc(prim["indices"])] if "indices" in prim else list(range(len(P)))
            mi = prim.get("material")
            mat = mat_names[mi] if mi is not None else "default"
            for k in range(0, len(idx) - 2, 3):
                tri = []
                for i in idx[k:k + 3]:
                    w = list(zip(J[i], Wt[i])) if J and Wt else [(0, 1.0)]
                    tri.append((tuple(P[i]), tuple(N[i]) if N else None, tuple(T[i]) if T else None,
                                (tuple(Cl[i]) + (1.0,))[:4] if Cl else None, w))
                by_mat.setdefault(mat, []).append(tuple(tri))
        out.append((n.get("name") or doc["meshes"][n["mesh"]].get("name") or "character",
                    names, parents, worlds, by_mat))
    return sc, out


def fbx_characters(path, opts):
    """Rigged meshes of an FBX file (Skin deformer + Clusters)."""
    sc = read_fbx(path)
    data = open(path, "rb").read()
    root = _fbx_binary(data)[0] if data[:18] == b"Kaydara FBX Binary" else _fbx_ascii(data.decode("utf-8", "replace"))
    objects = root.find("Objects")
    objs = {o.props[0]: o for o in objects.children if o.props}
    links = root.find("Connections")
    kids, par = {}, {}
    for c in (links.all("C") if links else []):
        if len(c.props) >= 3:
            kids.setdefault(c.props[2], []).append(c.props[1])
            par.setdefault(c.props[1], []).append(c.props[2])

    def mat16(node, key):
        n = node.find(key)
        if n is None or not n.props or len(n.props[0]) < 16:
            return None
        v = n.props[0]
        return [[float(v[c * 4 + r]) for c in range(4)] for r in range(4)]

    models = {i: o for i, o in objs.items() if o.name == "Model"}
    out = []
    for gid, g in objs.items():
        if g.name != "Geometry":
            continue
        skins = [s for s in kids.get(gid, []) if s in objs and objs[s].name == "Deformer"
                 and len(objs[s].props) > 2 and objs[s].props[2] == "Skin"]
        if not skins:
            continue
        clusters = [c for c in kids.get(skins[0], []) if c in objs and objs[c].name == "Deformer"]
        bones, worlds, vweights, xforms = [], [], {}, []
        for cid in clusters:
            cl = objs[cid]
            bone = [m for m in kids.get(cid, []) if m in models]
            if not bone:
                continue
            link = mat16(cl, "TransformLink")
            if link is None:
                continue
            xforms.append(mat16(cl, "Transform") or m4_ident())
            k = len(bones)
            bones.append(bone[0])
            worlds.append(link)
            ix = cl.find("Indexes")
            wt = cl.find("Weights")
            if ix is not None and wt is not None and ix.props and wt.props:
                for i, w in zip(ix.props[0], wt.props[0]):
                    vweights.setdefault(i, []).append((k, w))
        if not bones:
            continue
        # Mesh bind matrix. Autodesk files: every cluster's Transform is the mesh's
        # bind matrix. Blender files: Transform is the mesh in the bone's space,
        # so TransformLink * Transform is the mesh's bind matrix for every cluster.
        def close(a, b):
            return all(abs(a[r][c] - b[r][c]) < 1e-4 * max(1.0, abs(b[r][c])) for r in range(4) for c in range(4))
        linked = [m4_mul(l, t) for l, t in zip(worlds, xforms)]
        if len(xforms) > 1 and all(close(x, xforms[0]) for x in xforms) and not all(close(x, linked[0]) for x in linked):
            mesh_bind = xforms[0]
        elif all(close(x, linked[0]) for x in linked):
            mesh_bind = linked[0]
        else:
            mesh_bind = xforms[0]
        # parents: nearest ancestor model that is also a skinned bone
        bset = {b: k for k, b in enumerate(bones)}
        parents = []
        for b in bones:
            p = next((x for x in par.get(b, []) if x in models), None)
            while p is not None and p not in bset:
                p = next((x for x in par.get(p, []) if x in models), None)
            parents.append(bset[p] if p is not None else -1)
        names = [_fbx_name(models[b].props[1]) if len(models[b].props) > 1 else "bone" for b in bones]
        # geometry corners with control-point weights
        vn, pn = g.find("Vertices"), g.find("PolygonVertexIndex")
        vals = vn.props[0]
        V = [(vals[i], vals[i + 1], vals[i + 2]) for i in range(0, len(vals) - 2, 3)]
        Vb = [tuple(m3_vec(m4_lin(mesh_bind), v)[k] + mesh_bind[k][3] for k in range(3)) for v in V]
        nb = m3_T(m3_inv(m4_lin(mesh_bind)))
        PV = pn.props[0]
        nl = _layer_get(g.find("LayerElementNormal"), "Normals", ("NormalsIndex", "NormalIndex"), 3)
        ul = _layer_get(g.find("LayerElementUV"), "UV", ("UVIndex",), 2)
        cl_ = _layer_get(g.find("LayerElementColor"), "Colors", ("ColorIndex",), 4)
        ml = g.find("LayerElementMaterial")
        mat_map, mat_idx = "AllSame", [0]
        if ml is not None:
            mm = ml.find("MappingInformationType")
            mat_map = mm.props[0] if mm and mm.props else "AllSame"
            mi = ml.find("Materials")
            mat_idx = mi.props[0] if mi is not None and mi.props else [0]
        owner = next((m for m in par.get(gid, []) if m in models), None)
        mats = [_fbx_name(objs[c].props[1]) for c in kids.get(owner, []) if c in objs and objs[c].name == "Material"]
        by_mat = {}
        start = 0
        poly = 0
        for k, v in enumerate(PV):
            if v >= 0:
                continue
            corners = []
            for c in range(start, k + 1):
                vi = PV[c] if PV[c] >= 0 else ~PV[c]
                n = _layer_value(nl, poly, c, vi)
                corners.append((Vb[vi], m3_vec(nb, n) if n else None, _layer_value(ul, poly, c, vi),
                                _layer_value(cl_, poly, c, vi), vweights.get(vi, [(0, 1.0)])))
            slot = mat_idx[0] if (mat_map == "AllSame" or not mat_idx) else (mat_idx[poly] if poly < len(mat_idx) else 0)
            mat = mats[slot] if 0 <= slot < len(mats) else "default"
            for i in range(1, len(corners) - 1):
                by_mat.setdefault(mat, []).append((corners[0], corners[i], corners[i + 1]))
            start = k + 1
            poly += 1
        name = _fbx_name(models[owner].props[1]) if owner in models else _fbx_name(g.props[1])
        out.append((name, names, parents, worlds, by_mat))
    return sc, out


def scene_characters(path, opts, tex):
    """Characters from a rigged glTF / FBX file."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".gltf", ".glb"):
        sc, found = gltf_characters(path, opts)
    elif ext == ".fbx":
        sc, found = fbx_characters(path, opts)
    else:
        return []
    B = scene_axes(sc, opts.up)
    k = sc.unit * opts.scale
    C = [[v * k for v in row] for row in m3_mul(_BLEND_TO_MSH, B)]
    mat_names = {m: _clean_name(str(m), "material") for m in sc.materials}
    stem = _clean_name(os.path.splitext(os.path.basename(path))[0], "character")
    chars = []
    for i, (name, bnames, parents, worlds, by_mat) in enumerate(found):
        ch = Character(stem if len(found) == 1 else "%s_%s" % (stem, _clean_name(name)))
        ch.rig = _rig_from_world(bnames, parents, worlds, C)
        _skinned_segments(ch, by_mat, C, sc.uv_flip, opts.colors, mat_names)
        for s in ch.segments:
            orig = next((m for m, v in mat_names.items() if v == s.material), s.material)
            ch.materials[s.material] = tex.for_material(sc.materials.get(orig) or SceneMaterial(s.material))
        chars.append(ch)
    return chars


def find_characters(paths):
    """TFU .mdl files with a skeleton, and glTF / FBX files with skins."""
    out = []
    for p in paths:
        files = [p] if os.path.isfile(p) else [os.path.join(r, f) for r, ds, fs in os.walk(p)
                                                for f in sorted(fs)]
        for f in files:
            low = f.lower()
            if low.endswith(".mdl"):
                if is_tfu_character(f):
                    out.append(f)
            elif low.endswith((".gltf", ".glb")):
                try:
                    raw = open(f, "rb").read()
                    if raw[:4] == b"glTF":
                        n = struct.unpack_from("<I", raw, 12)[0]
                        doc = json.loads(raw[20:20 + n].decode("utf-8"))
                    else:
                        doc = json.loads(raw.decode("utf-8-sig"))
                    if doc.get("skins"):
                        out.append(f)
                except Exception:
                    pass
            elif low.endswith(".fbx"):
                try:
                    raw = open(f, "rb").read()
                    if b"Cluster" in raw and (b"Skin" in raw):
                        out.append(f)
                except OSError:
                    pass
    return sorted(dict.fromkeys(out), key=lambda s: s.lower())


# ==========================================================================
# Force Unleashed (Xbox 360) players: LevelPacks\player\*.actor.xml_x360.lp -> SWBF2 soldier msh rigged to the
# stock SWBF2 skeleton (so the game's own animation banks play on them), textures, low-res model, odf
# ==========================================================================
# the stock soldier skeleton (assets\Animations\SoldierAnimationBank\human_0\basepose.msh): name, parent, MTYP,
# local rotation (x, y, z, w) and position
SWBF2_SOLDIER_SKELETON = [
    ('bone_root', '', 4, (-0.0, -0.0, -0.0, 1.0, 0.0, 1.159374, 0.0)),
    ('root_a_spine', 'bone_root', 0, (-0.0, 0.707107, -0.0, 0.707107, 0.0, 0.0, 0.0)),
    ('bone_a_spine', 'root_a_spine', 3, (-0.0, -0.0, 0.67581, 0.737075, 0.0, 0.0, 0.0)),
    ('bone_b_spine', 'bone_a_spine', 3, (-0.0, -0.0, 0.016106, 0.99987, 0.163415, -8e-06, -0.0)),
    ('bone_ribcage', 'bone_b_spine', 3, (-0.0, -0.0, 0.03834, 0.999265, 0.159204, -2.7e-05, -0.0)),
    ('eff_ribcage', 'bone_ribcage', 0, (-0.0, -0.0, -0.0, 1.0, 0.235115, -7.5e-05, -0.0)),
    ('root_l_clavicle', 'eff_ribcage', 0, (-0.707066, 0.007593, -0.707066, -0.007593, -0.0, 0.0, -0.0)),
    ('bone_l_clavicle', 'root_l_clavicle', 3, (-0.008588, 0.141359, 0.058541, 0.988189, 0.0, 0.0, 0.0)),
    ('eff_l_clavicle', 'bone_l_clavicle', 0, (-0.0, -0.0, -0.0, 1.0, 0.240102, 8.1e-05, 8e-05)),
    ('root_l_upperarm', 'eff_l_clavicle', 0, (0.008399, -0.141045, -0.058668, 0.988228, 0.0, 0.0, -0.0)),
    ('bone_l_upperarm', 'root_l_upperarm', 3, (0.002685, 0.023236, 0.114763, 0.993117, 0.0, 0.0, 0.0)),
    ('bone_l_forearm', 'bone_l_upperarm', 3, (-0.0, -0.0, -0.251155, 0.967947, 0.240162, -2.1e-05, -7.9e-05)),
    ('eff_l_forearm', 'bone_l_forearm', 0, (-0.0, -0.0, -0.0, 1.0, 0.303566, 6.4e-05, -9.9e-05)),
    ('root_l_hand', 'eff_l_forearm', 0, (0.003237, -0.023166, 0.138342, 0.990108, 0.0, 0.0, 0.0)),
    ('bone_l_hand', 'root_l_hand', 0, (0.003956, 0.000618, -0.136104, 0.990687, 0.0, 0.0, 0.0)),
    ('eff_l_hand', 'bone_l_hand', 0, (-0.0, -0.0, -0.0, 1.0, 0.127133, 0.0, 0.0)),
    ('root_r_clavicle', 'eff_ribcage', 0, (-0.707066, 0.007593, 0.707066, 0.007593, -0.0, 0.0, 0.0)),
    ('bone_r_clavicle', 'root_r_clavicle', 3, (0.008588, -0.141359, 0.058541, 0.988189, 0.0, 0.0, 0.0)),
    ('eff_r_clavicle', 'bone_r_clavicle', 0, (-0.0, -0.0, -0.0, 1.0, 0.240102, 8.1e-05, -8e-05)),
    ('root_r_upperarm', 'eff_r_clavicle', 0, (-0.008398, 0.141045, -0.058668, 0.988228, 0.0, 0.0, 0.0)),
    ('bone_r_upperarm', 'root_r_upperarm', 3, (-0.002685, -0.023236, 0.114763, 0.993117, 0.0, 0.0, 0.0)),
    ('bone_r_forearm', 'bone_r_upperarm', 3, (0.0, 0.0, -0.251155, 0.967947, 0.240162, -2.1e-05, 7.9e-05)),
    ('eff_r_forearm', 'bone_r_forearm', 0, (-0.0, -0.0, -0.0, 1.0, 0.303566, 6.4e-05, 9.9e-05)),
    ('root_r_hand', 'eff_r_forearm', 0, (-0.003237, 0.023166, 0.138342, 0.990108, -0.0, -0.0, 0.0)),
    ('bone_r_hand', 'root_r_hand', 0, (-0.002384, -0.000447, -0.136102, 0.990692, 0.0, 0.0, 0.0)),
    ('eff_r_hand', 'bone_r_hand', 0, (-0.0, -0.0, -0.0, 1.0, 0.127133, -0.0, -0.0)),
    ('hp_weapons', 'bone_r_hand', 0, (-0.735626, 0.092735, -0.668034, 0.063125, 0.166233, -0.066317, 0.006925)),
    ('root_neck', 'eff_ribcage', 0, (-0.0, -0.0, -0.714927, 0.699199, -0.0, 0.0, -0.0)),
    ('bone_neck', 'root_neck', 3, (-0.0, -0.0, 0.785269, 0.619154, 0.0, 0.0, 0.0)),
    ('bone_head', 'bone_neck', 3, (-0.0, -0.0, -0.117461, 0.993077, 0.131129, 0.0, 0.0)),
    ('eff_head', 'bone_head', 0, (-0.0, -0.0, -0.0, 1.0, 0.199974, 0.0, 0.0)),
    ('bone_pelvis', 'bone_root', 3, (-0.0, -0.0, -0.0, 1.0, 0.0, -0.000114, 0.0)),
    ('root_r_thigh', 'bone_pelvis', 0, (-0.0, 0.707107, -0.0, 0.707107, -0.09428, -0.104937, 0.009118)),
    ('bone_r_thigh', 'root_r_thigh', 3, (0.056249, 0.054752, -0.716047, 0.693625, 0.0, 0.0, 0.0)),
    ('bone_r_calf', 'bone_r_thigh', 3, (0.000304, -0.000111, 0.130782, 0.991411, 0.48, 8e-06, 3.6e-05)),
    ('eff_r_calf', 'bone_r_calf', 0, (-0.0, -0.0, -0.0, 1.0, 0.47, -0.000171, -6e-05)),
    ('root_r_foot', 'eff_r_calf', 0, (-0.48232, 0.519451, 0.393136, 0.585647, -0.0, -0.0, 0.0)),
    ('bone_r_foot', 'root_r_foot', 3, (-0.710197, 0.224556, 0.636133, -0.20132, 0.0, 0.0, 0.0)),
    ('bone_r_toe', 'bone_r_foot', 3, (0.000186, -0.00017, -0.303308, 0.952893, 0.165, -5.7e-05, 8e-06)),
    ('eff_r_toe', 'bone_r_toe', 0, (-0.0, -0.0, -0.0, 1.0, 0.1, -2e-06, -3.4e-05)),
    ('root_l_thigh', 'bone_pelvis', 0, (-0.0, 0.707107, -0.0, 0.707107, 0.09428, -0.104937, 0.009118)),
    ('bone_l_thigh', 'root_l_thigh', 3, (-0.056249, -0.054752, -0.716047, 0.693625, 0.0, 0.0, 0.0)),
    ('bone_l_calf', 'bone_l_thigh', 3, (-0.000304, 0.000111, 0.130782, 0.991411, 0.48, 8e-06, -3.6e-05)),
    ('eff_l_calf', 'bone_l_calf', 0, (-0.0, -0.0, -0.0, 1.0, 0.47, -0.000171, 6e-05)),
    ('root_l_foot', 'eff_l_calf', 0, (0.482321, -0.51945, 0.393137, 0.585647, 0.0, -0.0, 0.0)),
    ('bone_l_foot', 'root_l_foot', 3, (-0.710197, 0.224556, -0.636133, 0.20132, 0.0, 0.0, 0.0)),
    ('bone_l_toe', 'bone_l_foot', 3, (-0.000186, 0.00017, -0.303308, 0.952893, 0.165, -5.7e-05, -8e-06)),
    ('eff_l_toe', 'bone_l_toe', 0, (-0.0, -0.0, -0.0, 1.0, 0.1, -2e-06, 3.4e-05)),
]
# TFU bone (name without [n], case-insensitive) -> SWBF2 bone that gets its weights
TFU_TO_SWBF2 = [
    (r"^(root|collision|trajectory|reference|origin)", "bone_root"),
    (r"^(hips|pelvis)", "bone_pelvis"),
    (r"^spine\[0\]", "bone_a_spine"), (r"^spine\[[12]\]", "bone_b_spine"),
    (r"^(spine|chest|collar|cloak|cape|backpack|holster\[2\])", "bone_ribcage"),
    (r"^neck\[[01]\]", "bone_neck"), (r"^(neck|head|jaw|eye|brow|lip|mouth|tongue|face|hair|helmet)", "bone_head"),
    (r"^([lr])(shoulder|scapula|clavicle)", "bone_%s_clavicle"),
    (r"^([lr])upperarm", "bone_%s_upperarm"), (r"^([lr])(lowerarm|forearm|elbow)", "bone_%s_forearm"),
    (r"^([lr])(hand|metathumb|metaindex|metamiddle|metaring|metapinky|thumb|index|middle|ring|pinky|finger|weapon|"
     r"wrist|palm)", "bone_%s_hand"),
    (r"^([lr])(upperleg|thigh)", "bone_%s_thigh"), (r"^([lr])(lowerleg|calf|knee)", "bone_%s_calf"),
    (r"^([lr])foot\[0\]", "bone_%s_foot"), (r"^([lr])(foot|toe)", "bone_%s_toe"),
    (r"^holster\[1\]", "bone_l_thigh"), (r"^holster\[0\]", "bone_r_thigh"),
]
# SWBF2 bone -> (TFU head bone, TFU tail bone) whose direction / length it takes; None tail = position only
TFU_SEGMENTS = {
    "bone_a_spine": ("spine[0]", "spine[1]", "bone_b_spine"), "bone_b_spine": ("spine[1]", "spine[3]", "bone_ribcage"),
    "bone_ribcage": ("spine[3]", "neck[0]", "eff_ribcage"), "bone_neck": ("neck[0]", "neck[2]", "bone_head"),
    "bone_%s_clavicle": ("%sShoulder[0]", "%sUpperArm[0]", "bone_%s_upperarm"),
    "bone_%s_upperarm": ("%sUpperArm[0]", "%sLowerArm[0]", "bone_%s_forearm"),
    "bone_%s_forearm": ("%sLowerArm[0]", "%sHand[0]", "bone_%s_hand"),
    "bone_%s_hand": ("%sHand[0]", "%sMiddle[0]", "eff_%s_hand"),
    "bone_%s_thigh": ("%sUpperLeg[0]", "%sLowerLeg[0]", "bone_%s_calf"),
    "bone_%s_calf": ("%sLowerLeg[0]", "%sFoot[0]", "bone_%s_foot"),
    "bone_%s_foot": ("%sFoot[0]", "%sFoot[1]", "bone_%s_toe"),
}
TFU_POINT_BONES = {"bone_root": "root[1]", "bone_pelvis": "hips[0]", "bone_head": "neck[2]", "bone_l_toe": "lFoot[1]",
                   "bone_r_toe": "rFoot[1]"}


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _q_to_m3(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def swbf2_soldier_rig():
    """Rig of the stock soldier skeleton (world bind positions / rotations) + MTYP per node."""
    rig = Rig()
    idx = {}
    rig.types = []
    for name, parent, mtyp, tr in SWBF2_SOLDIER_SKELETON:
        R, t = _q_to_m3(tr[:4]), tr[4:]
        p = idx.get(parent, -1)
        if p >= 0:
            R = m3_mul(rig.rot[p], R)
            t = _add(rig.pos[p], m3_vec(rig.rot[p], t))
        idx[name] = len(rig.names)
        rig.names.append(name)
        rig.parents.append(p)
        rig.pos.append(tuple(t))
        rig.rot.append(R)
        rig.types.append(mtyp)
    return rig


def _rot_between(a, b):
    a, b = _unit(a), _unit(b)
    c = _dot(a, b)
    v = _cross(a, b)
    s = math.sqrt(_dot(v, v))
    if s < 1e-8:
        if c > 0:
            return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
        ax = _unit(_cross(a, (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)))
        return [[2 * ax[i] * ax[j] - (1.0 if i == j else 0.0) for j in range(3)] for i in range(3)]
    k = (1 - c) / (s * s)
    vx = [[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]]
    vx2 = m3_mul(vx, vx)
    return [[(1.0 if i == j else 0.0) + vx[i][j] + vx2[i][j] * k for j in range(3)] for i in range(3)]


def _tfu_map_bone(name):
    for pat, tgt in TFU_TO_SWBF2:
        m = re.match(pat, name, re.I)
        if m:
            return tgt % m.group(1).lower() if "%s" in tgt else tgt
    return None


class _Xf(object):
    """v -> H + R (v - h) with a stretch k along the unit axis u (TFU bind -> SWBF2 bind of one bone)."""

    def __init__(self, h, H, R=None, u=None, k=1.0, g=1.0):
        self.h, self.H, self.R, self.u, self.k, self.g = h, H, R or [[1, 0, 0], [0, 1, 0], [0, 0, 1]], u, k, g

    def p(self, v):
        d = _sub(v, self.h)
        if self.u is not None:
            along = _dot(d, self.u)
            d = _add(tuple(c * self.g for c in _sub(d, tuple(along * c for c in self.u))),
                     tuple(along * self.k * c for c in self.u))
        else:
            d = tuple(c * self.g for c in d)
        return _add(self.H, m3_vec(self.R, d))

    def n(self, v):
        return m3_vec(self.R, v)


def tfu_retarget_transforms(sk, rig):
    """{SWBF2 bone: _Xf}, {TFU bone index: SWBF2 bone}, notes."""
    names = sk.names
    tidx = {n.lower(): i for i, n in enumerate(names)}
    sidx = {n: i for i, n in enumerate(rig.names)}

    def tpos(n):
        i = tidx.get(n.lower())
        return sk.pos(i) if i is not None else None
    notes = []
    # global scale: SWBF2 head height over TFU head height (feet on the ground)
    th, tf = tpos("neck[2]"), tpos("lFoot[0]")
    g = 1.0
    if th and tf:
        g = (rig.pos[sidx["bone_head"]][1] - rig.pos[sidx["bone_l_foot"]][1]) / max(0.2, th[1] - tf[1])
        g = max(0.5, min(2.0, g))
    xf = {}
    for sw, (h, t, swt) in [(k_, v) for k_, v in TFU_SEGMENTS.items()]:
        for side in (("l", "r") if "%s" in sw else ("",)):
            sw_n = sw % side if side else sw
            h_n = h % side if side else h
            t_n = t % side if side else t
            st_n = swt % side if side else swt
            hp, tp = tpos(h_n), tpos(t_n)
            if not hp or not tp or sw_n not in sidx or st_n not in sidx:
                continue
            H, T_ = rig.pos[sidx[sw_n]], rig.pos[sidx[st_n]]
            d_t, d_s = _sub(tp, hp), _sub(T_, H)
            lt, ls = math.sqrt(_dot(d_t, d_t)), math.sqrt(_dot(d_s, d_s))
            if lt < 1e-4 or ls < 1e-4:
                continue
            R = _rot_between(d_t, d_s)
            xf[sw_n] = _Xf(hp, H, R, _unit(d_t), max(0.5, min(1.8, ls / lt)), g)
    for sw_n, tb in TFU_POINT_BONES.items():
        hp = tpos(tb)
        if hp is None or sw_n not in sidx:
            continue
        if sw_n.endswith("_toe") and ("bone_%s_foot" % sw_n[5]) in xf:
            f = xf["bone_%s_foot" % sw_n[5]]
            xf[sw_n] = _Xf(hp, f.p(hp), f.R, None, 1.0, g)
        else:
            xf[sw_n] = _Xf(hp, rig.pos[sidx[sw_n]], None, None, 1.0, g)
    if "bone_root" not in xf:
        xf["bone_root"] = _Xf((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), None, None, 1.0, g)
    # TFU bone -> SWBF2 bone (own name, else the nearest mapped ancestor)
    bone_map = {}
    for i, n in enumerate(names):
        j, tgt = i, None
        while j >= 0 and tgt is None:
            tgt = _tfu_map_bone(names[j])
            if tgt not in xf:
                tgt = None
            j = sk.parents[j] if 0 <= sk.parents[j] < len(names) and sk.parents[j] != j else -1
        bone_map[i] = tgt or "bone_root"
    missing = sorted({s for s in ("bone_l_upperarm", "bone_r_upperarm", "bone_l_thigh", "bone_r_thigh",
                                  "bone_a_spine", "bone_head") if s not in xf})
    if missing:
        notes.append("TFU skeleton without " + ", ".join(missing) + " - those parts follow the nearest bone")
    notes.append("rebound to the SWBF2 soldier skeleton (TFU size x %.2f, limbs fitted to the stock bone lengths)" % g)
    return xf, bone_map, notes


def _tfu_cloak_pre(sk):
    """Cloaks / capes are bound spread out flat behind the character (the cloth simulation drops them): turn each
    cloak chain down so it hangs. {TFU bone index: (pivot, R)}."""
    out = {}
    names = sk.names
    chains = {}
    for i, n in enumerate(names):
        m = re.match(r"^(cloak|cape)(\w*?)\[(\d+)\]$", n, re.I)
        if m and m.group(2).lower() != "base":
            chains.setdefault(m.group(1) + m.group(2), []).append((int(m.group(3)), i))
    for key, items in chains.items():
        items.sort()
        if len(items) < 2:
            continue
        p0, p1 = sk.pos(items[0][1]), sk.pos(items[-1][1])
        d = _sub(p1, p0)
        if abs(d[1]) > 0.5 * math.sqrt(_dot(d, d)):
            continue                                    # already hanging
        want = _unit((d[0] * 0.25, -math.sqrt(_dot(d, d)), d[2] * 0.25))
        R = _rot_between(d, want)
        for _, i in items:
            out[i] = (p0, R)
    return out


def tfu_player_character(model, name, rig, tex_for, normalmaps, hand_rigid=True):
    """A decoded TFU .gto (skeleton + skinned sub-meshes) -> Character on the SWBF2 soldier skeleton."""
    sk = model.skeleton
    xf, bmap, notes = tfu_retarget_transforms(sk, rig)
    pre = _tfu_cloak_pre(sk)
    sidx = {n: i for i, n in enumerate(rig.names)}
    ch = Character(name)
    ch.rig = rig
    ch.rigid = []
    ch.notes += notes
    if pre:
        ch.notes.append("cloak bones hung down (the game drapes them with cloth simulation)")
    hand_segs = {"l": {}, "r": {}}
    segs = {}
    n_tri = 0
    for sm in model.subs:
        mat = _clean_name(sm.material.split("-")[-1].replace("MaterialShader", "") or sm.name, "material")
        if mat not in ch.materials:
            ch.materials[mat] = tex_for(sm.material)
        P, N = [], []
        W = []
        for v in range(len(sm.pos)):
            ws = sm.weights[v] or [(0, 1.0)]
            tot = sum(w for _, w in ws) or 1.0
            acc_p, acc_n, sw = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), {}
            for b, w in ws:
                w /= tot
                p, nn = sm.pos[v], sm.nrm[v]
                if b in pre:
                    piv, R = pre[b]
                    p = _add(piv, m3_vec(R, _sub(p, piv)))
                    nn = m3_vec(R, nn)
                tgt = bmap.get(b, "bone_root")
                X = xf[tgt]
                acc_p = _add(acc_p, tuple(w * c for c in X.p(p)))
                acc_n = _add(acc_n, tuple(w * c for c in X.n(nn)))
                sw[tgt] = sw.get(tgt, 0.0) + w
            P.append(acc_p)
            N.append(_unit(acc_n) if acc_n != (0.0, 0.0, 0.0) else (0.0, 1.0, 0.0))
            W.append(sw)
        for tri in sm.tris:
            if max(tri) >= len(P):
                continue
            side = None
            if hand_rigid:
                hs = [max(("l", "r"), key=lambda s_: W[q].get("bone_%s_hand" % s_, 0.0)) for q in tri]
                if len(set(hs)) == 1 and all(W[q].get("bone_%s_hand" % hs[0], 0.0) >= 0.5 for q in tri):
                    side = hs[0]
            if side:
                seg = hand_segs[side].get(mat)
                if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                    seg = hand_segs[side][mat] = Segment(mat)
                ids = [seg.vertex(tuple(round(c, 6) for c in P[q]), tuple(round(c, 5) for c in N[q]),
                                  (round(sm.uv[q][0], 6), round(sm.uv[q][1], 6)), None) for q in tri]
            else:
                seg = segs.get(mat)
                if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                    seg = segs[mat] = SkinSegment(mat)
                    ch.segments.append(seg)
                ids = []
                for q in tri:
                    w = {}
                    for b_, v_ in W[q].items():
                        if b_.endswith("_hand"):
                            b_ = b_.replace("_hand", "_forearm")       # stock bodies weight no hand bones
                        w[b_] = w.get(b_, 0.0) + v_
                    w = _norm_weights([(sidx[b_], v_) for b_, v_ in w.items()]) or ((sidx["bone_root"], 1.0),)
                    ids.append(seg.vertex(tuple(round(c, 6) for c in P[q]), tuple(round(c, 5) for c in N[q]),
                                          (round(sm.uv[q][0], 6), round(sm.uv[q][1], 6)), None, w))
            if len(set(ids)) == 3:
                seg.tris.append(tuple(ids))
                n_tri += 1
    for s in ch.segments:
        s.colors = [None] * len(s.positions)
    ch.segments = [s for s in ch.segments if s.tris]
    for side in ("l", "r"):
        hs = [s for s in hand_segs[side].values() if s.tris]
        if hs:
            ch.rigid.append(("%s_%s_hand" % (name, side), sidx["bone_%s_hand" % side], hs))
    return ch


def _tfu_costume_name(lp_name):
    n = os.path.basename(lp_name).lower()
    n = re.sub(r"\.actor\.xml.*$", "", n)
    n = re.sub(r"^player", "", n) or "starkiller"
    return _clean_name(n, "player")


TFU_ANIM_BANK = {"malebrute": "vader", "maleaverage": "starkiller", "femaleaverage": "human", "wookiee": "wookie",
                 "bigwookiee": "wookie", "dwarf": "human", "kazdan": "human"}


def tfu_player_packs(src):
    """The player costume packs under a LevelPacks / player folder (or one .lp)."""
    if os.path.isfile(src):
        return [src]
    out = []
    for r, ds, fs in os.walk(src):
        ds[:] = [d for d in ds if d.lower() not in ("fmv", "$systemupdate", "combopacks")]
        for f in fs:
            fl = f.lower()
            if fl.endswith(("_x360.lp", "_x360.lp.wad")) and ".actor.xml" in fl and fl.startswith("player"):
                out.append(os.path.join(r, f))
    return sorted(out, key=lambda p: os.path.basename(p).lower())


class _TfuTexLibrary(object):
    """Textures shared between TFU 360 packs: costume packs reuse each other's faces / cloth / sabres. Packs are
    opened only when a texture is missing (the costume packs next to it, then gp_x360)."""

    def __init__(self, packs):
        self.pending = list(packs)
        self.dds = {}                       # base name (no extension) -> (game path, gpu bytes)

    def add(self, path, assets):
        if path in self.pending:
            self.pending.remove(path)
        for n, a in assets.items():
            if n.endswith(".dds") and a.gpu:
                self.dds.setdefault(os.path.basename(n)[:-4], (n, a.gpu))

    def _lookup(self, st):
        if st in self.dds:
            return self.dds[st]
        if len(st) >= 4:
            c = sorted(b for b in self.dds if b.startswith(st) or (len(b) >= 4 and st.startswith(b)))
            if c:
                return self.dds[c[0]]
        return None

    def find(self, base):
        st = base.lower()
        st = st[:-4] if st.endswith(".dds") else st
        hit = self.dds.get(st)
        while hit is None and self.pending:
            p = self.pending.pop(0)
            try:
                self.add(p, _addon_module("tfu360_chars", ("tfu360_chars.py",)).load_pack(p))
            except Exception:
                pass
            hit = self.dds.get(st)
        return hit or self._lookup(st)


_TFU_TEX_LIBS = {}


def _tfu_tex_library(lp):
    folder = os.path.dirname(os.path.abspath(lp))
    if folder not in _TFU_TEX_LIBS:
        packs = tfu_player_packs(folder)
        for g in (os.path.join(folder, "gp_x360.lp"), os.path.join(os.path.dirname(folder), "gp_x360.lp")):
            if os.path.isfile(g):
                packs.append(g)
        _TFU_TEX_LIBS[folder] = _TfuTexLibrary(packs)
    return _TFU_TEX_LIBS[folder]


def convert_tfu_player(lp, out_root, opts, log):
    C = _addon_module("tfu360_chars", ("tfu360_chars.py",))
    costume = _tfu_costume_name(lp)
    assets = C.load_pack(lp)
    rigs = C.character_rigs(assets)
    if not rigs:
        log("   %s %s: no character rig in the pack" % (yellow("!"), os.path.basename(lp)))
        return 0
    msh_dir, odf_dir = os.path.join(out_root, "msh"), os.path.join(out_root, "odf")
    os.makedirs(msh_dir, exist_ok=True)
    os.makedirs(odf_dir, exist_ok=True)
    tex_done, missing = {}, []
    lib = _tfu_tex_library(lp)
    lib.add(lp, assets)
    runtime = C.material_files(assets)

    def write_tex(k, gpu):
        d = C.decode_texture(gpu)
        if not d:
            return None
        w, h, rgba, _fmt = d
        nm = _clean_name(os.path.splitext(os.path.basename(k))[0], "tex") + ".tga"
        kind = _alpha_kind(rgba)
        p = os.path.join(msh_dir, nm)
        if not os.path.exists(p):
            write_tga(p, w, h, rgba, kind is not None)
        return (nm, kind)

    def texture(path, quiet=False):
        """A texture by its game path: this pack, then the other costume packs / gp_x360 (same name, then the
        packed variant of the name such as vader_chain -> vader_chainGame)."""
        if not path:
            return None
        k = path.lower().replace("\\", "/")
        if k in tex_done:
            return tex_done[k]
        res = None
        hit = lib.find(os.path.basename(k))
        if hit:
            try:
                res = write_tex(hit[0], hit[1])
            except Exception as e:
                missing.append("%s (%s)" % (os.path.basename(k), e))
        if res is None and not quiet:
            missing.append(os.path.basename(k))
        tex_done[k] = res
        return res

    def material_for(model):
        def f(mat_name):
            props = dict(model.materials.get(mat_name, {}))
            md = {"tex0": "", "tex1": "", "flags": 0, "rendertype": 0}
            rt_ = C.runtime_material(props, runtime)
            d = texture(props.get("BaseTexture"), quiet=True)
            if d is None and rt_ and rt_.get("Diffuse"):
                d = texture(rt_["Diffuse"], quiet=True)
            if d is None and props.get("BaseTexture"):
                texture(props["BaseTexture"])                  # report it
            if not props.get("NormalMap") and rt_ and rt_.get("Normal"):
                props["NormalMap"] = rt_["Normal"]
            md["tex0"] = d[0] if d else "white.tga"
            if not d and not os.path.exists(os.path.join(msh_dir, "white.tga")):
                write_tga(os.path.join(msh_dir, "white.tga"), 4, 4, b"\xff" * 64, False)
            if props.get("Alpha") == "1" or (d and d[1] == "mask"):
                md["flags"] |= FLAG_HARDEDGED
            if "SpecularMask" in props or "SpecularColor" in props:
                md["flags"] |= FLAG_SPECULAR
            if opts.normalmaps and props.get("NormalMap"):
                nm = texture(props["NormalMap"], quiet=True)
                if nm:
                    md["tex1"] = nm[0]
                    md["rendertype"] = RENDER_NORMALMAPPED
            return md
        return f
    made = 0
    rig = swbf2_soldier_rig()
    for i, rname in enumerate(rigs[:1] if not getattr(opts, "all_rigs", False) else rigs):
        a = assets[rname]
        model = C.decode_model(rname, a.data, a.gpu)
        if model.skeleton is None or not model.subs:
            continue
        body = rname.split("/pcdx/")[1].split("/")[0] if "/pcdx/" in rname else ""
        unit = "tfu_hero_" + costume if i == 0 else "tfu_hero_" + _clean_name(os.path.basename(rname)[:-4], "rig")
        ch = tfu_player_character(model, unit, rig, material_for(model), opts.normalmaps)
        write_skinned_msh(os.path.join(msh_dir, unit + ".msh"), ch)
        with open(os.path.join(msh_dir, unit + ".msh.option"), "w") as fh:
            fh.write("-lodgroup soldier -nocollision -softskin")
        low = None
        for lod in ("_lod2.gto", "_lod1.gto"):
            ln = rname[:-4] + lod
            if ln in assets and assets[ln].gpu:
                try:
                    lm = C.decode_model(ln, assets[ln].data, assets[ln].gpu)
                    if lm.skeleton is None:
                        lm.skeleton = model.skeleton
                    lch = tfu_player_character(lm, unit + "_low1", rig, material_for(lm), False)
                    write_skinned_msh(os.path.join(msh_dir, unit + "_low1.msh"), lch)
                    with open(os.path.join(msh_dir, unit + "_low1.msh.option"), "w") as fh:
                        fh.write("-lodgroup soldier -nocollision -softskin")
                    low = unit + "_low1"
                    break
                except Exception as e:
                    log(grey("       low-res %s: %s" % (lod, e)))
        bank = TFU_ANIM_BANK.get(body.lower(), "human")
        with open(os.path.join(odf_dir, unit + ".odf"), "w", newline="\r\n") as fh:
            fh.write('[GameObjectClass]\nClassParent     = "com_jedi_default"\nGeometryName    = "%s.msh"\n\n'
                     '[Properties]\nGeometryName    = "%s"\n%s'
                     '// TFU body type %s: an animation bank for that build (SoldierAnimationBank\\%s)\n'
                     'AnimationName   = "%s"\n' % (unit, unit, ('GeometryLowRes  = "%s"\n' % low) if low else "",
                                                     body, bank, bank))
        tris = sum(len(s.tris) for s in ch.segments) + sum(len(s.tris) for _, _, ss in ch.rigid for s in ss)
        log("   %s %-30s %s" % (green("✔"), unit + ".msh", grey("%d triangles, %d materials%s (%s)" % (
            tris, len(ch.materials), ", low-res " + low if low else "", body))))
        for note in ch.notes:
            log("       " + grey(note))
        made += 1
    # hand-held models (lightsabers): static msh in their own space
    for hn in C.handheld_models(assets):
        try:
            hm = C.decode_model(hn, assets[hn].data, assets[hn].gpu)
        except Exception:
            continue
        nm = "tfu_weap_" + _clean_name(os.path.basename(hn)[:-4].lower(), "weapon")
        if os.path.exists(os.path.join(msh_dir, nm + ".msh")):
            continue
        segs = {}
        f = material_for(hm)
        mats = {}
        for sm in hm.subs:
            mat = _clean_name(sm.material.split("-")[-1].replace("MaterialShader", "") or sm.name, "material")
            mats.setdefault(mat, f(sm.material))
            for tri in sm.tris:
                seg = segs.get(mat)
                if seg is None or len(seg.positions) > MSH_MAX_VERTS - 3:
                    seg = segs[mat] = Segment(mat)
                ids = [seg.vertex(tuple(round(c, 6) for c in sm.pos[q]), tuple(round(c, 5) for c in sm.nrm[q]),
                                  (round(sm.uv[q][0], 6), round(sm.uv[q][1], 6)), None) for q in tri]
                if len(set(ids)) == 3:
                    seg.tris.append(tuple(ids))
        segl = [s for s in segs.values() if s.tris]
        if segl:
            write_msh(os.path.join(msh_dir, nm + ".msh"), nm, [(nm, "", False, segl)], mats)
            log("   %s %-30s %s" % (green("✔"), nm + ".msh", grey("hand-held model")))
    if missing:
        log("   %s textures not decoded: %s" % (yellow("!"), ", ".join(sorted(set(missing))[:8])))
    return made


def cmd_tfu_players(a):
    packs = tfu_player_packs(a.source.strip('"'))
    if not packs:
        print(red("   No player costume packs (player*.actor.xml_x360.lp) found there."))
        return 3
    if a.list:
        for i, p in enumerate(packs, 1):
            print("   %s %-34s %s" % (cyan("%3d" % i), "tfu_hero_" + _tfu_costume_name(p),
                                     grey("%.1f MB  %s" % (os.path.getsize(p) / 1048576.0, os.path.basename(p)))))
        return 0
    try:
        chosen = _pick_files(packs, a.files)
    except ValueError as e:
        print(red("   '%s' is not a number from the list." % e))
        return 2
    log = Log()
    os.makedirs(a.out, exist_ok=True)
    log(grey("   Source: %s" % a.source))
    log(grey("   Output: %s  (msh\\ + odf\\, like a side folder)" % a.out))
    total = 0
    for n, p in enumerate(chosen, 1):
        log(bold(cyan(" ▶ %s" % os.path.basename(p))) + grey("  (%d of %d)" % (n, len(chosen))))
        try:
            total += convert_tfu_player(p, a.out, a, log)
        except Exception as e:
            log("   %s %s: %s: %s" % (red("x"), os.path.basename(p), type(e).__name__, e))
    log("")
    log(bold(green(" ✔ Done: %d player model(s) in %s" % (total, os.path.join(a.out, "msh")))))
    log(grey("   Rigged to the stock SWBF2 soldier skeleton: any soldier / hero animation bank plays on them."))
    log.save(os.path.join(a.out, "MSHIFY_tfu_players_log.txt"))
    return 0


def convert_character_file(path, out_root, opts, log):
    dirs = {"msh": os.path.join(out_root, "msh")}
    os.makedirs(dirs["msh"], exist_ok=True)
    chars = []
    if path.lower().endswith(".mdl"):
        mdg = os.path.splitext(path)[0] + ".mdg"
        if not os.path.exists(mdg):
            mdg = os.path.splitext(path)[0] + ".MDG"
        index = AssetIndex([os.path.dirname(path)] + list(opts.textures or []), [])
        tex = Textures(index, dirs["msh"], log, opts.normalmaps)
        ch = tfu_character(path, mdg, tex, opts.scale_tfu, opts.colors)
        if ch:
            chars.append(ch)
        missing = tex.missing
    else:
        tex = SceneTextures(dirs["msh"], [os.path.dirname(os.path.abspath(path))] + list(opts.textures or []),
                            opts.normalmaps)
        chars = scene_characters(path, opts, tex)
        missing = tex.missing
    for ch in chars:
        n = write_skinned_msh(os.path.join(dirs["msh"], ch.name + ".msh"), ch)
        tris = sum(len(s.tris) for s in ch.segments)
        log("   %s %-30s %s" % (green("✔"), ch.name + ".msh", grey("%d bones (%d weighted), %d triangles" % (
            len(ch.rig.names), n, tris))))
        for note in ch.notes:
            log("       " + grey(note))
    if not chars:
        log("   " + yellow("!") + " %s: no skeleton / skinned mesh found" % os.path.basename(path))
    if missing:
        items = sorted(missing)
        log("   %s %d textures not found or not converted:" % (yellow("!"), len(items)))
        for s in items[:8]:
            log("       " + grey(s))
    return len(chars)

# ==========================================================================
# MSH Beautify - .msh files made pretty for SWBF2, no Blender needed
# (materials, textures, incans, collision / sv / LOD copies, clean up)
# ==========================================================================
"""Beautify .msh files directly - no Blender.

The same jobs as the BF2 Workflow add-on's Blender steps, done on the .msh file itself:

  materials   MSH Beautify: rendertype, flags (per-pixel, specular, transparency, glow, doublesided) and the
              texture slots (diffuse / normal / detail / cubemap) per material type - picked from the
              material and texture names, the textures' alpha and colours, the object names and the faces
              (floors). Partial-alpha materials are split into an opaque part and a see-through _alpha part;
              floors with a glossy spec texture get a _glossy copy on the up-facing faces.
  textures    .png / .jpg / .dds / .bmp -> .tga, spec map into the diffuse / normal alpha, blend map into the
              diffuse alpha, clashing names renamed, .tga.option for normal maps.
  incans      MSH Incans: emissive parts (an _incan / _illum / _emissive texture next to the diffuse) get
              incan faces - a copy of the lit faces just in front of them with a Blended + Glow material.
  prepare     SWBF Mesh Prepare: hidden collision_ and sv_ (shadow volume) copies and _lod2 / _lod3 copies
              (55% / 33% of the triangles) of every mesh that has none.
  clean up    duplicate materials (name.001 copies with the same settings) merged, mask vertex colours
              (pure red / green / blue blend masks from other games) made white.

Units and other skinned / boned models keep their geometry: only materials, textures and vertex colours are
changed for them. Everything else in the file stays byte-for-byte the same.

Command line:  python mshify.py beautify [options] <file.msh | folder> ...
"""
import shutil
import types as _types

# ---- .msh chunk reader / writer (from the BF2 ModToolkit) ----
_bm_CONTAINERS = {b'HEDR', b'MSH2', b'MODL', b'GEOM', b'SEGM', b'MATD', b'SINF', b'CLTH', b'ANM2'}

def _bm_pad4(b):
    return b + b'\0' * ((-len(b)) % 4)


class _BmChunk:
    __slots__ = ('tag', 'data', 'children', 'prefix')

    def __init__(self, tag, data=None, children=None, prefix=b''):
        self.tag, self.data, self.children, self.prefix = tag, data, children, prefix

    def find(self, tag):
        for c in self.children or ():
            if c.tag == tag:
                return c

    def find_all(self, tag):
        return [c for c in self.children or () if c.tag == tag]

    def string(self):
        return (self.data or b'').split(b'\0')[0].decode('latin-1')

    def serialize(self):
        if self.children is not None:
            body = self.prefix + b''.join(c.serialize() for c in self.children)
        else:
            body = self.data
        return self.tag + struct.pack('<I', len(body)) + body


def _bm_parse(d, o, e):
    out = []
    while o + 8 <= e:
        tag = d[o:o + 4]
        n = struct.unpack_from('<I', d, o + 4)[0]
        s = o + 8
        if s + n > e or not all(32 <= b < 127 for b in tag):
            break
        if tag in _bm_CONTAINERS:
            out.append(_BmChunk(tag, None, _bm_parse(d, s, s + n)))
        elif tag == b'MATL':
            out.append(_BmChunk(tag, None, _bm_parse(d, s + 4, s + n), prefix=d[s:s + 4]))
        else:
            out.append(_BmChunk(tag, d[s:s + n]))
        o = s + n
        # chunks are usually 4-byte aligned (sizes include padding); tolerate unaligned
    return out


def _bm_load(path):
    with open(path, 'rb') as f:
        d = f.read()
    return _bm_parse_bytes(d)


def _bm_parse_bytes(d):
    root = _bm_parse(d, 0, len(d))
    if not root or root[0].tag != b'HEDR':
        raise ValueError('Not a .msh file (no HEDR chunk)')
    return root


def _bm_save(root, path):
    with open(path, 'wb') as f:
        f.write(b''.join(c.serialize() for c in root))


def _bm_msh2(root):
    h = root[0]
    return h.find(b'MSH2')


def _bm_count(c):
    return struct.unpack('<I', c.data[:4])[0] if c and len(c.data) >= 4 else 0


def _bm_ndxl_parse(d, n, w):
    fmt = '<I' if w == 4 else '<H'
    o = 4
    polys = []
    for _ in range(n):
        if o + w > len(d):
            return None
        k = struct.unpack_from(fmt, d, o)[0]
        o += w
        if k > 4096 or o + w * k > len(d):
            return None
        polys.append(list(struct.unpack_from('<%d%s' % (k, fmt[1]), d, o)))
        o += w * k
    return polys, o


def _bm_read_ndxl(c):
    """Polygon list. Stock XSI exports use 16-bit counts/indices; some newer exporters write 32-bit ones."""
    d = c.data
    if len(d) < 4:
        return []
    n = struct.unpack_from('<I', d, 0)[0]
    r16 = _bm_ndxl_parse(d, n, 2)
    if r16 and r16[1] == len(d):
        return r16[0]
    r32 = _bm_ndxl_parse(d, n, 4)
    if r32 and r32[1] == len(d):
        return r32[0]
    if r16:
        return r16[0]
    if r32:
        return r32[0]
    # damaged list: keep what parses as 16-bit
    o, polys = 4, []
    for _ in range(n):
        if o + 2 > len(d):
            break
        k = struct.unpack_from('<H', d, o)[0]
        if o + 2 + 2 * k > len(d):
            break
        polys.append(list(struct.unpack_from('<%dH' % k, d, o + 2)))
        o += 2 + 2 * k
    return polys


def _bm_read_ndxt(c):
    n = _bm_count(c)
    v = struct.unpack_from('<%dH' % (n * 3), c.data, 4)
    return [v[i:i + 3] for i in range(0, len(v), 3)]


def _bm_read_strip(c):
    n = _bm_count(c)
    s = struct.unpack_from('<%dH' % n, c.data, 4)
    tris = []
    i = 0
    while i < n:
        if s[i] & 0x8000 and i + 1 < n and s[i + 1] & 0x8000:
            a, b = s[i] & 0x7fff, s[i + 1] & 0x7fff
            i += 2
            k = 0
            while i < n and not (s[i] & 0x8000 and i + 1 < n and s[i + 1] & 0x8000):
                c2 = s[i] & 0x7fff
                tris.append((a, b, c2) if k % 2 == 0 else (b, a, c2))
                a, b = b, c2
                i += 1
                k += 1
        else:
            i += 1
    return tris


def _bm_write_tris(sg, tris, keep_strip=False):
    def setc(tag, body, after=None):
        c = sg.find(tag)
        if c is None:
            c = _BmChunk(tag, b'')
            sg.children.append(c)
        c.data = _bm_pad4(body)
    setc(b'NDXL', struct.pack('<I', len(tris)) + b''.join(struct.pack('<4H', 3, *t) for t in tris))
    setc(b'NDXT', struct.pack('<I', len(tris)) + b''.join(struct.pack('<3H', *t) for t in tris))
    if not keep_strip:
        flat = []
        for a, b, c in tris:
            flat += [a | 0x8000, b | 0x8000, c]
        setc(b'STRP', struct.pack('<I', len(flat)) + struct.pack('<%dH' % len(flat), *flat))


M = _types.SimpleNamespace(pad4=_bm_pad4, Chunk=_BmChunk, _parse=_bm_parse, load=_bm_load, parse_bytes=_bm_parse_bytes, save=_bm_save, msh2=_bm_msh2, _count=_bm_count, _ndxl_parse=_bm_ndxl_parse, read_ndxl=_bm_read_ndxl, read_ndxt=_bm_read_ndxt, read_strip=_bm_read_strip, _write_tris=_bm_write_tris, CONTAINERS=_bm_CONTAINERS)


try:
    import numpy as np
    from PIL import Image
except ImportError:          # textures are optional - materials still work without them
    np = Image = None

# ---------------------------------------------------------------------------------------------------------
# names
IMAGE_EXTS = ('.tga', '.png', '.dds', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff', '.psd', '.webp')
DIFFUSE_SUFFIXES = ('_col', '_color', '_diff', '_diffuse', '_albedo', '_d', '_c')
ROLE_SUFFIXES = {
    'normal': ('_norm', '_nrm', '_normal', '_n', '_nm', '_bump_n'),
    'spec': ('_spec', '_specular', '_s', '_spc', '_sir'),
    'glossy': ('_glossy_spec', '_glossyspec', '_glossy'),
    'ocl': ('_ocl', '_ao', '_occlusion'),
    'bump': ('_bump', '_parra', '_height'),
    'blend': ('_blend', '_blendmap'),
    'incan': ('_incan', '_illum', '_i', '_emissive', '_emis', '_glowmap', '_selfillum'),
}
CATEGORIES = (
    ('WATER', ('water', 'ocean', 'lake', 'river', 'sea', 'pool', 'waterfall')),
    ('GLASS', ('glass', 'window', 'windscreen', 'windshield', 'canopy', 'visor')),
    ('REFRACT', ('ice', 'stained', 'refract', 'crystal', 'frosted')),
    ('SHIELD', ('shield', 'forcefield', 'rayshield')),
    ('SCREEN', ('screen', 'monitor', 'display', 'holo', 'hologram', 'readout', 'hud')),
    ('LIGHT', ('bulb', 'lightbulb', 'neon', 'lightstrip', 'lightpanel', 'glow', 'beacon')),
    ('INCAN', ('incan',)),
    ('ANIMATED', ('animated', 'flicker', 'frames')),
    ('SCROLL', ('scroll', 'scrolling', 'conveyor', 'flowing')),
    ('BLENDMAP', ('blendmap',)),
    ('CUBEFLOOR', ('chrome', 'mirror', 'polished', 'reflective', 'shiny')),
    ('CUTOUT', ('leaf', 'leaves', 'foliage', 'grass', 'plant', 'fern', 'vine', 'ivy', 'bush', 'fence', 'grate',
                'grating', 'chainlink', 'railing', 'net', 'branch', 'branches')),
    ('DECAL', ('decal', 'decals', 'alpha', 'transparent', 'graffiti', 'overlay')),
    ('STONE', ('stone', 'sandstone', 'rock', 'rocks', 'concrete', 'brick', 'bricks', 'marble', 'cobble', 'granite',
               'cliff', 'cement', 'plaster', 'rubble', 'boulder', 'masonry', 'slate', 'ruin', 'rockwall')),
    ('GROUND', ('sand', 'dirt', 'mud', 'gravel', 'soil', 'dust', 'desert', 'dune', 'earth', 'terrain', 'snow',
                'moss', 'turf', 'ash', 'swamp', 'ground')),
    ('WOOD', ('wood', 'wooden', 'plank', 'planks', 'timber', 'bark', 'log', 'logs', 'lumber')),
    ('FABRIC', ('cloth', 'fabric', 'canvas', 'tarp', 'rug', 'carpet', 'banner', 'flag', 'leather', 'tent',
                'curtain')),
    ('FLOOR', ('floor', 'floors', 'deck', 'tile', 'tiles', 'walkway', 'catwalk', 'road', 'pavement', 'platform',
               'landingpad')),
    ('METAL', ('metal', 'metallic', 'steel', 'iron', 'alum', 'aluminum', 'aluminium', 'rust', 'rusty', 'hull',
               'durasteel', 'copper', 'brass', 'bronze', 'pipe', 'pipes', 'plate', 'plating', 'bolt', 'rivet',
               'girder', 'beam', 'machinery', 'engine')),
)
TYPE_LABEL = {'DEFAULT': 'standard', 'METAL': 'metal', 'STONE': 'stone / concrete', 'GROUND': 'sand / dirt / ground',
              'WOOD': 'wood', 'FABRIC': 'fabric', 'FLOOR': 'floor', 'CUBEFLOOR': 'cubemap surface',
              'GLOSSY': 'glossy floor', 'GLASS': 'glass', 'REFRACT': 'refractive', 'DECAL': 'alpha (blended)',
              'PARTIAL': 'partial alpha', 'CUTOUT': 'cutout', 'SCREEN': 'screen', 'LIGHT': 'light',
              'SHIELD': 'shield', 'ANIMATED': 'animated', 'SCROLL': 'scrolling', 'BLENDMAP': 'blendmap',
              'INCAN': 'incan', 'WATER': 'water', 'REFLECT': 'reflective floor (blended + specular)', 'SKIP': 'left alone', 'KEEP': 'kept (special rendertype)'}
OPAQUE = {'DEFAULT', 'FLOOR', 'CUBEFLOOR', 'GLOSSY', 'METAL', 'STONE', 'GROUND', 'WOOD', 'FABRIC'}

# rendertypes / flags as stored in ATRB
RT = {'NORMAL': 0, 'SCROLLING': 3, 'ENVMAPPED': 6, 'ANIMATED': 7, 'REFRACTION': 22, 'NORMALMAPPED_TILED': 24,
      'BLINK': 25, 'NORMALMAPPED_ENVMAPPED': 26, 'NORMALMAPPED': 27, 'NORMALMAPPED_TILED_ENVMAPPED': 29}
NO_NORMAL = {27: 0, 24: 0, 26: 6, 29: 6}
F_UNLIT, F_GLOW, F_BLEND, F_DOUBLE, F_HARD, F_PERPIXEL, F_ADD, F_SPEC = 1, 2, 4, 8, 16, 32, 64, 128
FLAG_NAMES = ((F_BLEND, 'blended'), (F_ADD, 'additive'), (F_HARD, 'hardedged'), (F_UNLIT, 'unlit'),
              (F_GLOW, 'glow'), (F_PERPIXEL, 'perpixel'), (F_SPEC, 'specular'), (F_DOUBLE, 'doublesided'))
TEX_LIMITS = {'PC': (1024, 512), 'XBOX': (512, 128), 'PS2': (256, 128), 'PSP': (128, 128)}
HELPER_PREFIXES = ('collision', 'sv_', 'p_', 'c_', 'cs_', 'coll_', 'col_')
LOD_RE = re.compile(r'_(lod\d|lowrez|lowres)$', re.I)

STEPS = ('cleanup', 'materials', 'incans', 'prepare')


class Options:
    platform = 'PC'
    steps = STEPS
    collision = True
    shadow = True
    lods = True
    lod_ratios = (0.55, 0.33)
    lod_min_tris = 300           # smaller meshes get no LOD copies
    perpixel = True
    spec_default = True          # Specular for standard materials without a spec map
    write_textures = True
    spec_to_alpha = True
    partial_threshold = 0.25     # less see-through area than this -> split instead of blending everything
    partial_cutoff = 0.5
    glossy_up = 0.7
    incan_offset = 0.01
    incan_doublesided = True
    alpha_doublesided = False
    mask_colours = True
    merge_dupes = True
    glow = ()                    # file / material / texture names (or parts of them) that must glow
    overwrite = True             # replace settings the material already has
    log = print


def tex_tokens(name):
    name = re.sub(r'\.\d{3,}$', '', name or '')
    name = re.sub(r'\.(%s)$' % '|'.join(e[1:] for e in IMAGE_EXTS), '', name, flags=re.I)
    name = re.sub(r'([a-z])([A-Z])', r'\1_\2', name)
    return [t for t in re.split(r'[^a-zA-Z]+', name.lower()) if t]


def has_word(name, words):
    toks = tex_tokens(name)
    for w in words:
        if '_' in w:
            if w in '_'.join(toks):
                return True
        elif any(t == w or (len(w) >= 4 and t.startswith(w)) for t in toks):
            return True
    return False


def stem(p):
    return os.path.splitext(os.path.basename(p))[0]


def base_stem(s):
    low = s.lower()
    for suf in DIFFUSE_SUFFIXES:
        if low.endswith(suf) and len(s) > len(suf):
            return s[:-len(suf)]
    return s


def s0(b):
    return M.pad4(b.encode('latin-1') + b'\0')


# ---------------------------------------------------------------------------------------------------------
# textures
class TexFinder:
    def __init__(self, folder, extra=()):
        dirs = [folder, os.path.join(folder, 'PC'), os.path.join(folder, 'msh'), os.path.dirname(folder),
                os.path.join(os.path.dirname(folder), 'msh')] + list(extra)
        self.files = {}
        for d in dirs:
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                s, e = os.path.splitext(f)
                if e.lower() in IMAGE_EXTS:
                    k = s.lower()
                    old = self.files.get(k)
                    # prefer .tga, then the first folder
                    if old is None or (e.lower() == '.tga' and not old.lower().endswith('.tga')):
                        self.files[k] = os.path.join(d, f)

    def find(self, name):
        if not name:
            return None
        return self.files.get(stem(name).lower())

    def role(self, diffuse_stem, role):
        b = base_stem(diffuse_stem)
        for base in {diffuse_stem, b}:
            for suf in ROLE_SUFFIXES[role]:
                p = self.files.get((base + suf).lower())
                if p:
                    return p
        return None


_IMG = collections.OrderedDict()
_IMG_BYTES = [0]
_IMG_LIMIT = 320 * 1024 * 1024      # keep at most ~320 MB of decoded textures (big worlds have dozens of 2k maps)


def _img_put(key, arr):
    _IMG[key] = arr
    _IMG_BYTES[0] += arr.nbytes if arr is not None else 0
    while _IMG_BYTES[0] > _IMG_LIMIT and len(_IMG) > 1:
        _, old = _IMG.popitem(last=False)
        _IMG_BYTES[0] -= old.nbytes if old is not None else 0


def load_rgba(path, max_side=None):
    """float32 HxWx4 array (0..1) or None."""
    if Image is None or not path:
        return None
    key = (path, max_side)
    if key in _IMG:
        _IMG.move_to_end(key)
        return _IMG[key]
    try:
        im = Image.open(path)
        im.load()
        im = im.convert('RGBA')
        if max_side and max(im.size) > max_side:
            f = max_side / max(im.size)
            im = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.BILINEAR)
        arr = np.asarray(im, dtype=np.float32) / 255.0
    except Exception:
        arr = None
    _img_put(key, arr)
    return arr


def has_alpha(path):
    a = load_rgba(path, 256)
    return a is not None and float(a[..., 3].min()) < 0.98


def alpha_kind(path):
    a = load_rgba(path, 256)
    if a is None:
        return 'NONE'
    al = a[..., 3]
    if float(al.min()) >= 0.98:
        return 'NONE'
    mid = float(((al > 0.1) & (al < 0.9)).mean())
    return 'CUTOUT' if mid < 0.08 else 'BLEND'


def reflect_alpha(path):
    """Alpha with no holes that is partly see-through everywhere (TFU reflective floors)."""
    a = load_rgba(path, 256)
    if a is None:
        return False
    al = a[..., 3]
    return float(al.min()) >= 0.19 and float(al.mean()) < 0.98


def alpha_fraction(path):
    a = load_rgba(path, 256)
    if a is None:
        return 0.0
    return float((a[..., 3] < 0.5).mean())


def lum(arr):
    return arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114


def looks_like_normal(path):
    a = load_rgba(path, 128)
    if a is None:
        return False
    r, g, b = (float(a[..., i].mean()) for i in range(3))
    return b > 0.7 and 0.35 < r < 0.65 and 0.35 < g < 0.65


def resample(ch, w, h):
    if ch.shape[1] == w and ch.shape[0] == h:
        return ch
    im = Image.fromarray(np.clip(ch * 255, 0, 255).astype(np.uint8), 'L').resize((w, h), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


class TexWriter:
    def __init__(self, out_dir, opts):
        self.dir, self.opts = out_dir, opts
        self.written = []
        self.limit = TEX_LIMITS.get(opts.platform, TEX_LIMITS['PC'])

    def save(self, name, arr, kind='diffuse'):
        if Image is None or arr is None or not self.opts.write_textures:
            return None
        lim = self.limit[1] if kind == 'normal' else self.limit[0]
        im = Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8), 'RGBA')
        if max(im.size) > lim and self.opts.platform != 'PC':
            f = lim / max(im.size)
            im = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.LANCZOS)
        if float(np.asarray(im)[..., 3].min()) >= 255:
            im = im.convert('RGB')
        os.makedirs(self.dir, exist_ok=True)
        path = os.path.join(self.dir, name + '.tga')
        im.save(path)
        self.written.append(path)
        return name + '.tga'

    def copy_as_tga(self, src, name):
        """A texture that isn't a .tga yet (png / dds / jpg ...) -> name.tga"""
        a = load_rgba(src)
        return self.save(name, a) if a is not None else None

    def option(self, name, text):
        if not self.opts.write_textures:
            return
        p = os.path.join(self.dir, name + '.tga.option')
        if not os.path.exists(p):
            os.makedirs(self.dir, exist_ok=True)
            with open(p, 'w', newline='\r\n') as f:
                f.write(text + '\n')
            self.written.append(p)


# ---------------------------------------------------------------------------------------------------------
# msh helpers
def vcount(sg):
    c = sg.find(b'POSL')
    return M._count(c) if c else 0


def per_vertex_chunks(sg):
    """[(chunk, stride)] for every per-vertex array of the segment (POSL, NRML, UV0L, CLRL, WGHT ...)."""
    n = vcount(sg)
    out = []
    for c in sg.children:
        if c.children is not None or c.tag in (b'NDXL', b'NDXT', b'STRP', b'MATI', b'SHDW', b'CLRB'):
            continue
        if len(c.data) < 8:
            continue
        cnt = struct.unpack_from('<I', c.data, 0)[0]
        if cnt != n or n == 0:
            continue
        body = len(c.data) - 4
        stride = body // n
        if stride and body - stride * n < 4:
            out.append((c, stride))
    return out


def fix_geom_bounds(m2):
    """Every model's GEOM BBOX from its vertices. Older MSHIFY conversions wrote a 1 m placeholder box, and
    level editors that cull with it hide big meshes (floors, walls) whenever that box is off screen."""
    n = 0
    for modl in m2.find_all(b'MODL'):
        g = modl.find(b'GEOM')
        if g is None:
            continue
        pts = []
        for sg in g.find_all(b'SEGM'):
            pc = sg.find(b'POSL')
            if pc is not None and M._count(pc):
                v = struct.unpack_from('<%df' % (M._count(pc) * 3), pc.data, 4)
                pts += [v[i:i + 3] for i in range(0, len(v), 3)]
        if not pts:
            continue
        new = struct.pack('<11f', *_bbox11(pts))
        bb = g.find(b'BBOX')
        if bb is None:
            g.children.insert(0, M.Chunk(b'BBOX', new))
            n += 1
        elif len(bb.data) < 44 or any(abs(a - b) > 1e-3 for a, b in zip(struct.unpack('<11f', bb.data[:44]),
                                                                          struct.unpack('<11f', new))):
            bb.data = new
            n += 1
    return n


def seg_tris(sg):
    st, nt, nd = sg.find(b'STRP'), sg.find(b'NDXT'), sg.find(b'NDXL')
    if st:
        tris = M.read_strip(st)
    elif nt:
        tris = M.read_ndxt(nt)
    elif nd:
        tris = []
        for p in M.read_ndxl(nd):
            for k in range(1, len(p) - 1):
                tris.append((p[0], p[k], p[k + 1]))
    else:
        tris = []
    return [tuple(t) for t in tris if len(set(t)) == 3]


def floats(c, k):
    n = M._count(c)
    return np.frombuffer(c.data, dtype='<f4', count=n * k, offset=4).reshape(n, k) if np is not None else None


def deep_copy(ch):
    raw = ch.serialize()
    return M._parse(raw, 0, len(raw))[0]


def mati_of(sg):
    c = sg.find(b'MATI')
    return M._count(c) if c else 0


def set_mati(sg, i):
    c = sg.find(b'MATI')
    if c is None:
        c = M.Chunk(b'MATI', b'')
        sg.children.insert(0, c)
    c.data = struct.pack('<I', i)


def subset_segment(sg, tris):
    """A copy of the segment that only has these triangles (vertex arrays compacted)."""
    used = sorted({i for t in tris for i in t})
    remap = {o: n for n, o in enumerate(used)}
    new = deep_copy(sg)
    for c, stride in per_vertex_chunks(new):
        body = c.data[4:]
        c.data = M.pad4(struct.pack('<I', len(used)) + b''.join(body[i * stride:(i + 1) * stride] for i in used))
    M._write_tris(new, [tuple(remap[i] for i in t) for t in tris])
    return new


def is_skinned(mo):
    g = mo.find(b'GEOM')
    if mo.find(b'ENVL') or (g and g.find(b'ENVL')):
        return True
    if g:
        for sg in g.find_all(b'SEGM'):
            if sg.find(b'WGHT'):
                return True
    mt = mo.find(b'MTYP')
    return bool(mt and M._count(mt) == 1)


def model_name(mo):
    c = mo.find(b'NAME')
    return c.string() if c else ''


def is_helper(name):
    low = name.lower()
    return low.startswith(HELPER_PREFIXES) or bool(LOD_RE.search(low)) or low.startswith(('hp_', 'bone_', 'root_'))


class Mat:
    def __init__(self, idx, chunk):
        self.idx, self.chunk = idx, chunk
        n = chunk.find(b'NAME')
        self.name = n.string() if n else f'material{idx}'
        a = chunk.find(b'ATRB')
        ad = (a.data if a else b'') + b'\0' * 4
        self.flags, self.rt, self.d0, self.d1 = ad[0], ad[1], ad[2], ad[3]
        self.tex = [(chunk.find(b'TX%dD' % i).string() if chunk.find(b'TX%dD' % i) else '') for i in range(4)]

    def write(self):
        a = self.chunk.find(b'ATRB')
        if a is None:
            a = M.Chunk(b'ATRB', b'')
            self.chunk.children.append(a)
        a.data = bytes([self.flags & 255, self.rt & 255, self.d0 & 255, self.d1 & 255])
        kids = [c for c in self.chunk.children if not (c.tag[:2] == b'TX' and c.tag[3:4] == b'D')]
        last = 3 if self.tex[3] else 2 if self.tex[2] else 1 if self.tex[1] else 0
        for i in range(last + 1):
            kids.append(M.Chunk(b'TX%dD' % i, s0(self.tex[i] or '')))
        self.chunk.children = kids

    def flag_text(self):
        return ', '.join(n for f, n in FLAG_NAMES if self.flags & f) or 'no flags'


def materials(m2):
    matl = m2.find(b'MATL')
    return [Mat(i, md) for i, md in enumerate(matl.find_all(b'MATD'))] if matl else []


def add_material(m2, src, name):
    matl = m2.find(b'MATL')
    new = deep_copy(src.chunk)
    nm = new.find(b'NAME')
    nm.data = s0(name)
    matl.children.append(new)
    matl.prefix = struct.pack('<I', len(matl.find_all(b'MATD')))
    return Mat(len(matl.find_all(b'MATD')) - 1, new)


def model_segments(m2):
    """[(model chunk, segment chunk)] of every model that has geometry."""
    out = []
    for mo in m2.find_all(b'MODL'):
        g = mo.find(b'GEOM')
        if g:
            for sg in g.find_all(b'SEGM'):
                out.append((mo, sg))
    return out


# ---------------------------------------------------------------------------------------------------------
# 1. clean up
def fix_mask_colours(m2):
    """Vertex colours that are blend masks from another game (only pure red / green / blue / black) tint the
    model in BF2 - make them white. Returns the number of segments changed."""
    n = 0
    for mo, sg in model_segments(m2):
        cl = sg.find(b'CLRL')
        if not cl:
            continue
        cnt = M._count(cl)
        cols = cl.data[4:4 + cnt * 4]
        if not cnt:
            continue
        mask = True
        seen = set()
        for i in range(0, len(cols), 4):
            px = cols[i:i + 4]
            rgb = px[:3] if px[3] in (0, 255) else px[:3]
            if any(16 < v < 239 for v in rgb):
                # in-between values: blends between mask colours are fine, a real paint job has grey / mixed
                if sorted(rgb)[1] > 16:          # two channels on: real colour
                    mask = False
                    break
            seen.add(tuple(v > 127 for v in rgb))
        if mask and seen and seen != {(True, True, True)}:
            if any(sum(s) == 1 for s in seen) or (False, False, False) in seen:
                cl.data = M.pad4(cl.data[:4] + b'\xff' * (cnt * 4))
                n += 1
    return n


def merge_duplicates(m2):
    """Materials that differ only by a .001 suffix and have the same settings become one. Returns count."""
    mats = materials(m2)
    if not mats:
        return 0
    key = {}
    remap = {}
    for m in mats:
        base = re.sub(r'\.\d{3,}$', '', m.name).lower()
        k = (base, m.flags, m.rt, m.d0, m.d1, tuple(t.lower() for t in m.tex))
        if k in key:
            remap[m.idx] = key[k]
        else:
            key[k] = m.idx
    if not remap:
        return 0
    keep = [m for m in mats if m.idx not in remap]
    new_index = {m.idx: i for i, m in enumerate(keep)}
    for old, tgt in remap.items():
        new_index[old] = new_index[tgt]
    for mo, sg in model_segments(m2):
        set_mati(sg, new_index.get(mati_of(sg), 0))
    matl = m2.find(b'MATL')
    matl.children = [m.chunk for m in keep]
    matl.prefix = struct.pack('<I', len(keep))
    for m in keep:                      # name.001 -> name when it no longer clashes
        nm = re.sub(r'\.\d{3,}$', '', m.name)
        if nm != m.name and not any(o.name == nm for o in keep if o is not m):
            m.chunk.find(b'NAME').data = s0(nm)
    return len(remap)


# ---------------------------------------------------------------------------------------------------------
# 2. materials
class MatInfo:
    pass


def analyze_material(m, users, finder):
    i = MatInfo()
    i.diffuse = finder.find(m.tex[0])
    d_stem = stem(m.tex[0]) if m.tex[0] else ''
    i.normal = None
    if m.tex[1]:
        p = finder.find(m.tex[1])
        if p and (m.rt in (24, 26, 27, 29, 22) or looks_like_normal(p)):
            i.normal = p
    if i.normal is None and d_stem:
        i.normal = finder.role(d_stem, 'normal')
    for r in ('spec', 'glossy', 'ocl', 'bump', 'blend', 'incan'):
        setattr(i, r, finder.role(d_stem, r) if d_stem else None)
    if i.glossy and i.spec == i.glossy:
        i.spec = None
    i.detail = m.tex[2]
    i.env = m.tex[3]
    i.alpha = bool(i.diffuse) and has_alpha(i.diffuse)
    i.users = users
    return i


def surface_from_pixels(info):
    a = load_rgba(info.diffuse, 128)
    if a is None:
        return None
    rgb = a[..., :3].reshape(-1, 3)
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    l_ = rgb[:, 0] * 0.299 + rgb[:, 1] * 0.587 + rgb[:, 2] * 0.114
    r, g, b = rgb.mean(axis=0)
    hi, lo = max(r, g, b), min(r, g, b)
    if hi - lo < 1e-4:
        hue = 0.0
    elif hi == r:
        hue = (60 * ((g - b) / (hi - lo))) % 360
    elif hi == g:
        hue = 60 * ((b - r) / (hi - lo)) + 120
    else:
        hue = 60 * ((r - g) / (hi - lo)) + 240
    s_mean, l_mean, l_std = float(sat.mean()), float(l_.mean()), float(l_.std())
    if 18 <= hue <= 55 and 0.15 <= s_mean <= 0.7 and l_std < 0.14 and l_mean > 0.25:
        return 'GROUND', f'sand / dirt colours (hue {hue:.0f})'
    if 70 <= hue <= 160 and s_mean >= 0.2 and l_mean < 0.6:
        return 'GROUND', f'grass colours (hue {hue:.0f})'
    if s_mean < 0.12 and info.spec:
        return 'METAL', 'grey with a spec map'
    if s_mean < 0.1 and l_std > 0.12 and not info.normal:
        return 'STONE', 'grey and rough-looking'
    return None


def up_fraction(users, either_way=False):
    """Share of faces pointing up (msh is Y-up) and whether they sit low in the model. either_way: faces
    pointing up or down count (level meshes that are placed turned over in the world)."""
    if np is None:
        return None
    up = tot = low = 0
    for mo, sg in users:
        pc, nc = sg.find(b'POSL'), sg.find(b'NRML')
        if not pc or not nc:
            continue
        P, N = floats(pc, 3), floats(nc, 3)
        tris = seg_tris(sg)
        if not tris:
            continue
        T = np.array(tris)
        n = N[T].mean(axis=1)
        y = P[T][..., 1].mean(axis=1)
        ups = (np.abs(n[:, 1]) if either_way else n[:, 1]) > 0.7
        up += int(ups.sum())
        tot += len(T)
        if len(y):
            low += int((ups & (y <= np.percentile(P[:, 1], 40))).sum())
    if not tot:
        return None
    return up / tot, (low / up) if up else 0.0


def classify(m, info, opts):
    low = m.name.lower()
    if low.endswith(('_incan', '_glow', '_alpha', '_glossy')):
        return 'SKIP', 'made by an earlier beautify / incan pass'
    if getattr(opts, 'reflect_mesh', '') and info.alpha and info.diffuse and reflect_alpha(info.diffuse):
        geo = up_fraction(info.users, either_way=True)
        if geo and geo[0] >= 0.6:
            return 'REFLECT', 'floor over %s: its alpha lets the mirrored room show through' % opts.reflect_mesh
    names = [m.name] + [stem(t) for t in (m.tex[0],) if t]
    glow = [g.lower() for g in getattr(opts, 'glow', ()) if g]
    if glow:
        hit = next((g for g in glow for n in names + [getattr(opts, 'current_file', '')] if n and
                    (n.lower() == g or (len(g) >= 4 and g in n.lower()))), None)
        if hit:
            return 'LIGHT', 'asked to glow (%s)' % hit
    part = info.alpha and info.diffuse and 0.0 < alpha_fraction(info.diffuse) < opts.partial_threshold
    for cat, words in CATEGORIES:
        if any(has_word(n, words) for n in names):
            if cat == 'GLASS' and any(has_word(n, ('frame', 'sill', 'trim', 'border', 'shutter')) for n in names):
                continue
            if cat == 'LIGHT' and not has_word(m.name, words):
                continue
            if cat == 'INCAN' and info.diffuse and not has_word(m.name, words):
                continue
            if cat == 'CUTOUT' and not (info.alpha and alpha_kind(info.diffuse) in ('CUTOUT', 'BLEND')):
                continue
            if cat in ('DECAL', 'FLOOR') and part:
                return 'PARTIAL', 'only a small part of the texture is see-through'
            if cat == 'FLOOR' and info.glossy:
                return 'GLOSSY', 'floor with a glossy spec texture'
            return cat, 'material / texture name'
    # what the material already is (special rendertypes made by hand are kept)
    if m.rt in (3, 7, 25):
        return 'KEEP', f'rendertype {m.rt} set by hand'
    if m.rt == 22:
        return 'REFRACT', 'already refractive'
    if m.rt in (6, 26, 29) and m.tex[3]:
        return 'CUBEFLOOR', 'already has a cubemap'
    if part:
        return 'PARTIAL', 'only a small part of the texture is see-through'
    if info.blend:
        return 'BLENDMAP', 'has a _blend map'
    if info.alpha:
        kind = alpha_kind(info.diffuse)
        if kind == 'CUTOUT' or m.flags & F_HARD:
            return 'CUTOUT', 'alpha is on / off'
        return 'DECAL', 'alpha is used'
    if m.flags & F_GLOW and not m.flags & F_BLEND:
        return 'LIGHT', 'already glows'
    user_names = [model_name(mo) for mo, sg in info.users]
    for cat, words in CATEGORIES:
        if cat in ('STONE', 'GROUND', 'WOOD', 'FABRIC', 'METAL') and any(has_word(n, words) for n in user_names):
            return cat, 'object name'
    look = surface_from_pixels(info) if info.diffuse and np is not None else None
    if look:
        return look[0], 'guessed: ' + look[1]
    geo = up_fraction(info.users)
    if geo and geo[0] >= 0.6 and geo[1] >= 0.5:
        return ('GLOSSY' if info.glossy else 'FLOOR'), f'{geo[0] * 100:.0f}% of faces point up, low in the model'
    if info.glossy:
        return 'GLOSSY', 'has a glossy spec texture'
    return 'DEFAULT', ''


def base_setup(m, cat, nm, opts, has_spec):
    spec = has_spec or opts.spec_default
    pp = F_PERPIXEL if opts.perpixel else 0
    old_rt, old_d = m.rt, (m.d0, m.d1)
    m.flags = 0

    def lit(s=True):
        m.rt = RT['NORMALMAPPED'] if nm else RT['NORMAL']
        m.flags = pp | (F_SPEC if s else 0)

    if cat == 'GLASS':
        if m.tex[3]:                     # reflections only with a cubemap
            m.rt = RT['NORMALMAPPED_ENVMAPPED'] if nm else RT['ENVMAPPED']
        else:
            m.rt = RT['NORMALMAPPED'] if nm else RT['NORMAL']
        m.flags = F_BLEND | F_SPEC | pp
    elif cat == 'REFRACT':
        m.rt, m.flags = RT['REFRACTION'], F_BLEND
    elif cat == 'SHIELD':
        m.rt, m.flags = RT['NORMAL'], F_BLEND | F_GLOW | F_DOUBLE
    elif cat in ('SCREEN', 'LIGHT'):
        m.rt, m.flags = RT['NORMAL'], F_GLOW
    elif cat == 'INCAN':
        m.rt, m.flags = RT['NORMAL'], F_BLEND | F_GLOW | (F_DOUBLE if opts.incan_doublesided else 0)
    elif cat == 'CUTOUT':
        lit(False)
        m.flags |= F_HARD | F_DOUBLE
    elif cat in ('DECAL', 'BLENDMAP'):
        lit(spec)
        m.flags |= F_BLEND | (F_DOUBLE if opts.alpha_doublesided else 0)
    elif cat == 'CUBEFLOOR':
        lit(True)
        if m.tex[3]:
            m.rt = RT['NORMALMAPPED_ENVMAPPED'] if nm else RT['ENVMAPPED']
    elif cat == 'METAL':
        lit(True)
    elif cat in ('STONE', 'WOOD'):
        lit(has_spec)
    elif cat == 'GROUND':
        m.rt = RT['NORMALMAPPED_TILED'] if nm else RT['NORMAL']
        m.flags = pp | (F_SPEC if has_spec else 0)
    elif cat == 'FABRIC':
        lit(False)
    elif cat in ('FLOOR', 'GLOSSY'):
        lit(True)
    elif cat == 'REFLECT':                 # see-through onto the *_Reflect mesh underneath, shiny
        lit(True)
        m.flags |= F_BLEND
    else:
        lit(spec)
    # data bytes: keep what was there when the rendertype stays, else sensible defaults
    if m.rt == old_rt:
        m.d0, m.d1 = old_d
    elif m.rt == RT['NORMALMAPPED_TILED']:
        m.d0, m.d1 = 1, 1
    elif m.rt == RT['REFRACTION']:
        m.d0, m.d1 = 0, 0
    else:
        m.d0, m.d1 = (old_d if old_rt in (0, 6, 26, 27) else (0, 0))


def platform_setup(m, cat, opts):
    plat = opts.platform
    if plat == 'PC':
        return
    m.flags &= ~F_PERPIXEL
    if m.rt in NO_NORMAL:
        m.rt = NO_NORMAL[m.rt]
    if plat == 'PS2' and cat not in ('FLOOR', 'CUBEFLOOR', 'GLOSSY', 'GLASS', 'REFLECT'):
        m.flags &= ~F_SPEC
    if plat == 'PSP':
        m.flags &= (F_BLEND | F_ADD | F_HARD | F_DOUBLE)
        m.rt = 0
        m.tex[2] = m.tex[3] = ''


def slots(m, normal_name, detail):
    """Texture slots for the rendertype."""
    if m.rt == RT['REFRACTION']:
        m.tex[1], m.tex[2] = normal_name or m.tex[1], ''
    elif m.rt in (24, 26, 27, 29):
        m.tex[1] = normal_name or m.tex[1]
    else:
        m.tex[1] = ''
    m.tex[2] = detail if m.rt != RT['REFRACTION'] else ''
    if m.rt not in (6, 26, 29):
        m.tex[3] = ''


def split_by(m2, mat, users, pick_fn, new_mat):
    """Move the triangles pick_fn(seg) chooses into new segments with new_mat. Returns triangles moved."""
    moved = 0
    for mo, sg in users:
        tris = seg_tris(sg)
        if not tris:
            continue
        pick = pick_fn(sg, tris)
        if pick is None:
            continue
        a = [t for t, p in zip(tris, pick) if p]
        b = [t for t, p in zip(tris, pick) if not p]
        if not a:
            continue
        g = mo.find(b'GEOM')
        if not b:
            set_mati(sg, new_mat.idx)
        else:
            M._write_tris(sg, b)
            new = subset_segment(sg, a)
            set_mati(new, new_mat.idx)
            g.children.insert(g.children.index(sg) + 1, new)
        moved += len(a)
    return moved


def uv_sample(sg, tris, img):
    """Image value (alpha or luminance array HxW) at each triangle's UV centre."""
    uc = sg.find(b'UV0L')
    if not uc or img is None:
        return None
    UV = floats(uc, 2)
    T = np.array(tris)
    c = UV[T].mean(axis=1)
    h, w = img.shape[:2]
    x = np.clip(((c[:, 0] % 1.0) * w).astype(int), 0, w - 1)
    y = np.clip(((1.0 - (c[:, 1] % 1.0)) * h).astype(int), 0, h - 1)
    return img[y, x]


class NameBook:
    def __init__(self):
        self.first, self.renamed, self.clashes = {}, {}, {}

    def name(self, path):
        if not path:
            return ''
        s = stem(path)
        key = s.lower()
        ap = os.path.normcase(os.path.abspath(path))
        first = self.first.setdefault(key, ap)
        if first != ap:
            self.clashes.setdefault(key, {first}).add(ap)
            if ap not in self.renamed:
                n = 2
                while f'{key}_{n}' in self.first:
                    n += 1
                self.renamed[ap] = f'{s}_{n}'
                self.first[f'{key}_{n}'] = ap
            return self.renamed[ap]
        return s


def beautify_materials(m2, finder, tw, opts, rep):
    mats = materials(m2)
    users = {}
    for mo, sg in model_segments(m2):
        users.setdefault(mati_of(sg), []).append((mo, sg))
    book = NameBook()
    for m in list(mats):
        info = analyze_material(m, users.get(m.idx, []), finder)
        cat, why = classify(m, info, opts)
        if cat in ('SKIP', 'KEEP', 'WATER'):
            rep.append(f"  material '{m.name}': {TYPE_LABEL[cat]}{' (' + why + ')' if why else ''}")
            continue
        nm_src = info.normal if opts.platform == 'PC' else None
        d_stem = book.name(info.diffuse) if info.diffuse else (stem(m.tex[0]) if m.tex[0] else '')
        n_stem = book.name(nm_src) if nm_src else ''
        has_spec = bool(info.spec)
        base_setup(m, cat, bool(n_stem), opts, has_spec)
        detail = info.detail
        platform_setup(m, cat, opts)
        if d_stem:
            m.tex[0] = d_stem + '.tga'
        slots(m, (n_stem + '.tga') if n_stem else '', detail)

        # ---- textures ----
        spec = None
        if opts.spec_to_alpha and has_spec and np is not None and tw.opts.write_textures:
            S = load_rgba(info.spec)
            if S is not None:
                spec = lum(S)
        D = load_rgba(info.diffuse) if info.diffuse else None
        need_d = D is not None and (not info.diffuse.lower().endswith('.tga') or stem(info.diffuse) != d_stem
                                    or (spec is not None and cat in OPAQUE) or cat in ('BLENDMAP', 'PARTIAL'))
        kind = 'incan' if cat == 'INCAN' else 'diffuse'
        if need_d:
            arr = D.copy()
            h, w = arr.shape[:2]
            if cat == 'BLENDMAP' and info.blend:
                B = load_rgba(info.blend)
                if B is not None:
                    arr[..., 3] = resample(lum(B), w, h)
                    m.tex[0] = tw.save(d_stem + '_blend', arr, kind) or m.tex[0]
            elif cat == 'PARTIAL':
                tw.save(d_stem + '_alpha', arr, kind)
                op = arr.copy()
                op[..., 3] = resample(spec, w, h) if spec is not None else 1.0
                tw.save(d_stem, op, kind)
            else:
                if spec is not None and cat in OPAQUE:
                    arr[..., 3] = resample(spec, w, h)
                tw.save(d_stem, arr, kind)
        if n_stem and nm_src:
            N = load_rgba(nm_src)
            if N is not None and (spec is not None or not nm_src.lower().endswith('.tga')
                                  or stem(nm_src) != n_stem):
                arr = N.copy()
                if spec is not None:
                    arr[..., 3] = resample(spec, arr.shape[1], arr.shape[0])
                tw.save(n_stem, arr, 'normal')
            tw.option(n_stem, '-format bump_alpha' if spec is not None else '-format bump')
        m.write()
        rep.append(f"  material '{m.name}': {TYPE_LABEL[cat]}{' (' + why + ')' if why else ''} -> rendertype "
                   f"{m.rt}, {m.flag_text()}; textures {', '.join(t for t in m.tex if t) or '-'}")

        # ---- splits ----
        if cat == 'PARTIAL' and D is not None and np is not None:
            am = add_material(m2, m, m.name + '_alpha')
            base_setup(am, 'DECAL', bool(n_stem), opts, has_spec)
            platform_setup(am, 'DECAL', opts)
            am.tex = list(m.tex)
            am.tex[0] = (d_stem + '_alpha.tga') if tw.opts.write_textures and Image is not None else m.tex[0]
            am.write()
            al = D[..., 3]

            def pick(sg, tris):
                v = uv_sample(sg, tris, al)
                return None if v is None else v < opts.partial_cutoff
            n = split_by(m2, m, users.get(m.idx, []), pick, am)
            rep.append(f"    partial alpha: {n} see-through triangle(s) -> '{am.name}'")
        if cat == 'GLOSSY' and info.glossy:
            gm = add_material(m2, m, m.name + '_glossy')
            base_setup(gm, 'FLOOR', bool(n_stem), opts, True)
            platform_setup(gm, 'FLOOR', opts)
            gm.tex = list(m.tex)
            G = load_rgba(info.glossy)
            if G is not None and D is not None:
                arr = D.copy()
                arr[..., 3] = resample(lum(G), arr.shape[1], arr.shape[0])
                gm.tex[0] = tw.save(d_stem + '_glossy', arr) or gm.tex[0]
            gm.write()

            def pick_up(sg, tris):
                nc = sg.find(b'NRML')
                if not nc:
                    return None
                N_ = floats(nc, 3)
                return N_[np.array(tris)].mean(axis=1)[:, 1] > opts.glossy_up
            n = split_by(m2, m, users.get(m.idx, []), pick_up, gm)
            rep.append(f"    glossy: {n} up-facing triangle(s) -> '{gm.name}'")
    for k, paths in book.clashes.items():
        rep.append(f"  texture name clash '{k}': {len(paths)} different files - the extra ones were renamed")


# ---------------------------------------------------------------------------------------------------------
# 2b. reflective floors over a *_Reflect mesh
REFLECT_FLOOR_ALPHA = 0.85        # how much of the floor covers the mirrored room (TFU floors: 0.6 - 0.9)


def _msh_y_range(path):
    """(min y, median y, max y) of every visible vertex of a .msh, in the file's own space."""
    try:
        m2 = M.msh2(M.load(path))
    except Exception:
        return None
    ys = []
    for mo, sg in model_segments(m2):
        n = model_name(mo).lower()
        if n.startswith(('collision', 'sv_', 'p_', 'c_')) or LOD_RE.search(n):
            continue
        pc = sg.find(b'POSL')
        if pc:
            ys.append(floats(pc, 3)[:, 1])
    if not ys:
        return None
    y = np.concatenate(ys)
    return float(y.min()), float(np.median(y)), float(y.max())


def reflect_floors(m2, folder, finder, tw, opts, rep):
    """The game draws a mirrored copy of the room (<name>_Reflect) under see-through floors. Every floor
    triangle that lies on the mirror plane gets a blended + specular '<material>_reflect' material whose
    alpha lets the mirrored room show through - also floors whose texture has no alpha of its own."""
    if np is None or not opts.reflect_mesh:
        return 0
    rr = _msh_y_range(os.path.join(folder, opts.reflect_mesh))
    if rr is None:
        return 0
    ys = []
    for mo, sg in model_segments(m2):
        pc = sg.find(b'POSL')
        if pc and not model_name(mo).lower().startswith(('collision', 'sv_')):
            ys.append(floats(pc, 3)[:, 1])
    if not ys:
        return 0
    main_med = float(np.median(np.concatenate(ys)))
    above = rr[1] > main_med              # the mirrored room sits above in the file (level stored upside down)
    plane = rr[0] if above else rr[2]
    tol = max(0.02, 0.002 * (rr[2] - rr[0]))
    face = -1.0 if above else 1.0         # floor faces point away from the mirrored room
    mats = materials(m2)
    users = {}
    for mo, sg in model_segments(m2):
        if not model_name(mo).lower().startswith(('collision', 'sv_')):
            users.setdefault(mati_of(sg), []).append((mo, sg))
    total = 0
    for m in list(mats):
        low = m.name.lower()
        if low.endswith(('_reflect', '_incan', '_glow')) or (m.flags & F_BLEND):
            continue

        def pick(sg, tris):
            pc = sg.find(b'POSL')
            if not pc:
                return None
            P = floats(pc, 3)
            T = np.array(tris)
            tp = P[T]
            on = np.all(np.abs(tp[..., 1] - plane) <= tol, axis=1)
            n = np.cross(tp[:, 1] - tp[:, 0], tp[:, 2] - tp[:, 0])
            ln = np.linalg.norm(n, axis=1) + 1e-12
            nc = sg.find(b'NRML')
            if nc:                         # winding can be either way: trust the stored normals
                ny = floats(nc, 3)[T][..., 1].mean(axis=1)
            else:
                ny = n[:, 1] / ln
            return on & (ny * face > 0.8)
        if not any(pick(sg, seg_tris(sg)) is not None and pick(sg, seg_tris(sg)).any()
                   for mo, sg in users.get(m.idx, []) if seg_tris(sg)):
            continue
        rm = add_material(m2, m, m.name + '_reflect')
        base_setup(rm, 'REFLECT', rm.rt in (24, 26, 27, 29) and bool(rm.tex[1]), opts, True)
        platform_setup(rm, 'REFLECT', opts)
        rm.tex = list(m.tex)
        src = finder.find(m.tex[0]) if m.tex[0] else None
        if src and not (has_alpha(src) and reflect_alpha(src)):
            D = load_rgba(src)
            if D is not None:
                arr = D.copy()
                arr[..., 3] = np.minimum(arr[..., 3], REFLECT_FLOOR_ALPHA)   # cut-out holes stay holes
                rm.tex[0] = tw.save(stem(m.tex[0]) + '_reflect', arr) or rm.tex[0]
        rm.write()
        n = split_by(m2, m, users.get(m.idx, []), pick, rm)
        total += n
        rep.append(f"  reflective floor: {n} triangle(s) of '{m.name}' over {opts.reflect_mesh} -> "
                   f"'{rm.name}' (blended {REFLECT_FLOOR_ALPHA:.0%} + specular)")
    return total


# ---------------------------------------------------------------------------------------------------------
# 3. incans
def make_incans(m2, finder, tw, opts, rep):
    if opts.platform == 'PSP':
        return 0
    mats = materials(m2)
    names = {m.name.lower() for m in mats}
    users = {}
    for mo, sg in model_segments(m2):
        users.setdefault(mati_of(sg), []).append((mo, sg))
    made = 0
    for m in mats:
        if m.name.lower().endswith(('_incan', '_glow', '_alpha', '_glossy')) or m.name.lower() + '_incan' in names:
            continue
        if m.flags & F_GLOW:
            continue                       # already glows as a whole
        d = stem(m.tex[0]) if m.tex[0] else ''
        src = finder.role(d, 'incan') if d else None
        if not src:
            continue
        I = load_rgba(src) if np is not None else None
        im = add_material(m2, m, m.name + '_incan')
        im.rt, im.d0, im.d1 = 0, 0, 0
        im.flags = F_BLEND | F_GLOW | (F_DOUBLE if opts.incan_doublesided else 0)
        name = stem(src)
        if I is not None:
            arr = I.copy()
            arr[..., 3] = np.maximum(lum(arr), arr[..., 3] * (lum(arr) > 0.02))     # glow strength in alpha
            name = (tw.save(name, arr, 'incan') or name + '.tga')[:-4]
        im.tex = [name + '.tga', '', '', '']
        im.write()
        lit = lum(I) if I is not None else None
        added = 0
        for mo, sg in users.get(m.idx, []):
            tris = seg_tris(sg)
            if not tris:
                continue
            v = uv_sample(sg, tris, lit) if lit is not None else None
            pick = [True] * len(tris) if v is None else list(v > 0.06)
            sel = [t for t, p in zip(tris, pick) if p]
            if not sel:
                continue
            new = subset_segment(sg, sel)
            pc, nc = new.find(b'POSL'), new.find(b'NRML')
            if pc and nc:
                P, N = floats(pc, 3).copy(), floats(nc, 3)
                P += N * opts.incan_offset
                pc.data = M.pad4(struct.pack('<I', len(P)) + P.astype('<f4').tobytes())
            set_mati(new, im.idx)
            g = mo.find(b'GEOM')
            g.children.insert(g.children.index(sg) + 1, new)
            added += len(sel)
        rep.append(f"  incan: '{m.name}' -> '{im.name}' ({os.path.basename(src)}, {added} lit triangle(s))")
        made += 1
    return made


# ---------------------------------------------------------------------------------------------------------
# 4. prepare: collision / shadow volume / LOD copies
def cluster_decimate(P, tris, target):
    """Vertex clustering: merge vertices on a grid until the triangle count is <= target.
    -> (kept vertex indices, new triangles in kept-vertex indices)"""
    T = np.array(tris)
    lo, hi = P.min(axis=0), P.max(axis=0)
    size = float(np.max(hi - lo)) or 1.0
    best = None
    a, b = size / 2000.0, size / 2.0
    for _ in range(18):
        cell = math.sqrt(a * b)
        key = np.floor((P - lo) / cell).astype(np.int64)
        _, rep_of = np.unique(key, axis=0, return_inverse=True)
        rep_of = rep_of.reshape(-1)
        nt = rep_of[T]
        ok = (nt[:, 0] != nt[:, 1]) & (nt[:, 1] != nt[:, 2]) & (nt[:, 0] != nt[:, 2])
        nt = nt[ok]
        nt = np.unique(np.sort(nt, axis=1), axis=0) if False else nt
        if len(nt) <= target:
            best = (rep_of, nt)
            b = cell
        else:
            a = cell
        if b / a < 1.05:
            break
    if best is None:
        return None
    rep_of, nt = best
    # each cluster keeps the vertex nearest its centre (so it keeps that vertex's UV / normal)
    n_cl = rep_of.max() + 1
    sums = np.zeros((n_cl, 3))
    np.add.at(sums, rep_of, P)
    cnt = np.bincount(rep_of, minlength=n_cl)[:, None]
    centre = sums / np.maximum(cnt, 1)
    d = np.linalg.norm(P - centre[rep_of], axis=1)
    order = np.lexsort((d, rep_of))
    first = np.ones(len(order), bool)
    first[1:] = rep_of[order][1:] != rep_of[order][:-1]
    keep_vertex = np.full(n_cl, -1)
    keep_vertex[rep_of[order][first]] = order[first]
    tris_v = keep_vertex[nt]
    return tris_v


def lod_segment(sg, ratio):
    pc = sg.find(b'POSL')
    tris = seg_tris(sg)
    if not pc or len(tris) < 8:
        return None
    P = floats(pc, 3)
    target = max(4, int(len(tris) * ratio))
    tv = cluster_decimate(P, tris, target)
    if tv is None or len(tv) == 0:
        return None
    return subset_segment(sg, [tuple(int(x) for x in t) for t in tv])


def prepare(m2, opts, rep):
    models = m2.find_all(b'MODL')
    names = [model_name(mo) for mo in models]
    low = [n.lower() for n in names]
    has_coll = any(n.startswith('collision') or n.startswith(('p_', 'c_', 'cs_')) for n in low) or \
        any(mo.find(b'SWCI') for mo in models)
    has_sv = any(n.startswith('sv_') for n in low)
    has_lod = any(LOD_RE.search(n) for n in low)
    mndx = [M._count(mo.find(b'MNDX')) for mo in models if mo.find(b'MNDX')]
    nxt = [max(mndx or [0]) + 1]
    used = set(low)
    added = {'collision': 0, 'sv': 0, 'lod': 0}
    if any(n.startswith(('hp_fire', 'hp_weapon')) for n in low):
        rep.append('  prepare: skipped (held weapon / unit attachment - has hp_fire)')
        return added
    if any(n.endswith('_reflect') for n in low if not n.startswith(('collision', 'sv_'))):
        rep.append('  prepare: skipped (mirrored *_Reflect copy under a floor - no collision or shadows)')
        return added

    def new_model(src, name, parent, segs, hidden, mtype=None):
        nm, k = name, 1
        while nm.lower() in used:
            nm = f'{name}_{k}'
            k += 1
        used.add(nm.lower())
        g_src = src.find(b'GEOM')
        geom = M.Chunk(b'GEOM', None, [])
        bb = g_src.find(b'BBOX')
        if bb:
            geom.children.append(M.Chunk(b'BBOX', bb.data))
        geom.children += segs
        kids = [M.Chunk(b'MTYP', struct.pack('<I', mtype if mtype is not None else 0)),
                M.Chunk(b'MNDX', struct.pack('<I', nxt[0])),
                M.Chunk(b'NAME', s0(nm)), M.Chunk(b'PRNT', s0(parent))]
        nxt[0] += 1
        if hidden:
            kids.append(M.Chunk(b'FLGS', struct.pack('<I', 1)))
        kids.append(M.Chunk(b'TRAN', struct.pack('<10f', 1, 1, 1, 0, 0, 0, 1, 0, 0, 0)))
        kids.append(geom)
        mt = src.find(b'MTYP')
        if mtype is None and mt:
            kids[0] = M.Chunk(b'MTYP', mt.data)
        return M.Chunk(b'MODL', None, kids), nm

    out = []
    for mo in models:
        out.append(mo)
        nm = model_name(mo)
        g = mo.find(b'GEOM')
        if not g or not g.find_all(b'SEGM') or is_helper(nm) or is_skinned(mo):
            continue
        fl = mo.find(b'FLGS')
        if fl and M._count(fl) & 1:
            continue
        segs = [sg for sg in g.find_all(b'SEGM') if seg_tris(sg)]
        if not segs:
            continue
        if opts.collision and not has_coll:
            cs = []
            for sg in segs:
                c = deep_copy(sg)
                set_mati(c, 0)
                cs.append(c)
            out.append(new_model(mo, 'collision_' + nm, nm, cs, True)[0])
            added['collision'] += 1
        if opts.shadow and not has_sv:
            vs = [deep_copy(sg) for sg in segs]
            out.append(new_model(mo, 'sv_' + nm, nm, vs, True)[0])
            added['sv'] += 1
        if opts.lods and not has_lod and np is not None and sum(len(seg_tris(sg)) for sg in segs) >= opts.lod_min_tris:
            for k, ratio in zip((2, 3), opts.lod_ratios):
                ls = [x for x in (lod_segment(sg, ratio) for sg in segs) if x is not None]
                if ls:
                    out.append(new_model(mo, f'{nm}_lod{k}', nm, ls, False)[0])
                    added['lod'] += 1
    # keep MSH2's other chunks in place, models in order
    kids = []
    it = iter(out)
    first = True
    for c in m2.children:
        if c.tag == b'MODL':
            if first:
                kids += out
                first = False
            continue
        kids.append(c)
    m2.children = kids
    if any(added.values()):
        rep.append(f"  prepare: {added['collision']} collision_, {added['sv']} sv_ and {added['lod']} LOD model(s) added")
    else:
        why = []
        if has_coll:
            why.append('has collision')
        if has_sv:
            why.append('has sv_')
        if has_lod:
            why.append('has LODs')
        rep.append('  prepare: nothing to add' + (f" ({', '.join(why)})" if why else ' (skinned / no plain meshes)'))
    return added


# ---------------------------------------------------------------------------------------------------------
def beautify_file(path, out_path, opts, extra_tex_dirs=()):
    """Beautify one .msh. Returns (ok, report lines, texture files written)."""
    rep = []
    root = M.load(path)
    m2 = M.msh2(root)
    if m2 is None:
        return False, ['  not a .msh with geometry (no MSH2)'], []
    if not m2.find(b'MATL') or not any(mo.find(b'GEOM') for mo in m2.find_all(b'MODL')):
        return False, ['  no materials / meshes (animation or empty .msh) - skipped'], []
    finder = TexFinder(os.path.dirname(os.path.abspath(path)), extra_tex_dirs)
    opts.current_file = os.path.splitext(os.path.basename(path))[0]
    folder, fname = os.path.split(os.path.abspath(path))
    want = os.path.splitext(fname)[0].lower() + '_reflect.msh'
    opts.reflect_mesh = next((f for f in os.listdir(folder) if f.lower() == want), '')
    tw = TexWriter(os.path.dirname(os.path.abspath(out_path)), opts)
    steps = set(opts.steps)
    if 'cleanup' in steps:
        n = fix_geom_bounds(m2)
        if n:
            rep.append(f'  bounding boxes fixed on {n} model(s)')
        if opts.mask_colours:
            n = fix_mask_colours(m2)
            if n:
                rep.append(f'  mask vertex colours made white in {n} segment(s)')
        if opts.merge_dupes:
            n = merge_duplicates(m2)
            if n:
                rep.append(f'  {n} duplicate material(s) merged')
    if 'materials' in steps:
        beautify_materials(m2, finder, tw, opts, rep)
        reflect_floors(m2, folder, finder, tw, opts, rep)
    if getattr(opts, 'glow', ()):
        g = glow_materials(m2, opts.glow, opts.current_file)
        if g:
            rep.append('  made to glow: ' + ', '.join(g))
    if 'incans' in steps:
        make_incans(m2, finder, tw, opts, rep)
    if 'prepare' in steps:
        prepare(m2, opts, rep)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    M.save(root, out_path)
    M.load(out_path)                       # re-read: the file must parse
    return True, rep, tw.written


def collect(paths, recursive=False):
    out = []
    for p in paths:
        p = p.strip('"')
        if os.path.isdir(p):
            if recursive:
                for r, ds, fs in os.walk(p):
                    ds[:] = [d for d in ds if d.lower() not in ('beautified', '_msh_backup')]
                    out += [os.path.join(r, f) for f in sorted(fs) if f.lower().endswith('.msh')]
            else:
                out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith('.msh')]
        elif p.lower().endswith('.msh') and os.path.isfile(p):
            out.append(p)
    seen, res = set(), []
    for f in out:
        k = os.path.normcase(os.path.abspath(f))
        if k not in seen:
            seen.add(k)
            res.append(os.path.abspath(f))
    return res


def run(paths, opts, out_dir='', overwrite_files=False, recursive=False, backup=True):
    log = opts.log
    files = collect(paths, recursive)
    if not files:
        log('No .msh files found.')
        return 0, 0, 0
    log(f"{len(files)} .msh file(s) - platform {opts.platform}, steps: {', '.join(opts.steps)}"
        + ('' if Image is not None else '   (Pillow / numpy missing: textures and pixel checks are skipped)'))
    ok = skipped = failed = 0
    for i, f in enumerate(files, 1):
        folder, name = os.path.split(f)
        if overwrite_files and not backup:
            dst = f
        elif overwrite_files:
            bak = backup_dir(folder, '_msh_backup')
            os.makedirs(bak, exist_ok=True)
            if not os.path.exists(os.path.join(bak, name)):
                shutil.copy2(f, os.path.join(bak, name))
            dst = f
        else:
            dst = os.path.join(out_dir or os.path.join(folder, 'beautified'), name)
        log(f'[{i}/{len(files)}] {f}')
        try:
            good, rep, written = beautify_file(f, dst, opts)
            for line in rep:
                log(line)
            if good:
                ok += 1
                log(f'  -> {dst}' + (f'  (+{len(written)} texture file(s))' if written else ''))
            else:
                skipped += 1
        except MemoryError:
            _IMG.clear()
            _IMG_BYTES[0] = 0
            failed += 1
            log('  FAILED: out of memory on this file (its textures are too big for this Python) - skipped')
        except Exception as e:
            import traceback
            failed += 1
            log(f'  FAILED: {e}')
            log(traceback.format_exc())
        if i % 25 == 0:
            gc.collect()
    log(f'Done: {ok} beautified, {skipped} skipped, {failed} failed.')
    return ok, skipped, failed



# ==========================================================================
# Command line (used by MSHIFY.bat)
# ==========================================================================

def _pick_files(files, sel):
    if sel.strip().upper() in ("A", "ALL", "*", ""):
        return list(files)
    out = []
    for part in re.split(r"[,\s]+", sel.strip()):
        if not part:
            continue
        m = re.match(r"^(\d+)-(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if not (1 <= a <= b <= len(files)):
                raise ValueError(part)
            out += files[a - 1:b]
        elif part.isdigit() and 1 <= int(part) <= len(files):
            out.append(files[int(part) - 1])
        else:
            raise ValueError(part)
    return list(dict.fromkeys(out))


def cmd_scan(a):
    files = find_scene_files([a.input])
    if not files:
        print(red("   No .fbx, .gltf, .glb, .obj or .gto files were found there."))
        return 3
    base = a.input if os.path.isdir(a.input) else os.path.dirname(a.input)
    kinds = {}
    for f in files:
        kinds[os.path.splitext(f)[1].lower()] = kinds.get(os.path.splitext(f)[1].lower(), 0) + 1
    if not os.path.isdir(a.input):
        base = os.path.dirname(_jk_split(a.input)[0])
    for i, f in enumerate(files[:200], 1):
        size = _scene_file_size(f)
        arc, inner = _jk_split(f)
        shown = os.path.relpath(arc, base) + (" > " + inner if inner else "")
        print("   %s %-60s %s" % (cyan("%3d" % i), shown[-60:],
                                  grey("%.1f MB" % (size / 1048576.0) if size > 1048576 else "%d KB" % (size // 1024))))
    if len(files) > 200:
        print(grey("   ... and %d more" % (len(files) - 200)))
    print("   %s %s" % (grey("•"), grey(", ".join("%d %s" % (n, k) for k, n in sorted(kinds.items())))))
    return 0


def cmd_scene_pick(a):
    files = find_scene_files([a.input])
    try:
        chosen = _pick_files(files, a.files)
    except ValueError as e:
        print("'%s' is not a file number from the list." % e)
        return 2
    if not chosen:
        print("No files selected.")
        return 2
    print("%d file(s)" % len(chosen))
    return 0


def cmd_scene(a):
    log = Log()
    files = find_scene_files([a.input])
    try:
        chosen = _pick_files(files, a.files)
    except ValueError as e:
        print(red("   '%s' is not a file number from the list." % e))
        return 2
    if not chosen:
        print(red("   No model files selected."))
        return 2
    os.makedirs(a.out, exist_ok=True)
    a.textures = [t for t in (a.textures or "").split(";") if t]
    yn = lambda v: "yes" if v else "no"
    log(grey("   Source: %s" % a.input))
    log(grey("   Output: %s" % a.out))
    log(grey("   Mode %s, up axis %s, scale %.4g, collision %s, LODs %s, shadow volumes %s, "
             "normal maps %s, vertex colours %s" % (
                 "one world per file" if a.mode == "level" else "one msh per file", a.up, a.scale,
                 yn(a.collision), yn(a.lods), a.shadows, yn(a.normalmaps), yn(a.colors))))
    log("")
    totals = dict(msh=0, objects=0, missing=0, failed=0, textures=0)
    for n, f in enumerate(chosen, 1):
        if a.mode == "level" or len(chosen) <= 20 or n % 25 == 1:
            log(bold(cyan(" ▶ %s" % os.path.basename(f))) + grey("  (%d of %d)" % (n, len(chosen))))
        try:
            r = convert_scene_file(f, a.out, a, log)
        except Exception as e:
            log("   " + red("x") + " %s failed: %s: %s" % (os.path.basename(f), type(e).__name__, e))
            r = dict(msh=0, objects=0, missing=0, failed=1, textures=0)
        for k in totals:
            totals[k] += r[k]
    log("")
    if a.mode == "level":
        log(bold(green(" ✔ Done: %d file(s), %d msh, %d objects placed" % (
            len(chosen), totals["msh"], totals["objects"]))))
    else:
        log(bold(green(" ✔ Done: %d msh written to %s" % (totals["msh"], os.path.join(a.out, "msh")))))
    if totals["failed"] or totals["textures"]:
        log(yellow("   %d file(s) or meshes failed, %d texture problem(s) - see the list above" % (
            totals["failed"], totals["textures"])))
    log_path = os.path.join(a.out, "MSHIFY_log.txt")
    log.save(log_path)
    print(grey("   Log saved to %s" % log_path))
    return 0


def cmd_dump(a):
    for f in a.files:
        try:
            g = GtoFile(open(f, "rb").read())
        except Exception as e:
            print(red("   %s: %s" % (f, e)))
            continue
        out = os.path.splitext(f)[0] + "_gto.txt"
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(g.dump() + "\n")
        print("   %s %s -> %s" % (green("✔"), os.path.basename(f), out))
    return 0


def cmd_chars_scan(a):
    files = find_characters([a.input])
    if not files:
        print(red("   No rigged models were found there (TFU .mdl with a skeleton, or FBX / glTF with a skin)."))
        return 3
    base = a.input if os.path.isdir(a.input) else os.path.dirname(a.input)
    for i, f in enumerate(files, 1):
        print("   %s %s" % (cyan("%3d" % i), os.path.relpath(f, base)))
    return 0


def cmd_chars_pick(a):
    try:
        chosen = _pick_files(find_characters([a.input]), a.files)
    except ValueError as e:
        print("'%s' is not a file number from the list." % e)
        return 2
    if not chosen:
        print("No files selected.")
        return 2
    print("%d model(s)" % len(chosen))
    return 0


def cmd_chars(a):
    log = Log()
    try:
        chosen = _pick_files(find_characters([a.input]), a.files)
    except ValueError as e:
        print(red("   '%s' is not a file number from the list." % e))
        return 2
    if not chosen:
        print(red("   No rigged models selected."))
        return 2
    os.makedirs(a.out, exist_ok=True)
    a.textures = [t for t in (a.textures or "").split(";") if t]
    log(grey("   Source: %s" % a.input))
    log(grey("   Output: %s" % a.out))
    total = 0
    for n, f in enumerate(chosen, 1):
        log(bold(cyan(" ▶ %s" % os.path.basename(f))) + grey("  (%d of %d)" % (n, len(chosen))))
        try:
            total += convert_character_file(f, a.out, a, log)
        except Exception as e:
            log("   " + red("x") + " %s failed: %s: %s" % (os.path.basename(f), type(e).__name__, e))
    log("")
    log(bold(green(" ✔ Done: %d rigged msh written to %s" % (total, os.path.join(a.out, "msh")))))
    log_path = os.path.join(a.out, "MSHIFY_characters_log.txt")
    log.save(log_path)
    print(grey("   Log saved to %s" % log_path))
    return 0



def cmd_beautify_scan(a):
    files = collect([a.input], a.recursive)
    if not files:
        print(red("   No .msh files found."))
        return 3
    base = a.input if os.path.isdir(a.input) else os.path.dirname(a.input)
    for i, f in enumerate(files, 1):
        print("   %s  %s" % (bold("%3d" % i), os.path.relpath(f, base)))
    print(grey("   %d .msh file(s)" % len(files)))
    return 0


def cmd_beautify_pick(a):
    files = collect([a.input], a.recursive)
    try:
        chosen = _pick_files(files, a.files)
    except ValueError as e:
        print("'%s' is not a file number from the list." % e)
        return 2
    if not chosen:
        print("No files selected.")
        return 2
    print("%d .msh file(s)" % len(chosen))
    return 0


def cmd_beautify(a):
    o = Options()
    o.platform = a.platform
    o.steps = tuple(x.strip() for x in a.steps.split(",") if x.strip() in STEPS)
    o.collision, o.shadow, o.lods = bool(a.collision), a.shadows != "none", bool(a.lods)
    o.write_textures = bool(a.textures)
    o.mask_colours = not a.keep_colors
    o.glow = tuple(re.sub(r"\.(tga|png|dds|msh)$", "", x.strip(), flags=re.I)
                   for x in (getattr(a, "glow", "") or "").split(",") if x.strip())
    if Image is None:
        print(yellow("   Pillow / numpy are not installed (pip install pillow numpy): only materials are "
                     "changed - no textures, pixel checks or LOD copies."))
    log = Log()

    def out(line):
        t = line.strip()
        if t.startswith("FAILED"):
            log(red(line), line)
        elif t.startswith("->") or t.startswith("Done"):
            log(green(line), line)
        elif line.startswith("["):
            log(cyan(line), line)
        elif "skipped" in t or "clash" in t:
            log(yellow(line), line)
        else:
            log(line)
    o.log = out
    files = collect([a.input], a.recursive)
    try:
        files = _pick_files(files, a.files or "A")
    except ValueError as e:
        print(red("   '%s' is not a file number from the list." % e))
        return 1
    if True:
        if not files:
            print(red("   No files match that selection."))
            return 1
    ok, sk, fail = run(files, o, a.out, a.overwrite, False, not a.no_backup)
    base = a.out or (a.input if os.path.isdir(a.input) else os.path.dirname(a.input))
    try:
        log.save(os.path.join(base, "MSHIFY_beautify_log.txt"))
    except OSError:
        pass
    return 0 if not fail else 2



# ==========================================================================
# Scale a whole world: every .msh in its msh folder and every object position in its .wld / .lyr files
# ==========================================================================
def scale_msh_file(path, f):
    """Scale one .msh about its origin: vertices, model positions, bounding boxes, collision primitives."""
    with open(path, "rb") as fh:
        root = M.parse_bytes(fh.read())
    m2 = M.msh2(root)
    if m2 is None:
        return False

    def mulf(c, idx, k):
        d = bytearray(c.data)
        for i in idx:
            if 4 * i + 4 <= len(d):
                struct.pack_into("<f", d, 4 * i, struct.unpack_from("<f", d, 4 * i)[0] * k)
        c.data = bytes(d)
    for mo in m2.find_all(b"MODL"):
        tr = mo.find(b"TRAN")
        if tr is not None:
            mulf(tr, (7, 8, 9), f)
        sw = mo.find(b"SWCI")
        if sw is not None:
            mulf(sw, (1, 2, 3), f)
        g = mo.find(b"GEOM")
        if g is None:
            continue
        bb = g.find(b"BBOX")
        if bb is not None:
            mulf(bb, (4, 5, 6, 7, 8, 9, 10), f)
        for sg in g.find_all(b"SEGM"):
            pc = sg.find(b"POSL")
            if pc is not None:
                mulf(pc, [1 + i for i in range(M._count(pc) * 3)], f)
            cl = sg.find(b"CLTH")
    sinf = m2.find(b"SINF")
    if sinf is not None and sinf.find(b"BBOX") is not None:
        mulf(sinf.find(b"BBOX"), (4, 5, 6, 7, 8, 9, 10), f)
    M.save(root, path)
    M.load(path)
    return True


_POS_RE = re.compile(r"(ChildPosition\()\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*(\))")


def backup_dir(folder, kind):
    """Where backups of files in `folder` go. Inside a BF2 data folder (data_XXX with Worlds / Common) they go
    OUTSIDE it, to <ModTools>\\_mshify_backups\\<data_XXX>\\<same sub path>\\<kind>: WorldEdit and the munge pick
    up every .msh / .odf / .tga under the data folder by file name, so a backup copy inside it can be loaded
    instead of the real file. Elsewhere the backup sits next to the files."""
    folder = os.path.abspath(folder)
    d = folder
    while True:
        parent = os.path.dirname(d)
        if parent == d:
            break
        if os.path.basename(d).lower().startswith("data_") or (
                os.path.isdir(os.path.join(d, "Worlds")) and os.path.isdir(os.path.join(d, "Common"))):
            return os.path.join(parent, "_mshify_backups", os.path.basename(d), os.path.relpath(folder, d), kind)
        d = parent
    return os.path.join(folder, kind)


def scale_world(world_path, f, log, msh=True, placements=True, backup=True, all_objects=False, keep_stock=False):
    w = find_world(world_path)
    if not w:
        raise ValueError("no .wld found in %s" % world_path)
    root = w["root"]
    bdir = backup_dir(root, "_mshify_scale_backup")
    n_msh = n_obj = 0
    import shutil as _sh
    if msh:
        mdir = os.path.join(root, "msh")
        files = sorted(x for x in os.listdir(mdir) if x.lower().endswith(".msh")) if os.path.isdir(mdir) else []
        for i, fn in enumerate(files):
            p = os.path.join(mdir, fn)
            if backup:
                os.makedirs(os.path.join(bdir, "msh"), exist_ok=True)
                b = os.path.join(bdir, "msh", fn)
                if not os.path.exists(b):
                    _sh.copy2(p, b)
            progress(i, len(files), fn)
            try:
                if scale_msh_file(p, f):
                    n_msh += 1
            except Exception as e:
                log("   %s %s: %s" % (red("x"), fn, e))
        progress(len(files), len(files), "")
        log("   %s %d .msh scaled by %g" % (green("✔"), n_msh, f))
    if placements:
        # only objects whose model lives in this world's msh folder (and so was scaled) move; stock / other
        # objects (template props, command posts, turrets, droids ...) keep their place and size
        mdir = os.path.join(root, "msh")
        scaled = {os.path.splitext(x)[0].lower() for x in os.listdir(mdir) if x.lower().endswith(".msh")} \
            if os.path.isdir(mdir) else set()
        geo = {}
        odir = os.path.join(root, "odf")
        if os.path.isdir(odir):
            for x in os.listdir(odir):
                if x.lower().endswith(".odf"):
                    try:
                        t, _ = _read(os.path.join(odir, x))
                    except OSError:
                        continue
                    m = re.search(r'^\s*GeometryName\s*=\s*"?([^"\r\n]+?)(?:\.msh)?"?\s*$', t, re.M | re.I)
                    if m:
                        geo[os.path.splitext(x)[0].lower()] = m.group(1).strip().lower()

        def ours(cls):
            # every object keeps its place relative to the scaled level - except control zones (common
            # objects the mapper places by hand) and, with keep_stock, objects whose model was not scaled
            c = cls.lower()
            if "controlzone" in c and not all_objects:
                return False
            if keep_stock and not all_objects:
                return c in scaled or geo.get(c, "") in scaled
            return True
        files = [os.path.join(w["wld_dir"], x) for x in sorted(os.listdir(w["wld_dir"]))
                 if x.lower().endswith((".wld", ".lyr"))]
        kept_total = 0
        for p in files:
            text, enc = _read(p)
            cnt, kept = [0], [0]

            def rep_obj(mo):
                if not ours(mo.group(2)):
                    kept[0] += 1
                    return mo.group(0)

                def rep(m):
                    cnt[0] += 1
                    return "%s%f, %f, %f%s" % (m.group(1), float(m.group(2)) * f, float(m.group(3)) * f,
                                               float(m.group(4)) * f, m.group(5))
                return _POS_RE.sub(rep, mo.group(0), count=1)
            new = _OBJ_RE.sub(rep_obj, text)
            kept_total += kept[0]
            if cnt[0]:
                if backup:
                    os.makedirs(os.path.join(bdir, "world"), exist_ok=True)
                    b = os.path.join(bdir, "world", os.path.basename(p))
                    if not os.path.exists(b):
                        _sh.copy2(p, b)
                _write(p, new, enc)
                n_obj += cnt[0]
                log("   %s %s: %d object positions scaled" % (green("✔"), os.path.basename(p), cnt[0]))
        if kept_total:
            log(grey("   %d object(s) kept their position (control zones%s)" % (
                kept_total, "" if not keep_stock else " and objects whose model is not in this world's msh folder")))
        log(grey("   Regions, paths, planning, barriers and the terrain are not scaled - redo them in ZeroEditor "
                 "if they belong to these objects."))
    if backup:
        log(grey("   Originals: %s" % bdir))
    return n_msh, n_obj


def cmd_scale_world(a):
    log = Log()
    try:
        f = float(a.factor)
    except ValueError:
        print(red("   The factor must be a number, e.g. 1.5"))
        return 2
    if f <= 0:
        print(red("   The factor must be above 0"))
        return 2
    w = find_world(a.world)
    if not w:
        print(red("   No .wld file found in %s" % a.world))
        return 3
    log(grey("   World %s (%s), factor %g" % (w["name"], w["root"], f)))
    scale_world(a.world, f, log, msh=not a.placements_only, placements=not a.models_only, backup=not a.no_backup,
                all_objects=a.all_objects, keep_stock=a.keep_stock)
    log.save(os.path.join(w["root"], "MSHIFY_scale_log.txt"))
    return 0


def cmd_scale_msh(a):
    """Scale every .msh of a folder (or one file) about its own origin. Originals go to _mshify_scale_backup."""
    try:
        f = float(a.factor)
    except ValueError:
        print(red("   The factor must be a number, e.g. 1.5"))
        return 2
    if f <= 0:
        print(red("   The factor must be above 0"))
        return 2
    if os.path.isdir(a.input):
        base = os.path.abspath(a.input)
        files = [p for p in collect([a.input], bool(a.recursive))
                 if "_mshify_scale_backup" not in p.lower() and "_msh_backup" not in p.lower()]
    else:
        base = os.path.dirname(os.path.abspath(a.input))
        files = [os.path.abspath(a.input)]
    if not files:
        print(red("   No .msh files found."))
        return 3
    log = Log()
    log(grey("   %d .msh file(s), factor %g%s" % (len(files), f, "" if a.no_backup else
                                                   ", originals in %s" % backup_dir(base, "_mshify_scale_backup"))))
    import shutil as _sh
    ok = bad = 0
    for i, p in enumerate(files):
        progress(i, len(files), os.path.basename(p))
        try:
            if not a.no_backup:
                b = os.path.join(backup_dir(base, "_mshify_scale_backup"), os.path.relpath(p, base))
                os.makedirs(os.path.dirname(b), exist_ok=True)
                if not os.path.exists(b):
                    _sh.copy2(p, b)
            if scale_msh_file(p, f):
                ok += 1
            else:
                bad += 1
                log("   %s %s: not a .msh with models" % (yellow("!"), os.path.relpath(p, base)))
        except Exception as e:
            bad += 1
            log("   %s %s: %s" % (red("x"), os.path.relpath(p, base), e))
    progress(len(files), len(files), "")
    log("   %s %d .msh scaled by %g%s" % (green("✔"), ok, f, ("" if not bad else ", %d skipped / failed" % bad)))
    log(grey("   Only the models change: objects placed in a .wld keep their positions (use scale-world for a level)."))
    try:
        log.save(os.path.join(base, "MSHIFY_scale_log.txt"))
    except OSError:
        pass
    return 0 if not bad else 1


def _world_args(p):
    p.add_argument("--world", default="", help="an existing SWBF world (Worlds\\ABC folder or its .wld): msh / odf "
                                               "go into its msh / odf folders and the placements into the world")
    p.add_argument("--merge", choices=("wld", "layer"), default="wld",
                   help="with --world: wld = add the objects to the world's .wld, layer = a new <world>_<level>.lyr "
                        "layer (added to the .ldx and the world .req)")


def _common(p, scale):
    p.add_argument("--scale", type=float, default=scale)
    p.add_argument("--collision", type=int, default=1, help="add collision_ copies (1/0)")
    p.add_argument("--colors", type=int, default=0, help="keep vertex colours (1/0)")
    p.add_argument("--lods", type=int, default=1, help="add _lod2 (55%%) and _lod3 (33%%) copies (1/0)")
    p.add_argument("--shadows", choices=("closed", "all", "none"), default="closed",
                   help="sv_ shadow volume copies: closed meshes only, all, or none")
    p.add_argument("--normalmaps", type=int, default=1, help="use normal maps (1/0)")
    p.add_argument("--unname-props", dest="unname_props", type=int, default=1,
                   help="plain props get a blank name, so they are not counted in SWBF2's named object limit (1/0)")
    p.add_argument("--merge-props", dest="merge_props", type=int, default=0,
                   help="over SWBF2's world object limit: bake plain props into chunk models (1/0)")


# ==========================================================================
# World environment: sky / fog, sky dome, lights and sun flare from a TFU level
# into an existing SWBF world (world1\<world>.sky, .LGT, .fx and dome .msh)
# ==========================================================================

def _floats_of(node, n=None):
    out = []
    for v in (node.values if node is not None else []):
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            pass
    return out if n is None else (out + [0.0] * n)[:n]


def _level_node(index, level):
    data = index.read("levels.ini.bni")
    if not data:
        return None
    root = parse_bni(data)
    for node in root.children:
        if (node.key or "").lower() == "level" and node.values and (node.values[0] or "").upper() == level.upper():
            return node
    return None


def level_env(index, level):
    """Everything the game says about a level's look: fog, clip planes, sun, ambient, the sky domes of its
    chunks and the lights of every chunk (<chunk>_lights.ini.bni)."""
    node = _level_node(index, level)
    if node is None:
        raise ValueError("level %s is not in levels.ini.bni" % level)
    env = dict(fog=None, fog_color=None, clip=None, sunflare=False, flare_scale=1.0,
               sun_dir=(0.0, -1.0, 0.0), sun_col=(0.8, 0.8, 0.8), ambient=(0.4, 0.4, 0.4),
               domes=[], lights=[], chunks=[])
    for c in node.children:
        k = (c.key or "").lower()
        if k == "fogplanes":
            env["fog"] = _floats_of(c, 2)
        elif k == "fogcolor":
            env["fog_color"] = _floats_of(c, 3)
        elif k == "clipplanes":
            env["clip"] = _floats_of(c, 2)
        elif k == "sunflare":
            env["sunflare"] = bool(_floats_of(c, 1)[0])
        elif k == "flarescale":
            env["flare_scale"] = _floats_of(c, 1)[0] or 1.0
        elif k == "lights.dir2":
            env["sun_dir"] = tuple(_floats_of(c, 3))
        elif k == "lights.col2":
            env["sun_col"] = tuple(_floats_of(c, 3))
        elif k == "lights.ambient":
            env["ambient"] = tuple(_floats_of(c, 3))
        elif k == "music" and c.values:
            env.setdefault("music", []).extend(v for v in c.values if v)
        elif k == "chunk" and c.values:
            chunk = c.values[0]
            env["chunks"].append(chunk)
            for cc in c.children:
                if (cc.key or "").lower() == "envdome" and cc.values:
                    env["domes"].append((chunk, cc.values[0]))
    for chunk in env["chunks"]:
        data = index.read(chunk + "_lights.ini.bni")
        if not data:
            continue
        try:
            root = parse_bni(data)
        except Exception:
            continue
        for i, ln in enumerate(root.children):
            d = {(x.key or "").lower(): _floats_of(x) for x in ln.children if x.key}
            if "pos" not in d or "color" not in d:
                continue
            d["chunk"], d["n"] = chunk, i + 1
            env["lights"].append(d)
    return env


def _placements_file(root):
    for f in sorted(os.listdir(root)):
        if f.lower().endswith("_placements.json"):
            return os.path.join(root, f)
    return None


TFU_LEVEL_FILE = "_mshify_tfu_level.json"


def detect_world_setup(world):
    """(level, unit) of a world made by MSHIFY, from its <LEVEL>_placements.json and the object positions now
    in its .wld - so a world scaled afterwards (option 6) is picked up too. Either can be None."""
    pf = _placements_file(world["root"])
    if not pf:
        try:                                   # a world not made by MSHIFY: the level the user named before
            with open(os.path.join(world["root"], TFU_LEVEL_FILE), encoding="utf-8") as f:
                d = json.load(f)
            return d.get("level") or None, d.get("scale") or None
        except Exception:
            return None, None
    level = os.path.basename(pf)[:-len("_placements.json")]
    try:
        with open(pf, encoding="utf-8") as f:
            recs = json.load(f)
    except Exception:
        return level, None
    text, _ = _read(world["wld"])
    now = {}
    for mo in _OBJ_RE.finditer(text):
        pm = _POS_RE.search(mo.group(0))
        if pm:
            now[mo.group(1).lower()] = [float(pm.group(2)), float(pm.group(3)), float(pm.group(4))]
    ratios = []
    for r in recs:
        g, w0 = r.get("game_position"), r.get("wld_position")
        cur = now.get((r.get("name") or "").lower())
        if not g or not w0 or cur is None:
            continue
        lg = math.sqrt(sum(v * v for v in g))
        lw, lc = math.sqrt(sum(v * v for v in w0)), math.sqrt(sum(v * v for v in cur))
        if lg > 100 and lw > 1e-6:
            ratios.append(lc / lg)
    if not ratios:
        return level, None
    ratios.sort()
    return level, ratios[len(ratios) // 2]


def _look_matrix(d):
    """Rotation whose -Z axis points along d (WorldEdit / ZeroEditor lights shine down their -Z)."""
    ln = math.sqrt(sum(v * v for v in d)) or 1.0
    z = [-d[0] / ln, -d[1] / ln, -d[2] / ln]
    up = [0.0, 1.0, 0.0] if abs(z[1]) < 0.99 else [1.0, 0.0, 0.0]
    x = _cross(up, z)
    lx = math.sqrt(sum(v * v for v in x)) or 1.0
    x = [v / lx for v in x]
    y = _cross(z, x)
    return [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]]


def _blocks(text):
    """Top-level Name(args) { ... } blocks of a ZeroEditor text file: [(start, end, name, args)]."""
    out, i, n = [], 0, len(text)
    head = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*\{')
    while i < n:
        m = head.search(text, i)
        if not m:
            break
        depth, j = 1, m.end()
        while j < n and depth:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        out.append((m.start(), j, m.group(1), m.group(2)))
        i = j
    return out


def _drop_blocks(text, pred):
    for s, e, name, args in reversed(_blocks(text)):
        if pred(name, args):
            text = text[:s] + text[e:].lstrip("\r\n")
    return text


AMBIENT_MIN, AMBIENT_GAIN = 128, 1.35      # TFU's ambient is low because its vertex colours carry the light


def _lift_ambient(c):
    return tuple(min(200, max(AMBIENT_MIN, int(round(v * AMBIENT_GAIN)))) for v in c)


VCOL_GAMMA = 0.6        # TFU Wii vertex colours are baked light at half strength (the Wii doubles them)


def brighten_vertex_colours(m2, gamma=VCOL_GAMMA):
    """Raise baked vertex light: c' = c ** gamma (0..1) - dark corners stay darker than lit ones, but the whole
    model is no longer half black. Shadow volumes / collision are skipped. Returns the segments changed."""
    n = 0
    lut = bytes(min(255, int(round(255.0 * (i / 255.0) ** gamma))) for i in range(256))
    for modl in m2.find_all(b'MODL'):
        nm = modl.find(b'NAME')
        low = (nm.string() if nm is not None else "").lower()
        if low.startswith(("sv_", "collision", "p_", "c_", "shadowvolume")):
            continue
        g = modl.find(b'GEOM')
        for sg in (g.find_all(b'SEGM') if g is not None else []):
            c = sg.find(b'CLRL')
            if c is None or M._count(c) == 0:
                continue
            d = bytearray(c.data)
            for i in range(M._count(c)):
                o = 4 + 4 * i                      # BGRA bytes (little-endian ARGB)
                d[o], d[o + 1], d[o + 2] = lut[d[o]], lut[d[o + 1]], lut[d[o + 2]]
            c.data = bytes(d)
            n += 1
    return n


def brighten_world(world, log, gamma=VCOL_GAMMA):
    """Every .msh of the world once (msh\\_mshify_vcol.json remembers which files, by size + time)."""
    msh_dir = os.path.join(world["root"], "msh")
    mark = os.path.join(msh_dir, "_mshify_vcol.json")
    try:
        with open(mark, encoding="utf-8") as f:
            done = json.load(f)
    except (OSError, ValueError):
        done = {}
    files = changed = 0
    for f in sorted(os.listdir(msh_dir)):
        if not f.lower().endswith(".msh"):
            continue
        p = os.path.join(msh_dir, f)
        st = os.stat(p)
        if done.get(f) == [st.st_size, int(st.st_mtime)]:
            continue
        try:
            root = M.parse_bytes(open(p, "rb").read())
            m2 = M.msh2(root)
            k = brighten_vertex_colours(m2, gamma) if m2 is not None else 0
            if k:
                M.save(root, p)
                changed += 1
        except Exception as e:
            log("   %s %s: %s" % (yellow("!"), f, e))
            continue
        st = os.stat(p)
        done[f] = [st.st_size, int(st.st_mtime)]
        files += 1
    with open(mark, "w", encoding="utf-8") as fh:
        json.dump(done, fh, indent=0)
    log("   %s brighter baked light (vertex colours ^%.2f) in %d of %d new .msh file(s)" % (
        green("✔"), gamma, changed, files) if files else grey("   - vertex colours already brightened"))


def glow_materials(m2, names, file_stem=""):
    """Materials whose name / texture (or the whole file, by its name) is in `names` glow: rendertype normal,
    flags glow (no specular / per-pixel, which would dim it). Returns the material names changed."""
    want = [n.lower() for n in names if n]
    whole = any(file_stem.lower() == w or (len(w) >= 4 and w in file_stem.lower()) for w in want)
    out = []
    ml = m2.find(b'MATL')
    for md in (ml.children if ml is not None else []):
        nm, t0, at = md.find(b'NAME'), md.find(b'TX0D'), md.find(b'ATRB')
        mname = nm.string() if nm is not None else ""
        tex = stem(t0.string()) if t0 is not None else ""
        hit = whole or any(x and (x.lower() == w or (len(w) >= 4 and w in x.lower())) for w in want for x in (mname, tex))
        if not hit or at is None:
            continue
        d = bytearray(at.data)
        d[0] = (d[0] & (F_BLEND | F_DOUBLE | F_HARD | F_ADD)) | F_GLOW
        d[1] = 0
        at.data = bytes(d)
        out.append(mname)
    return out


def _col255(c):
    m = max(1.0, max(c))
    return tuple(int(round(max(0.0, v / m) * 255)) for v in c)


def _col01(c):
    m = max(1.0, max(c))
    return tuple(max(0.0, v / m) for v in c)


def write_sky(path, env, unit, domes, log):
    old = _read(path)[0] if os.path.exists(path) else ""
    fog = env["fog"] or [10000.0, 100000.0]
    fcol = _col255(env["fog_color"] or (0.5, 0.5, 0.5))
    far = max((env["clip"] or [0, 0])[1], fog[1]) * unit
    sky_lines = ["\tFogColor(%d, %d, %d, 128);" % fcol,
                 "\tFogRange(%.1f, %.1f);" % (fog[0] * unit, fog[1] * unit)]
    blocks = {b[2]: b for b in _blocks(old)}
    if "SkyInfo" in blocks:
        s, e, _, _ = blocks["SkyInfo"]
        body = old[s:e]
        body = re.sub(r"[ \t]*(FogColor|FogRange)\s*\([^)]*\)\s*;?[ \t]*\r?\n", "", body)
        prev = [float(x) for m in re.finditer(r"FarSceneRange\s*\(([^)]*)\)", body)
                for x in re.findall(r"-?[\d.]+", m.group(1))]
        far = max([far] + prev)                    # never pull the far clip in closer than it was
        body = re.sub(r"FarSceneRange\s*\([^)]*\)\s*;", "FarSceneRange(%.1f);" % far, body)
        body = re.sub(r"(Enable\s*\(\s*\d+\s*\)\s*;?[ \t]*\r?\n)", lambda m: m.group(1) + "\n".join(sky_lines) + "\n",
                      body, count=1) if re.search(r"Enable\s*\(", body) else body.replace(
            "{", "{\n\tEnable(1);\n" + "\n".join(sky_lines), 1)
        sky = body
    else:
        sky = ("SkyInfo()\n{\n\tEnable(1);\n%s\n\tPC()\n\t{\n\t\tNearSceneRange(180.0, 250.0, 200.0, 270.0);\n"
               "\t\tFarSceneRange(%.1f);\n\t}\n}" % ("\n".join(sky_lines), far))
    dome_models = "".join('\tDomeModel()\n\t{\n\t\tGeometry("%s");\n\t}\n' % d for d in domes)
    if "DomeInfo" in blocks:
        s, e, _, _ = blocks["DomeInfo"]
        body = old[s:e]
        for bs, be, bn, _ in reversed(_blocks(body[body.index("{") + 1:])):
            if bn == "DomeModel":
                off = body.index("{") + 1
                body = body[:off + bs] + body[off + be:]
        body = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", body)
        body = re.sub(r"Ambient\s*\([^)]*\)", "Ambient(255.0, 255.0, 255.0)", body)   # the game draws domes unlit
        k = body.rstrip().rfind("}")
        dome = body[:k].rstrip() + "\n\n" + dome_models + "}"
    else:
        dome = ('DomeInfo()\n{\n\tAngle(0.0);\n\tAmbient(255.0, 255.0, 255.0);\n\tSoftness(1);\n'
                '\tSoftnessParam(60);\n\n%s}' % dome_models)
    rest = _drop_blocks(old, lambda n, a: n in ("SkyInfo", "DomeInfo")).strip()
    text = sky.strip() + "\n\n" + dome + "\n" + ("\n" + rest + "\n" if rest else "")
    if old:
        _backup(path)
    _write(path, text)
    log("   %s %s  %s" % (green("✔"), os.path.basename(path), grey(
        "fog %.0f-%.0f m, colour %d %d %d, far %.0f m, dome %s" % (
            fog[0] * unit, fog[1] * unit, fcol[0], fcol[1], fcol[2], far, ", ".join(domes) or "-"))))


def write_lights(path, env, unit, T, log, set_global=True, chunk_lights=True):
    old = _read(path)[0] if os.path.exists(path) else ""
    keep = _drop_blocks(old, lambda n, a: n == "GlobalLights" or (
        n == "Light" and a.strip().strip('"').lower().startswith("tfu_")) or (
        n == "Light" and re.match(r'\s*"TFU_', a, re.I) is not None))
    glob = [b for b in _blocks(old) if b[2] == "GlobalLights"]
    gtext = old[glob[0][0]:glob[0][1]] if glob else ""
    seqs = [int(x) for x in re.findall(r'Light\("[^"]*"\s*,\s*(\d+)\)', keep)]
    seq = max(seqs + [0]) + 1
    out = [keep.strip()] if keep.strip() else []
    made = 0

    def light(name, kind, R, pos, col, extra):
        nonlocal seq, made
        rot, p = wld_location(R, pos, unit)
        lines = ['Light("%s", %d)' % (name, seq), "{",
                 "\tRotation(%f, %f, %f, %f);" % rot, "\tPosition(%f, %f, %f);" % p,
                 "\tType(%d);" % kind, "\tColor(%f, %f, %f);" % _col01(col)] + extra + ["}"]
        seq += 1
        made += 1
        out.append("\n".join(lines))

    ident = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    sun = m3_vec(T, list(env["sun_dir"]))
    light("TFU_Sun", 1, _look_matrix(sun), m3_vec(T, [0.0, 20000.0, 0.0]), env["sun_col"],
          ["\tCastShadow();", "\tStatic();", "\tCastSpecular(1);", "\tPS2BlendMode(0);",
           "\tTileUV(1.000000, 1.000000);", "\tOffsetUV(0.000000, 0.000000);"])
    points = spots = 0
    if chunk_lights:
        for d in env["lights"]:
            pos = m3_vec(T, (d["pos"] + [0, 0, 0])[:3])
            col = (d["color"] + [0, 0, 0])[:3]
            rng = (d.get("range") or [1000.0])[0] * unit
            name = "TFU_%s_%d" % (d["chunk"], d["n"])
            if d.get("dir"):
                rngc = (d.get("range") or [1000.0])[0]
                def cone(v):
                    return 2.0 * math.atan(v / rngc) if v > math.pi else v
                hot = cone((d.get("hotspot") or [0.4])[0])
                fall = max(hot, cone((d.get("falloff") or [0.6])[0]))
                light(name, 3, _look_matrix(m3_vec(T, (d["dir"] + [0, 0, 0])[:3])), pos, col,
                      ["\tStatic();", "\tRange(%f);" % rng, "\tCone(%f, %f);" % (hot, fall),
                       "\tPS2BlendMode(0);", "\tBidirectional(0);"])
                spots += 1
            else:
                light(name, 2, ident, pos, col, ["\tStatic();", "\tRange(%f);" % rng])
                points += 1
    amb = _lift_ambient(_col255(env["ambient"]))
    if gtext:
        g = gtext
        if set_global:
            g = re.sub(r'Light1\("[^"]*"\)', 'Light1("TFU_Sun")', g)
        names = set(re.findall(r'^Light\("([^"]+)"', "\n".join(out), re.M))
        g = re.sub(r'Light2\("([^"]*)"\)', lambda m: m.group(0) if not m.group(1) or m.group(1) in names
                   else 'Light2("")', g)            # a global light that is not in the file
        g = re.sub(r"Top\([^)]*\)", "Top(%d, %d, %d)" % amb, g)
        g = re.sub(r"Bottom\([^)]*\)", "Bottom(%d, %d, %d)" % amb, g)
    else:
        g = ('GlobalLights()\n{\n\tEditorGlobalDirIconSize(10);\n\tLight1("TFU_Sun");\n\tLight2("");\n'
             '\tTop(%d, %d, %d);\n\tBottom(%d, %d, %d);\n}' % (amb + amb))
    out.append(g.strip())
    if old:
        _backup(path)
    _write(path, "\n\n".join(out) + "\n")
    log("   %s %s  %s" % (green("✔"), os.path.basename(path), grey(
        "TFU_Sun%s + %d point / %d spot lights, ambient %d %d %d" % (
            " (global light 1)" if set_global else "", points, spots, amb[0], amb[1], amb[2]))))


def write_sunflare(path, env, T, log):
    old = _read(path)[0] if os.path.exists(path) else ""
    text = _drop_blocks(old, lambda n, a: n == "SunFlare").rstrip()
    s = m3_vec(T, [-v for v in env["sun_dir"]])          # towards the sun, in the world's space
    ln = math.sqrt(sum(v * v for v in s)) or 1.0
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, s[1] / ln))))
    yaw = math.degrees(math.atan2(s[0], s[2]))
    size = 5.0 * env["flare_scale"]
    flare = ("SunFlare()\n{\n\tAngle(%.6f, %.6f);\n\tColor(255, 255, 255);\n\tSize(%.1f);\n"
             "\tSpikeColor(255, 230, 160, 128);\n\tSpikeSize(20.0);\n\tPC()\n\t{\n\t\tFlareOutSize(8.0);\n"
             "\t\tNumFlareOuts(30);\n\t\tHaloInnerRing(0.0, 255, 255, 255, 255);\n"
             "\t\tHaloMiddleRing(3.0, 255, 230, 180, 150);\n\t\tHaloOutterRing(30.0, %d, %d, %d, 0);\n\t}\n}"
             % ((pitch, yaw, size) + _col255(env["fog_color"] or (0.45, 0.58, 0.71))))
    if old:
        _backup(path)
    _write(path, (text + "\n\n" if text else "") + flare + "\n")
    log("   %s %s  %s" % (green("✔"), os.path.basename(path),
                          grey("SunFlare angle %.0f, %.0f, size %.1f (other effects kept)" % (pitch, yaw, size))))


def build_dome(index, name, folder, unit, mirror, Rt, log):
    """One sky dome model -> <folder>\\<name>.msh (+ textures), with the level's mirror / turn baked in."""
    mdl, mdg = index.read(name + ".mdl"), index.read(name + ".mdg")
    if mdg is None:
        raise ValueError("%s.mdg not found" % name)
    segs = build_segments(parse_model(mdl, mdg), (1.0, 1.0, 1.0), unit, True, mirror)
    for sg in segs:
        sg.positions = [tuple(round(v, 6) for v in m3_vec(Rt, list(p))) for p in sg.positions]
        sg.normals = [tuple(round(v, 5) for v in m3_vec(Rt, list(n))) for n in sg.normals]
    textures = Textures(index, folder, log, False)
    mats = {s.material: textures.for_material(s.material) for s in segs}
    cls = _BAD_CHARS.sub("_", name)
    # TFU fades its sky layers with vertex alpha; tiny untextured tint balls at the centre would wrap the camera
    segs = [sg for sg in segs if not (
        max(abs(v) for p in sg.positions for v in p) < 1.0 and (mats.get(sg.material) or {}).get("tex0", "").lower() in ("", "white.tga"))]
    blended = {sg.material for sg in segs if sg.colors and sg.colors[0] is not None
               and sum(c[3] for c in sg.colors) / len(sg.colors) < 0.98}
    for m in blended:
        md = mats.get(m) or {"tex0": "white.tga", "tex1": "", "flags": 0, "rendertype": 0}
        md = dict(md)
        md["flags"] = (md.get("flags", 0) | 4) & ~16
        mats[m] = md
    write_msh(os.path.join(folder, cls + ".msh"), cls, [(cls, "", False, segs)], mats)
    with open(os.path.join(folder, cls + ".msh.option"), "w") as f:
        f.write("-nocollision")
    return cls, textures.missing


def cmd_world_env(a):
    log = Log()
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    index = AssetIndex([a.props])
    level, unit = detect_world_setup(world)
    if a.level and a.level.lower() != "auto":
        level = a.level
    if not level:
        print(yellow("   Which TFU level is this world? It was not converted by MSHIFY - give the level code (e.g. NS)."))
        return 3
    if a.scale and a.scale.lower() != "auto":
        unit = float(a.scale)
    if not unit:
        unit = 0.01
    if not _placements_file(world["root"]) and not a.dry_run:
        try:                                   # remember the level (and scale) for next time
            with open(os.path.join(world["root"], TFU_LEVEL_FILE), "w", encoding="utf-8") as f:
                json.dump({"level": level, "scale": unit}, f)
        except OSError:
            pass
    mirror = "" if (a.mirror or "").lower() == "none" else a.mirror
    rotate = "" if (a.rotate or "").lower() == "none" else a.rotate
    try:
        sgn, T, S = level_transform(mirror, rotate)
    except ValueError as e:
        print(red("   %s" % e))
        return 2
    Rt = m3_mul(T, S)                              # T = turn * mirror, so turn = T * S
    try:
        env = level_env(index, level)
    except Exception as e:
        print(red("   %s" % e))
        return 2
    parts = set((a.parts or "sky,dome,lights,flare").lower().replace(" ", "").split(","))
    wdir = world["wld_dir"]
    name = world["name"]
    log(bold(cyan(" ▶ %s  ←  TFU level %s" % (name, level))))
    repair_layers(world, log)
    log(grey("   Scale %.5g (1 game unit = %.4g m), mirror %s, turn %s" % (
        unit, unit, mirror or "none", rotate or "none")))
    all_domes = [d for _, d in env["domes"]]
    if a.domes in ("", "main", None):
        domes = [d for c, d in env["domes"] if "theme" in c.lower()] or all_domes[:1]
    elif a.domes == "all":
        domes = all_domes
    elif a.domes == "none":
        domes = []
    else:
        want = [x.strip().lower() for x in a.domes.split(",") if x.strip()]
        domes = [d for d in all_domes if d.lower() in want] + [
            w for w in a.domes.split(",") if w.strip() and w.strip().lower() not in (d.lower() for d in all_domes)]
    log(grey("   Sky domes in the level: %s" % (", ".join("%s (%s)" % (d, c) for c, d in env["domes"]) or "none")))
    if a.dry_run:
        log(grey("   Lights: sun + %d chunk lights" % len(env["lights"])))
        return 0
    made_domes, missing = [], set()
    if "dome" in parts:
        for d in domes:
            done_cls = _BAD_CHARS.sub("_", d)
            if not getattr(a, "redo", False) and os.path.exists(os.path.join(wdir, done_cls + ".msh")):
                made_domes.append(done_cls)
                log(grey("   - %s.msh already made by MSHIFY - kept (choose Redo to rebuild)" % done_cls))
                continue
            try:
                cls, miss = build_dome(index, d, wdir, unit, sgn, Rt, log)
                made_domes.append(cls)
                missing |= miss
                log("   %s %s.msh  %s" % (green("✔"), cls, grey("sky dome, in %s" % os.path.basename(wdir))))
            except Exception as e:
                log("   %s dome %s: %s" % (red("x"), d, e))
    if "sky" in parts:
        sky_path = os.path.join(wdir, name + ".sky")
        if "dome" not in parts:
            made_domes = [m.group(1) for m in re.finditer(r'Geometry\("([^"]+)"\)',
                                                          _read(sky_path)[0] if os.path.exists(sky_path) else "")]
        write_sky(sky_path, env, unit, made_domes, log)
    elif made_domes:
        log("   %s add the dome to %s.sky yourself: DomeModel(){ Geometry(\"%s\"); }" % (
            yellow("!"), name, made_domes[0]))
    if "lights" in parts:
        lgt = [f for f in os.listdir(wdir) if f.lower() == (name + ".lgt").lower()]
        write_lights(os.path.join(wdir, lgt[0] if lgt else name + ".LGT"), env, unit, T, log,
                     set_global=not a.keep_global, chunk_lights=not a.sun_only)
    if "brighten" in parts:
        brighten_world(world, log)
    if "music" in parts:
        if getattr(a, "audio", "") and os.path.isdir(a.audio):
            write_level_music(world, level, a.audio, env, log)
        else:
            log("   %s music: give the Force Unleashed Wii Audio folder" % yellow("!"))
    if "wind" in parts:
        fx = [f for f in os.listdir(wdir) if f.lower() == (name + ".fx").lower()]
        write_wind(os.path.join(wdir, fx[0] if fx else name + ".fx"), index, level, unit, T, log)
    if "terrain" in parts:
        build_terrain(world, log)
    if "turrets" in parts or "ships" in parts:
        pf = _placements_file(world["root"])
        if pf:
            with open(pf, encoding="utf-8") as f:
                recs = json.load(f)
            tcls, tstock, tdest, veh = [], set(), "world", {}
            if "turrets" in parts:
                tcls, tstock, tdest = make_turrets(world, recs, index, _ModelDefs(index, level), unit, sgn, log,
                                                   dest=getattr(a, "turret_dest", "world"),
                                                   redo=getattr(a, "redo", False), Rt=Rt)
            if "ships" in parts:
                veh = make_vehicle_spawns(world, recs, log)
            if tcls or veh:
                update_mission_scripts(world, tcls, tstock, tdest, veh, log)
        else:
            log("   %s no *_placements.json - convert the level with MSHIFY first" % yellow("!"))
    if "destruct" in parts:
        pf = _placements_file(world["root"])
        if pf:
            with open(pf, encoding="utf-8") as f:
                recs = json.load(f)
            make_destructibles(world["root"], recs, index, _ModelDefs(index, level), unit, sgn, log,
                               redo=getattr(a, "redo", False))
        else:
            log("   %s no *_placements.json - convert the level with MSHIFY first" % yellow("!"))
    if "elevators" in parts:
        pf = _placements_file(world["root"])
        if pf:
            with open(pf, encoding="utf-8") as f:
                recs = json.load(f)
            made_el = make_elevators(world, recs, index, _ModelDefs(index, level), level, unit, T, log)
            if made_el:
                update_elevator_scripts(world, made_el, log)
        else:
            log("   %s no *_placements.json - convert the level with MSHIFY first" % yellow("!"))
    if "pickups" in parts:
        pf = _placements_file(world["root"])
        if pf:
            with open(pf, encoding="utf-8") as f:
                recs = json.load(f)
            picks = make_pickups(world, recs, _ModelDefs(index, level), unit, log)
            if picks:
                _inject_lua_block(world, PICK_MARK, _pickup_lua(picks), "MSHIFY_SetupPickups", log,
                                  "handle the pickups")
        else:
            log("   %s no *_placements.json - convert the level with MSHIFY first" % yellow("!"))
    if "flare" in parts:
        fx = [f for f in os.listdir(wdir) if f.lower() == (name + ".fx").lower()]
        if env["sunflare"]:
            write_sunflare(os.path.join(wdir, fx[0] if fx else name + ".fx"), env, T, log)
        else:
            log(grey("   - the level has no sun flare"))
    if "anims" in parts:
        log(bold("   Animated props"))
        animate_props(world, index, a.anims, unit, sgn, log, redo=getattr(a, "redo", False))
        pf = _placements_file(world["root"])
        if pf:
            with open(pf, encoding="utf-8") as fh:
                make_generic_doors(world, json.load(fh), log)      # doors the level has no animation for
    if missing:
        log("   %s textures not found: %s" % (yellow("!"), ", ".join(sorted(missing)[:10])))
    log(grey("   Changed files keep a copy as <file>.mshify.bak (first time only)."))
    if "merge" in parts:
        drop_low_duplicates(world, log)
        merge_props(world, log)
    if "unname" in parts or count_world_objects(world) > UNNAME_AT:
        unname_props(world, log)
    log(bold(green(" ✔ Done")))
    log.save(os.path.join(world["root"], "MSHIFY_env_log.txt"))
    return 0


# ==========================================================================
# TFU Wii animated props -> SWBF2 animated props (bone msh + animation bank)
# ==========================================================================
# .anm (3MNA, big endian): bone count at 4, frame count (u16) at 6; 32-byte bone records from 0x20:
#   bind position (3 floats, model space), hash, name offset, key count (u16), parent (u8, 0xFF = none),
#   key offset (u32), key type (u32):
#     0x200  rotation only, inline: frame u16 + quaternion x y z (s16 / 32767, w >= 0)      8 bytes
#     0x100  rotation only, from the pool: frame u16 + rotation entry u16                  4 bytes
#     0x000  frame u16 + position entry + rotation entry + scale entry (u16 each)          8 bytes
# .ang (ANG3): the pool, 8-byte entries from 0x10. Rotation entries: quaternion x y z w (s16 / 16383).
#   Position / scale entries: three sign + 15-bit mantissas and one u16 of three 5-bit exponents
#   (x bits 14-10, y 9-5, z 4-0): value = +-2^(e-15) * (1 + m/32768), e = 0 -> 0. Positions are offsets
#   from the bind position, in the parent's space (cm).
# .bbi: the object's states (idle, opening, open, closing ...) with their frame ranges in the .anm.
TFU_ANIM_FPS = 30.0


def _kfr_crc(name):
    """Bone id used by KFR3: zero-based CRC-32 (MSB first, poly 0x04C11DB7) of the lower-case name."""
    tab = _kfr_crc.table
    if tab is None:
        tab = _kfr_crc.table = []
        for i in range(256):
            c = i << 24
            for _ in range(8):
                c = ((c << 1) ^ 0x04C11DB7) if c & 0x80000000 else (c << 1)
            tab.append(c & 0xFFFFFFFF)
    c = 0xFFFFFFFF
    for ch in name.lower().encode("latin-1", "replace"):
        c = ((c << 8) & 0xFFFFFFFF) ^ tab[((c >> 24) ^ ch) & 0xFF]
    return c ^ 0xFFFFFFFF


_kfr_crc.table = None


def _ang_value(m, e):
    if e == 0:
        return 0.0
    v = 2.0 ** (e - 15) * (1.0 + (m & 0x7FFF) / 32768.0)
    return -v if m & 0x8000 else v


class TfuAnim(object):
    def __init__(self):
        self.frames = 0
        self.bones = []          # [(name, parent index, bind position)]
        self.tracks = []         # per bone: [(frame, (x, y, z, w), (dx, dy, dz))]

    def moving(self, b):
        k = self.tracks[b]
        if len(k) < 2:
            return False
        q0, d0 = k[0][1], k[0][2]
        return any(max(abs(a - c) for a, c in zip(q, q0)) > 1e-4 or max(abs(a - c) for a, c in zip(d, d0)) > 1e-3
                   for _, q, d in k[1:])

    def sample(self, b, frame):
        k = self.tracks[b]
        if not k:
            return (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)
        if frame <= k[0][0]:
            return k[0][1], k[0][2]
        if frame >= k[-1][0]:
            return k[-1][1], k[-1][2]
        lo, hi = 0, len(k) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if k[mid][0] <= frame:
                lo = mid
            else:
                hi = mid
        a, c = k[lo], k[hi]
        t = (frame - a[0]) / float((c[0] - a[0]) or 1)
        qa, qc = a[1], c[1]
        d = sum(x * y for x, y in zip(qa, qc))
        if d < 0:
            qc, d = tuple(-x for x in qc), -d
        if d > 0.9995:
            q = tuple(x + (y - x) * t for x, y in zip(qa, qc))
        else:
            th = math.acos(min(1.0, d))
            s = math.sin(th)
            wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
            q = tuple(wa * x + wb * y for x, y in zip(qa, qc))
        n = math.sqrt(sum(x * x for x in q)) or 1.0
        return tuple(x / n for x in q), tuple(x + (y - x) * t for x, y in zip(a[2], c[2]))


def parse_tfu_anm(anm, ang=None):
    if not anm or len(anm) < 0x20 or anm[:4] not in (b"3MNA", b"ANM3"):
        raise ValueError("not a TFU .anm")
    nb, frames = anm[4], struct.unpack_from(">H", anm, 6)[0]
    pool = []
    if ang and ang[:4] in (b"ANG3", b"3GNA"):
        pool = [struct.unpack_from(">4H", ang, o) for o in range(0x10, len(ang) - 7, 8)]

    def rot(i):
        if i >= len(pool):
            return (0.0, 0.0, 0.0, 1.0)
        q = [(v - 65536 if v > 32767 else v) / 16383.0 for v in pool[i]]
        n = math.sqrt(sum(x * x for x in q)) or 1.0
        return tuple(x / n for x in q)

    def vec(i):
        if i >= len(pool):
            return (0.0, 0.0, 0.0)
        a, b, c, e = pool[i]
        return (_ang_value(a, (e >> 10) & 31), _ang_value(b, (e >> 5) & 31), _ang_value(c, e & 31))

    an = TfuAnim()
    an.frames = frames
    for b in range(nb):
        o = 0x20 + 32 * b
        pos = struct.unpack_from(">3f", anm, o)
        _h, no, cnt, par, _z, ko, kind = struct.unpack_from(">IIHBBII", anm, o + 12)
        an.bones.append((_cstr(anm, no) or "bone%02d" % b, -1 if par == 0xFF or par >= nb else par, pos))
        keys = []
        for k in range(cnt):
            if kind == 0x200:
                f, x, y, z = struct.unpack_from(">Hhhh", anm, ko + 8 * k)
                x, y, z = x / 32767.0, y / 32767.0, z / 32767.0
                keys.append((f, (x, y, z, math.sqrt(max(0.0, 1.0 - x * x - y * y - z * z))), (0.0, 0.0, 0.0)))
            elif kind == 0x100:
                f, r = struct.unpack_from(">HH", anm, ko + 4 * k)
                keys.append((f, rot(r), (0.0, 0.0, 0.0)))
            else:
                f, p, r, _s = struct.unpack_from(">HHHH", anm, ko + 8 * k)
                keys.append((f, rot(r), vec(p)))
        keys.sort(key=lambda kk: kk[0])
        an.tracks.append(keys)
    return an


def bbi_states(data, frames):
    """[(state name, first frame, last frame)] from a TFU .bbi (object states)."""
    if not data or len(data) < 0x40:
        return []
    name = data[:0x20].split(b"\0")[0]
    t = data.find(name, 0x20) if name else -1
    if t < 0:
        return []
    strs, o = {}, t
    while o < len(data):
        e = data.find(b"\0", o)
        if e < 0:
            break
        if e > o:
            strs[o] = data[o:e].decode("latin-1")
        o = e + 1
    out, seen = [], set()
    for p in range(0x20, t - 0xE, 2):
        off = struct.unpack_from(">I", data, p)[0]
        if off in strs and off != t:
            f0, f1 = struct.unpack_from(">HH", data, p + 0xA)
            nm = strs[off]
            if f0 <= f1 <= frames + 1 and f1 > 0 and nm.lower() not in seen:
                seen.add(nm.lower())
                out.append((nm, f0, min(f1, max(0, frames - 1))))
    return out


def _bone_for_mesh(mesh, bones, anim):
    """Index of the bone a TFU mesh part (M_Arm_Extend, M_TC_Turret_Lid ...) hangs from."""
    low = [b[0].lower() for b in bones]
    if mesh.lower() in low:
        return low.index(mesh.lower())
    toks = set(re.split(r"[_\W]+", re.sub(r"^[mfc]_", "", mesh.lower())))
    generic = {"z", "root", "world", "bone", "bone01", "main_root", ""}
    best, score = None, 0
    for i, n in enumerate(low):
        bt = [x for x in re.split(r"[_\W]+", re.sub(r"^z_", "", n)) if x and x not in generic and not x.isdigit()]
        if bt and all(x in toks for x in bt) and len(bt) > score:
            best, score = i, len(bt)
    if best is not None:
        return best
    if len(bones) == 1:
        return 0
    roots = [i for i, b in enumerate(bones) if b[1] < 0 and not b[0].lower().startswith(("f_", "c_", "m_", "r_"))]
    for i in roots:
        if any(g in low[i] for g in ("root", "world")):
            return i
    movers = [i for i in range(len(bones)) if anim.moving(i)]
    return roots[0] if roots else (movers[0] if movers else 0)


def _mirror_quat(q, sgn):
    """Rotation as seen in a mirrored copy: S R S (S = diag(sgn))."""
    if sgn == (1, 1, 1) or sgn == (-1, -1, -1):
        return q
    x, y, z, w = q
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
         [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
         [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]
    R = [[R[i][j] * sgn[i] * sgn[j] for j in range(3)] for i in range(3)]
    return _quat_xyzw(R)


def _write_anim_prop(path, name, bones, parts, materials, cycle=None, keys=None, extra_nulls=()):
    """bones: [(name, parent name, local translation)]; parts: [(name, bone, hidden, segments)];
    cycle: (name, frames) and keys {bone: ([(f, x, y, z)], [(f, x, y, z, w)])} for an animation .msh."""
    bank_file = not parts                     # an animation / basepose .msh for ZenAsset
    root_segs = _stub_segments() if bank_file else []
    if bank_file:
        materials = {"white": {"tex0": "", "tex1": "", "flags": 0, "rendertype": 0}}
    order = sorted({s.material for _, _, _, segs in parts for s in segs} | {s.material for s in root_segs})
    mat_index = {m: i for i, m in enumerate(order)}
    hedr = _Chunk("HEDR")
    msh2 = hedr.child("MSH2")
    sinf = msh2.child("SINF")
    sinf.child("NAME").string(name)
    sinf.child("FRAM").raw(struct.pack("<iif", 0, (cycle[1] if cycle else 1), TFU_ANIM_FPS))
    pts = [p for _, _, _, segs in parts for s in segs for p in s.positions] or [(0.0, 0.0, 0.0)]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    ctr = [(a + b) / 2 for a, b in zip(lo, hi)]
    ext = [(b - a) / 2 for a, b in zip(lo, hi)]
    sinf.child("BBOX").f32(0.0, 0.0, 0.0, 1.0, *ctr).f32(*ext).f32(math.sqrt(sum(e * e for e in ext)))
    matl = msh2.child("MATL").u32(len(order))
    for m in order:
        md = materials.get(m) or {"tex0": "white.tga", "tex1": "", "flags": 0, "rendertype": 0}
        matd = matl.child("MATD")
        matd.child("NAME").string(m)
        matd.child("DATA").f32(1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 50.0)
        dat = md.get("data") or (0, 0)
        matd.child("ATRB").u8(md["flags"], md["rendertype"], int(dat[0]), int(dat[1]))
        if md["tex0"]:
            matd.child("TX0D").string(md["tex0"])
        if md["tex1"]:
            matd.child("TX1D").string(md["tex1"])
    k = 0

    def model(mname, mtyp, parent, hidden, t=(0.0, 0.0, 0.0)):
        nonlocal k
        k += 1
        modl = msh2.child("MODL")
        modl.child("MTYP").u32(mtyp)
        modl.child("MNDX").u32(k)
        modl.child("NAME").string(mname)
        if parent:
            modl.child("PRNT").string(parent)
        if hidden:
            modl.child("FLGS").u32(1)
        modl.child("TRAN").f32(1, 1, 1, 0, 0, 0, 1, *t)
        return modl
    if bank_file:                              # like the ModTools' own banks: a hidden root with a speck of
        _write_geometry(model("DummyRoot", 4, "", True), root_segs, mat_index)   # geometry, or ZenAsset skips it
    else:
        model("DummyRoot", MTYP_NULL, "", False)
    for bname, parent, t in bones:
        model(bname, MTYP_NULL, parent or "DummyRoot", False, t)
    for nname, parent, t in extra_nulls:
        model(nname, MTYP_NULL, parent or "DummyRoot", True, t)
    for pname, bone, hidden, segs in parts:
        _write_geometry(model(pname, 4, bone, hidden), segs, mat_index)
    if cycle is None:                          # the model itself: a two-frame bind pose, like stock props
        cycle = ("fullanimation", 1)
        keys = {bn: ([(f,) + tuple(t) for f in (0, 1)], [(f, 0.0, 0.0, 0.0, 1.0) for f in (0, 1)])
                for bn, _p, t in bones}
    skel = ["DummyRoot"] + [b[0] for b in bones]
    skl = hedr.child("SKL2").u32(len(skel))
    for bn in skel:
        skl.raw(struct.pack("<IIfII", _kfr_crc(bn), 0, 1.0, 0, 0))
    bln = hedr.child("BLN2").u32(len(skel))
    for bn in skel:
        bln.raw(struct.pack("<If", _kfr_crc(bn), 0.0))
    keys = dict(keys)
    keys.setdefault("DummyRoot", ([(0, 0.0, 0.0, 0.0), (cycle[1], 0.0, 0.0, 0.0)],
                                  [(0, 0.0, 0.0, 0.0, 1.0), (cycle[1], 0.0, 0.0, 0.0, 1.0)]))
    anm = hedr.child("ANM2")
    cy = anm.child("CYCL").u32(1)
    cy.raw(cycle[0].encode("latin-1")[:63].ljust(64, b"\0"))
    cy.raw(struct.pack("<fIII", TFU_ANIM_FPS, 0, 0, cycle[1]))
    kf = anm.child("KFR3").u32(len(keys))
    for bname in skel:
        if bname not in keys:
            continue
        tk, rk = keys[bname]
        kf.raw(struct.pack("<IIII", _kfr_crc(bname), 0, len(tk), len(rk)))
        for f, x, y, z in tk:
            kf.raw(struct.pack("<I3f", f, x, y, z))
        for f, x, y, z, w in rk:
            kf.raw(struct.pack("<I4f", f, x, y, z, w))
    hedr.child("CL1L")
    with open(path, "wb") as f:
        f.write(hedr.encode())


def _zen_tools(start):
    """ZenAsset.exe and BinMunge.exe of the ModTools (ToolsFL\\bin) above a folder, or (None, None)."""
    d = os.path.abspath(start)
    while True:
        b = os.path.join(d, "ToolsFL", "bin")
        if os.path.isfile(os.path.join(b, "ZenAsset.exe")):
            return os.path.join(b, "ZenAsset.exe"), os.path.join(b, "BinMunge.exe")
        p = os.path.dirname(d)
        if p == d:
            return None, None
        d = p


def _anim_munge_bat(banks, src_root, munged, zen, binm):
    """ZenAsset works on the folder it is started in (like the ModTools' munge_animation.bat): each bank is
    munged from inside its folder, then BinMunge turns the .zaf / .zaa into .zafbin / .zaabin in <world>\\munged."""
    lines = ["@echo off", "rem MSHIFY: munge the animated props' banks into this world's munged folder",
             'set "ZEN=%s"' % (zen or r"C:\BF2_ModTools\ToolsFL\bin\ZenAsset.exe"),
             'set "BINMUNGE=%s"' % (binm or r"C:\BF2_ModTools\ToolsFL\bin\BinMunge.exe"),
             'set "SRC=%s"' % src_root, 'set "OUT=%s"' % munged, 'if not exist "%OUT%" mkdir "%OUT%"']
    for b in banks:
        lines += ['pushd "%%SRC%%\\%s"' % b,
                  'del /q *.zaf *.zaa 2>nul',
                  '"%%ZEN%%" /multimsh /writefiles /keepframe0 /specialquathack /dest %s.zaf > ZenAsset.log 2>&1' % b,
                  'if not exist "%s.zaf" echo   ZenAsset made nothing for %s - see %%CD%%\\ZenAsset.log' % (b, b),
                  '"%BINMUNGE%" -inputfile *.zaa -chunkid zaa_ -ext zaabin -outputdir .\\ >nul',
                  '"%BINMUNGE%" -inputfile *.zaf -chunkid zaf_ -ext zafbin -outputdir .\\ >nul',
                  'move /y *.zaabin "%OUT%" >nul 2>&1',
                  'move /y *.zafbin "%OUT%" >nul 2>&1',
                  'if exist "%s.anims" copy /y "%s.anims" "%%OUT%%\\" >nul' % (b, b),
                  'del /q *.zaf *.zaa 2>nul', 'popd']
    lines += ["echo Done."]
    return "\r\n".join(lines) + "\r\n"


def animate_props(world, index, anim_dir, unit, sgn, log, colors=True, redo=False):
    """Every prop of the world that has a TFU animation (.anm + .ang, states from its .bbi) becomes an animated
    SWBF2 prop: its .msh gets one bone per moving part, its .odf becomes door / animatedprop, and every state is
    written as an animation .msh, munged with the ModTools' ZenAsset + BinMunge into <world>\\munged."""
    root = world["root"]
    pf = _placements_file(root)
    if not pf:
        log("   %s no *_placements.json in %s - convert the level with MSHIFY first" % (yellow("!"), root))
        return 0
    with open(pf, encoding="utf-8") as f:
        recs = json.load(f)
    classes = {}
    for r in recs:
        if r.get("type") == "level geometry":
            continue
        classes.setdefault(r["odf"], r.get("type") or r["odf"])
    defs = _ModelDefs(index, os.path.basename(pf)[:-len("_placements.json")])
    loose = {}
    if anim_dir and os.path.isdir(anim_dir):
        loose = {f.lower(): os.path.join(anim_dir, f) for f in os.listdir(anim_dir)}

    def read(name):
        p = loose.get(name.lower())
        if p:
            with open(p, "rb") as fh:
                return fh.read()
        return index.read(name)
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    src_root = backup_dir(root, "_mshify_anim_src")
    munged = os.path.join(root, "munged")
    banks, notes = [], []
    textures = Textures(index, msh_dir, log, True)
    kept = []
    for cls, typ in sorted(classes.items()):
        odf_now = os.path.join(odf_dir, cls + ".odf")
        if os.path.exists(odf_now) and re.search(r"armedbuilding", _read(odf_now)[0], re.I):
            continue                                # a turret (option 8) stays one
        if (not redo and os.path.exists(os.path.join(munged, cls + ".zafbin")) and os.path.exists(odf_now)
                and re.search(r"AnimationName", _read(odf_now)[0])):
            kept.append(cls)                        # already an animated prop from an earlier run, munged
            continue
        model, _ = _find_model(index, typ, defs)
        model = model or re.sub(r"_s[\dx]+$", "", cls)
        anm = read(model + ".anm")
        if not anm:
            continue
        try:
            an = parse_tfu_anm(anm, read(model + ".ang"))
        except Exception as e:
            notes.append("%s: %s" % (cls, e))
            continue
        if not any(an.moving(b) for b in range(len(an.bones))):
            continue
        mdl, mdg = index.read(model + ".mdl"), index.read(model + ".mdg")
        if mdg is None:
            continue
        m = re.search(r"_s(\d+)(?:x(\d+)x(\d+))?$", cls)
        scale = (1.0, 1.0, 1.0)
        if m:
            scale = tuple(int(v) / 100.0 for v in (m.group(1), m.group(2) or m.group(1), m.group(3) or m.group(1)))
        tm = parse_model(mdl, mdg)
        mul = tuple(s * u * g for s, u, g in zip(scale, (unit,) * 3, sgn))

        def sp(p):
            return tuple(p[i] * mul[i] for i in range(3))
        # skeleton (bind positions are in model space with identity rotations)
        names = [_clean_name(b[0], "bone%02d" % i) for i, b in enumerate(an.bones)]
        bpos = [sp(b[2]) for b in an.bones]
        bones = []
        for i, (bn, par, _p) in enumerate(an.bones):
            t = _sub(bpos[i], bpos[par]) if par >= 0 else bpos[i]
            bones.append((names[i], names[par] if par >= 0 else "", t))
        # geometry: each mesh part under its bone, in that bone's space
        groups = {}
        for sm in tm.submeshes:
            if sm.tris and not _is_extra_part(sm):
                groups.setdefault(_bone_for_mesh(sm.record or sm.name, an.bones, an), []).append(sm)
        parts, mats = [], {}
        for b, sms in sorted(groups.items()):
            sub = Model()
            sub.submeshes = sms
            segs = build_segments(sub, scale, unit, colors, sgn)
            for sg in segs:
                sg.positions = [tuple(round(p[i] - bpos[b][i], 6) for i in range(3)) for p in sg.positions]
                mats.setdefault(sg.material, textures.for_material(sg.material))
            if segs:
                pn = "%s_%s" % (cls, names[b])
                parts.append((pn, names[b], False, segs))
                parts.append(("collision_" + pn, names[b], True, segs))
        if not parts:
            continue
        # states -> animations
        states = [(n, a, b) for n, a, b in bbi_states(read(model + ".bbi"), an.frames) if b - a >= 1]
        low = {n.lower(): (a, b) for n, a, b in states}
        door = ("opening" in low or "open" in low) and ("closing" in low or "closed" in low) or "door" in cls.lower()
        anims = []
        if door:
            op = low.get("opening") or low.get("open") or (0, an.frames - 1)
            anims.append(("open", op[0], op[1]))
            c = low.get("closed") or (op[0], op[0])
            anims.append(("idle", c[0], max(c[1], c[0] + 1)))
        else:
            for n, a, b in states:
                nm = _clean_name(n.lower(), "anim")
                if nm not in (x[0] for x in anims):
                    anims.append((nm, a, b))
            if not anims:
                anims.append(("idle", 0, max(1, an.frames - 1)))
        primary = "open" if door else max(anims, key=lambda x: x[2] - x[1])[0]
        bank_dir = os.path.join(src_root, cls)
        os.makedirs(bank_dir, exist_ok=True)
        for f in os.listdir(bank_dir):
            if f.lower().endswith(".msh"):
                os.remove(os.path.join(bank_dir, f))
        bind_local = [b[2] for b in bones]
        for an_name, a, b in anims:
            keys = {}
            for i in range(len(an.bones)):
                tk, rk = [], []
                for f in range(a, b + 1):
                    q, d = an.sample(i, f)
                    q = _mirror_quat(q, sgn)
                    d = sp(d)
                    t = tuple(bind_local[i][k] + d[k] for k in range(3))
                    tk.append((f - a, t[0], t[1], t[2]))
                    rk.append((f - a, q[0], q[1], q[2], q[3]))
                keys[names[i]] = (tk, rk)
            _write_anim_prop(os.path.join(bank_dir, an_name + ".msh"), an_name, bones, [], {},
                             (an_name, b - a), keys)
        _write_anim_prop(os.path.join(bank_dir, "basepose.msh"), "basepose", bones, [], {})
        # the prop itself
        ext = [max(abs(v) for sg in s for p in sg.positions for v in (p[0], p[2])) for _, _, _, s in parts[:1]]
        radius = max(2.0, 1.5 * (ext[0] if ext else 1.0))
        hp = [("hp_doorradius", "", (0.0, 0.0, 0.0))] if door else []
        bdir = backup_dir(root, "_mshify_anim_backup")
        for src in (os.path.join(msh_dir, cls + ".msh"), os.path.join(odf_dir, cls + ".odf")):
            dst = os.path.join(bdir, os.path.basename(os.path.dirname(src)), os.path.basename(src))
            if os.path.exists(src) and not os.path.exists(dst):     # the static prop, before it got bones
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                import shutil as _sh
                _sh.copy2(src, dst)
        _write_anim_prop(os.path.join(msh_dir, cls + ".msh"), cls, bones, parts, mats, extra_nulls=hp)
        with open(os.path.join(msh_dir, cls + ".msh.option"), "w") as f:
            f.write("-vertexlighting")
        with open(os.path.join(odf_dir, cls + ".odf"), "w", encoding="utf-8", newline="\r\n") as f:
            f.write('[GameObjectClass]\nClassLabel      = "%s"\nGeometryName    = "%s.msh"\n\n[Properties]\n'
                    'GeometryName    = "%s"\nAnimationName   = "%s"\n' % ("door" if door else "animatedprop", cls, cls, cls))
            if door:
                f.write('Animation       = "open"\nAnimationTrigger = "hp_doorradius %.1f"\n' % radius)
            else:
                f.write('Animation       = "%s"\n' % primary)
        os.makedirs(munged, exist_ok=True)
        with open(os.path.join(munged, cls + ".anims"), "w", newline="\r\n") as f:
            f.write('ucft\n{\n\tANIM\n\t{\n%s\t}\n}\n' % "".join('\t\t"%s"\n' % a[0] for a in anims))
        banks.append(cls)
        log("   %s %-34s %s" % (green("✔"), cls, grey("%s, %d bone(s), %d part(s): %s" % (
            "door" if door else "animated prop", len(bones), len(parts) // 2,
            ", ".join("%s %d-%d" % x for x in anims)))))
    for n in notes:
        log("   %s %s" % (yellow("!"), n))
    if kept:
        log(grey("   - %d animated prop(s) already made by MSHIFY - kept (choose Redo to rebuild): %s" % (
            len(kept), ", ".join(kept[:6]) + (" ..." if len(kept) > 6 else ""))))
    if not banks:
        log(grey("   - no animated props found (no .anm for the props placed in this world)"))
        return 0
    _munge_banks(root, banks, src_root, munged, log)
    return len(banks)


def _munge_banks(root, banks, src_root, munged, log):
    zen, binm = _zen_tools(root)
    bat = os.path.join(root, "MSHIFY_munge_anims.bat")
    with open(bat, "w", newline="") as f:
        f.write(_anim_munge_bat(banks, src_root, munged, zen, binm))
    if zen and os.name == "nt":
        import subprocess
        ok = subprocess.call(["cmd", "/c", bat], cwd=root) == 0
        made = [b for b in banks if os.path.exists(os.path.join(munged, b + ".zafbin"))]
        log("   %s munged %d of %d animation bank(s) into %s%s" % (
            green("✔") if len(made) == len(banks) else yellow("!"), len(made), len(banks), munged,
            "" if ok else " (ZenAsset / BinMunge reported an error - see the window above)"))
    else:
        log("   %s run %s on Windows to munge the %d animation bank(s) into %s" % (
            yellow("!"), bat, len(banks), munged))



# ==========================================================================
# TFU destructible props -> SWBF2 destructablebuilding (intact / destroyed geometry + flying chunks)
# ==========================================================================
# In the game's model definitions a breakable type has a 'shatter' section: groups of sub-objects
# ('subObjects = F_Frag01, ...') each with the states they show in ('visibility = unshattered, shattering,
# shattered'), and hitPoints (-1 = never breaks). 'Destroyable = 1' types (explosive barrels ...) just blow up.
DESTRUCT_MAX_CHUNKS = 6


def destruct_info(defs, typ, part_names):
    """dict(intact, destroyed, chunks, hp, explode) for a breakable type, or None. part_names: the model's
    visible sub-object names (lower case)."""
    sec = defs.section(typ, "shatter")
    hp_v = None
    groups, cur = [], None
    if sec is not None:
        for c in sec.children:
            k = (c.key or "").lower()
            if k == "subobjects":
                cur = [(v or "").strip().lower() for v in c.values if v and v.strip()]
            elif k == "visibility" and cur is not None:
                groups.append((cur, set((v or "").strip().lower() for v in c.values if v and v.strip())))
                cur = None
            elif k == "hitpoints" and c.values:
                hp_v = c.values[0]
        if cur:
            groups.append((cur, {"shattering"}))
    explode = (defs.value(typ, "destroyable") or "").strip() == "1"
    if not groups and not explode:
        return None
    try:
        hp = float(hp_v) if hp_v not in (None, "") else 1.0
    except ValueError:
        hp = 1.0
    if hp < 0 or hp >= 999999:
        return None                                 # shatter states for show only: never breaks
    grouped = set(n for g, _ in groups for n in g)
    base = set(n for n in part_names if n not in grouped and not n.startswith("f_"))
    damaged = set(n for n in base if "dmg" in n or "fragged" in n)
    intact = (base - damaged) | set(n for g, vis in groups if "unshattered" in vis for n in g)
    destroyed = set() if explode and not groups else (
        (base - damaged) | damaged | set(n for g, vis in groups if "shattered" in vis for n in g))
    chunks = [n for g, vis in groups if "shattering" in vis and "shattered" not in vis
              for n in g if n in part_names]
    intact &= part_names
    destroyed &= part_names
    if not explode and intact == destroyed and not chunks:
        return None
    return dict(intact=intact, destroyed=destroyed, chunks=chunks, hp=hp, explode=explode)


def _stub_segments():
    """A 1 mm triangle: SWBF2 needs some destroyed geometry, this one is not seen."""
    sg = Segment("white")
    a = sg.vertex((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0), None)
    b = sg.vertex((0.001, 0.0, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0), None)
    c = sg.vertex((0.0, 0.0, 0.001), (0.0, 1.0, 0.0), (0.0, 1.0), None)
    sg.tris.append((a, b, c))
    return [sg]


def make_destructibles(root, records, index, defs, unit, mirror, log, colors=True, redo=False):
    """Turn every breakable TFU prop placed in a world into a destructablebuilding: <cls>.odf, plus
    <cls>_destroyed.msh and <cls>_chunk1..N.msh next to <cls>.msh. records: the world's placement records
    (odf, type, game_scale). Returns the number of props changed."""
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    seen, made, kept = set(), [], []
    textures = None
    for r in records:
        cls, typ = r.get("odf"), r.get("type") or ""
        if not cls or cls.lower() in seen or typ == "level geometry":
            continue
        seen.add(cls.lower())
        if not os.path.exists(os.path.join(msh_dir, cls + ".msh")):
            continue
        odf_now = os.path.join(odf_dir, cls + ".odf")
        if os.path.exists(odf_now) and re.search(r'ClassLabel\s*=\s*"?(animatedprop|door|armedbuilding)',
                                                 _read(odf_now)[0], re.I):
            continue                                # an animated prop / door / turret (option 8) stays one
        if not redo and os.path.exists(odf_now) and re.search(r'ClassLabel\s*=\s*"?destructablebuilding',
                                                              _read(odf_now)[0], re.I):
            kept.append(cls)
            continue
        model, _ = _find_model(index, typ, defs)
        if model is None:
            continue
        try:
            mdl = parse_model(index.read(model + ".mdl"), index.read(model + ".mdg"))
        except Exception:
            continue
        names = set(_part_name(sm) for sm in mdl.submeshes if sm.tris and not
                    _part_name(sm).startswith(("c_", "m_boundingbox")))
        info = destruct_info(defs, typ, names)
        if info is None:
            continue
        scale = tuple(r.get("game_scale") or (1.0, 1.0, 1.0))
        if textures is None:
            textures = Textures(index, msh_dir, log, False)

        def segs_for(only):
            return build_segments(mdl, scale, unit, colors, mirror, only=only) if only else []

        bdir = backup_dir(root, "_mshify_destruct_backup")
        for src in (os.path.join(msh_dir, cls + ".msh"), os.path.join(odf_dir, cls + ".odf")):
            dst = os.path.join(bdir, os.path.basename(os.path.dirname(src)), os.path.basename(src))
            if os.path.exists(src) and not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                import shutil as _sh
                _sh.copy2(src, dst)
        default = set(n for n in names if not n.startswith(_EXTRA_PART) and "dmg" not in n)
        if info["intact"] and info["intact"] != default:          # the intact look needs other parts
            segs = segs_for(info["intact"])
            if segs:
                write_msh(os.path.join(msh_dir, cls + ".msh"), cls,
                          [(cls, "", False, segs), ("collision_" + cls, cls, True, segs)],
                          {s.material: textures.for_material(s.material) for s in segs})
        dsegs = segs_for(info["destroyed"]) or _stub_segments()
        if dsegs and dsegs[0].material == "white":
            textures._white()
        dname = cls + "_destroyed"
        write_msh(os.path.join(msh_dir, dname + ".msh"), dname,
                  [(dname, "", False, dsegs)] + ([("collision_" + dname, dname, True, dsegs)]
                                                 if info["destroyed"] else []),
                  {s.material: textures.for_material(s.material) for s in dsegs if s.material != "white"})
        chunk_names = []
        pieces = info["chunks"]
        if pieces:
            n = min(DESTRUCT_MAX_CHUNKS, len(pieces))
            groups = [pieces[i::n] for i in range(n)]
            for i, g in enumerate(groups, 1):
                segs = segs_for(set(g))
                if not segs:
                    continue
                cn = "%s_chunk%d" % (cls, i)
                write_msh(os.path.join(msh_dir, cn + ".msh"), cn, [(cn, "", False, segs)],
                          {s.material: textures.for_material(s.material) for s in segs})
                with open(os.path.join(msh_dir, cn + ".msh.option"), "w") as f:
                    f.write("-nocollision")
                chunk_names.append(cn)
        health = max(100.0, min(20000.0, 300.0 * info["hp"]))
        lines = ['[GameObjectClass]', 'ClassLabel      = "destructablebuilding"', 'GeometryName    = "%s.msh"' % cls,
                 '', '[Properties]', 'GeometryName    = "%s"' % cls, 'DestroyedGeometryName = "%s"' % dname,
                 'MaxHealth       = "%.0f"' % health]
        if info["explode"]:
            exp = cls + "_exp"
            lines.append('ExplosionName   = "%s"' % exp)
            with open(os.path.join(odf_dir, exp + ".odf"), "w", encoding="utf-8", newline="\r\n") as f:
                f.write('[ExplosionClass]\nClassLabel      = "explosion"\n\n[Properties]\nLifeSpan        = "0.2"\n'
                        'Damage          = "60.0"\nDamageRadius    = "6.0"\nShake           = "1.0"\n'
                        'ShakeLength     = "0.5"\nShakeRadius     = "15.0"\nPush            = "8.0"\n'
                        'PushRadius      = "5.0"\nEffect          = "com_sfx_explosion_xl"\n')
        for i, cn in enumerate(chunk_names, 1):
            om = ((-2.0, 0.3, 2.5), (2.5, 0.1, 2.0), (1.1, 0.3, 1.9), (-2.0, 0.1, 2.5), (0.5, 0.2, 0.5),
                  (-1.1, 0.3, 2.9))[(i - 1) % 6]
            lines += ['', 'CHUNKSECTION    = "CHUNK%d"' % i, 'ChunkGeometryName = "%s"' % cn, 'ChunkNodeName   = ""',
                      'ChunkTerrainCollisions = "3"', 'ChunkPhysics    = "FULL"',
                      'ChunkOmega      = "%.1f %.1f %.1f"' % om, 'ChunkSpeed      = "%.1f"' % (5.0 + 1.5 * i),
                      'ChunkUpFactor   = "%.1f"' % (10.0 + 2.0 * i), 'ChunkTrailEffect = "com_sfx_chunktrail_sm"']
        with open(os.path.join(odf_dir, cls + ".odf"), "w", encoding="utf-8", newline="\r\n") as f:
            f.write("\n".join(lines) + "\n")
        made.append((cls, len(chunk_names), info["explode"]))
    if made:
        log("   %s %d destructible prop(s) -> destructablebuilding: %s" % (green("✔"), len(made), ", ".join(
            "%s (%s)" % (c, "explodes" if e else "%d chunk(s)" % n) for c, n, e in made[:10]) +
            (" ..." if len(made) > 10 else "")))
    elif not kept:
        log(grey("   - no destructible props among the ones placed"))
    if kept:
        log(grey("   - %d destructible prop(s) already made by MSHIFY - kept (choose Redo to rebuild)" % len(kept)))
    return len(made)


def _msh_size(path):
    """(width, height, depth) in m of a .msh's visible geometry (collision / shadow / LOD parts left out)."""
    try:
        with open(path, "rb") as fh:
            m2 = M.msh2(M.parse_bytes(fh.read()))
    except Exception:
        return None
    if m2 is None:
        return None
    lo, hi = [1e30] * 3, [-1e30] * 3
    for mo in m2.find_all(b"MODL"):
        nm = mo.find(b"NAME")
        n = (nm.string() if nm is not None else "").lower()
        if n.startswith(("collision", "sv_", "p_", "c_")) or "_lod" in n:
            continue
        g = mo.find(b"GEOM")
        if g is None:
            continue
        for sg in g.find_all(b"SEGM"):
            pc = sg.find(b"POSL")
            if pc is None:
                continue
            cnt = M._count(pc)
            vals = struct.unpack_from("<%df" % (cnt * 3), pc.data, 4)
            for k in range(3):
                col = vals[k::3]
                if col:
                    lo[k], hi[k] = min(lo[k], min(col)), max(hi[k], max(col))
    if hi[0] < lo[0]:
        return None
    return tuple(h - l for l, h in zip(lo, hi))


def cmd_scale_info(a):
    """What size a world / folder is now: the placement scale against the game's own size, the models
    against their pre-scaling originals, and the biggest models in metres."""
    path = os.path.abspath(a.path.strip('"'))
    world = find_world(path) if os.path.isdir(path) else None
    if world and os.path.normcase(world["root"]) not in (os.path.normcase(path), os.path.normcase(os.path.dirname(path))):
        world = None
    folder = path
    if world:
        level, unit = detect_world_setup(world)
        if unit:
            print("   %s %s: objects are placed at %s the game's size %s" % (
                cyan("•"), world["name"], bold("%.3g×" % (unit / 0.01)),
                grey("(%s, 1 game unit = %.4g m; 0.01 = the game's own size)" % (level or "?", unit))))
        else:
            print(grey("   %s: no *_placements.json, so the size against the game is unknown" % world["name"]))
        folder = os.path.join(world["root"], "msh")
    if not os.path.isdir(folder):
        return 0
    files = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith(".msh")]
    if not files:
        print(grey("   no .msh files in %s" % folder))
        return 0
    backups = [backup_dir(folder, "_mshify_scale_backup"), os.path.join(folder, "_mshify_scale_backup")]
    if world:
        backups += [os.path.join(backup_dir(world["root"], "_mshify_scale_backup"), "msh"),
                    os.path.join(world["root"], "_mshify_scale_backup", "msh")]
    ratios, sizes = [], []
    for f in files[:400]:
        sz = _msh_size(f)
        if not sz:
            continue
        sizes.append((max(sz), os.path.basename(f), sz))
        for b in backups:
            o = os.path.join(b, os.path.basename(f))
            if os.path.exists(o):
                so = _msh_size(o)
                if so and max(so) > 1e-6:
                    ratios.append(max(sz) / max(so))
                break
    cur = 1.0
    if ratios:
        ratios.sort()
        cur = ratios[len(ratios) // 2]
        print("   %s models: %s their original size %s" % (cyan("•"), bold("%.3g×" % ratios[len(ratios) // 2]),
              grey("(%d with a pre-scaling copy in _mshify_backups)" % len(ratios))))
    elif not world:
        print(grey("   models: not scaled with MSHIFY yet (no copies in _mshify_backups), so shown as they are"))
    sizes.sort(reverse=True)
    print("   %s %d .msh; the biggest (width × height × depth, m):" % (cyan("•"), len(files)))
    for _, n, sz in sizes[:5]:
        print(grey("       %-40s %7.1f × %6.1f × %6.1f" % (n[:40], sz[0], sz[1], sz[2])))
    small = [x for x in sizes if 0.8 <= x[2][1] <= 3.5]
    if small:
        n, sz = small[len(small) // 2][1], small[len(small) // 2][2]
        print(grey("       a typical prop: %s, %.2f m high (a SWBF2 soldier is about 1.8 m)" % (n, sz[1])))
    print("")
    _scale_recommend(path, world, folder, cur, getattr(a, "out", "") or "")
    return 0


# ==========================================================================
# Recommended scale: per game, and measured from a world's own models (options 6 / 7)
# ==========================================================================
# SWBF2's proportions: a soldier is ~1.85 m, but doorways are ~3.5-4.5 m, railings ~1.1 m, crates ~1.2 m - the maps
# are built roomier than real life for the third-person camera. The factor is on top of what MSHIFY already does
# to the game's units (so 1 = MSHIFY's default); TFU Wii (option 1) asks for the absolute scale, 0.01 = metres.
GAME_SCALE_HINT = {
    # id: (factor, why)
    "tfuwii":   (1.0, "TFU is built in centimetres around a 1.8 m Starkiller and its doors are 4-6 m - already SWBF2-sized"),
    "tfu360":   (1.0, "TFU 360 levels are in metres; doors measure 4.5 m, railings 1.2 m - already SWBF2-sized"),
    "tfu2_360": (1.0, "same engine and units as TFU 360 - already SWBF2-sized"),
    "tfu2wii":  (1.0, "same engine and units as TFU (metres) - already SWBF2-sized"),
    "gto":      (1.0, "TFU PC models are centimetres and MSHIFY turns them into metres - already SWBF2-sized"),
    "jk":       (1.25, "a JK player is 64 units (1.8 m) but its doors measure ~3.3 m and corridors are tight for "
                      "SWBF2's third-person camera"),
    "rots":     (1.3, "Revenge of the Sith's doors measure ~2.6 m and its consoles ~1.8 m - small next to SWBF2's 4 m doors"),
    "rc":       (1.0, "Republic Commando's 2 cm Unreal units give ~1.9 m commandos and 3.8 m doors - already SWBF2-sized"),
    "lego_tcs": (1.75, "LEGO levels are built around ~1 m minifigures, so doors and ledges are half SWBF2 size "
                       "(an estimate - check it with option 6 on the converted world)"),
    "lego_cw":  (1.75, "LEGO levels are built around ~1 m minifigures, so doors and ledges are half SWBF2 size "
                       "(an estimate - check it with option 6 on the converted world)"),
    "lswtss":   (1.6, "Skywalker Saga levels are metres but built around minifigures (~1.1 m), so doorways are small "
                      "for a 1.85 m soldier (an estimate - check it with option 6 on the converted world)"),
    "frostbite": (1.3, "DICE's maps are real-world size (2.4-3 m doors, 1.8 m troopers); SWBF2 (2005) maps are "
                       "roomier, so ~30% larger reads right"),
    "blend":    (1.0, "depends on the file - convert at 1, then use option 6 to measure the doors / railings"),
    "fbx":      (1.0, "units are read from the file - convert at 1, then use option 6 to measure the result"),
    "gltf":     (1.0, "glTF is metres - convert at 1, then use option 6 to measure the result"),
    "glb":      (1.0, "glTF is metres - convert at 1, then use option 6 to measure the result"),
    "obj":      (1.0, "OBJ has no units - convert at 1, then use option 6 to measure the result"),
}
GAME_SCALE_EXT = {".ctm": "rc", ".pak": "rots", ".bsp": "jk", ".pk3": "jk", ".gto": "gto", ".lvl": "tfu2wii",
                  ".lp": "tfu360", ".wad": "tfu2_360", ".fbx": "fbx", ".gltf": "gltf", ".glb": "glb", ".obj": "obj",
                  ".blend": "blend"}


def _scale_words(f):
    if abs(f - 1) < 0.03:
        return "keep the size (×1)"
    if f > 1:
        return "scale UP ×%.3g (+%d%%)" % (f, round((f - 1) * 100))
    return "scale DOWN ×%.3g (-%d%%)" % (f, round((1 - f) * 100))


def _guess_scale_game(path):
    """Game id from the files of a path (for option 2's flow when no game letter was picked)."""
    path = (path or "").strip('"')
    names = []
    if os.path.isdir(path):
        try:
            for r, ds, fs in os.walk(path):
                names += fs
                if len(names) > 400:
                    break
        except Exception:
            pass
    else:
        names = [os.path.basename(path)]
    seen = {}
    for n in names:
        nl = n.lower()
        if nl.endswith(".gsc"):
            g = "lego_cw" if "nxg" in nl else "lego_tcs"
        elif "_wii.lvl" in nl:
            g = "tfu2wii"
        elif nl.endswith((".zip", ".rar", ".7z")):
            continue
        else:
            g = GAME_SCALE_EXT.get(os.path.splitext(nl)[1])
        if g:
            seen[g] = seen.get(g, 0) + 1
    return max(seen, key=seen.get) if seen else ""


def cmd_scale_hint(a):
    """Print the recommended scale for a game (by id or from a path's files) and write it to --out for the .bat."""
    game = (a.game or "").lower() or _guess_scale_game(a.path)
    f, why = GAME_SCALE_HINT.get(game, (1.0, ""))
    val = f * float(a.base or 1.0)
    if a.out:
        try:
            with open(a.out, "w") as fh:
                fh.write("%.4g\n" % val)
        except Exception:
            pass
    if not why:
        print(grey("   Recommended scale: %.4g - MSHIFY's units already give metres; measure the result with option 6." % val))
        return 0
    label = GAME_LABELS.get(game, game)
    print("   %s Recommended for %s: %s  %s" % (cyan("•"), label, bold("%.4g" % val),
                                               yellow("(" + _scale_words(f) + ")")))
    print(grey("     " + why))
    return 0


# what a SWBF2 map's props measure (m): stock doors 3.5-6, railings ~1.1, consoles ~1.3-1.9, crates ~1.2
SCALE_REFS = [
    # (name, regex on the model name, SWBF2 height, weight, plausible height range in the CURRENT models)
    ("doors", r"door|hatch", 4.0, 3.0, (1.2, 12.0)),
    ("railings", r"rail(?!road|way)", 1.15, 2.0, (0.4, 3.0)),
    ("consoles", r"console|computer|terminal|controlpanel|control_panel", 1.5, 1.0, (0.5, 4.0)),
    ("crates", r"crate", 1.3, 1.0, (0.3, 4.0)),
    ("barrels", r"barrel(?!_?vault)", 1.1, 1.0, (0.3, 3.0)),
    ("tables", r"(?<![a-z])(table|desk)(?![a-z])", 1.0, 1.0, (0.4, 2.5)),
    ("chairs", r"chair|stool", 1.1, 0.5, (0.4, 2.5)),
]
_SCALE_SKIP = re.compile(r"dest|destroy|debris|broken|chunk|piece|frame_?big|hangar|_lod|^collision|^sv_|blast|gate|"
                         r"handle|switch|button|light|lamp|glass|decal|base(?:$|_)|top(?:$|_)")


def estimate_world_scale(folder, cap=1500):
    """(factor, [(name, count, median height, target)]) from the names / heights of the .msh in a folder, or (None, [])."""
    import math
    import statistics
    found = {}
    try:
        names = sorted(f for f in os.listdir(folder) if f.lower().endswith(".msh"))
    except Exception:
        return None, []
    for f in names[:cap]:
        n = f.lower()[:-4]
        if _SCALE_SKIP.search(n):
            continue
        for ref in SCALE_REFS:
            if re.search(ref[1], n):
                sz = _msh_size(os.path.join(folder, f))
                if sz and ref[4][0] <= sz[1] <= ref[4][1] * 1.0:
                    found.setdefault(ref[0], []).append(sz[1])
                break
    rows, num, den = [], 0.0, 0.0
    for name, rx, target, w, rng in SCALE_REFS:
        hs = found.get(name)
        if not hs:
            continue
        med = statistics.median(hs)
        if name == "doors" and len(hs) >= 4:          # big hangar / blast doors pull the median up: use the lower third
            med = sorted(hs)[len(hs) // 3]
        r = max(0.25, min(4.0, target / med))
        wt = w * min(len(hs), 6) / 6.0 * (1.0 if len(hs) > 1 else 0.6)
        num += wt * math.log(r)
        den += wt
        rows.append((name, len(hs), med, target))
    if den < 0.5:
        return None, rows
    conf = min(1.0, den / 3.0)                  # few samples: pull the answer towards "keep the size"
    return math.exp(num / den * conf), rows


def _scale_recommend(path, world, folder, current_ratio, out=""):
    """Options 6 / 7: print the recommended factor for the CURRENT models, and write it to `out` for the .bat."""
    import math
    est, rows = estimate_world_scale(folder)
    game = ""
    if world:
        try:
            game, _src = world_game(world)
        except Exception:
            game = ""
    if game in ("", "unknown"):
        game = ""
    gf = GAME_SCALE_HINT.get(game, (None, ""))[0] if game else None
    rec, how = None, ""
    if est is not None:
        rec = est
        thin = sum(min(c, 6) / 6.0 * w for (n, c, h, t), w in zip(rows, [r[3] for r in SCALE_REFS if r[0] in
                                                                          [x[0] for x in rows]])) < 3.0
        how = ("measured (few samples, so kept close to 1): " if thin else "measured: ") + ", ".join("%d %s ~%.1f m (SWBF2 ~%.1f m)" % (c, n, h, t) for n, c, h, t in rows)
        if gf is not None and len(rows) == 1 and rows[0][1] < 3:   # thin evidence: lean on the game's figure
            rec = math.sqrt(est * gf / max(current_ratio, 1e-6))
            how += "; blended with the %s figure" % GAME_LABELS.get(game, game)
    elif gf is not None:
        rec = gf / max(current_ratio, 1e-6)
        how = "from the game (%s%s); no doors / railings / crates found by name to measure" % (
            GAME_LABELS.get(game, game), "" if abs(current_ratio - 1) < 0.02 else
            ", already scaled ×%.3g" % current_ratio)
    if rec is None:
        print(grey("   No recommendation: no doors / railings / crates / consoles found by name, and the source game "
                   "is unknown. A SWBF2 doorway is ~4 m, a railing ~1.1 m."))
        if out:
            try:
                os.remove(out)
            except Exception:
                pass
        return None
    rec = round(rec * 20) / 20.0 if rec >= 0.5 else round(rec, 2)    # nearest 0.05
    if 0.95 <= rec <= 1.05:
        rec = 1.0
    print("   %s Recommended factor: %s  %s" % (cyan("•"), bold("%g" % rec), yellow("(" + _scale_words(rec) + ")")))
    print(grey("     " + how))
    if out:
        try:
            with open(out, "w") as fh:
                fh.write("%g\n" % rec)
        except Exception:
            pass
    return rec


# ==========================================================================
# Option 8 extras: level music (streams), wind, and a terrain under the level
# ==========================================================================
# TFU Wii music is in the Audio folder as 32 kHz .wav; SWBF2 streams want 22050 / 44100 Hz. The level's own
# track is levels.ini "Music"; the battle / ambient loops (mx<area>_..._lp) are picked by the level's area.
TFU_MUSIC_AREAS = {
    "JT": ["mxJT", "music_JT_"], "TC": ["mxTIE", "music_TC_", "music_wii_tc"],
    "FE": ["mxFE1", "mxFE2", "mxFEL", "music_wii_fellucia"], "KA": ["mxKA2", "mxKAS", "music_wii_kashyyk"],
    "RP": ["mxRX1", "music_wii_rp", "music_rp"], "RX": ["mxRX1", "mxRX2", "music_wii_rp"], "RA": ["mxRX2", "mxRP2", "music_wii_rp", "music_rp"],
    "CC": ["mxCLO", "music_cloudcity"], "DS": ["mxDEA", "music_wii_deathstar"],
    "NS": ["mxNAS", "music_wii_ns", "music_narsh"], "PL": ["music_pl_"], "TA": ["music_wii_tatooine"],
    "HH": ["music_wii_hoth"], "MU": ["music_wii_mustafar"], "GE": ["music_wii_geo"], "CO": ["music_wii_cor"],
}


def _wav_read(path):
    """(rate, channels, int16 samples interleaved as array('h')) of a PCM .wav (or an .ogg, via soundfile)."""
    import wave
    from array import array
    if path.lower().endswith(".ogg"):
        _need_module("soundfile")
        import soundfile as _sf
        data, rate = _sf.read(path, dtype="int16", always_2d=True)
        a = array("h")
        a.frombytes(data.tobytes())
        return rate, data.shape[1], a
    with wave.open(path, "rb") as w:
        rate, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError("%s: %d-bit wav (16-bit expected)" % (os.path.basename(path), width * 8))
    a = array("h")
    a.frombytes(raw)
    return rate, ch, a


def _wav_write(path, rate, ch, samples):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())


def wav_to_stream(src, dst, rate_out=44100):
    """Copy a .wav for a SWBF2 stream: 16-bit, resampled to 44100 Hz when it is not 22050 / 44100."""
    rate, ch, a = _wav_read(src)
    if rate in (22050, 44100) and src.lower().endswith(".wav"):
        import shutil as _sh
        _sh.copyfile(src, dst)
        return rate
    n = len(a) // ch
    m = int(n * rate_out / rate)
    if np is not None:
        x = np.frombuffer(a.tobytes(), dtype="<i2").reshape(-1, ch).astype(np.float32)
        t = np.arange(m, dtype=np.float64) * (rate / rate_out)
        out = np.empty((m, ch), dtype=np.float32)
        for c in range(ch):
            out[:, c] = np.interp(t, np.arange(n), x[:, c])
        from array import array
        res = array("h")
        res.frombytes(np.clip(out, -32768, 32767).astype("<i2").tobytes())
    else:                                   # plain Python: linear interpolation
        from array import array
        res = array("h", bytes(2 * m * ch))
        step = rate / rate_out
        for i in range(m):
            p = i * step
            j = int(p)
            f = p - j
            j2 = min(j + 1, n - 1)
            for c in range(ch):
                res[i * ch + c] = int(a[j * ch + c] * (1 - f) + a[j2 * ch + c] * f)
    _wav_write(dst, rate_out, ch, res)
    return rate_out


def _data_root(world_root):
    d = os.path.abspath(world_root)
    while True:
        parent = os.path.dirname(d)
        if parent == d:
            return None
        if os.path.basename(d).lower() == "worlds":
            return parent
        d = parent


def pick_level_music(audio, level, env_music):
    """{'start': [...], 'middle': [...], 'end': [...], 'victory': [...], 'defeat': [...]} of .wav stems."""
    files = {os.path.splitext(f)[0]: f for f in os.listdir(audio) if f.lower().endswith(".wav")
             and not f.lower().endswith(".bnk.wav")}
    low = {k.lower(): k for k in files}
    prefixes = TFU_MUSIC_AREAS.get(level.upper(), ["music_%s" % level])
    own = [low[m.lower()] for m in env_music if m and m.lower() in low]
    loops = sorted(k for k in files if any(k.lower().startswith(p.lower()) for p in prefixes)
                   and "_cs" not in k.lower() and not k.lower().startswith("music_cs") and k not in own
                   and not k.lower().endswith("_nl"))
    amb = [k for k in loops if "amb" in k.lower() or "explore" in k.lower() or "hall" in k.lower()
           or "ruins" in k.lower() or "wii" in k.lower()]
    battle = [k for k in loops if k not in amb]
    start = (own + amb)[:3] or loops[:3]
    middle = (battle[:4] or amb[1:4] or loops[:4])
    end = (battle[4:7] or battle[-2:] or amb[-2:] or loops[-2:])
    win = [k for k in ("music_wii_win_sting", "Sting_win") if k.lower() in low][:1]
    lose = [k for k in ("Sting_lose",) if k.lower() in low][:1]
    return dict(start=start, middle=middle, end=end, victory=win, defeat=lose), files


def write_level_music(world, level, audio, env, log, pick=None):
    """Sound\\worlds\\<W>: the TFU music as SWBF2 streams (<W>_music), and the world's mission scripts set to
    play it. Returns True when written."""
    name = world["name"]
    data = _data_root(world["root"])
    if not data:
        log("   %s music: %s is not inside a data_XXX\\Worlds folder" % (yellow("!"), world["root"]))
        return False
    music_key = env.get("music") or []
    if pick is None:
        pick, files = pick_level_music(audio, level, music_key)
    else:
        pick, files = pick
    used = []
    for k in ("start", "middle", "end", "victory", "defeat"):
        for s in pick[k]:
            if s not in used:
                used.append(s)
    if not used:
        log("   %s music: no TFU music for level %s in %s" % (yellow("!"), level, audio))
        return False
    sdir = os.path.join(data, "Sound", "worlds", name)
    st = os.path.join(sdir, "streams")
    os.makedirs(st, exist_ok=True)
    for i, s in enumerate(used):
        progress(i, len(used), s)
        dst = os.path.join(st, s + ".wav")
        if not os.path.exists(dst):
            wav_to_stream(os.path.join(audio, files[s]), dst)
    progress(len(used), len(used), "")
    W = name
    stm = "// MSHIFY: music for %s (from %s)\n" % (W, level) + "".join(
        "streams\\%s.wav\t%s\n" % (s, s) for s in used)
    cfg, mus = [], []
    for team in ("all", "imp", "rep", "cis"):
        for k in ("start", "middle", "end", "victory", "defeat"):
            segs = pick[k] or pick["start"]
            if not segs:
                continue
            nm = "%s_%s_amb_%s" % (team, W, k)
            cfg.append('SoundStream()\n{\n    Name("%s");\n    Pitch(1.0);\n    PitchDev(0.0);\n    Gain(1.0);\n'
                       '    GainDev(0.0);\n    ReverbGain(0.0);\n    Bus("ingamemusic");\n    Looping(0);\n    Pan(0.0);\n'
                       '    Mode3D(0);\n%s    Stream("%s_music");\n    SegmentList()\n    {\n%s    }\n}\n' % (
                           nm, "    CyclePlayback(1);\n" if k == "middle" else "", W,
                           "".join('        Segment("%s", %.1f);\n' % (s, 1.0 if k != "middle" else 0.5) for s in segs)))
            fade_in = "0.0" if k in ("victory", "defeat") else "1.0"
            mus.append('Music()\n{\n    Name("%s");\n    Priority(%s);\n    FadeInTime(%s);\n    FadeOutTime(1.0);\n'
                       '    MinPlaybackTime(20.0);\n    MinInactiveTime(5.0);\n    SoundStream("%s");\n}\n' % (
                           nm, "1.0" if k in ("victory", "defeat") else "0.0", fade_in, nm))
    files_out = {
        W + ".req": 'ucft\n{\n    REQN\n    {\n        "str"\n        "align=2048"\n        "%s_music"\n    }\n'
                    '    REQN\n    {\n        "lvl"\n        "%s_mus"\n    }\n}\n' % (W, W),
        W + "_mus.req": 'ucft\n{\n    REQN\n    {\n        "bnk"\n        "align=2048"\n    }\n    REQN\n    {\n'
                        '        "config"\n        "%s_music_config"\n        "%s_music"\n    }\n}\n' % (W, W),
        W + "_music.stm": stm,
        W + "_music_config.snd": "\n".join(cfg),
        W + "_music.mus": "\n".join(mus),
    }
    for fn, text in files_out.items():
        p = os.path.join(sdir, fn)
        if os.path.exists(p):
            _backup(p)
        _write(p, text)
    # the mission scripts
    sc_dir = os.path.join(data, "Common", "scripts", W)
    changed = []
    if os.path.isdir(sc_dir):
        for fn in sorted(os.listdir(sc_dir)):
            if not fn.lower().endswith(".lua"):
                continue
            p = os.path.join(sc_dir, fn)
            t, enc = _read(p)
            o = t
            lvl = 'ReadDataFile("dc:sound\\\\%s.lvl;%s_mus")' % (W, W)
            if lvl.lower() not in t.lower():
                t = re.sub(r'(\n([ \t]*)ReadDataFile\("[^"]*sound\\\\[^"]*"\)[^\n]*)',
                           lambda m: m.group(1) + "\n" + m.group(2) + lvl, t, count=1)
            opn = 'OpenAudioStream("dc:sound\\\\%s.lvl",  "%s_music")' % (W, W)
            if opn.lower() not in t.lower():
                t = re.sub(r'(\n([ \t]*)OpenAudioStream\("[^"]*",\s*"[^"]*music[^"]*"\)[^\n]*)',
                           lambda m: "\n" + m.group(2) + opn + m.group(1).replace("\n" + m.group(2), "\n" + m.group(2) + "-- ", 1),
                           t, count=1)
            for team in ("ALL", "IMP", "REP", "CIS"):
                for i, k in enumerate(("start", "middle", "end")):
                    t = re.sub(r'(SetAmbientMusic\(\s*%s\s*,\s*[\d.]+\s*,\s*)"[^"]*"(\s*,\s*%d\s*,)' % (team, i),
                               lambda m, k=k, team=team: '%s"%s_%s_amb_%s"%s' % (m.group(1), team.lower(), W, k, m.group(2)), t)
                t = re.sub(r'(SetVictoryMusic\(\s*%s\s*,\s*)"[^"]*"' % team,
                           lambda m, team=team: '%s"%s_%s_amb_victory"' % (m.group(1), team.lower(), W), t)
                t = re.sub(r'(SetDefeatMusic\s*\(\s*%s\s*,\s*)"[^"]*"' % team,
                           lambda m, team=team: '%s"%s_%s_amb_defeat"' % (m.group(1), team.lower(), W), t)
            if t != o:
                _backup(p)
                _write(p, t, enc if enc != "utf-8" else "cp1252")
                changed.append(fn)
    log("   %s music: %d track(s) -> Sound\\worlds\\%s (%s)  %s" % (
        green("✔"), len(used), W, ", ".join(used[:5]) + (" ..." if len(used) > 5 else ""),
        grey("scripts set to play it: %s" % (", ".join(changed) or "none found"))))
    log(grey("     munge with Sound ticked (VisualMunge) or _BUILD\\Sound\\munge.bat so sound\\%s.lvl is built" % W))
    return True


def write_wind(path, index, level, unit, T, log):
    """Effect("Wind") in <world>.fx from the level's <level>_weather.ini (first wind type)."""
    data = index.read(level.lower() + "_weather.ini.bni")
    if not data:
        log(grey("   - the level has no wind settings"))
        return False
    root = parse_bni(data)
    wt = None
    for c in root.children:
        if (c.key or "").lower() == "windtype":
            wt = c
            break
    if wt is None:
        return False
    kv = {(c.key or "").lower(): _floats_of(c) for c in wt.children if c.key}
    d = (kv.get("dir") or [1.0, 0.0, 0.0]) + [0, 0, 0]
    d = m3_vec(T, d[:3])
    sp = (kv.get("speed") or [150.0])[0] * unit
    ln = math.sqrt(d[0] ** 2 + d[2] ** 2) or 1.0
    vx, vz = d[0] / ln * sp, -d[2] / ln * sp            # file space: z the other way round
    rng = sp * (kv.get("speedvariance") or [0.4])[0]
    rate = 0.1 * (kv.get("wobblerate") or [2.0])[0]
    old = _read(path)[0] if os.path.exists(path) else ""
    text = _drop_blocks(old, lambda n, a: n == "Effect" and a.strip().strip('"').lower() == "wind").rstrip()
    block = ('Effect("Wind")\n{\n\tEnable(1);\n\tVelocity(%.2f, %.2f);\n\tVelocityRange(%.2f);\n'
             '\tVelocityChangeRate(%.2f);\n}' % (vx, vz, rng, rate))
    if old:
        _backup(path)
    _write(path, (text + "\n\n" if text else "") + block + "\n")
    log("   %s %s  %s" % (green("✔"), os.path.basename(path), grey("Wind %.1f m/s (%s)" % (sp, wt.values[0] if wt.values else ""))))
    return True


# ---- terrain: a ground under the level, shaped like its lowest walkable floors ---------------------
TER_HEADER = struct.Struct('<4sIhhhhI16f16B16fffiii')


def _level_triangles(world):
    """Triangles of the world's level geometry (*_Viz_*, chunks), in .wld file space (x, y, z)."""
    pf = _placements_file(world["root"])
    geo = set()
    if pf:
        with open(pf, encoding="utf-8") as f:
            recs = json.load(f)
        geo = set(r["odf"].lower() for r in recs if r.get("type") == "level geometry")
        if not geo and recs and "node" in recs[0]:          # a world from option 2 / 9: every mesh counts
            geo = set(r["odf"].lower() for r in recs)
    text, _ = _read(world["wld"])
    msh_dir = os.path.join(world["root"], "msh")
    names = {f.lower(): f for f in os.listdir(msh_dir)} if os.path.isdir(msh_dir) else {}
    tris = []
    for mo in _OBJ_RE.finditer(text):
        cls = mo.group(2).lower()
        if (geo and cls not in geo) or (not geo and "_viz" not in cls and "_chunk" not in cls):
            continue
        fn = names.get(cls + ".msh")
        if not fn:
            continue
        rm = re.search(r"ChildRotation\(([^)]*)\)", mo.group(0))
        pm = _POS_RE.search(mo.group(0))
        a, b, c, d = [float(v) for v in rm.group(1).split(",")]
        w, x, y, z = c, -d, a, -b                     # WorldEdit's load: file -> internal rotation
        R = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
             [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
             [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]
        P = [float(pm.group(2)), float(pm.group(3)), -float(pm.group(4))]   # internal position
        with open(os.path.join(msh_dir, fn), "rb") as fh:
            m2 = M.msh2(M.parse_bytes(fh.read()))
        for modl in m2.find_all(b"MODL"):
            nm = modl.find(b"NAME")
            n = (nm.string() if nm is not None else "").lower()
            if n.startswith(("sv_", "p_", "c_")) or "_lod" in n or n.endswith("_reflect"):
                continue
            g = modl.find(b"GEOM")
            if g is None:
                continue
            for sg in g.find_all(b"SEGM"):
                pc = sg.find(b"POSL")
                if pc is None:
                    continue
                cnt = M._count(pc)
                v = struct.unpack_from("<%df" % (cnt * 3), pc.data, 4)
                pts = []
                for i in range(cnt):
                    q = (v[3 * i], v[3 * i + 1], v[3 * i + 2])
                    ix = R[0][0] * q[0] + R[0][1] * q[1] + R[0][2] * q[2] + P[0]
                    iy = R[1][0] * q[0] + R[1][1] * q[1] + R[1][2] * q[2] + P[1]
                    iz = R[2][0] * q[0] + R[2][1] * q[1] + R[2][2] * q[2] + P[2]
                    pts.append((ix, iy, -iz))          # internal -> file space
                for t in seg_tris(sg):
                    tris.append((pts[t[0]], pts[t[1]], pts[t[2]]))
    return tris


def build_terrain(world, log, cells=None, below=0.3, smooth=6.0, ground_window=150.0, step=6.0, max_rise=20.0):
    """Rewrite <world>.ter: a terrain covering the level, just under its lowest walkable surfaces (so it
    never shows through floors), switched on. The old .ter is backed up; its texture names are kept."""
    if np is None:
        log("   %s terrain: needs numpy (pip install numpy)" % yellow("!"))
        return False
    tris = _level_triangles(world)
    if not tris:
        log("   %s terrain: no level geometry found in the world" % yellow("!"))
        return False
    A = np.array(tris, dtype=np.float64)                       # (n, 3, 3)
    nrm = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    ln = np.linalg.norm(nrm, axis=1) + 1e-12
    walk = np.abs(nrm[:, 1]) / ln > 0.7                         # floors, either winding
    A = A[walk]
    if not len(A):
        log("   %s terrain: no walkable floors in the level geometry" % yellow("!"))
        return False
    # the play area, not the far-away scenery (vistas kilometres out would make the cells huge)
    ctr = A.reshape(-1, 3)
    ext = max(np.percentile(np.abs(ctr[:, 0]), 98), np.percentile(np.abs(ctr[:, 2]), 98)) + 30.0
    L = cells or (1024 if ext > 1000 else 512 if ext > 300 else 256)
    half = L // 2
    g = max(1.0, math.ceil(ext / half * 2) / 2)
    inside = (np.abs(A[:, :, 0]).max(axis=1) < half * g) & (np.abs(A[:, :, 2]).max(axis=1) < half * g)
    A = A[inside]
    hmin = np.full((L, L), np.inf)
    # every triangle: its corners, centre and edge midpoints, plus a grid sample inside big ones
    pts = [A[:, 0], A[:, 1], A[:, 2], A.mean(axis=1), (A[:, 0] + A[:, 1]) / 2, (A[:, 1] + A[:, 2]) / 2,
           (A[:, 2] + A[:, 0]) / 2]
    big = (A[:, :, [0, 2]].max(axis=1) - A[:, :, [0, 2]].min(axis=1)).max(axis=1) > g
    for tri in A[big]:
        (x0, z0), (x1, z1) = tri[:, [0, 2]].min(axis=0), tri[:, [0, 2]].max(axis=0)
        xs = np.arange(math.floor(x0 / g), math.ceil(x1 / g) + 1) * g
        zs = np.arange(math.floor(z0 / g), math.ceil(z1 / g) + 1) * g
        X, Z = np.meshgrid(xs, zs)
        p0, p1, p2 = tri
        d = (p1[2] - p2[2]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[2] - p2[2])
        if abs(d) < 1e-9:
            continue
        l0 = ((p1[2] - p2[2]) * (X - p2[0]) + (p2[0] - p1[0]) * (Z - p2[2])) / d
        l1 = ((p2[2] - p0[2]) * (X - p2[0]) + (p0[0] - p2[0]) * (Z - p2[2])) / d
        l2 = 1 - l0 - l1
        ins = (l0 >= -0.01) & (l1 >= -0.01) & (l2 >= -0.01)
        if ins.any():
            Y = l0 * p0[1] + l1 * p1[1] + l2 * p2[1]
            pts.append(np.stack([X[ins], Y[ins], Z[ins]], axis=1))
    P = np.concatenate(pts)
    c = np.clip(np.round(P[:, 0] / g).astype(int) + half, 0, L - 1)
    r = np.clip(np.round(P[:, 2] / g).astype(int) + half, 0, L - 1)
    np.minimum.at(hmin, (r, c), P[:, 1])
    known = np.isfinite(hmin)
    lowest = hmin[known].min()
    # Only the GROUND counts: the lowest floor of a cell is ground when nothing walkable within ~ground_window m
    # around it is much lower. Upper floors, walkways, branches and tree-top platforms (whose cells have no
    # floor under them) are left out and the ground is carried under them from the cells around - otherwise
    # every platform over a drop pulls the terrain up into a cliff / spike.
    R = max(1, int(round(ground_window / g)))

    def _shift_min(a, r):
        out = a.copy()
        for ax in (0, 1):
            src = out.copy()
            pad = np.pad(src, [(r, r) if k == ax else (0, 0) for k in (0, 1)], mode="edge")
            for d in range(2 * r + 1):
                sl = [slice(None), slice(None)]
                sl[ax] = slice(d, d + src.shape[ax])
                out = np.minimum(out, pad[tuple(sl)])
        return out

    def _box(a, r):
        for ax in (0, 1):
            pad = np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in (0, 1)], mode="edge")
            c = np.cumsum(pad, axis=ax)
            hi_ = [slice(None), slice(None)]
            lo_ = [slice(None), slice(None)]
            hi_[ax] = slice(2 * r + 1, None)
            lo_[ax] = slice(0, -(2 * r + 1))
            a = (c[tuple(hi_)] - c[tuple(lo_)]) / (2 * r + 1)
        return a
    floor_low = _shift_min(np.where(known, hmin, np.inf), R)
    ground = known & (hmin <= floor_low + step)
    h = np.where(ground, hmin, np.nan)
    for _ in range(4 * L):                                       # carry the ground under everything else
        miss = np.isnan(h)
        if not miss.any():
            break
        pad = np.pad(h, 1, constant_values=np.nan)
        nb = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fill = np.nanmean(nb, axis=0)
        h = np.where(miss & np.isfinite(fill), fill, h)
    h = np.where(np.isnan(h), lowest, h)
    # separate areas far above the rest (a high deck with nothing under it) do not pull the terrain up into
    # a tower: it rises at most max_rise m over the level's low ground
    base = float(np.percentile(hmin[ground], 5)) if ground.any() else lowest
    h = np.minimum(h, base + max_rise)
    sm = max(1, int(round(smooth / g)))
    h = np.minimum(_box(h, sm), np.where(known, hmin, np.inf)) - below      # smooth, never above a floor
    hs = max(0.01, float(np.abs(h).max()) / 30000.0)
    hi = np.clip(np.round(h / hs), -32768, 32767).astype("<i2")
    # keep the old terrain's textures / scales
    ter = [f for f in os.listdir(world["wld_dir"]) if f.lower() == world["name"].lower() + ".ter"]
    path = os.path.join(world["wld_dir"], ter[0] if ter else world["name"] + ".ter")
    tex_scales, tex_axes, tex_rot, names = [0.1] * 16, [0] * 16, [0.0] * 16, [b""] * 32
    if os.path.exists(path):
        with open(path, "rb") as f:
            head = f.read(184 + 1 + 16 * 64)
        if len(head) >= 184 + 1 + 1024 and head[:4] == b"TERR":
            hv = TER_HEADER.unpack_from(head, 0)
            tex_scales, tex_axes, tex_rot = list(hv[7:23]), [x % 12 for x in hv[23:39]], list(hv[39:55])
            o = 184 + (1 if hv[1] == 22 else 0)
            names = [head[o + i * 32:o + i * 32 + 32].split(b"\0")[0] for i in range(32)]
        bdir = backup_dir(world["wld_dir"], "_mshify_terrain_backup")
        os.makedirs(bdir, exist_ok=True)
        if not os.path.exists(os.path.join(bdir, os.path.basename(path))):
            import shutil as _sh
            _sh.copy2(path, os.path.join(bdir, os.path.basename(path)))
    if not names[0]:
        names[0] = (world["name"] + "_main_1").encode()
    out = bytearray(TER_HEADER.pack(b"TERR", 22, -half, -half, half, half, 164, *tex_scales, *tex_axes, *tex_rot,
                                    hs, float(g), 0, L, 2))
    out.append(0b101)                                            # terrain + foliage on, no water
    for nm in names:
        out += nm[:31].ljust(32, b"\0")
    out += bytes(16 * 68) + bytes(16 * 32) + struct.pack("<iii", 0, 0, 0)
    out += hi.tobytes()                                           # file row r = z (r - L/2) * grid
    out += b"\xff" * (L * L * 4)                                   # colour
    out += b"\xff" * (L * L * 4)                                   # light
    wts = np.zeros((L, L, 16), dtype=np.uint8)
    wts[:, :, 0] = 255
    out += wts.tobytes()
    cn = L // 4
    blk = hi.reshape(cn, 4, cn, 4)
    out += blk.min(axis=(1, 3)).astype("<i2").tobytes() + blk.max(axis=(1, 3)).astype("<i2").tobytes()
    out += np.ones(cn * cn, dtype="<u4").tobytes()
    out += bytes(512 * 512 // 2) + bytes(262144 + 131072) + struct.pack("<II", 4, 0)
    with open(path, "wb") as f:
        f.write(out)
    log("   %s %s  %s" % (green("✔"), os.path.basename(path), grey(
        "terrain on: %dx%d cells of %.1f m (%.0f m across), ground only (upper floors / platforms "
        "left out), always under the floors; old one in _mshify_backups" % (L, L, g, L * g))))
    return True


# ==========================================================================
# TFU turrets / cannons -> SWBF2 armedbuilding (aimer nodes, fire point, stock weapons + effects),
# TFU ships / walkers -> com_item_vehicle_spawn with the matching stock vehicle
# ==========================================================================
TURRET_NAME = re.compile(r"turret|cannon|laserbattery|guntower|(?<!ship)gun(?!ship)", re.I)
# stock weapon (and the stock turret that loads it with its effects) per kind of gun
TURRET_WEAPONS = {
    "laser": ("tur_weap_laser", "tur_bldg_laser", "tur_bldg_laser_exp"),
    "laser_auto": ("tur_weap_laser_auto", "tur_bldg_laser", "tur_bldg_laser_exp"),
    "cannon": ("tur_weap_recoilless_kas", "tur_bldg_recoilless_kas", "tur_bldg_recoilless_lg_exp"),
}
# TFU ship / walker model name -> (side lvl, stock vehicle, kind)
SHIP_MAP = [
    (r"tie_?bomber", "imp", "imp_fly_tiebomber_sc", "flyer"),
    (r"tie_?fighter|tiefighter", "imp", "imp_fly_tiefighter_sc", "flyer"),
    (r"x_?wing", "all", "all_fly_xwing_sc", "flyer"),
    (r"y_?wing", "all", "all_fly_ywing_sc", "flyer"),
    (r"a_?wing", "all", "all_fly_awing", "flyer"),
    (r"lambda|shuttle", "imp", "imp_fly_trooptrans", "flyer"),
    (r"republicgunship|kotagunship|gunship", "rep", "rep_fly_gunship", "flyer"),
    (r"at_?at", "imp", "imp_walk_atat", "walker2"),
    (r"at_?st", "imp", "imp_walk_atst", "walker1"),
    (r"speederbike|speeder_bike", "imp", "imp_hover_speederbike", "hover"),
    (r"snowspeeder", "all", "all_fly_snowspeeder", "flyer"),
]
SHIP_SKIP = re.compile(r"low(res)?|stardestroyer|destroyer|wreck|dead|crash|burning|cockpit|wing_fp|_fp\b", re.I)


def _names_of(v):
    return [x.strip().lower() for x in re.split(r"[,\s]+", v or "") if x.strip()]


def _seg_points(segs):
    return [p for s in segs for p in s.positions]


def _rot_y(segs, ang):
    c, s_ = math.cos(ang), math.sin(ang)
    for sg in segs:
        sg.positions = [(round(c * p[0] + s_ * p[2], 6), p[1], round(-s_ * p[0] + c * p[2], 6)) for p in sg.positions]
        sg.normals = [(round(c * n[0] + s_ * n[2], 5), n[1], round(-s_ * n[0] + c * n[2], 5)) for n in sg.normals]


def _shift(segs, d):
    for sg in segs:
        sg.positions = [(round(p[0] - d[0], 6), round(p[1] - d[1], 6), round(p[2] - d[2], 6)) for p in sg.positions]


def _quat_mat(w, x, y, z):
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]


def _turn_placements(text, cls, Ry):
    """Every object of class cls: its rotation multiplied by Ry (model space), so a model that was re-oriented
    by the inverse of Ry stays exactly where it was."""

    def fix(m):
        block = m.group(0)
        if m.group(2).lower() != cls.lower():
            return block
        rm = re.search(r"ChildRotation\(([^)]*)\)", block)
        a, b, cc, d = [float(v) for v in rm.group(1).split(",")]
        R = _quat_mat(cc, -d, a, -b)                          # file -> WorldEdit internal
        rot, _ = wld_location(m3_mul(R, Ry), (0, 0, 0), 1.0)  # internal -> file
        return block.replace(rm.group(0), "ChildRotation(%f, %f, %f, %f)" % rot)
    return _OBJ_RE.sub(fix, text)


def _turret_info(defs, typ, names):
    yaw = _names_of(defs.value(typ, "yawsubobject"))
    pitch = _names_of(defs.value(typ, "pitchsubobject"))
    manned = bool(defs.value(typ, "standpointref"))
    wt = (defs.value(typ, "weapontype") or defs.value(typ, "weapon") or "").lower()
    damaged = set(n for n in names if "fragged" in n or "damaged" in n or "dmg" in n)
    tsd = defs.section(typ, "turretsubobjectdata")
    if tsd is not None:
        for c in tsd.children:
            if (c.key or "").lower() in ("damagedsubobjects", "forceremainssubobjects"):
                for v in c.values:
                    if (c.key or "").lower() == "damagedsubobjects":
                        damaged |= set(_names_of(v))
    if not yaw:
        yaw = [n for n in names if re.search(r"gun|barrel|cannon|dome|head|top", n) and n not in damaged]
    yaw = [n for n in yaw if n in names]
    pitch = [n for n in pitch if n in names]
    if not yaw:
        return None
    base = [n for n in names if n not in yaw and n not in pitch and n not in damaged]
    destroyed = [n for n in names if n in damaged] or base
    kind = "cannon" if ("cannon" in wt or "rocket" in wt or "missile" in wt or "cannon" in typ.lower()) else \
        ("laser" if manned else "laser_auto")
    ymin, ymax = defs.value(typ, "yawmin"), defs.value(typ, "yawmax")
    try:
        ylim = (float(ymin), float(ymax)) if ymin is not None and ymax is not None else (-180.0, 180.0)
    except ValueError:
        ylim = (-180.0, 180.0)
    try:
        health = float(defs.value(typ, "maxhealth") or 0) * 25.0 or 800.0
    except ValueError:
        health = 800.0
    return dict(yaw=yaw, pitch=pitch, base=base, destroyed=destroyed, manned=manned, kind=kind,
                ylim=ylim, health=max(300.0, min(5000.0, health)))


def make_turrets(world, records, index, defs, unit, mirror, log, dest="world", redo=False, colors=True, Rt=None):
    """Breakable / usable guns of the level -> armedbuilding with the ModTools' turret weapons and effects.
    dest 'world': odf + msh in the world; 'side': in data_XXX\\Sides\\tur (munged into its tur.lvl).
    Returns (made classes, stock turrets whose weapons / effects the mission must load)."""
    root = world["root"]
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    data = _data_root(root)
    if dest == "side":
        side = os.path.join(data, "Sides", "tur") if data else None
        if not side or not os.path.isdir(side):
            log("   %s turrets: no Sides\\tur folder in %s - putting them in the world instead" % (yellow("!"), data))
            dest = "world"
        else:
            out_msh, out_odf = os.path.join(side, "msh"), os.path.join(side, "odf")
    if dest == "world":
        out_msh, out_odf = msh_dir, odf_dir
    os.makedirs(out_msh, exist_ok=True)
    os.makedirs(out_odf, exist_ok=True)
    textures = Textures(index, out_msh, log, True)
    made, needs, kept = [], set(), []
    turned = {}
    seen = set()
    for r in records:
        cls, typ = r.get("odf"), r.get("type") or ""
        if not cls or cls.lower() in seen or typ == "level geometry":
            continue
        seen.add(cls.lower())
        if not (defs.value(typ, "yawsubobject") or TURRET_NAME.search(typ) or TURRET_NAME.search(cls)):
            continue
        if re.search(r"gunship|ship", cls, re.I) or re.match(r"^V\d{3}_", cls):
            continue
        odf_out = os.path.join(out_odf, cls + ".odf")
        if not redo and os.path.exists(odf_out) and re.search(r"armedbuilding", _read(odf_out)[0], re.I):
            kept.append(cls)
            info_w = re.search(r'WeaponName\s*=\s*"([^"]+)"', _read(odf_out)[0])
            for k, (w, b, e) in TURRET_WEAPONS.items():
                if info_w and info_w.group(1) == w:
                    needs.add(b)
            continue
        model, _ = _find_model(index, typ, defs)
        if model is None:
            continue
        try:
            mdl = parse_model(index.read(model + ".mdl"), index.read(model + ".mdg"))
        except Exception:
            continue
        names = set(_part_name(sm) for sm in mdl.submeshes if sm.tris and
                    not _part_name(sm).startswith(("c_", "f_", "m_boundingbox")))
        info = _turret_info(defs, typ, names)
        if info is None:
            continue
        scale = tuple(r.get("game_scale") or (1.0, 1.0, 1.0))

        def segs_for(only):
            return build_segments(mdl, scale, unit, colors, mirror, only=set(only)) if only else []
        yaw_s, pitch_s, base_s = segs_for(info["yaw"]), segs_for(info["pitch"]), segs_for(info["base"])
        dest_s = segs_for(info["destroyed"])
        if not yaw_s:
            continue
        if Rt is not None:                          # upright, like the level (the turret turns about +Y)
            for segs in (yaw_s, pitch_s, base_s, dest_s):
                for sg in segs:
                    sg.positions = [tuple(round(v, 6) for v in m3_vec(Rt, list(q))) for q in sg.positions]
                    sg.normals = [tuple(round(v, 5) for v in m3_vec(Rt, list(q))) for q in sg.normals]
        gun = pitch_s or yaw_s
        yp = _seg_points(yaw_s)
        piv_y = ((min(p[0] for p in yp) + max(p[0] for p in yp)) / 2, min(p[1] for p in yp),
                 (min(p[2] for p in yp) + max(p[2] for p in yp)) / 2)
        gp = _seg_points(gun)
        tip = max(gp, key=lambda p: (p[0] - piv_y[0]) ** 2 + (p[2] - piv_y[2]) ** 2)
        ang = math.atan2(tip[0] - piv_y[0], tip[2] - piv_y[2])   # barrel heading; turn it to +Z
        for segs in (yaw_s, pitch_s, base_s, dest_s):
            _rot_y(segs, -ang)
        c, s_ = math.cos(-ang), math.sin(-ang)

        def rp(p):
            return (c * p[0] + s_ * p[2], p[1], -s_ * p[0] + c * p[2])
        piv_y, tip = rp(piv_y), rp(tip)
        if pitch_s:
            pp = _seg_points(pitch_s)
            piv_x = tuple((min(q[k] for q in pp) + max(q[k] for q in pp)) / 2 for k in range(3))
        else:
            piv_x = (piv_y[0], sum(p[1] for p in _seg_points(yaw_s)) / max(1, len(yp)), piv_y[2])
        # parts in their node's space
        bones = [("aimer_y", "", piv_y), ("aimer_x", "aimer_y", _sub(piv_x, piv_y))]
        parts, mats = [], {}
        for nm, segs, node, off in ((cls + "_base", base_s, "", (0.0, 0.0, 0.0)),
                                    (cls + "_yaw", yaw_s, "aimer_y", piv_y),
                                    (cls + "_pitch", pitch_s, "aimer_x", piv_x)):
            if not segs:
                continue
            _shift(segs, off)
            for sg in segs:
                mats.setdefault(sg.material, textures.for_material(sg.material))
            parts.append((nm, node or "DummyRoot", False, segs))
            parts.append(("collision_" + nm, node or "DummyRoot", True, segs))
        hp = [("hp_fire", "aimer_x", _sub(tip, piv_x)),
              ("hp_active", "", (piv_y[0], piv_y[1], piv_y[2] - 1.0)),
              ("hp_smoke_1", "", (piv_y[0], piv_y[1] + 0.5, piv_y[2]))]
        bdir = backup_dir(root, "_mshify_turret_backup")
        for src in (os.path.join(msh_dir, cls + ".msh"), os.path.join(odf_dir, cls + ".odf")):
            dst = os.path.join(bdir, os.path.basename(os.path.dirname(src)), os.path.basename(src))
            if os.path.exists(src) and not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                import shutil as _sh
                _sh.copy2(src, dst)
        _write_anim_prop(os.path.join(out_msh, cls + ".msh"), cls, bones, parts, mats, extra_nulls=hp)
        dname = cls + "_destroyed"
        dsegs = dest_s or _stub_segments()
        if dsegs[0].material == "white":
            textures._white()
        write_msh(os.path.join(out_msh, dname + ".msh"), dname, [(dname, "", False, dsegs)],
                  {s.material: textures.for_material(s.material) for s in dsegs if s.material != "white"})
        weap, stock, exp = TURRET_WEAPONS[info["kind"]]
        needs.add(stock)
        ext = max(abs(v) for p in _seg_points(yaw_s) for v in p) if yaw_s else 1.0
        lines = ['[GameObjectClass]', 'ClassLabel      = "armedbuilding"', 'GeometryName    = "%s.msh"' % cls, '',
                 '[Properties]', 'BUILDINGSECTION = "BODY"', 'RespawnTime     = "999999.9"',
                 'Label           = "%s"' % re.sub(r"^[A-Za-z]\d{3,4}_", "", cls).replace("_", " "),
                 'MapTexture      = "turret_icon"', 'MapScale        = "1.2"',
                 'HealthTexture   = "HUD_enclosedturret_icon"', 'GeometryName    = "%s"' % cls,
                 'DestroyedGeometryName = "%s"' % dname, 'ExplosionName   = "%s"' % exp,
                 'MaxHealth       = "%.0f"' % info["health"], 'FoleyFXGroup    = "metal_foley"', '',
                 'BUILDINGSECTION = "TURRET1"', 'TurretNodeName  = "aimer_y"',
                 'YawLimits       = "%.1f %.1f"' % info["ylim"], 'PitchLimits     = "-30.0 35.0"',
                 'PitchTurnFactor = "0.0"', 'MaxTurnSpeed    = "2.85"', 'MaxPitchSpeed   = "1.5"',
                 'EyePointOffset  = "0.0 %.1f %.1f"' % (piv_x[1] + 1.0, -1.5),
                 'TrackCenter     = "0.0 %.1f -2.0"' % (piv_x[1] + 0.5), 'TrackOffset     = "0.0 0.75 %.1f"' % (2.0 + ext),
                 'TiltValue       = "5"']
        if info["manned"]:
            lines += ['PilotPosition   = "hp_active"', 'Pilot9Pose      = "minigun_9pose"']
        else:
            lines += ['Pilottype       = "self"']
        lines += ['', 'TURRETSECTION   = "TURRET1"', 'ForceMode       = 1', 'WeaponName      = "%s"' % weap,
                  'WeaponAmmo      = "0"', 'AimerNodeName   = "aimer_x"', 'AimerPitchLimits = "-30.0 35.0"',
                  'AimerYawLimits  = "0.0 0.0"', 'FirePointName   = "hp_fire"',
                  'TurretYawSound  = "turret_whir_yaw_lp"', 'TurretYawSoundPitch = "0.7"',
                  'TurretPitchSound = "turret_whir_pitch_lp"', 'TurretPitchSoundPitch = "0.7"',
                  'TurretActivateSound = "vehicle_equip"', '',
                  'DamageStartPercent = 50.0', 'DamageStopPercent = 30.0', 'DamageEffect = "com_sfx_vehiclespark"',
                  'DamageStartPercent = 30.0', 'DamageStopPercent = 0.0', 'DamageEffect = "com_sfx_smokeplume"',
                  'DamageAttachPoint = "hp_smoke_1"']
        with open(odf_out, "w", encoding="utf-8", newline="\r\n") as f:
            f.write("\n".join(lines) + "\n")
        if dest == "side":
            for p in (os.path.join(msh_dir, cls + ".msh"), os.path.join(odf_dir, cls + ".odf")):
                if os.path.exists(p):
                    os.remove(p)                    # backed up above; the class now comes from tur.lvl
            req_dir = os.path.join(side, "req")
            os.makedirs(req_dir, exist_ok=True)
            with open(os.path.join(req_dir, cls + ".req"), "w", newline="\r\n") as f:
                f.write('ucft\n{\n    REQN\n    {\n        "class"\n        "%s"\n    }\n}\n' % cls)
            tr = os.path.join(side, "tur.req")
            if os.path.exists(tr):
                t = _read(tr)[0]
                if '"%s"' % cls.lower() not in t.lower():
                    t = re.sub(r'("lvl"\s*\n)', lambda m: m.group(1) + '        "%s"\n' % cls, t, count=1)
                    _backup(tr)
                    _write(tr, t)
        ca, sa = math.cos(ang), math.sin(ang)
        Ry = [[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]]
        turned[cls] = m3_mul(m3_T(Rt), Ry) if Rt is not None else Ry
        made.append((cls, info["kind"], info["manned"]))
    if turned:
        text, enc = _read(world["wld"])
        for cls, M_ in turned.items():
            text = _turn_placements(text, cls, M_)
        _backup(world["wld"])
        _write(world["wld"], text, enc if enc != "utf-8" else "cp1252")
    if made:
        log("   %s %d turret(s) -> armedbuilding (%s): %s" % (green("✔"), len(made),
            "in Sides\\tur" if dest == "side" else "in the world", ", ".join(
                "%s (%s, %s)" % (c, k.replace("_", " "), "manned" if m else "fires by itself") for c, k, m in made)))
    if kept:
        log(grey("   - %d turret(s) already made by MSHIFY - kept (choose Redo to rebuild)" % len(kept)))
    if not made and not kept:
        log(grey("   - no turrets / cannons among the props placed"))
    return [c for c, _, _ in made] + kept, needs, dest


def make_vehicle_spawns(world, records, log, generic=False):
    """TFU ships / walkers placed in the level -> com_item_vehicle_spawn of the matching stock vehicle (every
    team, neutral too), at the same spot. Returns {side: set(vehicle classes)}."""
    text, enc = _read(world["wld"])
    by_cls = {}
    for r in records:
        cls = r.get("odf") or ""
        if cls.lower() in by_cls or r.get("type") == "level geometry" or SHIP_SKIP.search(cls) or \
                (not generic and not re.match(r"^V\d{3}_", cls)):   # TFU vehicles are V###_ (P###_ are props)
            continue
        key = re.sub(r"^[A-Za-z]\d{3,4}_", "", cls).lower()
        for pat, side, veh, kind in SHIP_MAP:
            if re.search(pat, key):
                by_cls[cls.lower()] = (side, veh, kind)
                break
    if not by_cls:
        log(grey("   - no ships / walkers among the props placed"))
        return {}
    used, count = {}, 0
    teams = ("All", "CIS", "Imp", "Rep")

    def swap(m):
        nonlocal count
        block = m.group(0)
        hit = by_cls.get(m.group(2).lower())
        if not hit:
            return block
        side, veh, kind = hit
        used.setdefault(side, {})[veh] = kind
        count += 1
        rm = re.search(r"ChildRotation\([^)]*\);", block)
        pm = re.search(r"ChildPosition\([^)]*\);", block)
        props = ['\tControlZone("");', '\tSpawnCount("1");', '\tSpawnTime("30.0");', '\tExpireTimeEnemy("20.0");',
                 '\tExpireTimeField("40.0");', '\tDecayTime("10.0");', '\tClassNeutral("%s");' % veh]
        props += ['\tClass%sATK("%s");' % (t, veh) for t in teams] + ['\tClass%sDEF("%s");' % (t, veh) for t in teams]
        return ('Object("%s_spawn", "com_item_vehicle_spawn", %s)\n{\n\t%s\n\t%s\n\tTeam(0);\n\tNetworkId(-1);\n%s\n}\n\n'
                % (m.group(1), m.group(3), rm.group(0), pm.group(0), "\n".join(props)))
    new = _OBJ_RE.sub(swap, text)
    if count:
        _backup(world["wld"])
        _write(world["wld"], new, enc if enc != "utf-8" else "cp1252")
        log("   %s %d ship / walker(s) -> vehicle spawns: %s" % (green("✔"), count, ", ".join(
            "%s" % v for s in used.values() for v in s)))
    return used


def update_mission_scripts(world, tur_classes, tur_stock, tur_dest, vehicles, log):
    """The world's mission scripts load what the turrets / vehicles need."""
    data = _data_root(world["root"])
    sc_dir = os.path.join(data, "Common", "scripts", world["name"]) if data else None
    if not sc_dir or not os.path.isdir(sc_dir):
        log("   %s no Common\\scripts\\%s - add the turrets / vehicles to your mission scripts yourself" % (
            yellow("!"), world["name"]))
        return
    changed = []
    for fn in sorted(os.listdir(sc_dir)):
        if not fn.lower().endswith(".lua"):
            continue
        p = os.path.join(sc_dir, fn)
        t, enc = _read(p)
        o = t

        def add_to(lvl_pat, lvl_new, classes, t):
            if not classes:
                return t
            m = re.search(r'ReadDataFile\(\s*"(?:dc:)?SIDE\\\\%s\.lvl"((?:[^()]|\([^()]*\))*)\)' % lvl_pat, t, re.I)
            if m:
                have = set(x.lower() for x in re.findall(r'"([^"]+)"', m.group(1)))
                extra = [c for c in classes if c.lower() not in have]
                head = 'ReadDataFile("%s"' % lvl_new
                body = m.group(1) + "".join(',\n                             "%s"' % c for c in extra)
                return t[:m.start()] + head + body + ")" + t[m.end():]
            line = 'ReadDataFile("%s", %s)' % (lvl_new, ", ".join('"%s"' % c for c in classes))
            m2 = list(re.finditer(r'\n([ \t]*)ReadDataFile\(\s*"(?:dc:)?SIDE\\\\[^"]+"(?:[^()]|\([^()]*\))*\)', t))
            if m2:
                e = m2[-1]
                return t[:e.end()] + "\n" + e.group(1) + line + t[e.end():]
            return t
        tur_lvl = "dc:SIDE\\\\tur.lvl" if tur_dest == "side" else "SIDE\\\\tur.lvl"
        tur_list = sorted(tur_stock) + (sorted(tur_classes) if tur_dest == "side" else [])
        t = add_to("tur", tur_lvl, tur_list, t)
        for side, vs in (vehicles or {}).items():
            t = add_to(side, "SIDE\\\\%s.lvl" % side, sorted(vs), t)
        kinds = set(k for vs in (vehicles or {}).values() for k in vs.values())
        if "flyer" in kinds and not re.search(r'SetMemoryPoolSize\("EntityFlyer"', t):
            t = re.sub(r'(\n([ \t]*)SetMemoryPoolSize\()', lambda m: '\n%sSetMemoryPoolSize("EntityFlyer", 6)%s' % (
                m.group(2), m.group(1)), t, count=1)
        if "hover" in kinds and not re.search(r'SetMemoryPoolSize\("EntityHover"', t):
            t = re.sub(r'(\n([ \t]*)SetMemoryPoolSize\()', lambda m: '\n%sSetMemoryPoolSize("EntityHover", 6)%s' % (
                m.group(2), m.group(1)), t, count=1)
        for kind, idx in (("walker1", 1), ("walker2", 2)):
            if kind in kinds:
                n = sum(1 for vs in vehicles.values() for k in vs.values() if k == kind) + 1
                if re.search(r"AddWalkerType\(\s*%d\s*,\s*\d+\s*\)" % idx, t):
                    t = re.sub(r"AddWalkerType\(\s*%d\s*,\s*(\d+)\s*\)" % idx,
                               lambda m: "AddWalkerType(%d, %d)" % (idx, max(int(m.group(1)), n)), t)
                else:
                    t = re.sub(r'(\n([ \t]*)SetMemoryPoolSize\()', lambda m: '\n%sAddWalkerType(%d, %d)%s' % (
                        m.group(2), idx, n, m.group(1)), t, count=1)
        if t != o:
            _backup(p)
            _write(p, t, enc if enc != "utf-8" else "cp1252")
            changed.append(fn)
    log("   %s mission scripts load the turrets / vehicles: %s" % (green("✔") if changed else grey("-"),
                                                                 ", ".join(changed) or "nothing to change"))


# ==========================================================================
# TFU elevators (CLS_Elevator) -> ZeroEditor animations + regions + a mission-script trigger
# ==========================================================================
# TFU: an elevator type aliases CLS_Elevator (acceleration, maxSpeed in cm/s). Each placed elevator carries
#   TriggerSphere { pos, radius } and PathList { ConnectType, PathNodes { pos, rot, SpeedPercent } ... }:
#   the ride starts when the player steps into the sphere, and the platform follows the nodes.
# SWBF2 (as on Gametoast): the platform is a world object moved by a ZeroEditor animation (<world>.ANM), started
#   from Lua with OnEnterRegion + PlayAnimation. Keep it slow - units fall through fast movers (worst in MP).
ELEV_MAX_SPEED = 5.0          # m/s
ELEV_MIN_SPEED = 1.5
ELEV_WAIT = 1.5               # s after stepping on before it moves
ELEV_MARK = ("-- MSHIFY elevators (begin)", "-- MSHIFY elevators (end)")


def _is_elevator_type(defs, typ):
    t, seen = (typ or "").lower(), set()
    while t and t not in seen:
        if t == "cls_elevator":
            return True
        seen.add(t)
        t = (defs.types.get(t, {}).get("alias") or "").lower()
    return False


def _level_elevators(index, level, defs):
    """{(chunk lower, id): dict(type, pos, trigger, radius, nodes [(pos, speed %)])} for the TFU level."""
    out = {}
    levels = find_levels_cached(index)
    for chunk, reader in levels.get(level.upper(), []):
        try:
            root = parse_bni(reader())
        except Exception:
            continue
        for obj in root.children:
            typ = obj.type or obj.key or ""
            pl = obj.get("PathList")
            if pl is None and not _is_elevator_type(defs, typ):
                continue
            nodes = []
            for n in (pl.children if pl is not None else []):
                if n.key == "PathNodes":
                    p = _floats(n.get("pos"))
                    sp = n.get("SpeedPercent")
                    try:
                        sp = float(sp.values[0]) if sp and sp.values else 1000.0
                    except (TypeError, ValueError):
                        sp = 1000.0
                    if p:
                        nodes.append((p, sp))
            if len(nodes) < 2:
                continue
            idn = obj.get("ID")
            ts = obj.get("TriggerSphere")
            rad = None
            if ts is not None and ts.get("radius") is not None:
                try:
                    rad = float(ts.get("radius").values[0])
                except (TypeError, ValueError, IndexError):
                    rad = None
            out[(chunk.lower(), idn.values[0] if idn and idn.values else "")] = dict(
                type=typ, pos=_floats(obj.get("pos")), nodes=nodes,
                trigger=_floats(ts.get("pos")) if ts is not None else None, radius=rad,
                max_speed=_num(defs.value(typ, "maxspeed"), 600.0))
    return out


def _num(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def find_levels_cached(index):
    c = getattr(index, "_levels_cache", None)
    if c is None:
        folders = set()
        for a in index.archives:
            folders.add(os.path.dirname(a.path))
        c = {}
        for f in sorted(folders) or [""]:
            if f:
                for k, v in find_levels(f, index).items():
                    c.setdefault(k, v)
        index._levels_cache = c
    return c


def _wld_object_frames(text):
    """{name lower: (class, internal rotation matrix, internal position)} from a .wld (WorldEdit's flip undone)."""
    out = {}
    for m in _OBJ_RE.finditer(text):
        b = m.group(0)
        rm = re.search(r"ChildRotation\(([^)]*)\)", b)
        pm = re.search(r"ChildPosition\(([^)]*)\)", b)
        if not rm or not pm:
            continue
        try:
            a, bb, c, d = [float(v) for v in rm.group(1).split(",")]
            px, py, pz = [float(v) for v in pm.group(1).split(",")]
        except ValueError:
            continue
        w, x, y, z = c, -d, a, -bb
        n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
        out[m.group(1).lower()] = (m.group(2), _quat_mat(w / n, x / n, y / n, z / n), (px, py, -pz))
    return out


def _find_ci(folder, fname):
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            if f.lower() == fname.lower():
                return os.path.join(folder, f)
    return os.path.join(folder, fname)


def _anm_text(name, runtime, keys):
    out = ['Animation("%s", %.2f, 0, 0)' % (name, runtime), "{"]
    for t, (x, y, z) in keys:
        out.append("\tAddPositionKey(%.2f, %.4f, %.4f, %.4f, 1, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00);" % (t, x, y, z))
    out.append("\tAddRotationKey(0.00, 0.00, 0.00, 0.00, 1, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00);")
    out.append("}\n")
    return "\n".join(out) + "\n"


def make_elevators(world, records, index, defs, level, unit, T, log):
    """TFU elevators of the level -> animatedbuilding moved by <world>.ANM, regions at both stops and a
    mission-script trigger (step on -> it rides to the other stop; stand at a stop -> it comes to you)."""
    elev = _level_elevators(index, level, defs)
    if not elev:
        log(grey("   - no elevators (CLS_Elevator with a path) in TFU level %s" % level))
        return []
    text, _ = _read(world["wld"])
    frames = _wld_object_frames(text)
    made, anm_parts, regions, classes = [], [], [], set()
    for r in records:
        hit = elev.get(((r.get("chunk") or "").lower(), str(r.get("id") or "")))
        if not hit or r.get("type") == "level geometry":
            continue
        fr = frames.get((r.get("name") or "").lower())
        if not fr:
            log("   %s elevator %s is not in %s.wld any more - skipped" % (yellow("!"), r.get("name"), world["name"]))
            continue
        cls, R, base = fr
        origin = hit["pos"] or hit["nodes"][0][0]
        # offsets from the placed object, in the world (internal) frame, then in the object's own frame
        world_d = [tuple(v * unit for v in m3_vec(T, _sub(p, origin))) for p, _ in hit["nodes"]]
        Rt_ = [[R[c][r_] for c in range(3)] for r_ in range(3)]
        local_d = [m3_vec(Rt_, d) for d in world_d]
        speed = hit["max_speed"] * unit
        times, t = [0.0], 0.0
        for i in range(1, len(world_d)):
            seg = math.sqrt(sum((a - b) ** 2 for a, b in zip(world_d[i], world_d[i - 1])))
            v = speed * min(1.0, max(0.1, hit["nodes"][i][1] / 1000.0))
            v = min(ELEV_MAX_SPEED, max(ELEV_MIN_SPEED, v))
            t += seg / v
            times.append(t)
        ride = max(times[-1], 0.5)
        obj = r["name"]
        up = list(zip(times, local_d))
        down = [(ride - tt, d) for tt, d in reversed(up)]
        anm_parts.append((obj, _anm_text(obj + "_rise", ride, up), _anm_text(obj + "_fall", ride, down)))
        # regions: TFU trigger sphere (bottom) and the same spot at the end of the path (top)
        trig = hit["trigger"] or origin
        rad = max(1.5, min(6.0, (hit["radius"] or 200.0) * unit))
        toff = tuple(v * unit for v in m3_vec(T, _sub(trig, origin)))
        for tag, d in (("bottom", world_d[0]), ("top", world_d[-1])):
            c = (base[0] + d[0] + toff[0], base[1] + d[1] + toff[1] + 1.0, base[2] + d[2] + toff[2])
            regions.append((obj + "_" + tag, c, (rad, 1.5, rad)))
        classes.add(cls.lower())
        made.append((obj, ride))
    if not made:
        log(grey("   - the level's elevators are not placed in this world"))
        return []
    wdir, name = world["wld_dir"], world["name"]
    # .ANM: replace what MSHIFY wrote before for these objects
    anm = _find_ci(wdir, name + ".anm")
    at = _read(anm)[0] if os.path.exists(anm) else ""
    for obj, _ in made:
        for nm in ("_rise", "_fall"):
            at = re.sub(r'Animation\("%s"[^\n]*\n\{.*?^\}\s*' % re.escape(obj + nm), "", at, flags=re.S | re.M)
        for nm in ("_up", "_down"):
            at = re.sub(r'AnimationGroup\("%s"[^\n]*\n\{.*?^\}\s*' % re.escape(obj + nm), "", at, flags=re.S | re.M)
    anims = "".join(a + b for _, a, b in anm_parts)
    groups = "".join('AnimationGroup("%s%s", 0, 0)\n{\n\tAnimation("%s%s", "%s");\n}\n\n' % (obj, g, obj, a, obj)
                     for obj, _ in made for g, a in (("_up", "_rise"), ("_down", "_fall")))
    m = re.search(r"^AnimationGroup\(", at, re.M)
    at = (at[:m.start()] + anims + at[m.start():] if m else at.rstrip() + ("\n\n" if at.strip() else "") + anims) \
        .rstrip() + "\n\n" + groups
    if os.path.exists(anm):
        _backup(anm)
    _write(anm, at)
    # .RGN (base layer)
    rgn = _find_ci(wdir, name + ".rgn")
    rt = _read(rgn)[0] if os.path.exists(rgn) else "Version(1);\nRegionCount(0);\n\n"
    for rn, _, _ in regions:
        rt = re.sub(r'Region\("[^"]*",\s*\d+\)\s*\{[^{}]*?Name\("%s"\);\s*\}\s*' % re.escape(rn), "", rt, flags=re.I)
    for rn, c, s in regions:
        rt = rt.rstrip() + "\n\n" + ('Region("%s", 0)\n{\n\tPosition(%f, %f, %f);\n\tRotation(0.000000, -0.000000, '
                                     '1.000000, -0.000000);\n\tSize(%f, %f, %f);\n\tName("%s");\n}\n'
                                     % (rn, c[0], c[1], -c[2], s[0], s[1], s[2], rn))
    n_rgn = len(re.findall(r"^Region\(", rt, re.M))
    rt = re.sub(r"RegionCount\(\s*\d+\s*\)", "RegionCount(%d)" % n_rgn, rt, count=1)
    if os.path.exists(rgn):
        _backup(rgn)
    _write(rgn, rt + "\n")
    # odf: a building that can be animated
    for cls in sorted(classes):
        p = _find_ci(os.path.join(world["root"], "odf"), cls + ".odf")
        if not os.path.exists(p):
            continue
        ot = _read(p)[0]
        cl = re.search(r'ClassLabel\s*=\s*"([^"]*)"', ot, re.I)
        if cl and cl.group(1).lower() in ("prop", "building", "destructablebuilding", "") :
            _backup(p)
            _write(p, ot[:cl.start(1)] + "animatedbuilding" + ot[cl.end(1):])
    log("   %s %d elevator(s): %s" % (green("✔"), len(made), ", ".join("%s (%.0f s ride)" % m for m in made)))
    log(grey("     %s.ANM (groups <name>_up / _down), %s.RGN (<name>_bottom / _top), odf -> animatedbuilding"
             % (name, name)))
    return made


def _elevator_lua(made):
    rows = "\n".join('    {"%s", %.2f},' % (o, t) for o, t in made)
    return ('''%s
-- TFU elevators: step into <name>_bottom / _top -> it rides to the other stop, or comes to the stop you are at.
MSHIFY_ELEVATORS = {
%s
}

function MSHIFY_SetupElevators()
    for i, e in ipairs(MSHIFY_ELEVATORS) do
        local obj, ride = e[1], e[2]
        local st = {at = "bottom", busy = false, want = "top"}
        local wait = CreateTimer(obj .. "_wait")
        local move = CreateTimer(obj .. "_move")
        OnTimerElapse(function(timer)
            StopTimer(wait)
            local anim = obj .. "_down"
            if st.want == "top" then anim = obj .. "_up" end
            RewindAnimation(anim)
            PlayAnimation(anim)
            SetTimerValue(move, ride + 1.0)
            StartTimer(move)
        end, wait)
        OnTimerElapse(function(timer)
            StopTimer(move)
            st.at = st.want
            st.busy = false
        end, move)
        local function call(stop)
            if st.busy then return end
            st.busy = true
            if st.at == stop then
                if stop == "bottom" then st.want = "top" else st.want = "bottom" end
            else
                st.want = stop
            end
            SetTimerValue(wait, %.1f)
            StartTimer(wait)
        end
        ActivateRegion(obj .. "_bottom")
        ActivateRegion(obj .. "_top")
        OnEnterRegion(function(region, character) call("bottom") end, obj .. "_bottom")
        OnEnterRegion(function(region, character) call("top") end, obj .. "_top")
    end
end
%s
''' % (ELEV_MARK[0], rows, ELEV_WAIT, ELEV_MARK[1]))


def update_elevator_scripts(world, made, log):
    data = _data_root(world["root"])
    sc_dir = os.path.join(data, "Common", "scripts", world["name"]) if data else None
    if not sc_dir or not os.path.isdir(sc_dir):
        log("   %s no Common\\scripts\\%s - call the elevators from your mission script yourself:" % (
            yellow("!"), world["name"]))
        log(grey(_elevator_lua(made)))
        return
    block = _elevator_lua(made)
    changed = []
    for fn in sorted(os.listdir(sc_dir)):
        if not fn.lower().endswith(".lua"):
            continue
        p = os.path.join(sc_dir, fn)
        t, enc = _read(p)
        if not re.search(r"function\s+ScriptPostLoad\s*\(", t):
            continue
        o = t
        t = re.sub(r"%s.*?%s\s*" % (re.escape(ELEV_MARK[0]), re.escape(ELEV_MARK[1])), "", t, flags=re.S)
        t = re.sub(r"\n[ \t]*MSHIFY_SetupElevators\(\)[^\n]*", "", t)
        m = re.search(r"^[ \t]*function\s+ScriptPostLoad\s*\(\s*\)[^\n]*\n", t, re.M)
        t = t[:m.start()] + block + "\n" + m.group(0) + "    MSHIFY_SetupElevators()\n" + t[m.end():]
        if t != o:
            _backup(p)
            _write(p, t, enc if enc != "utf-8" else "cp1252")
            changed.append(fn)
    log("   %s mission scripts start the elevators: %s" % (green("✔") if changed else grey("-"),
                                                          ", ".join(changed) or "nothing to change"))



# ==========================================================================
# TFU collectables (CLS_Collectable) -> pickups: a sphere region per prop + a mission-script handler
# ==========================================================================
# TFU collectableType: 0 holocron, 1 small health, 2 large health, 5 Force power (timed), 7 max health,
#   8 max Force, 9 invincibility (timed). SWBF2: the prop becomes a destructablebuilding that units walk
#   through (all collision CLEAR); stepping into <name>_pick gives the effect, KillObject hides it and
#   RespawnObject brings it back.
PICKUP_KINDS = {            # collectableType -> (kind, default respawn s)
    0: ("hero", 90.0), 1: ("health", 30.0), 2: ("bighealth", 45.0), 5: ("endurance", 30.0),
    7: ("recharge", 60.0), 8: ("endurance", 60.0), 9: ("recharge", 45.0)}
PICK_MARK = ("-- MSHIFY pickups (begin)", "-- MSHIFY pickups (end)")
PICKUP_ODF_EXTRA = ('MaxHealth           = "1e+37"\nSoldierCollision    = "CLEAR"\nVehicleCollision    = "CLEAR"\n'
                    'OrdnanceCollision   = "CLEAR"\nBuildingCollision   = "CLEAR"\nTargetableCollision = "CLEAR"\n')


def _pickup_kind(defs, typ, cls):
    ct = defs.value(typ, "collectabletype")
    try:
        ct = int(float(ct))
    except (TypeError, ValueError):
        ct = None
    if ct is None:
        n = (cls + " " + typ).lower()
        ct = 0 if "holocron" in n else 2 if re.search(r"largehealth|large_health|medpack|bacta_?tank", n) \
            else 1 if re.search(r"health|medkit|bacta", n) and "max" not in n \
            else 8 if re.search(r"fu_power|force_?power|powerup", n) else 7 if "invincib" in n else None
    if ct not in PICKUP_KINDS:
        return None
    if not _is_collectable(defs, typ) and not re.search(r"holocron|health|fu_power|fu_invinc|medkit|medpack|"
                                                        r"bacta|force_?power|powerup", cls, re.I):
        return None
    kind, rs = PICKUP_KINDS[ct]
    trs = _num(defs.value(typ, "respawntime"), 0.0)
    rad = _num(defs.value(typ, "collectionradius"), 100.0)
    return kind, (trs if trs > 0 else rs), rad


def _is_collectable(defs, typ):
    t, seen = (typ or "").lower(), set()
    while t and t not in seen:
        if t == "cls_collectable":
            return True
        seen.add(t)
        t = (defs.types.get(t, {}).get("alias") or "").lower()
    return False


def make_pickups(world, records, defs, unit, log):
    text, _ = _read(world["wld"])
    names = {}
    for m in _OBJ_RE.finditer(text):
        pm = re.search(r"ChildPosition\(([^)]*)\)", m.group(0))
        if pm:
            try:
                names[m.group(1).lower()] = (m.group(1), [float(v) for v in pm.group(1).split(",")])
            except ValueError:
                pass
    picks, classes = [], {}
    for r in records:
        cls, typ = r.get("odf") or "", r.get("type") or ""
        if not cls or typ == "level geometry":
            continue
        info = _pickup_kind(defs, typ, cls)
        if not info:
            continue
        hit = names.get((r.get("name") or "").lower())
        if not hit:
            continue
        kind, respawn, rad = info
        picks.append((hit[0], kind, respawn, hit[1], max(1.0, min(3.0, rad * unit * 1.2))))
        classes.setdefault(cls, kind)
    if not picks:
        log(grey("   - no collectables (holocrons, health, Force power) placed in this world"))
        return []
    # odf: hideable, no collision for anything
    odf_dir = os.path.join(world["root"], "odf")
    for cls in sorted(classes):
        p = _find_ci(odf_dir, cls + ".odf")
        if not os.path.exists(p):
            continue
        t = _read(p)[0]
        o = t
        t = re.sub(r'(ClassLabel\s*=\s*")[^"]*(")', r"\1destructablebuilding\2", t, count=1, flags=re.I)
        t = re.sub(r'^\s*(MaxHealth|SoldierCollision|VehicleCollision|OrdnanceCollision|BuildingCollision|'
                   r'TargetableCollision)\s*=.*\n?', "", t, flags=re.I | re.M)
        t = re.sub(r"(\[Properties\][^\n]*\n)", lambda m: m.group(1) + PICKUP_ODF_EXTRA, t, count=1, flags=re.I)
        if t != o:
            _backup(p)
            _write(p, t)
    # regions
    rgn = _find_ci(world["wld_dir"], world["name"] + ".rgn")
    rt = _read(rgn)[0] if os.path.exists(rgn) else "Version(1);\nRegionCount(0);\n\n"
    rt = re.sub(r'Region\("[^"]*",\s*\d+\)\s*\{[^{}]*?Name\("[^"]*_pick"\);\s*\}\s*', "", rt)
    for obj, _, _, p, rad in picks:
        rt = rt.rstrip() + "\n\n" + ('Region("%s_pick", 1)\n{\n\tPosition(%f, %f, %f);\n\tRotation(0.000000, -0.000000, '
                                     '1.000000, -0.000000);\n\tSize(%f, %f, %f);\n\tName("%s_pick");\n}\n'
                                     % (obj, p[0], p[1] + 0.5, p[2], rad, rad, rad, obj))
    rt = re.sub(r"RegionCount\(\s*\d+\s*\)", "RegionCount(%d)" % len(re.findall(r"^Region\(", rt, re.M)), rt, count=1)
    if os.path.exists(rgn):
        _backup(rgn)
    _write(rgn, rt + "\n")
    count = {}
    for _, k, _, _, _ in picks:
        count[k] = count.get(k, 0) + 1
    label = {"hero": "holocron -> hero", "health": "small health", "bighealth": "large health",
             "endurance": "Force power -> endurance", "recharge": "max health -> health recharge"}
    log("   %s %d pickup(s): %s" % (green("✔"), len(picks), ", ".join("%d %s" % (n, label[k]) for k, n in
                                                                   sorted(count.items()))))
    log(grey("     odf -> destructablebuilding, no collision; %s.RGN <name>_pick" % world["name"]))
    return picks


def _pickup_lua(picks):
    rows = "\n".join('    {"%s", "%s", %.0f},' % (o, k, rs) for o, k, rs, _, _ in picks)
    return ('''%s
-- TFU collectables. Kinds: hero (holocron: unlocks the hero for the team), health / bighealth (health pack),
-- endurance (Force power: fast energy + some health regen), recharge (health regen). Third value: respawn seconds.
MSHIFY_PICKUP_FX = {
    health    = {heal = 150},
    bighealth = {heal = 400},
    endurance = {energy = 60, regen = 10, time = 20},
    recharge  = {heal = 100, regen = 30, time = 20},
}
MSHIFY_PICKUPS = {
%s
}

function MSHIFY_SetupPickups()
    for i, e in ipairs(MSHIFY_PICKUPS) do
        local obj, kind, respawn = e[1], e[2], e[3]
        local fx = MSHIFY_PICKUP_FX[kind] or {}
        local st = {taken = false, unit = nil}
        local back = CreateTimer(obj .. "_back")
        local stop = CreateTimer(obj .. "_stop")
        OnTimerElapse(function(timer)
            StopTimer(back)
            RespawnObject(obj)
            st.taken = false
        end, back)
        OnTimerElapse(function(timer)
            StopTimer(stop)
            local u = st.unit
            st.unit = nil
            if u and IsObjectAlive(u) then
                if fx.energy then SetProperty(u, "EnergyRestore", 9.0) end
                if fx.regen then SetProperty(u, "AddHealth", 0) end
            end
        end, stop)
        ActivateRegion(obj .. "_pick")
        OnEnterRegion(function(region, character)
            if st.taken then return end
            local u = GetCharacterUnit(character)
            if not u then return end
            st.taken = true
            KillObject(obj)
            if kind == "hero" then
                UnlockHeroForTeam(GetCharacterTeam(character))
            end
            if fx.heal then SetProperty(u, "CurHealth", GetObjectHealth(u) + fx.heal) end
            if fx.energy then SetProperty(u, "EnergyRestore", fx.energy) end
            if fx.regen then SetProperty(u, "AddHealth", fx.regen) end
            if fx.time then
                st.unit = u
                SetTimerValue(stop, fx.time)
                StartTimer(stop)
            end
            if respawn > 0 then
                SetTimerValue(back, respawn)
                StartTimer(back)
            end
        end, obj .. "_pick")
    end
end
%s
''' % (PICK_MARK[0], rows, PICK_MARK[1]))


def _inject_lua_block(world, mark, block, call, log, what):
    data = _data_root(world["root"])
    sc_dir = os.path.join(data, "Common", "scripts", world["name"]) if data else None
    if not sc_dir or not os.path.isdir(sc_dir):
        log("   %s no Common\\scripts\\%s - add this to your mission script and call %s() in ScriptPostLoad:"
            % (yellow("!"), world["name"], call))
        log(grey(block))
        return
    changed = []
    for fn in sorted(os.listdir(sc_dir)):
        if not fn.lower().endswith(".lua"):
            continue
        p = os.path.join(sc_dir, fn)
        t, enc = _read(p)
        if not re.search(r"function\s+ScriptPostLoad\s*\(", t):
            continue
        o = t
        t = re.sub(r"%s.*?%s\s*" % (re.escape(mark[0]), re.escape(mark[1])), "", t, flags=re.S)
        t = re.sub(r"\n[ \t]*%s\(\)[^\n]*" % call, "", t)
        m = re.search(r"^[ \t]*function\s+ScriptPostLoad\s*\(\s*\)[^\n]*\n", t, re.M)
        t = t[:m.start()] + block + "\n" + m.group(0) + "    %s()\n" % call + t[m.end():]
        if t != o:
            _backup(p)
            _write(p, t, enc if enc != "utf-8" else "cp1252")
            changed.append(fn)
    log("   %s mission scripts %s: %s" % (green("✔") if changed else grey("-"), what,
                                         ", ".join(changed) or "nothing to change"))



# ==========================================================================
# Option 8 for worlds made from other games: which game a world came from, and what can come over
# ==========================================================================
GAME_LABELS = {
    "tfuwii": "Force Unleashed (Wii)", "tfu360": "Force Unleashed (Xbox 360)", "tfu2wii": "Force Unleashed II (Wii)",
    "lego_tcs": "LEGO Star Wars: The Complete Saga", "lego_cw": "LEGO Star Wars III: The Clone Wars",
    "rc": "Republic Commando", "rots": "Revenge of the Sith (Xbox)", "blend": "a Blender .blend", "fbx": "an FBX file", "gltf": "a glTF file",
    "glb": "a glTF file", "obj": "an OBJ file", "gto": "Force Unleashed (PC)", "unknown": "another game",
    "tfu2_360": "Force Unleashed II (Xbox 360)", "jk": "Jedi Outcast / Jedi Academy",
    "lswtss": "LEGO Star Wars: The Skywalker Saga", "frostbite": "Battlefront (2015 / 2017)"}
# game ports option 8 asks for: the id the world tools use for each (TFU / TFU II 360 share one reader)
GAME_NORM = {"tfu2_360": "tfu360"}
GAME_FILE_HINT = {
    "tfu360": "the .lp file, the LevelPacks folder or the <level>_x360_data folder",
    "tfu2_360": "the .lp.wad file, the LevelPacks folder or the <level>_x360_data folder",
    "tfu2wii": "the <level>_wii.lvl", "rc": "the .ctm map", "rots": "the res_*.pak / _segNN.pak",
    "lego_tcs": "the .gsc", "lego_cw": "the .gsc", "gto": "the folder of .gto models",
    "jk": "the map's .pk3 / .zip / .rar or .bsp", "lswtss": "the .blend the LSWTSS Level Exporter made"}
GAME_PARTS = {"tfu360": ["terrain", "lights", "dome"], "tfu2wii": ["terrain", "dome"], "rc": ["terrain", "lights"],
              "lego_cw": ["terrain", "lights"], "rots": ["terrain", "lights"], "jk": ["terrain", "lights", "dome"],
              "lswtss": ["terrain", "lights"]}


def _source_files(root):
    return sorted(os.path.join(root, f) for f in os.listdir(root) if f.lower().endswith("_source.json"))


def world_sources(world):
    """Every _source.json of a world (a world can hold several converted levels)."""
    out = []
    for p in _source_files(world["root"]):
        try:
            with open(p, encoding="utf-8") as f:
                out.append(json.load(f))
        except Exception:
            continue
    return out


def world_game_for(world, want):
    """(game id the tools use, source dict or None) for the game port the user picked."""
    norm = GAME_NORM.get(want, want)
    for src in world_sources(world):
        if (src.get("game") or "") == norm:
            return norm, src
    return norm, None


def world_game(world):
    """(game id, source dict or None) of a world MSHIFY made."""
    for p in _source_files(world["root"]):
        try:
            with open(p, encoding="utf-8") as f:
                src = json.load(f)
            return src.get("game") or "unknown", src
        except Exception:
            continue
    pf = _placements_file(world["root"])
    if pf:
        try:
            with open(pf, encoding="utf-8") as f:
                recs = json.load(f)
        except Exception:
            recs = []
        if recs and "chunk" in recs[0]:
            return "tfuwii", None
        if recs and "node" in recs[0]:
            return "unknown", None           # made by option 2 / 9 before MSHIFY wrote _source.json
    return "unknown", None


def cmd_world_game(a):
    world = find_world(a.world)
    if not world:
        print("none|no world|")
        return 2
    want = (getattr(a, "game", "") or "").lower()
    if want:
        game, src = world_game_for(world, want)
        if not src and a.search:
            pf = _placements_file(world["root"])
            stem = os.path.basename(pf)[:-len("_placements.json")] if pf else world["name"]
            found = _find_source_for(stem, [x for x in a.search.split(";") if x])
            if found:
                try:
                    link_world_source(world, found)
                    game, src = world_game_for(world, want)
                except Exception:
                    pass
        have_src = bool(src and _scene_path_exists(src.get("source", "")))
        parts = ["sky", "terrain", "music", "unname", "retex"]
        if have_src:
            parts += [p for p in GAME_PARTS.get(game, []) if p != "terrain"]
            if "lights" in parts:
                parts.append("flare")
        counts = generic_part_counts(world, src) if game != "tfuwii" else {}
        parts += ["%s:%d" % (k, n) for k, n in counts.items() if n]
        print("%s|%s|%s" % (want, GAME_LABELS.get(want, want), ",".join(parts)))
        if not src:
            print("need|%s" % GAME_FILE_HINT.get(want, "the game file it was made from"))
        elif not _scene_path_exists(src.get("source", "")):
            print("moved|%s" % src.get("source"))
        return 0
    game, src = world_game(world)
    if game == "unknown" and not src and a.search:
        pf = _placements_file(world["root"])
        stem = os.path.basename(pf)[:-len("_placements.json")] if pf else world["name"]
        found = _find_source_for(stem, [x for x in a.search.split(";") if x])
        if found:
            try:
                link_world_source(world, found)
                game, src = world_game(world)
            except Exception:
                pass
    have_src = bool(src and _scene_path_exists(src.get("source", "")))
    parts = ["sky", "terrain", "music", "unname", "retex"]
    if have_src:
        parts += [p for p in GAME_PARTS.get(game, []) if p != "terrain"]
        if "lights" in parts:
            parts.append("flare")
    counts = generic_part_counts(world, src) if game != "tfuwii" else {}
    parts += ["%s:%d" % (k, n) for k, n in counts.items() if n]
    if game == "tfuwii":
        parts = []
    print("%s|%s|%s" % (game, GAME_LABELS.get(game, game), ",".join(parts)))
    if src and not _scene_path_exists(src.get("source", "")):
        print("moved|%s" % src.get("source"))
    return 0


def _world_scale_factor(world, stem=None):
    """How much the world was scaled (option 6) since it was converted: current / original positions."""
    pf = os.path.join(world["root"], stem + "_placements.json") if stem else _placements_file(world["root"])
    if not pf or not os.path.exists(pf):
        return 1.0
    with open(pf, encoding="utf-8") as f:
        recs = json.load(f)
    text, _ = _read(world["wld"])
    now = {}
    for mo in _OBJ_RE.finditer(text):
        pm = _POS_RE.search(mo.group(0))
        if pm:
            now[mo.group(1).lower()] = [float(pm.group(2)), float(pm.group(3)), float(pm.group(4))]
    ratios = []
    for r in recs:
        w0, cur = r.get("wld_position"), now.get((r.get("name") or "").lower())
        if not w0 or cur is None:
            continue
        lw, lc = math.sqrt(sum(v * v for v in w0)), math.sqrt(sum(v * v for v in cur))
        if lw > 1.0:
            ratios.append(lc / lw)
    if not ratios:
        return 1.0
    ratios.sort()
    return ratios[len(ratios) // 2]


def _source_lights(game, path):
    """Lights in the source file's own space: dict(name, kind point/spot/sun, pos, dir, color 0-1, range, cone)."""
    out = []
    if game == "tfu360":
        man = json.load(open(path, encoding="utf-8"))
        for p in man.get("placements") or []:
            L = p.get("light")
            if p.get("type") != "Light" or not L:
                continue
            G = p["matrix"]
            pos = (G[3], G[7], G[11])
            d = (-G[2], -G[6], -G[10])                 # Maya lights shine down local -Z
            kind = {"SUN": "sun", "SPOT": "spot"}.get(L.get("kind"), "point")
            col = [max(0.0, c) * max(0.0, L.get("intensity", 1.0)) for c in L["color"][:3]]
            out.append(dict(name=p.get("name") or "Light", kind=kind, pos=pos, dir=d, color=col,
                            range=L.get("outer_radius", 10.0),
                            cone=(math.radians(L.get("cone_inner", 45.0)), math.radians(L.get("cone_outer", 60.0)))))
    elif game == "rc":
        R = _addon_module("rc_ctm", ("rc_ctm.py", "io_import_rc_ctm.py"))
        pkg = R.UPackage(path)
        for i, e in enumerate(pkg.exports):
            if not (e["flags"] & R.RF_HasStack) or e["size"] <= 0:
                continue
            cls = pkg.export_class(i)
            props, _ = pkg.object_props(i)
            if not R.CtmImporter.is_light(cls, props) or R.prop(props, "LightType", 1) == 0:
                continue
            loc = R.prop(props, "Location", (0.0, 0.0, 0.0))
            rot = R.prop(props, "Rotation", (0, 0, 0))
            M = R.actor_matrix(loc, rot, (1.0, 1.0, 1.0), (0.0, 0.0, 0.0), RC_SCALE)
            bright = float(R.prop(props, "LightBrightness", 64.0))
            col = [c * min(2.0, bright / 128.0) for c in R.ue_light_color(R.prop(props, "LightHue", 0),
                                                                           R.prop(props, "LightSaturation", 255))]
            cone = R.prop(props, "LightCone")
            kind = "sun" if ("Sun" in cls or "Directional" in cls) else "spot" if cone is not None else "point"
            ang = math.radians(max(1.0, min(170.0, (cone or 64) / 255.0 * 180.0)))
            out.append(dict(name=e["name"], kind=kind, pos=(M[0][3], M[1][3], M[2][3]),
                            dir=(M[0][0], M[1][0], M[2][0]), color=col,
                            range=float(R.prop(props, "LightRadius", 400.0)) * RC_SCALE / 1.0,
                            cone=(ang * 0.6, ang), in_metres=True))
    elif game == "lswtss":
        glb = os.path.join(os.path.dirname(os.path.abspath(path)), "_mshify_glb",
                           os.path.splitext(os.path.basename(path))[0] + ".glb.info.json")
        with open(glb, encoding="utf-8") as fh:
            out = json.load(fh).get("lights") or []
    elif game == "rots":
        out = _rots_lights(path)
    elif game == "jk":
        out = _jk_lights(path)
    elif game == "lego_cw":
        L = _addon_module("lego_cw_gsc", ("lego_cw_gsc.py", "import_lego_clonewars_gsc.py"))
        led = L.find_lighting_led(path)
        if led:
            for l in L.read_led_lights(led):
                c = l["cone"] if l["cone"] <= math.pi else math.radians(l["cone"])
                out.append(dict(name=l["name"], kind=l["kind"].lower(), pos=tuple(l["pos"]), dir=tuple(l["dir"]),
                                color=[c_ * max(0.2, l.get("diffuse", 1.0)) for c_ in l["color"]],
                                range=l["outer"] or 10.0, cone=(c * 0.7, c)))
    return out


def write_source_lights(path, lights, C, f, log):
    """Lights (source space) -> <world>.LGT as SRC_* lights (replaced on every run); others are kept."""
    old = _read(path)[0] if os.path.exists(path) else ""
    keep = _drop_blocks(old, lambda n, a: n == "GlobalLights" or (
        n == "Light" and re.match(r'\s*"SRC_', a, re.I) is not None))
    gl = [b for b in _blocks(old) if b[2] == "GlobalLights"]
    gtext = old[gl[0][0]:gl[0][1]] if gl else ""
    seqs = [int(x) for x in re.findall(r'Light\("[^"]*"\s*,\s*(\d+)\)', keep)]
    seq = max(seqs + [0]) + 1
    k = math.sqrt(sum(C[r][0] ** 2 for r in range(3))) * f
    suns = sorted([L for L in lights if L["kind"] == "sun"], key=lambda L: -sum(L["color"]))
    lights = [L for L in lights if L["kind"] != "sun"] + suns[:2]       # the world has two global lights
    blocks, counts, sun, sun2 = [], {"point": 0, "spot": 0, "sun": 0}, None, None
    used = set()
    for L in lights:
        pos = [v * f for v in m3_vec(C, list(L["pos"]))]
        d = m3_vec(C, list(L.get("dir") or (0.0, -1.0, 0.0)))
        R = _look_matrix(d)
        rot, p = wld_location(R, pos, 1.0)
        base = "SRC_" + (_BAD_CHARS.sub("_", L["name"]) or "Light")[:40]
        name, n = base, 2
        while name.lower() in used:
            name, n = "%s_%d" % (base, n), n + 1
        used.add(name.lower())
        rng = max(1.0, min(80.0, L.get("range", 10.0) * (f if L.get("in_metres") else k)))
        kind = L["kind"]
        lines = ['Light("%s", %d)' % (name, seq), "{", "\tRotation(%f, %f, %f, %f);" % rot,
                 "\tPosition(%f, %f, %f);" % p]
        if kind == "sun":
            lines += ["\tType(1);", "\tColor(%f, %f, %f);" % _col01(L["color"]), "\tCastShadow();", "\tStatic();",
                      "\tCastSpecular(1);", "\tPS2BlendMode(0);", "\tTileUV(1.000000, 1.000000);",
                      "\tOffsetUV(0.000000, 0.000000);"]
            if sun is None:
                sun = name
            else:
                sun2 = sun2 or name
        elif kind == "spot":
            lines += ["\tType(3);", "\tColor(%f, %f, %f);" % _col01(L["color"]), "\tStatic();",
                      "\tRange(%f);" % rng, "\tCone(%f, %f);" % tuple(L.get("cone") or (0.5, 0.8)),
                      "\tPS2BlendMode(0);", "\tBidirectional(0);"]
        else:
            lines += ["\tType(2);", "\tColor(%f, %f, %f);" % _col01(L["color"]), "\tStatic();",
                      "\tRange(%f);" % rng]
        lines.append("}")
        blocks.append("\n".join(lines))
        counts[kind] = counts.get(kind, 0) + 1
        seq += 1
    if gtext:
        g = re.sub(r'Light1\("[^"]*"\)', 'Light1("%s")' % sun, gtext) if sun else gtext
        g = re.sub(r'Light2\("[^"]*"\)', 'Light2("%s")' % sun2, g) if sun2 else g
    else:
        g = ('GlobalLights()\n{\n\tEditorGlobalDirIconSize(10);\n\tLight1("%s");\n\tLight2("%s");\n'
             '\tTop(90, 90, 90);\n\tBottom(60, 60, 60);\n}' % (sun or "", sun2 or ""))
    text = "\n\n".join(([keep.strip()] if keep.strip() else []) + blocks + [g.strip()]) + "\n"
    if old:
        _backup(path)
    _write(path, text)
    log("   %s %s  %s" % (green("✔"), os.path.basename(path), grey("%d point, %d spot, %d sun light(s) from the game" % (
        counts["point"], counts["spot"], counts["sun"]))))


def build_source_dome(world, game, src, f, log):
    """The game's sky models -> world1\\<world>_dome.msh (centred, no collision) and the .sky's DomeModel."""
    path = src["source"]
    sc = read_tfu360(path, sky=True) if game == "tfu360" else read_jk(path, sky=True) if game == "jk" else \
        read_tfu2_lvl(path, sky=True)
    for n in sc.notes:
        log(grey("   " + n))
    if not sc.nodes:
        log("   %s the level has no sky models" % yellow("!"))
        return None
    C = [[v * f for v in row] for row in src["C"]]
    wdir = world["wld_dir"]
    mat_names = {m: _clean_name(str(m), "material") for m in sc.materials}
    tex = SceneTextures(wdir, [sc.folder], False)
    segs = []
    for name, wm, mesh in sc.nodes:
        lin = m3_mul(m3_mul(C, m4_lin(wm)), m3_inv(C))          # rotation / scale only: domes follow the camera
        segs += scene_segments(mesh, m3_mul(lin, C), (0.0, 0.0, 0.0), sc.uv_flip, False, mat_names)
    if not segs:
        return None
    rad = max((math.sqrt(sum(c * c for c in p)) for sg in segs for p in sg.positions), default=0.0)
    if 0.0 < rad < 300.0:                       # the game draws its skybox tiny around the camera: make it a
        k = 600.0 / rad                         # real dome that the level sits inside
        for sg in segs:
            sg.positions = [tuple(round(c * k, 4) for c in p) for p in sg.positions]
    orig = {v: k for k, v in mat_names.items()}
    mats = {s.material: tex.for_material(sc.materials.get(orig.get(s.material)) or SceneMaterial(s.material))
            for s in segs}
    cls = _clean_name(world["name"] + "_dome", "dome")
    write_msh(os.path.join(wdir, cls + ".msh"), cls, [(cls, "", False, segs)], mats)
    with open(os.path.join(wdir, cls + ".msh.option"), "w") as fh:
        fh.write("-nocollision")
    sky = [x for x in os.listdir(wdir) if x.lower() == world["name"].lower() + ".sky"]
    sp = os.path.join(wdir, sky[0] if sky else world["name"] + ".sky")
    old = _read(sp)[0] if os.path.exists(sp) else ""
    model = '\tDomeModel()\n\t{\n\t\tGeometry("%s");\n\t}\n' % cls
    blocks = {b[2]: b for b in _blocks(old)}
    if "DomeInfo" in blocks:
        s0, e0, _, _ = blocks["DomeInfo"]
        body = old[s0:e0]
        if ('Geometry("%s")' % cls) not in body:
            k = body.rstrip().rfind("}")
            body = body[:k].rstrip() + "\n\n" + model + "}"
        text = old[:s0] + body + old[e0:]
    else:
        sky_info = "" if "SkyInfo" in blocks else ("SkyInfo()\n{\n\tEnable(1);\n\tPC()\n\t{\n\t\tNearSceneRange(180.0, "
                                                  "250.0, 200.0, 270.0);\n\t\tFarSceneRange(2000.0);\n\t}\n}\n\n")
        text = (old.rstrip() + "\n\n" if old.strip() else "") + sky_info + (
            'DomeInfo()\n{\n\tAngle(0.0);\n\tAmbient(255.0, 255.0, 255.0);\n\tSoftness(1);\n\tSoftnessParam(60);\n\n'
            '%s}\n' % model)
    if old:
        _backup(sp)
    _write(sp, text)
    log("   %s %s.msh  %s" % (green("✔"), cls, grey("%d sky model(s) -> %s DomeModel" % (len(sc.nodes),
                                                                                   os.path.basename(sp)))))
    if tex.missing:
        log("   %s sky textures not found: %s" % (yellow("!"), ", ".join(sorted(tex.missing)[:6])))
    return cls



# ---- option 8 for other games: the parts found by name in the world's props -------------------------------
GEN_DESTRUCT = re.compile(r"breakable|destruct|destroyable|explod|barrel|crate|fuel_?tank|canister|_dmg\b", re.I)
GEN_EXPLODE = re.compile(r"explod|barrel|fuel|canister|tank", re.I)
GEN_PICKUP = re.compile(r"health|medkit|medpack|bacta|holocron|ammo|force_?power|powerup", re.I)


def _world_records(world, src=None):
    stem = (src or {}).get("stem")
    pf = os.path.join(world["root"], stem + "_placements.json") if stem else _placements_file(world["root"])
    if not pf or not os.path.exists(pf):
        return []
    with open(pf, encoding="utf-8") as f:
        return json.load(f)


def _gen_name(r):
    return "%s %s" % (r.get("odf") or "", r.get("node") or "")


def _gen_classes(recs, rx, skip=None):
    out = []
    for r in recs:
        c = r.get("odf")
        if c and c not in out and rx.search(_gen_name(r)) and not (skip and skip.search(_gen_name(r))):
            out.append(c)
    return out


def generic_part_counts(world, src=None):
    recs = _world_records(world, src)
    ships = [c for c in dict.fromkeys(r.get("odf") for r in recs if r.get("odf"))
             if not SHIP_SKIP.search(c) and any(re.search(p, c.lower()) for p, _, _, _ in SHIP_MAP)]
    return {"destruct": len(_gen_classes(recs, GEN_DESTRUCT, TURRET_NAME)),
            "turrets": len(_gen_classes(recs, TURRET_NAME, re.compile(r"gunship|ship|wreck|dead", re.I))),
            "ships": len(ships), "pickups": len(_gen_classes(recs, GEN_PICKUP)),
            "doors": len(_gen_classes(recs, GEN_DOOR, GEN_DOOR_SKIP)),
            "glass": len(_tfu360_dmm_models(src, world)) if (src or {}).get("game") == "tfu360" else 0}


def _gen_msh_points(m2):
    pts = []
    for modl in m2.find_all(b"MODL"):
        nm = modl.find(b"NAME")
        n = (nm.string() if nm is not None else "").lower()
        if n.startswith(("collision", "sv_", "p_", "c_")) or "_lod" in n:
            continue
        g = modl.find(b"GEOM")
        for sg in (g.find_all(b"SEGM") if g is not None else []):
            pc = sg.find(b"POSL")
            if pc is not None:
                cnt = M._count(pc)
                v = struct.unpack_from("<%df" % (cnt * 3), pc.data, 4)
                pts += [(v[3 * i], v[3 * i + 1], v[3 * i + 2]) for i in range(cnt)]
    return pts


def _tran(t=(0.0, 0.0, 0.0)):
    return struct.pack("<10f", 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 1.0, t[0], t[1], t[2])

FX_STEAM_NAME = "mshify_sfx_steamvent"
FX_STEAM = """ParticleEmitter("Steam")
{
	MaxParticles(-1.0000,-1.0000);
	StartDelay(0.0000,0.0000);
	BurstDelay(0.1000, 0.1000);
	BurstCount(1.0000,1.0000);
	MaxLodDist(60.0000);
	MinLodDist(15.0000);
	BoundingRadius(3.0);
	SoundName("com_amb_steam_slow")
	Size(1.0000, 1.0000);
	Hue(255.0000, 255.0000);
	Saturation(255.0000, 255.0000);
	Value(255.0000, 255.0000);
	Alpha(255.0000, 255.0000);
	Spawner()
	{
		Spread()
		{
			PositionX(-0.3000,0.3000);
			PositionY(2.0000,3.0000);
			PositionZ(-0.3000,0.3000);
		}
		Offset()
		{
			PositionX(-%(r)s,%(r)s);
			PositionY(0.0000,0.0000);
			PositionZ(-%(r)s,%(r)s);
		}
		PositionScale(0.0000,0.0000);
		VelocityScale(2.5000,3.5000);
		InheritVelocityFactor(0.0000,0.0000);
		Size(0, 1.5000, 2.2000);
		Hue(0, 150.0000, 180.0000);
		Saturation(0, 10.0000, 40.0000);
		Value(0, 160.0000, 255.0000);
		Alpha(0, 0.0000, 0.0000);
		StartRotation(0, 0.0000, 360.0000);
		RotationVelocity(0, -40.0000, 40.0000);
		FadeInTime(0.0000);
	}
	Transformer()
	{
		LifeTime(3.0000);
		Position()
		{
			LifeTime(3.0000)
			Scale(0.3000);
		}
		Size(0)
		{
			LifeTime(3.0000)
			Scale(4.0000);
		}
		Color(0)
		{
			LifeTime(0.3000)
			Move(0.0000,0.0000,0.0000,40.0000);
			Next()
			{
				LifeTime(2.7000)
				Move(0.0000,0.0000,0.0000,-40.0000);
			}
		}
	}
	Geometry()
	{
		BlendMode("NORMAL");
		Type("PARTICLE");
		Texture("com_sfx_smoke3");
	}
}
"""


def _tri_clusters(P, T, gap):
    """Groups of triangles that share vertices or lie within `gap` of each other: [(centroid, normal, radius)]."""
    n = len(T)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    cent = [tuple(sum(P[v][k] for v in t) / 3.0 for k in range(3)) for t in T]
    by_v = {}
    for i, t in enumerate(T):
        for v in t:
            key = tuple(round(c / max(gap, 1e-3)) for c in P[v])
            by_v.setdefault(key, []).append(i)
    for idx in by_v.values():
        for j in idx[1:]:
            a, b = find(idx[0]), find(j)
            if a != b:
                parent[b] = a
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    out = []
    for g in groups.values():
        area, c, nrm = 0.0, [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
        for i in g:
            a, b, d = (P[v] for v in T[i])
            cr = _cross(_sub(b, a), _sub(d, a))
            ar = math.sqrt(sum(x * x for x in cr)) / 2.0
            area += ar
            for k in range(3):
                c[k] += cent[i][k] * ar
                nrm[k] += cr[k]
        if area <= 0:
            continue
        c = [x / area for x in c]
        L = math.sqrt(sum(x * x for x in nrm)) or 1.0
        rad = max(math.sqrt(sum((cent[i][k] - c[k]) ** 2 for k in range(3))) for i in g) + 0.3
        out.append((tuple(c), tuple(x / L for x in nrm), rad))
    return out


def _quat_from_up(nrm):
    """Rotation (x, y, z, w) that turns +y onto the unit vector nrm."""
    x, y, z = nrm
    if y < -0.9999:
        return (1.0, 0.0, 0.0, 0.0)
    # axis = up x n, angle = acos(up . n)
    q = (z, 0.0, -x, 1.0 + y)
    L = math.sqrt(sum(v * v for v in q))
    return tuple(v / L for v in q)


def attach_fx_to_texture(world, textures, fx_name, fx_text, log, gap=1.0, max_per_model=24, up_mode="world"):
    """Every surface (group of triangles) whose material uses one of `textures` gets an effect: a hidden
    hp_mshify_fx_N in its .msh at the surface's middle, pointing out of it, and AttachEffect / AttachToHardPoint
    in the .odf. The .fx goes into <world>\\effects. Re-running replaces the earlier hardpoints."""
    root = world["root"]
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    want = {stem(t).lower() for t in textures if t}
    fx_dir = os.path.join(root, "effects")
    os.makedirs(fx_dir, exist_ok=True)
    made = []
    # steam rises: point each hardpoint at the world's up, seen from the model (its first placement)
    rot = {}
    try:
        wtext = _read(world["wld"])[0]
        for m in re.finditer(r'Object\("[^"]*",\s*"([^"]+)"[^)]*\)\s*\{\s*ChildRotation\(([^)]*)\)', wtext):
            cls_ = m.group(1).lower()
            if cls_ not in rot:
                a_, b_, c_, d_ = (float(x) for x in m.group(2).split(","))
                rot[cls_] = (-d_, a_, -b_, c_)          # x, y, z, w (file stores y, -z, w, -x)
    except Exception:
        pass

    def world_up(cls_):
        q = rot.get(cls_.lower())
        if not q:
            return None
        x, y, z, w = q
        return _q_rot((-x, -y, -z, w), (0.0, 1.0, 0.0))
    for f in sorted(os.listdir(msh_dir)):
        if not f.lower().endswith(".msh"):
            continue
        cls = f[:-4]
        odf = _find_ci(odf_dir, cls + ".odf")
        if not os.path.exists(odf):
            continue
        p = os.path.join(msh_dir, f)
        try:
            rt = M.parse_bytes(open(p, "rb").read())
            m2 = M.msh2(rt)
        except Exception:
            continue
        if m2 is None or m2.find(b"MATL") is None:
            continue
        mats = []
        for md in m2.find(b"MATL").children:
            t0 = md.find(b"TX0D")
            mats.append(stem(t0.string()).lower() if t0 is not None else "")
        hit_mats = {i for i, t in enumerate(mats) if t in want}
        if not hit_mats:
            continue
        # drop hardpoints from an earlier run
        m2.children = [c for c in m2.children if not (c.tag == b"MODL" and c.find(b"NAME") is not None
                                                        and c.find(b"NAME").string().startswith("hp_mshify_fx_"))]
        spots = []
        for modl in m2.find_all(b"MODL"):
            nm = modl.find(b"NAME")
            name = nm.string() if nm is not None else ""
            low = name.lower()
            fl = modl.find(b"FLGS")
            g = modl.find(b"GEOM")
            if g is None or (fl is not None and struct.unpack("<I", fl.data[:4])[0] & 1) or \
                    low.startswith(("collision", "sv_", "p_", "c_")) or re.search(r"_lod\d", low):
                continue
            for sg in g.find_all(b"SEGM"):
                mi = sg.find(b"MATI")
                if mi is None or struct.unpack("<I", mi.data[:4])[0] not in hit_mats:
                    continue
                pc = sg.find(b"POSL")
                n = M._count(pc)
                v = struct.unpack_from("<%df" % (n * 3), pc.data, 4)
                P = [v[3 * i:3 * i + 3] for i in range(n)]
                for c, nrm, rad in _tri_clusters(P, seg_tris(sg), gap):
                    spots.append((name, c, nrm, rad))
        if not spots:
            continue
        spots = spots[:max_per_model]
        idx = max(i for i, c in enumerate(m2.children) if c.tag == b"MODL") + 1
        mndx = max([struct.unpack("<I", c.find(b"MNDX").data[:4])[0] for c in m2.find_all(b"MODL")
                    if c.find(b"MNDX") is not None] or [0])
        hps = []
        for k, (parent, c, nrm, rad) in enumerate(spots, 1):
            hp = "hp_mshify_fx_%d" % k
            up = world_up(cls) if up_mode == "world" else None
            q = _quat_from_up(up or nrm)
            mndx += 1                             # every model needs its own index - duplicates hide the model
            ch = [M.Chunk(b"MTYP", struct.pack("<I", 0)), M.Chunk(b"MNDX", struct.pack("<I", mndx)),
                  M.Chunk(b"NAME", M.pad4(hp.encode() + b"\0")),
                  M.Chunk(b"PRNT", M.pad4(parent.encode() + b"\0")),
                  M.Chunk(b"FLGS", struct.pack("<I", 1)),
                  M.Chunk(b"TRAN", struct.pack("<10f", 1, 1, 1, q[0], q[1], q[2], q[3], c[0], c[1], c[2]))]
            m2.children.insert(idx, M.Chunk(b"MODL", None, ch))
            idx += 1
            hps.append(hp)
        _backup(p)
        M.save(rt, p)
        text, enc = _read(odf)
        text = re.sub(r'(?m)^[ \t]*(AttachEffect|AttachToHardPoint)[ \t]*=[^\r\n]*(mshify|// mshify fx)[^\r\n]*\r?\n?',
                      "", text)                      # an earlier run (hp_mshify_fx_N / mshify_sfx_...)
        text = re.sub(r'(?m)^[ \t]*// mshify fx[^\r\n]*\r?\n?', "", text)
        lines = "// mshify fx\n" + "".join('AttachEffect      = "%s"\nAttachToHardPoint = "%s"\n' % (fx_name, h)
                                           for h in hps)
        if re.search(r"(?mi)^\[Properties\]", text):
            text = text.rstrip() + "\n" + lines
        else:
            text = text.rstrip() + "\n\n[Properties]\n" + lines
        _backup(odf)
        _write(odf, text, enc if enc != "utf-8" else "cp1252")
        made.append("%s (%d)" % (cls, len(hps)))
    if made:
        rad = 1.0
        with open(os.path.join(fx_dir, fx_name + ".fx"), "w", newline="\r\n") as fh:
            fh.write(fx_text % {"r": "%.4f" % rad})
        log("   %s %s on the surfaces textured %s: %s" % (green("✔"), fx_name, ", ".join(sorted(want)), ", ".join(made)))
        log(grey("     effect written to %s" % os.path.join(fx_dir, fx_name + ".fx")))
    else:
        log(grey("   - no material uses %s" % ", ".join(sorted(want))))
    return made


def cmd_fx_attach(a):
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    log = Log()
    tex = [t.strip() for t in a.textures.split(",") if t.strip()]
    if a.fx.lower() in ("steam", "steamvent", ""):
        name, text = FX_STEAM_NAME, FX_STEAM
    else:
        name = a.fx
        src = a.fx if os.path.isfile(a.fx) else None
        if not src:
            print(red("   --fx is 'steam' or a .fx file"))
            return 1
        name = os.path.splitext(os.path.basename(src))[0]
        with open(src, encoding="latin-1") as fh:
            text = fh.read().replace("%", "%%")
    attach_fx_to_texture(world, tex, name, text, log)
    return 0


def _null_modl(name, parent, t, hidden=False):
    ch = [M.Chunk(b"MTYP", struct.pack("<I", 0)), M.Chunk(b"MNDX", struct.pack("<I", 0)),
          M.Chunk(b"NAME", M.pad4(name.encode() + b"\0"))]
    if parent:
        ch.append(M.Chunk(b"PRNT", M.pad4(parent.encode() + b"\0")))
    if hidden:
        ch.append(M.Chunk(b"FLGS", struct.pack("<I", 1)))
    ch.append(M.Chunk(b"TRAN", _tran(t)))
    return M.Chunk(b"MODL", None, ch)


def make_generic_turrets(world, recs, log, dest="world"):
    """Props named turret / cannon / gun -> armedbuilding: the whole model turns on an aimer at its base and
    fires the stock turret weapons. The model is turned so its longest side (the barrel) faces +Z."""
    root = world["root"]
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    made, needs, turned = [], set(), {}
    for cls in _gen_classes(recs, TURRET_NAME, re.compile(r"gunship|ship|wreck|dead", re.I)):
        mp = _find_ci(msh_dir, cls + ".msh")
        if not os.path.exists(mp):
            continue
        odf = _find_ci(odf_dir, cls + ".odf")
        if os.path.exists(odf) and re.search(r"armedbuilding", _read(odf)[0], re.I):
            continue                                        # done before
        try:
            root_ch = M.load(mp)
        except Exception:
            continue
        m2 = M.msh2(root_ch)
        pts = _gen_msh_points(m2)
        if not pts:
            continue
        cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        cz = (min(p[2] for p in pts) + max(p[2] for p in pts)) / 2
        y0 = min(p[1] for p in pts)
        tip = max(pts, key=lambda p: (p[0] - cx) ** 2 + (p[2] - cz) ** 2)
        ang = math.atan2(tip[0] - cx, tip[2] - cz)
        c_, s_ = math.cos(-ang), math.sin(-ang)
        for modl in m2.find_all(b"MODL"):                   # turn the geometry: barrel along +Z
            g = modl.find(b"GEOM")
            for sg in (g.find_all(b"SEGM") if g is not None else []):
                for tag in (b"POSL", b"NRML"):
                    ck = sg.find(tag)
                    if ck is None:
                        continue
                    cnt = M._count(ck)
                    v = list(struct.unpack_from("<%df" % (cnt * 3), ck.data, 4))
                    for i in range(cnt):
                        x, z = v[3 * i], v[3 * i + 2]
                        if tag == b"POSL":
                            x, z = x - cx, z - cz
                        v[3 * i], v[3 * i + 2] = c_ * x + s_ * z, -s_ * x + c_ * z
                        if tag == b"POSL":
                            v[3 * i] += cx
                            v[3 * i + 2] += cz
                    ck.data = ck.data[:4] + struct.pack("<%df" % (cnt * 3), *v)
        reach = math.sqrt((tip[0] - cx) ** 2 + (tip[2] - cz) ** 2)
        hgt = max(p[1] for p in pts) - y0
        piv = (cx, y0, cz)
        modls = m2.find_all(b"MODL")
        main = None
        for modl in modls:
            nm = modl.find(b"NAME")
            if nm is not None and nm.string().lower() == cls.lower():
                main = modl
        main = main or modls[0]
        pr = main.find(b"PRNT")
        if pr is None:
            pr = M.Chunk(b"PRNT", b"")
            main.children.insert(3, pr)
        pr.data = M.pad4(b"aimer_x\0")
        tr = main.find(b"TRAN")
        if tr is not None:
            tr.data = _tran((-piv[0], -piv[1] - hgt * 0.5, -piv[2]))
        nulls = [_null_modl("aimer_y", "", piv), _null_modl("aimer_x", "aimer_y", (0.0, hgt * 0.5, 0.0)),
                 _null_modl("hp_fire", "aimer_x", (0.0, 0.0, max(1.0, reach)), True),
                 _null_modl("hp_smoke_1", "", (piv[0], piv[1] + hgt, piv[2]), True)]
        i0 = m2.children.index(modls[0])
        m2.children[i0:i0] = nulls
        for n, modl in enumerate(m2.find_all(b"MODL")):
            mn = modl.find(b"MNDX")
            if mn is not None:
                mn.data = struct.pack("<I", n)
        bdir = backup_dir(root, "_mshify_turret_backup")
        for src in (mp, odf):
            dst = os.path.join(bdir, os.path.basename(os.path.dirname(src)), os.path.basename(src))
            if os.path.exists(src) and not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                import shutil as _sh
                _sh.copy2(src, dst)
        M.save(root_ch, mp)
        dname = cls + "_destroyed"
        write_msh(os.path.join(msh_dir, dname + ".msh"), dname, [(dname, "", False, _stub_segments())],
                  {})
        if not os.path.exists(os.path.join(msh_dir, "white.tga")):
            write_tga(os.path.join(msh_dir, "white.tga"), 4, 4, b"\xff" * 64, False)
        kind = "cannon" if re.search(r"cannon|rocket|missile|artillery", cls, re.I) else "laser_auto"
        weap, stock, exp = TURRET_WEAPONS[kind]
        needs.add(stock)
        lines = ['[GameObjectClass]', 'ClassLabel      = "armedbuilding"', 'GeometryName    = "%s.msh"' % cls, '',
                 '[Properties]', 'BUILDINGSECTION = "BODY"', 'RespawnTime     = "999999.9"',
                 'Label           = "%s"' % cls.replace("_", " "), 'MapTexture      = "turret_icon"',
                 'MapScale        = "1.2"', 'HealthTexture   = "HUD_enclosedturret_icon"', 'GeometryName    = "%s"' % cls,
                 'DestroyedGeometryName = "%s"' % dname, 'ExplosionName   = "%s"' % exp, 'MaxHealth       = "800"',
                 'FoleyFXGroup    = "metal_foley"', '', 'BUILDINGSECTION = "TURRET1"', 'TurretNodeName  = "aimer_y"',
                 'YawLimits       = "-180.0 180.0"', 'PitchLimits     = "-30.0 35.0"', 'MaxTurnSpeed    = "2.85"',
                 'MaxPitchSpeed   = "1.5"', 'Pilottype       = "self"', '', 'TURRETSECTION   = "TURRET1"',
                 'ForceMode       = 1', 'WeaponName      = "%s"' % weap, 'WeaponAmmo      = "0"',
                 'AimerNodeName   = "aimer_x"', 'AimerPitchLimits = "-30.0 35.0"', 'AimerYawLimits  = "0.0 0.0"',
                 'FirePointName   = "hp_fire"', 'TurretYawSound  = "turret_whir_yaw_lp"',
                 'TurretPitchSound = "turret_whir_pitch_lp"', '', 'DamageStartPercent = 30.0',
                 'DamageStopPercent = 0.0', 'DamageEffect = "com_sfx_smokeplume"', 'DamageAttachPoint = "hp_smoke_1"']
        with open(os.path.join(odf_dir, os.path.basename(odf) if os.path.exists(odf) else cls + ".odf"), "w",
                  encoding="utf-8", newline="\r\n") as f:
            f.write("\n".join(lines) + "\n")
        ca, sa = math.cos(ang), math.sin(ang)
        turned[cls] = [[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]]
        made.append((cls, kind))
    if turned:
        text, enc = _read(world["wld"])
        for cls, R in turned.items():
            text = _turn_placements(text, cls, R)
        _backup(world["wld"])
        _write(world["wld"], text, enc if enc != "utf-8" else "cp1252")
    if made:
        log("   %s %d turret(s) -> armedbuilding: %s" % (green("✔"), len(made), ", ".join(
            "%s (%s)" % (c, k.replace("_", " ")) for c, k in made[:8])))
    else:
        log(grey("   - no turrets / cannons to change (or done before)"))
    return [c for c, _ in made], needs, "world"

GEN_DOOR = re.compile(r"door|hatch|gate|shutter", re.I)
GEN_DOOR_SKIP = re.compile(r"doorway|junction|holefix|doorwall|cover|frame|glass|_dmm|destroyed|broken|_lod\d", re.I)
DOOR_OPEN_TIME = 1.0                     # seconds to slide open (when no TFU door animation is found)
DOOR_ANIM_DIRS = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "door_anims")] + \
                 [os.path.join(r, "Animations") for r in TFU_PC_XBOX_ROOTS]
DOOR_ANIM_OPEN = "imperialTroopT_ship_nav_door_open.animations"
DOOR_ANIM_IDLE = "imperialTroopT_ship_nav_door_close_idle.animations"


def _r2d2_duration(d):
    i = d.find(b"mina")
    if i < 0 or i + 0x1c > len(d):
        return None
    t = struct.unpack_from("<f", d, i + 0x18)[0]
    return t if 0.01 < t < 600 else None


def read_tfu_door_curve(path):
    """TFU PC / Xbox .animations (R2D2 'mina'): the slide of a door panel, as (frames at 30 fps, [0..1 per frame]).
    The sliding panels are 16-bit tracks that go from 0 to +-16383 along one axis; their key frame numbers are
    byte lists 0 ... last frame. Every such track is normalised and the panels are averaged."""
    with open(path, "rb") as f:
        d = f.read()
    dur = _r2d2_duration(d)
    if not dur:
        return None
    n = int(round(dur * TFU_ANIM_FPS))
    if n < 2:
        return n, [0.0] * (n + 1)
    lists = []
    for i in range(len(d) - 8):
        if d[i] != 0 or d[i + 1] != 1:
            continue
        seq, j = [0], i + 1
        while j < len(d) and d[j] > seq[-1] and d[j] <= n:
            seq.append(d[j])
            j += 1
            if seq[-1] == n:
                break
        if seq[-1] == n and len(seq) >= 8:
            lists.append(seq)
    curves = []
    used = set()
    for seq in lists:
        L = len(seq)
        for o in range(0, len(d) - 6 * L, 2):
            if o in used:
                continue
            v = struct.unpack_from("<%dh" % (3 * L), d, o)
            if v[0] or v[1] or v[2]:
                continue
            last = v[-3:]
            ax = max(range(3), key=lambda k: abs(last[k]))
            if abs(last[ax]) < 16000 or any(last[k] for k in range(3) if k != ax):
                continue
            vals = [v[3 * k + ax] / float(last[ax]) for k in range(L)]
            if max(vals) > 1.3 or min(vals) < -0.3 or any(v[3 * k + q] for k in range(L) for q in range(3) if q != ax):
                continue
            used.add(o)
            curve = []
            for f in range(n + 1):                       # key frames -> every frame
                k = max(q for q in range(L) if seq[q] <= f)
                if k == L - 1:
                    curve.append(vals[-1])
                else:
                    u = (f - seq[k]) / float(seq[k + 1] - seq[k])
                    curve.append(vals[k] + (vals[k + 1] - vals[k]) * u)
            curves.append(curve)
            break
    if not curves:
        return None
    return n, [sum(c[f] for c in curves) / len(curves) for f in range(n + 1)]


_DOOR_CURVE = []


def door_open_curve(log=None):
    """(frames, curve) for opening a door: from the TFU PC / Xbox troop transport door animation if it can be
    found (door_anims folder next to mshify.py, or the TFU PC Animations folder), else a 1 s ease in / out."""
    if _DOOR_CURVE:
        return _DOOR_CURVE[0]
    res = None
    for d in DOOR_ANIM_DIRS:
        p = _find_ci(d, DOOR_ANIM_OPEN) if os.path.isdir(d) else ""
        if p and os.path.exists(p):
            try:
                res = read_tfu_door_curve(p)
            except Exception:
                res = None
            if res:
                if log:
                    log(grey("     door motion from %s (%.1f s)" % (os.path.basename(p), res[0] / TFU_ANIM_FPS)))
                break
    if not res:
        n = max(2, int(round(DOOR_OPEN_TIME * TFU_ANIM_FPS)))
        res = (n, [(f / float(n)) ** 2 * (3 - 2 * f / float(n)) for f in range(n + 1)])
    _DOOR_CURVE.append(res)
    return res


def door_idle_frames():
    for d in DOOR_ANIM_DIRS:
        p = _find_ci(d, DOOR_ANIM_IDLE) if os.path.isdir(d) else ""
        if p and os.path.exists(p):
            try:
                with open(p, "rb") as f:
                    t = _r2d2_duration(f.read())
                if t:
                    return max(1, int(round(t * TFU_ANIM_FPS)))
            except OSError:
                pass
    return 1


def _q_rot(q, v):
    x, y, z, w = q
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx)


def _msh_visible_segments(path):
    """(segments in model space, {material: info}) of the visible geometry of a static .msh - no collision,
    shadow volume or LOD models."""
    root = M.parse_bytes(open(path, "rb").read())
    m2 = M.msh2(root)
    mats, names = {}, []
    ml = m2.find(b"MATL")
    for md in (ml.children if ml is not None else []):
        nm = md.find(b"NAME")
        name = nm.string() if nm is not None else "mat%d" % len(names)
        at = md.find(b"ATRB")
        t0, t1 = md.find(b"TX0D"), md.find(b"TX1D")
        mats[name] = {"flags": at.data[0] if at is not None else 0, "rendertype": at.data[1] if at is not None else 0,
                      "tex0": t0.string() if t0 is not None else "white.tga", "tex1": t1.string() if t1 is not None else ""}
        names.append(name)
    models = {}
    for modl in m2.find_all(b"MODL"):
        nm = modl.find(b"NAME")
        models[nm.string() if nm is not None else ""] = modl

    def frame(modl):
        tr = modl.find(b"TRAN")
        sc, q, t = (1, 1, 1), (0, 0, 0, 1), (0, 0, 0)
        if tr is not None and len(tr.data) >= 40:
            v = struct.unpack("<10f", tr.data[:40])
            sc, q, t = v[0:3], v[3:7], v[7:10]
        pr = modl.find(b"PRNT")
        parent = models.get(pr.string()) if pr is not None else None
        return sc, q, t, parent

    def to_model(modl, p):
        seen = 0
        while modl is not None and seen < 32:
            sc, q, t, parent = frame(modl)
            p = _q_rot(q, (p[0] * sc[0], p[1] * sc[1], p[2] * sc[2]))
            p = (p[0] + t[0], p[1] + t[1], p[2] + t[2])
            modl, seen = parent, seen + 1
        return p

    def to_model_n(modl, n):
        seen = 0
        while modl is not None and seen < 32:
            _sc, q, _t, parent = frame(modl)
            n = _q_rot(q, n)
            modl, seen = parent, seen + 1
        return n
    segs = []
    for name, modl in models.items():
        low = name.lower()
        g = modl.find(b"GEOM")
        fl = modl.find(b"FLGS")
        if g is None or (fl is not None and struct.unpack("<I", fl.data[:4])[0] & 1) or \
                low.startswith(("collision", "sv_", "p_", "c_", "shadowvolume")) or re.search(r"_lod\d", low):
            continue
        for sg in g.find_all(b"SEGM"):
            pc, nc, uc = sg.find(b"POSL"), sg.find(b"NRML"), sg.find(b"UV0L")
            if pc is None:
                continue
            n = M._count(pc)
            P = struct.unpack_from("<%df" % (n * 3), pc.data, 4)
            N = struct.unpack_from("<%df" % (n * 3), nc.data, 4) if nc is not None and M._count(nc) == n else None
            U = struct.unpack_from("<%df" % (n * 2), uc.data, 4) if uc is not None and M._count(uc) == n else None
            mi = sg.find(b"MATI")
            k = struct.unpack("<I", mi.data[:4])[0] if mi is not None else 0
            seg = Segment(names[k] if k < len(names) else "default")
            seg.positions = [to_model(modl, P[3 * i:3 * i + 3]) for i in range(n)]
            seg.normals = [to_model_n(modl, N[3 * i:3 * i + 3]) if N else (0.0, 1.0, 0.0) for i in range(n)]
            seg.uvs = [U[2 * i:2 * i + 2] if U else (0.0, 0.0) for i in range(n)]
            seg.colors = [None] * n
            seg.tris = seg_tris(sg)
            if seg.tris:
                segs.append(seg)
    return segs, mats


def _split_segments(segs, keep):
    """The triangles of `segs` for which keep(centroid) is true, as new segments."""
    out = []
    for sg in segs:
        new = Segment(sg.material)
        remap = {}
        for t in sg.tris:
            c = [sum(sg.positions[i][k] for i in t) / 3.0 for k in range(3)]
            if not keep(c):
                continue
            tt = []
            for i in t:
                if i not in remap:
                    remap[i] = len(new.positions)
                    new.positions.append(sg.positions[i])
                    new.normals.append(sg.normals[i])
                    new.uvs.append(sg.uvs[i])
                    new.colors.append(None)
                tt.append(remap[i])
            new.tris.append(tuple(tt))
        if new.tris:
            out.append(new)
    return out


def _clip_segments(segs, ax, mid):
    """Cut segments along the plane coordinate[ax] = mid: (below, above). Triangles across the cut are split,
    so big faces that span a whole double door end up half on each side."""
    def lerp(a, b, t):
        return tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a)))
    below, above = [], []
    for sg in segs:
        lo_s, hi_s = Segment(sg.material), Segment(sg.material)
        for t in sg.tris:
            vs = [(sg.positions[i], sg.normals[i], sg.uvs[i]) for i in t]
            d = [v[0][ax] - mid for v in vs]
            for side, keep in ((lo_s, lambda x: x <= 0), (hi_s, lambda x: x >= 0)):
                poly = []
                for k in range(3):
                    a, b = vs[k], vs[(k + 1) % 3]
                    da, db = d[k], d[(k + 1) % 3]
                    if keep(da):
                        poly.append(a)
                    if (da < 0 < db) or (db < 0 < da):
                        u = da / (da - db)
                        poly.append((lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)))
                if len(poly) < 3 or all(abs(v[0][ax] - mid) < 1e-6 for v in poly):
                    continue
                ids = [side.vertex(tuple(round(c, 6) for c in v[0]), v[1], v[2], None) for v in poly]
                for k in range(1, len(ids) - 1):
                    if len({ids[0], ids[k], ids[k + 1]}) == 3:
                        side.tris.append((ids[0], ids[k], ids[k + 1]))
        for s_ in (lo_s, hi_s):
            s_.keys = {}
        if lo_s.tris:
            below.append(lo_s)
        if hi_s.tris:
            above.append(hi_s)
    return below, above


def _offset_segments(segs, d):
    for sg in segs:
        sg.positions = [(p[0] - d[0], p[1] - d[1], p[2] - d[2]) for p in sg.positions]
    return segs


def make_generic_doors(world, recs, log):
    """Doors of a level from another game (no animation data): each door .msh is cut in two down the middle and
    the halves slide apart (a single panel slides away from its hinge side). The .odf becomes a SWBF2 door that
    opens when someone comes close; the animations are munged into <world>\\munged."""
    root = world["root"]
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    src_root = backup_dir(root, "_mshify_anim_src")
    munged = os.path.join(root, "munged")
    banks, made = [], []
    frames, curve = door_open_curve(log)
    idle_n = door_idle_frames()
    for cls in _gen_classes(recs, GEN_DOOR, GEN_DOOR_SKIP):
        mp, odf = _find_ci(msh_dir, cls + ".msh"), _find_ci(odf_dir, cls + ".odf")
        if not os.path.exists(mp):
            continue
        txt = _read(odf)[0] if os.path.exists(odf) else ""
        if re.search(r'ClassLabel\s*=\s*"?(armedbuilding|destructablebuilding)', txt, re.I) or (
                re.search(r'ClassLabel\s*=\s*"?door', txt, re.I) and os.path.exists(os.path.join(munged, cls + ".anims"))
                and (os.path.exists(os.path.join(munged, cls + ".zafbin"))
                     or not os.path.exists(os.path.join(src_root, cls, "_mshify_generic_door.txt")))):
            continue                     # a door already (its own animation, or munged before)
        try:
            segs, mats = _msh_visible_segments(mp)
        except Exception as e:
            log("   %s %s: %s" % (yellow("!"), cls, e))
            continue
        pts = [p for sg in segs for p in sg.positions]
        if len(pts) < 3:
            continue
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        ax = 0 if hi[0] - lo[0] >= hi[2] - lo[2] else 2           # the door's width runs along x or z
        width = hi[ax] - lo[ax]
        if width < 0.5 or hi[1] - lo[1] < 0.8:
            continue
        mid = (lo[ax] + hi[ax]) / 2.0
        single = abs(mid) > 0.3 * width                          # a lone panel hinged at its origin
        bones, parts = [], []
        if single:
            sgn = 1.0 if mid > 0 else -1.0
            moves = [("door_panel", segs, sgn * width * 0.95)]
        else:
            left, right = _clip_segments(segs, ax, mid)
            moves = [("door_left", left, -(mid - lo[ax]) * 0.95), ("door_right", right, (hi[ax] - mid) * 0.95)]
        moves = [m for m in moves if m[1]]
        for bname, ss, _d in moves:
            bones.append((bname, "", (0.0, 0.0, 0.0)))
            pn = "%s_%s" % (cls, bname)
            parts.append((pn, bname, False, ss))
            parts.append(("collision_" + pn, bname, True, ss))
        bank_dir = os.path.join(src_root, cls)
        os.makedirs(bank_dir, exist_ok=True)
        for f in os.listdir(bank_dir):
            if f.lower().endswith(".msh"):
                os.remove(os.path.join(bank_dir, f))
        rk = lambda n: [(f, 0.0, 0.0, 0.0, 1.0) for f in range(n + 1)]
        open_keys, idle_keys = {}, {}
        for bname, _ss, d in moves:
            tk = []
            for f in range(frames + 1):
                off = [0.0, 0.0, 0.0]
                off[ax] = d * curve[f]
                tk.append((f, off[0], off[1], off[2]))
            open_keys[bname] = (tk, rk(frames))
            idle_keys[bname] = ([(f, 0.0, 0.0, 0.0) for f in range(idle_n + 1)], rk(idle_n))
        _write_anim_prop(os.path.join(bank_dir, "open.msh"), "open", bones, [], {}, ("open", frames), open_keys)
        _write_anim_prop(os.path.join(bank_dir, "idle.msh"), "idle", bones, [], {}, ("idle", idle_n), idle_keys)
        _write_anim_prop(os.path.join(bank_dir, "basepose.msh"), "basepose", bones, [], {})
        with open(os.path.join(bank_dir, "_mshify_generic_door.txt"), "w") as f:
            f.write("MSHIFY generic sliding door - safe to rebuild\n")
        bdir = backup_dir(root, "_mshify_anim_backup")
        for src in (mp, odf):
            dst = os.path.join(bdir, os.path.basename(os.path.dirname(src)), os.path.basename(src))
            if os.path.exists(src) and not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        radius = max(3.0, 0.75 * width + 2.0)
        _write_anim_prop(mp, cls, bones, parts, mats, extra_nulls=[("hp_doorradius", "", (0.0, 0.0, 0.0))])
        with open(mp + ".option", "w") as f:
            f.write("-vertexlighting")
        with open(odf if os.path.exists(odf) else os.path.join(odf_dir, cls + ".odf"), "w", encoding="utf-8",
                  newline="\r\n") as f:
            f.write('[GameObjectClass]\nClassLabel      = "door"\nGeometryName    = "%s.msh"\n\n[Properties]\n'
                    'GeometryName    = "%s"\nAnimationName   = "%s"\nAnimation       = "open"\n'
                    'AnimationTrigger = "hp_doorradius %.1f"\n' % (cls, cls, cls, radius))
        os.makedirs(munged, exist_ok=True)
        with open(os.path.join(munged, cls + ".anims"), "w", newline="\r\n") as f:
            f.write('ucft\n{\n\tANIM\n\t{\n\t\t"open"\n\t\t"idle"\n\t}\n}\n')
        banks.append(cls)
        made.append("%s (%s)" % (cls, "1 panel" if single else "2 halves"))
    if made:
        log("   %s %d door(s) -> SWBF2 door, slides open: %s" % (green("✔"), len(made), ", ".join(made[:8]) +
                                                                  (" ..." if len(made) > 8 else "")))
        _munge_banks(root, banks, src_root, munged, log)
    else:
        log(grey("   - no doors to change (or done before)"))
    return made


def _tfu360_dmm_models(src, world=None):
    """Model stems of a TFU 360 level that are DMM (Digital Molecular Matter) objects - breakable glass etc.
    Their vertices are stored for the DMM simulation, not as a plain mesh, so they come out as a heap of shards."""
    cands = []
    s = (src or {}).get("source") or ""
    if s:
        cands.append(s if s.lower().endswith(".json") else os.path.join(s, "manifest.json"))
    if world:
        cands += sorted(glob.glob(os.path.join(world["root"], "_tfu360_data", "*", "manifest.json")))
    mp = next((c for c in cands if os.path.isfile(c)), None)
    if not mp:
        return set()
    with open(mp, encoding="utf-8") as f:
        man = json.load(f)
    return {stem_name(k).lower() for k, v in (man.get("models") or {}).items()
            if any("TETSHADER" in (x or "").upper() for x in v.get("slots") or [])}


def hide_dmm_glass(world, src, log):
    root = world["root"]
    msh_dir = os.path.join(root, "msh")
    dmm = _tfu360_dmm_models(src, world)
    done = []
    for f in sorted(os.listdir(msh_dir)) if dmm else []:
        stem, ext = os.path.splitext(f)
        if ext.lower() != ".msh" or re.sub(r"_s[\dx]+$|_sm[\dx]+$", "", stem).lower() not in dmm:
            continue
        mp = os.path.join(msh_dir, f)
        bdir = backup_dir(msh_dir, "_mshify_dmm_backup")
        if os.path.getsize(mp) < 4096 and os.path.exists(os.path.join(bdir, f)):
            continue                                              # emptied before
        os.makedirs(bdir, exist_ok=True)
        if not os.path.exists(os.path.join(bdir, f)):
            shutil.copy2(mp, os.path.join(bdir, f))
        write_msh(mp, stem, [(stem, "", False, _stub_segments())], {})
        done.append(stem)
    if done:
        if not os.path.exists(os.path.join(msh_dir, "white.tga")):
            write_tga(os.path.join(msh_dir, "white.tga"), 4, 4, b"\xff" * 64, False)
        log("   %s %d DMM glass model(s) emptied (they were a heap of shards): %s" % (
            green("✔"), len(done), ", ".join(done[:8]) + (" ..." if len(done) > 8 else "")))
        log(grey("     originals kept in %s" % backup_dir(msh_dir, "_mshify_dmm_backup")))
    else:
        log(grey("   - no DMM glass models to empty"))
    return done


def make_generic_destructibles(world, recs, log):
    root = world["root"]
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    made = []
    for cls in _gen_classes(recs, GEN_DESTRUCT, TURRET_NAME):
        mp, odf = _find_ci(msh_dir, cls + ".msh"), _find_ci(odf_dir, cls + ".odf")
        if not os.path.exists(mp):
            continue
        if os.path.exists(odf) and re.search(r'ClassLabel\s*=\s*"?(destructablebuilding|armedbuilding|animatedprop|'
                                             r'door|animatedbuilding)', _read(odf)[0], re.I):
            continue
        try:
            size = max(_msh_size(mp) or [1.0])
        except Exception:
            size = 1.0
        if size > 8.0:                                     # buildings / walls stay solid
            continue
        dname = cls + "_destroyed"
        write_msh(os.path.join(msh_dir, dname + ".msh"), dname, [(dname, "", False, _stub_segments())],
                  {})
        if not os.path.exists(os.path.join(msh_dir, "white.tga")):
            write_tga(os.path.join(msh_dir, "white.tga"), 4, 4, b"\xff" * 64, False)
        lines = ['[GameObjectClass]', 'ClassLabel      = "destructablebuilding"', 'GeometryName    = "%s.msh"' % cls,
                 '', '[Properties]', 'GeometryName    = "%s"' % cls, 'DestroyedGeometryName = "%s"' % dname,
                 'MaxHealth       = "%.0f"' % max(150.0, min(3000.0, 250.0 * size))]
        boom = bool(GEN_EXPLODE.search(cls))
        if boom:
            exp = cls + "_exp"
            lines.append('ExplosionName   = "%s"' % exp)
            with open(os.path.join(odf_dir, exp + ".odf"), "w", encoding="utf-8", newline="\r\n") as f:
                f.write('[ExplosionClass]\nClassLabel      = "explosion"\n\n[Properties]\nLifeSpan        = "0.2"\n'
                        'Damage          = "60.0"\nDamageRadius    = "6.0"\nShake           = "1.0"\n'
                        'ShakeLength     = "0.5"\nShakeRadius     = "15.0"\nPush            = "8.0"\n'
                        'PushRadius      = "5.0"\nEffect          = "com_sfx_explosion_xl"\n')
        else:
            lines.append('ExplosionName   = "com_weap_inf_remotedroid_exp"')
        if os.path.exists(odf):
            _backup(odf)
        with open(odf if os.path.exists(odf) else os.path.join(odf_dir, cls + ".odf"), "w", encoding="utf-8",
                  newline="\r\n") as f:
            f.write("\n".join(lines) + "\n")
        made.append((cls, boom))
    if made:
        log("   %s %d destructible prop(s) -> destructablebuilding: %s" % (green("✔"), len(made), ", ".join(
            "%s%s" % (c, " (explodes)" if b else "") for c, b in made[:10]) + (" ..." if len(made) > 10 else "")))
    else:
        log(grey("   - no breakable props (crates, barrels, ...) to change"))


def pick_folder_music(audio, label):
    """Music from any folder of .wav: names with win / lose -> stings, calm names start, battle names loop."""
    files = _music_files(audio)
    keys = list(files)
    win = [k for k in keys if re.search(r"win|victory", k, re.I)][:1]
    lose = [k for k in keys if re.search(r"lose|defeat|fail", k, re.I)][:1]
    rest = [k for k in keys if k not in win + lose]
    calm = [k for k in rest if re.search(r"amb|explore|calm|menu|intro|quiet", k, re.I)]
    battle = [k for k in rest if k not in calm]
    start = (calm or rest)[:3]
    middle = (battle or rest)[:4]
    end = (battle[4:7] or battle[-2:] or rest[-2:])
    return dict(start=start, middle=middle, end=end, victory=win, defeat=lose), files


def _rc_fog(path):
    """Republic Commando ZoneInfo / LevelInfo distance fog -> (start, end metres, colour 0-1) or None."""
    R = _addon_module("rc_ctm", ("rc_ctm.py", "io_import_rc_ctm.py"))
    pkg = R.UPackage(path)
    for i, e in enumerate(pkg.exports):
        cls = pkg.export_class(i)
        if "zoneinfo" not in cls.lower() and "levelinfo" not in cls.lower():
            continue
        props, _ = pkg.object_props(i)
        if not R.prop(props, "bDistanceFog", False):
            continue
        st, en = R.prop(props, "DistanceFogStart", None), R.prop(props, "DistanceFogEnd", None)
        col = R.prop(props, "DistanceFogColor", None)
        try:
            c = tuple(R.struct_field(col, k, 128) / 255.0 for k in ("R", "G", "B")) if col is not None else None
        except Exception:
            c = None
        if isinstance(st, float) and isinstance(en, float):
            return st * RC_SCALE, en * RC_SCALE, c
    return None


def _world_extent(world):
    text, _ = _read(world["wld"])
    pts = [(float(m.group(2)), float(m.group(4))) for m in _POS_RE.finditer(text)]
    if not pts:
        return 200.0
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    return max(50.0, 0.5 * math.hypot(max(xs) - min(xs), max(zs) - min(zs)))



# ---- music for worlds from other games: the game's own music folder, picked for the level ----------------
TFU_PC_AREAS = [("empirical", "Empirical"), ("kashyyyk", "Kashyyyk"), ("cloudcity", "CloudCity"),
                ("deathstar", "DeathStar"), ("felucia", "Felucia"), ("raxus", "Raxus"), ("tie", "TieConstr"),
                ("sarlac", "Sarlaac"), ("coruscant", "Cor"), ("junkyard", "Raxus")]


def _up_find(path, names, depth=6):
    """The first ancestor folder of path that has one of the sub folders `names` (case-insensitive)."""
    d = os.path.dirname(os.path.abspath(path))
    for _ in range(depth):
        for nm in names:
            hit = [x for x in (os.listdir(d) if os.path.isdir(d) else []) if x.lower() == nm.lower()]
            if hit:
                return os.path.join(d, hit[0])
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return None


def game_music_folder(game, src):
    p = (src or {}).get("source") or ""
    if not p:
        return None
    if game == "rc":
        return _up_find(p, ["Music"])
    if game == "lego_tcs":
        a = _up_find(p, ["Audio"])
        return os.path.join(a, "_MUSIC") if a and os.path.isdir(os.path.join(a, "_MUSIC")) else a
    if game == "lego_cw":
        a = _up_find(p, ["AUDIO"])
        m = os.path.join(a, "TRACKS", "MUSIC") if a else None
        return m if m and os.path.isdir(m) else a
    if game == "tfu360":
        s = _up_find(p, ["Sounds"], 8)
        if s:
            return s
        for c in [os.path.join(r, "Sounds") for r in TFU_PC_XBOX_ROOTS]:
            if os.path.isdir(c):
                return c
    return None


def _music_files(folder):
    out = {}
    for r, _, fs in os.walk(folder):
        for f in sorted(fs):
            if f.lower().endswith((".wav", ".ogg")) and not f.lower().endswith(".bnk.wav"):
                out.setdefault(os.path.splitext(f)[0], os.path.relpath(os.path.join(r, f), folder))
    return out


def pick_game_music(game, folder, src, stem):
    """{'start','middle','end','victory','defeat'} of track stems from the game's music for this level."""
    files = _music_files(folder)
    keys = sorted(files)
    low = lambda k: k.lower()
    src_path = ((src or {}).get("source") or "").replace("\\", "/").lower()
    st = (stem or "").lower()
    start, middle, end, win, lose = [], [], [], [], []
    if game == "rc":
        pre = "musgeo_" if st.startswith("geo") else "musras" if st.startswith("ras") else \
            "musyyy" if st.startswith("yyy") else None
        if pre:
            mine = [k for k in keys if low(k).startswith(pre)]
            start = [k for k in mine if re.search(r"suspense|cadence|briefing_lp", low(k))][:3]
            middle = [k for k in mine if "battle" in low(k) and low(k).endswith("_lp") and "victory" not in low(k)][:4]
            end = [k for k in mine if "battle" in low(k) and k not in middle and "victory" not in low(k)][:3]
            win = [k for k in mine if "victory" in low(k)][:1]
        else:                                   # multiplayer maps: the general Jedi battle themes
            middle = [k for k in keys if low(k).startswith("musgen_jwbattle")][:6]
            start = [k for k in keys if low(k).startswith(("anticipation", "cog-base-idle"))][:3]
            end = [k for k in keys if low(k).startswith("musgen_jwbattle")][6:9]
            win = [k for k in keys if "victory" in low(k)][:1]
        lose = [k for k in keys if "deathstinger" in low(k)][:1]
    elif game == "lego_tcs":
        m = re.search(r"episode_(i{1,3}|iv|v|vi)\b", src_path)
        ep = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6}.get(m.group(1) if m else "", 0)
        mine = [k for k in keys if low(k).startswith("ep%d_" % ep)] if ep else keys
        start = [k for k in mine if re.search(r"quiet|ambience", low(k))][:3]
        middle = [k for k in mine if "action" in low(k)][:4]
        end = middle[-2:]
        win = [k for k in keys if low(k) == "statusscreen"][:1]
    elif game == "lego_cw":
        lv = ""
        m = re.search(r"/levels/([^/]+)/", src_path)
        if m:
            lv = m.group(1)
        mine = [k for k in keys if lv and low(k).startswith(lv[:10])] or \
            [k for k in keys if re.search(r"_act|_qui", low(k))]
        start = [k for k in mine if re.search(r"_qui|_amb", low(k))][:3]
        middle = [k for k in mine if "_act" in low(k)][:4]
        end = middle[-2:]
        win = [k for k in keys if low(k) == "pvp_republicwin"][:1]
        lose = [k for k in keys if low(k) == "pvp_separatistwin"][:1]
    elif game == "tfu360":
        area = next((a for k, a in TFU_PC_AREAS if k in st), None)
        mine = [k for k in keys if area and area.lower() in low(k) and low(k).startswith("bgd_")]
        start, middle = mine[:3], mine[:4]
        end = mine[-2:]
    if not (start or middle):
        return pick_folder_music(folder, stem)
    if not middle:
        middle = start[:]
    if not start:
        start = middle[:2]
    return dict(start=start, middle=middle, end=end or middle[-2:], victory=win, defeat=lose), files


def cmd_world_extra(a):
    """Option 8 for a world made from another game (option 2 / 9): terrain, lights, sky dome."""
    log = Log()
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    want = (getattr(a, "game", "") or "").lower()
    if want:
        game, src = world_game_for(world, want)
    else:
        game, src = world_game(world)
    if a.source:
        src = dict(src or {}, source=a.source)
    parts = set((a.parts or "terrain").lower().replace(" ", "").split(","))
    log(bold(cyan(" ▶ %s  ←  %s" % (world["name"], GAME_LABELS.get(want or game, want or game)))))
    repair_layers(world, log)
    do_merge, do_unname, do_retex = "merge" in parts, "unname" in parts, "retex" in parts
    parts -= {"merge", "unname", "retex"}
    if do_retex:
        tdirs = [d.strip().strip('"') for d in (getattr(a, "textures", "") or "").split(";") if d.strip()]
        mdir = _find_ci(world["root"], "msh")
        if tdirs and os.path.isdir(mdir):
            retexture_folder(mdir, tdirs, log)
        else:
            log(yellow("   ! textures: give a folder of textures (.dds / .tga / .png)"))
    f = _world_scale_factor(world, src.get("stem") if src else None)
    if abs(f - 1.0) > 0.01:
        log(grey("   The world was scaled by %.4g since it was converted - lights / dome follow that." % f))
    have_src = bool(src and src.get("source") and _scene_path_exists(src["source"]) and src.get("C"))
    if (parts & {"lights", "dome", "flare"}) and not have_src:
        log("   %s lights / dome / flare need the game file the world was made from (%s)" % (
            yellow("!"), (src or {}).get("source") or "link it in option 8"))
        parts -= {"lights", "dome", "flare"}
    recs = _world_records(world, src)
    lights = None
    if "sky" in parts:
        fog = None
        if game == "rc" and have_src:
            try:
                fog = _rc_fog(src["source"])
            except Exception:
                fog = None
        ext = _world_extent(world)
        if fog:
            env = dict(fog=[fog[0] * f, fog[1] * f], fog_color=fog[2] or (0.5, 0.55, 0.6), clip=[0, fog[1] * f * 1.2])
        else:
            env = dict(fog=[ext * 0.8, ext * 2.5], fog_color=(0.55, 0.6, 0.68), clip=[0, ext * 3.0])
        sky = [x for x in os.listdir(world["wld_dir"]) if x.lower() == world["name"].lower() + ".sky"]
        sp = os.path.join(world["wld_dir"], sky[0] if sky else world["name"] + ".sky")
        domes = re.findall(r'Geometry\("([^"]+)"\)', _read(sp)[0]) if os.path.exists(sp) else []
        write_sky(sp, env, 1.0, domes, log)
        if not fog:
            log(grey("     fog / far clip from the level's size (%.0f m) - the game file has no fog MSHIFY reads" % ext))
    if "terrain" in parts:
        build_terrain(world, log)
    if "flare" in parts:
        try:
            lights = _source_lights(game, src["source"])
        except Exception:
            lights = []
        suns = sorted([L for L in lights if L["kind"] == "sun"], key=lambda L: -sum(L["color"]))
        if suns:
            d = m3_vec(src["C"], list(suns[0].get("dir") or (0.0, -1.0, 0.0)))
            fx = [x for x in os.listdir(world["wld_dir"]) if x.lower() == world["name"].lower() + ".fx"]
            write_sunflare(os.path.join(world["wld_dir"], fx[0] if fx else world["name"] + ".fx"),
                           dict(sun_dir=d, flare_scale=1.0, fog_color=(0.55, 0.6, 0.68)),
                           [[1, 0, 0], [0, 1, 0], [0, 0, 1]], log)
        else:
            log(grey("   - no sun light in the game file - no sun flare"))
    if "music" in parts:
        folder = a.audio if a.audio and os.path.isdir(a.audio) else (game_music_folder(game, src) if have_src else None)
        if folder:
            if folder == a.audio and not (have_src and os.path.normcase(folder).startswith(
                    os.path.normcase(game_music_folder(game, src) or "?"))):
                pick = pick_folder_music(folder, world["name"])
            else:
                pick = pick_game_music(game, folder, src, (src or {}).get("stem") or world["name"])
            write_level_music(world, os.path.basename(folder.rstrip("\\/")), folder, {}, log, pick=pick)
        else:
            log("   %s music: no music folder for this game - give a folder of .wav / .ogg music" % yellow("!"))
    if "glass" in parts and game == "tfu360":
        hide_dmm_glass(world, src, log)
    if "destruct" in parts:
        make_generic_destructibles(world, recs, log)
    if "doors" in parts:
        make_generic_doors(world, recs, log)
    tcls, tstock, veh = [], set(), {}
    if "turrets" in parts:
        tcls, tstock, _ = make_generic_turrets(world, recs, log)
    if "ships" in parts:
        veh = make_vehicle_spawns(world, recs, log, generic=True)
    if tcls or tstock or veh:
        update_mission_scripts(world, tcls, tstock, "world", veh, log)
    if "pickups" in parts:
        class _NoDefs(object):
            types = {}

            def value(self, typ, key):
                return None
        picks = make_pickups(world, recs, _NoDefs(), 0.01, log)
        if picks:
            _inject_lua_block(world, PICK_MARK, _pickup_lua(picks), "MSHIFY_SetupPickups", log, "handle the pickups")
    if "lights" in parts:
        try:
            lights = _source_lights(game, src["source"])
        except Exception as e:
            lights = []
            log("   %s lights: %s" % (red("x"), e))
        if lights:
            lgt = [x for x in os.listdir(world["wld_dir"]) if x.lower() == world["name"].lower() + ".lgt"]
            write_source_lights(os.path.join(world["wld_dir"], lgt[0] if lgt else world["name"] + ".LGT"),
                                lights, src["C"], f, log)
        else:
            log(grey("   - no lights found in the game file"))
    if "dome" in parts:
        try:
            build_source_dome(world, game, src, f, log)
        except Exception as e:
            log("   %s sky dome: %s" % (red("x"), e))
    log(grey("   Changed files keep a copy as <file>.mshify.bak (first time only)."))
    if do_merge:
        drop_low_duplicates(world, log)
        merge_props(world, log)
    if do_unname or count_world_objects(world) > UNNAME_AT:
        unname_props(world, log)
    log(bold(green(" ✔ Done")))
    log.save(os.path.join(world["root"], "MSHIFY_env_log.txt"))
    return 0



GAME_AXES = {"tfu360": "y", "tfu2wii": "y", "lego_tcs": "y", "lego_cw": "y", "rc": "z", "rots": "z", "jk": "z", "lswtss": "y"}


def _game_of_file(path):
    p = path.lower()
    if _is_tfu360_manifest(path) or (p.endswith(".json") and os.path.basename(p) == "manifest.json"):
        return "tfu360"
    if p.endswith(".lp") or p.endswith(".lp.wad"):      # TFU (.lp) and TFU 2 (.lp.wad) Xbox 360 packs
        return "tfu360"
    if _is_tfu2_lvl(path):
        return "tfu2wii"
    if p.endswith(".ctm"):
        return "rc"
    if _is_rots_pak(path):
        return "rots"
    if p.endswith(".gsc"):
        with open(path, "rb") as f:
            return "lego_cw" if f.read(16)[8:12] == b"02UN" else "lego_tcs"
    return None


def _tfu360_data(lp_or_dir, level, work, exporter=""):
    """manifest.json for a TFU 360 level: an existing <level>_data folder, or the exporter run on the .lp."""
    if os.path.isdir(lp_or_dir) and os.path.exists(os.path.join(lp_or_dir, "manifest.json")):
        return os.path.join(lp_or_dir, "manifest.json")
    exe = find_tfu360_exporter(exporter)
    if not exe:
        raise ValueError("TFU360 Level Exporter.exe not found")
    game_dir = os.path.dirname(lp_or_dir) if os.path.isfile(lp_or_dir) else lp_or_dir
    lv = re.sub(r"(?i)\.lp(\.wad)?$", "", os.path.basename(lp_or_dir)) if os.path.isfile(lp_or_dir) else level
    os.makedirs(work, exist_ok=True)
    print(cyan("   Reading %s with the TFU360 Level Exporter ..." % lv))
    subprocess.run([exe, "-game", game_dir, "-level", lv, "-out", work, "-blender", " ", "-keep-data"])
    mp = os.path.join(work, lv + "_data", "manifest.json")
    if not os.path.exists(mp):
        raise ValueError("the exporter made no data for %s" % lv)
    return mp


def _find_source_for(stem, roots):
    """Look for the game file a world (stem) was made from under some folders."""
    want = {stem.lower() + "_x360_data": "dir", stem.lower() + "_x360.lp": "file", stem.lower() + "_x360.lp.wad": "file",
            stem.lower() + "_wii.lvl": "file",
            stem.lower() + ".ctm": "file", stem.lower() + ".gsc": "file", "res_" + stem.lower() + ".pak": "file"}
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        base = root.rstrip("\\/").count(os.sep)
        for dp, dns, fns in os.walk(root):
            if dp.count(os.sep) - base >= 4:
                dns[:] = []
            for d in dns:
                if want.get(d.lower()) == "dir" and os.path.exists(os.path.join(dp, d, "manifest.json")):
                    return os.path.join(dp, d, "manifest.json")
            for f in fns:
                if want.get(f.lower()) == "file":
                    return os.path.join(dp, f)
    return None


def link_world_source(world, path, exporter=""):
    """Write <stem>_source.json for a world converted before MSHIFY recorded it. Returns the game id."""
    pf = _placements_file(world["root"])
    stem = os.path.basename(pf)[:-len("_placements.json")] if pf else world["name"]
    path = path.strip().strip('"')
    if os.path.isdir(path):
        if os.path.exists(os.path.join(path, "manifest.json")):
            path = os.path.join(path, "manifest.json")
        else:                                          # a LevelPacks folder
            lp = _find_source_for(stem, [path])
            if not lp:
                raise ValueError("no %s_x360.lp / _wii.lvl / .ctm / .gsc in %s" % (stem, path))
            path = lp
    game = _game_of_file(path)
    if not game:
        raise ValueError("not a level file MSHIFY knows: %s" % path)
    if path.lower().endswith(".lp") or path.lower().endswith(".lp.wad"):
        path = _tfu360_data(path, stem + "_x360", os.path.join(world["root"], "_tfu360_data"), exporter)
    up = GAME_AXES.get(game, "y")
    B = _Y_UP if up == "y" else _Z_UP
    C = m3_mul(_BLEND_TO_MSH, B)
    with open(os.path.join(world["root"], stem + "_source.json"), "w", encoding="utf-8") as f:
        json.dump(dict(game=game, source=os.path.abspath(path), stem=stem, C=C, up=up, scale=1.0,
                       linked=True), f, indent=1)
    return game


def cmd_world_link(a):
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    try:
        game = link_world_source(world, a.source, a.exporter)
    except Exception as e:
        print(red("   %s" % e))
        return 1
    print(green("   ✔ %s: made from %s (%s) - saved for next time" % (world["name"], GAME_LABELS.get(game, game),
                                                                     a.source)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mshify", description="MSHIFY - convert game models and levels to SWBF .msh "
                                             "models, .odf files and .wld worlds, and beautify .msh files")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("list", help="TFU Wii: list the levels in a PropData folder")
    p.add_argument("props")
    p.add_argument("--extra", default="")
    p = sub.add_parser("pick", help="TFU Wii: check a level selection")
    p.add_argument("props")
    p.add_argument("levels")
    p.add_argument("--extra", default="")
    p = sub.add_parser("convert", help="TFU Wii: convert levels")
    p.add_argument("props")
    p.add_argument("out")
    p.add_argument("--levels", default="A", help="A for all, or numbers / names: 1,3 or CC,FE")
    p.add_argument("--geometry", type=int, default=1, help="include level geometry (1/0)")
    p.add_argument("--destruct", type=int, default=1, help="breakable props become destructablebuilding (1/0)")
    p.add_argument("--extra", default="", help="extra folder of extracted files")
    p.add_argument("--mirror", default="xyz", help="mirror the whole level on these axes (TFU Wii levels are "
                                                   "mirrored: default xyz); '' or none = as stored")
    p.add_argument("--rotate", default="x:180", help="then turn the whole level, axis:degrees (default x:180, "
                                                     "which puts an xyz-mirrored level the right way up); none = no turn")
    _world_args(p)
    _common(p, 0.01)
    p = sub.add_parser("scan", help="list the FBX / glTF / GLB / OBJ / GTO files in a folder")
    p.add_argument("input")
    p = sub.add_parser("scene-pick", help="check a file selection")
    p.add_argument("input")
    p.add_argument("files")
    p = sub.add_parser("scene", help="convert FBX / glTF / GLB / OBJ / GTO files")
    p.add_argument("input", help="a file, or a folder (searched with subfolders)")
    p.add_argument("out")
    p.add_argument("--files", default="A", help="A for all, or numbers from 'scan': 1,3,5-9")
    p.add_argument("--mode", choices=("level", "model"), default="level",
                   help="level: a world per file with every node placed; model: one msh per file")
    p.add_argument("--up", choices=("auto", "y", "z"), default="auto",
                   help="up axis of the files (auto: from the file; OBJ and glTF are Y up)")
    p.add_argument("--textures", default="", help="extra texture folders, separated by ;")
    _world_args(p)
    _common(p, 1.0)
    p = sub.add_parser("chars-scan", help="list rigged models (characters) in a folder")
    p.add_argument("input")
    p = sub.add_parser("chars-pick", help="check a character selection")
    p.add_argument("input")
    p.add_argument("files")
    p = sub.add_parser("chars", help="convert rigged models to skinned msh")
    p.add_argument("input")
    p.add_argument("out")
    p.add_argument("--files", default="A")
    p.add_argument("--up", choices=("auto", "y", "z"), default="auto")
    p.add_argument("--scale", type=float, default=1.0, help="extra scale for FBX / glTF")
    p.add_argument("--scale-tfu", dest="scale_tfu", type=float, default=0.01, help="TFU units to metres")
    p.add_argument("--textures", default="")
    p.add_argument("--colors", type=int, default=0)
    p.add_argument("--normalmaps", type=int, default=1)
    p = sub.add_parser("tfu-players", help="Force Unleashed 360 player costumes -> SWBF2 soldier msh (stock skeleton)")
    p.add_argument("source", help="LevelPacks folder, its player folder, or one player*.actor.xml_x360.lp")
    p.add_argument("out", nargs="?", default="")
    p.add_argument("--files", default="A")
    p.add_argument("--list", action="store_true")
    p.add_argument("--normalmaps", type=int, default=1)
    p.add_argument("--all-rigs", dest="all_rigs", action="store_true", help="every character rig in a pack")
    p = sub.add_parser("scale-world", help="scale every .msh of a world and the object positions in its .wld / .lyr")
    p.add_argument("world")
    p.add_argument("factor")
    p.add_argument("--models-only", dest="models_only", action="store_true")
    p.add_argument("--placements-only", dest="placements_only", action="store_true")
    p.add_argument("--no-backup", dest="no_backup", action="store_true")
    p.add_argument("--all-objects", dest="all_objects", action="store_true",
                   help="move every object, control zones too")
    p.add_argument("--keep-stock", dest="keep_stock", action="store_true",
                   help="leave objects whose model is not in the world's msh folder where they are")
    p = sub.add_parser("scale-msh", help="scale the .msh files of a folder (or one file) about their origin")
    p.add_argument("input")
    p.add_argument("factor")
    p.add_argument("--recursive", type=int, default=0, help="also sub-folders (1/0)")
    p.add_argument("--no-backup", dest="no_backup", action="store_true")
    p = sub.add_parser("world-env", help="TFU: sky / fog, sky dome, lights and sun flare into an existing world")
    p.add_argument("world")
    p.add_argument("props")
    p.add_argument("--level", default="auto")
    p.add_argument("--scale", default="auto", help="game unit -> metres (auto = what the world was made with)")
    p.add_argument("--mirror", default="xyz")
    p.add_argument("--rotate", default="x:180")
    p.add_argument("--parts", default="sky,dome,lights,flare")
    p.add_argument("--domes", default="main", help="main, all, none or dome names")
    p.add_argument("--audio", default="", help="the Force Unleashed Wii Audio folder (music .wav) for part music")
    p.add_argument("--turret-dest", dest="turret_dest", default="world", choices=["world", "side"],
                   help="turrets: in the world, or in data_XXX\\Sides\\tur")
    p.add_argument("--redo", action="store_true", help="rebuild domes / animated / destructible props MSHIFY made before")
    p.add_argument("--keep-global", dest="keep_global", action="store_true",
                   help="keep the world's global light 1 (the TFU sun is still added)")
    p.add_argument("--sun-only", dest="sun_only", action="store_true", help="no chunk point / spot lights")
    p.add_argument("--anims", default="", help="folder with the game's .anm files (parts: anims)")
    p.add_argument("--dry-run", dest="dry_run", action="store_true")
    p = sub.add_parser("x360", help="TFU / TFU 2 Xbox 360 levels (.lp / .lp.wad, via the TFU360 Level Exporter) -> SWBF2 worlds")
    p.add_argument("game", help="LevelPacks folder with the .lp / .lp.wad files, or a <level>_data folder / manifest.json")
    p.add_argument("out")
    p.add_argument("--levels", default="", help="level names, e.g. kashyyyk_act2_x360 or dag_1_x360 (comma separated)")
    p.add_argument("--list", action="store_true")
    p.add_argument("--exporter", default="", help="TFU360 Level Exporter.exe")
    p.add_argument("--up", default="y")
    p.add_argument("--textures", default="")
    _world_args(p)
    _common(p, 1.0)
    p = sub.add_parser("lswtss", help="LEGO Star Wars: The Skywalker Saga levels (via the LSWTSS Level Exporter + Blender) -> SWBF2 worlds")
    p.add_argument("out", nargs="?", default="")
    p.add_argument("--levels", default="", help="level numbers from --list, e.g. 12 or 3,7 or 10-14")
    p.add_argument("--list", action="store_true")
    p.add_argument("--search", default="", help="only list levels whose path contains this, e.g. kachirho")
    p.add_argument("--game", default="", help="the game folder (with GAME.DAT) - default: found from Steam")
    p.add_argument("--exporter", default="", help="the LSWTSS Level Exporter folder")
    p.add_argument("--blender", default="", help="blender.exe (4.2 or newer)")
    p.add_argument("--cache", default="", help="the exporter's archive cache folder (reused between levels)")
    p.add_argument("--rebuild", action="store_true", help="make the .blend again even if it exists")
    p.add_argument("--up", default="y")
    p.add_argument("--textures", default="")
    _world_args(p)
    _common(p, 1.0)
    p = sub.add_parser("swbf2", help="Battlefront II (2017) via SWBF2Dump (SWBF2 Map Importer add-on) -> SWBF2 worlds")
    p.add_argument("out", nargs="?", default="")
    p.add_argument("--status", action="store_true", help="add-on, game, Frosty and extracted levels")
    p.add_argument("--list", action="store_true", help="list the game's levels (numbered)")
    p.add_argument("--export", default="", help="numbers from --list to extract and convert")
    p.add_argument("--scenes", default="", help=".swbf2scene.json files (separated by ;)")
    p.add_argument("--pick-scene", dest="pick_scene", default="", help="S numbers from --status")
    p.add_argument("--frosty", default="", help="Frosty folder for SWBF2Dump (default: the installed Frosty Editor)")
    p.add_argument("--year", default="2017", choices=("2015", "2017"),
                   help="2017 = Battlefront II, 2015 = Battlefront (SWBF2Dump reads both)")
    p.add_argument("--game", default="")
    p.add_argument("--cache", default="")
    p.add_argument("--maxtex", type=int, default=2048)
    p.add_argument("--include", default="")
    p.add_argument("--exclude", default="")
    p.add_argument("--all-layers", dest="all_layers", type=int, default=0,
                   help="also game-mode / logic / cinematic layers (1/0)")
    p.add_argument("--mode", default="", help="game mode whose layers are kept (default: the one placing the most, "
                                               "e.g. PlanetaryBattles = Galactic Assault)")
    p.add_argument("--bake", type=int, default=1, help="bake each material's colour from its own shader (1/0); "
                                                        "0 = pick the colour texture by name")
    p.add_argument("--bake-size", dest="bake_size", type=int, default=1024, help="largest baked texture")
    p.add_argument("--tex-size", dest="tex_size", type=int, default=1024, help="largest copied texture (ZeroEditor "
                                                                             "runs out of memory on many 2048s)")
    p.add_argument("--terrain", type=int, default=1)
    p.add_argument("--flip-green", dest="flip_green", type=int, default=0)
    p.add_argument("--up", default="z")
    p.add_argument("--textures", default="")
    _world_args(p)
    _common(p, 1.0)
    p = sub.add_parser("frostbite-scan", help="Battlefront 2015 / II 2017: games, Frosty Editor, plugin and exported levels")
    p.add_argument("input", nargs="?", default="", help="extra folders / xml files to list (separated by ;)")
    p = sub.add_parser("frostbite", help="Battlefront 2015 / II 2017 levels exported by Frosty's LevelEditorPlugin -> SWBF2 worlds")
    p.add_argument("levels", nargs="?", default="", help="level .xml files or export folders (separated by ;)")
    p.add_argument("out", nargs="?", default="")
    p.add_argument("--pick", default="", help="numbers from frostbite-scan: 1,3,5-9 or A")
    p.add_argument("--up", default="y")
    p.add_argument("--textures", default="")
    p.add_argument("--terrain", type=int, default=1, help="terrain chunks (TerrainChunks\\*.ply) as msh (1/0)")
    p.add_argument("--flip-green", dest="flip_green", type=int, default=0,
                   help="flip the normal maps' green channel (if bumps look inverted in game)")
    p.add_argument("--mirror", type=int, default=0, help="mirror the level on X (if it comes out mirrored)")
    p.add_argument("--install-plugin", dest="install_plugin", action="store_true",
                   help="copy LevelEditorPlugin.dll into Frosty Editor's Plugins folder")
    p.add_argument("--plugin", default="", help="LevelEditorPlugin.dll to install")
    _world_args(p)
    _common(p, 1.0)
    p = sub.add_parser("world-merge", help="stay under SWBF2's world object limit: bake plain props into chunk models")
    p.add_argument("world")
    p.add_argument("--target", type=int, default=MERGE_TARGET, help="world objects to stay under (default %d)" % MERGE_TARGET)
    p.add_argument("--cell", type=float, default=0.0, help="chunk size in m (default: as small as the target allows)")
    p.add_argument("--dry-run", dest="dry_run", action="store_true")
    p.add_argument("--undo", action="store_true", help="put the merged props back (restores the .wld / .lyr)")
    p = sub.add_parser("retexture", help="materials without textures get them from a folder of loose textures "
                                          "(by material name: <name>_C / _N)")
    p.add_argument("input", help="a world folder or a folder of .msh")
    p.add_argument("textures", help="texture folder(s), ;-separated (searched with subfolders)")
    p.add_argument("--all", action="store_true", help="also replace textures that are already set")
    p = sub.add_parser("world-template", help="give a converted world a stock world's files (terrain, sky + dome, fx, "
                                              "req, layers / game modes, boundary) so WorldEdit opens it")
    p.add_argument("world")
    p.add_argument("--template", default="geo", help="geo / tat / kam ... or a stock world1 folder")
    p.add_argument("--modes", default="Conquest,CTF", help="game mode layers to make (comma separated)")
    p.add_argument("--ter-height", dest="ter_height", default="auto", help="height of the flat terrain (default: "
                                                                             "under the lowest object)")
    p = sub.add_parser("world-rename", help="rename a world (Worlds\\018 -> NAR) and everything that points at it")
    p.add_argument("world")
    p.add_argument("new", help="the new 3-letter world id, e.g. NAR")
    p.add_argument("--dry-run", dest="dry_run", action="store_true")
    p = sub.add_parser("world-unname", help="plain props get a blank name: SWBF2 only loads ~1024/2048 NAMED objects")
    p.add_argument("world")
    p.add_argument("--dry-run", dest="dry_run", action="store_true")
    p.add_argument("--undo", action="store_true", help="put the names back")
    p = sub.add_parser("world-game", help="which game a world MSHIFY made came from, and option 8's parts for it")
    p.add_argument("world")
    p.add_argument("--search", default="", help="folders (;-separated) to look for the game file in")
    p.add_argument("--game", default="", help="the game port picked in option 8 (instead of the detected one)")
    p = sub.add_parser("world-link", help="tell MSHIFY which game file a world was made from")
    p.add_argument("world")
    p.add_argument("source", help=".lp / LevelPacks folder / <level>_data folder / _wii.lvl / .ctm / .gsc")
    p.add_argument("--exporter", default="")
    p = sub.add_parser("world-extra", help="option 8 for worlds from other games: terrain, lights, sky dome")
    p.add_argument("world")
    p.add_argument("--parts", default="terrain")
    p.add_argument("--source", default="", help="the game file the world was made from (if it moved)")
    p.add_argument("--audio", default="", help="part music: a folder of .wav music")
    p.add_argument("--textures", default="", help="part retex: folder(s) of loose textures, ;-separated")
    p.add_argument("--game", default="", help="the game port the world is from (tfu360, tfu2_360, tfu2wii, rc, rots, "
                                              "lego_tcs, lego_cw, gto) - default: detected")
    p = sub.add_parser("scale-info", help="show the current size of a world / .msh folder before scaling it")
    p.add_argument("path")
    p.add_argument("--out", default="", help="write the recommended factor to this file (for MSHIFY.bat)")
    p = sub.add_parser("scale-hint", help="the recommended scale for a game (by id, or from a file / folder)")
    p.add_argument("path", nargs="?", default="")
    p.add_argument("--game", default="", help="tfuwii, tfu360, tfu2_360, tfu2wii, gto, jk, rots, rc, lego_tcs, lego_cw, "
                                              "lswtss, frostbite, fbx, gltf, obj, blend")
    p.add_argument("--base", default="1", help="multiply the factor by this (0.01 for option 1's absolute scale)")
    p.add_argument("--out", default="", help="write the recommended value to this file (for MSHIFY.bat)")
    p = sub.add_parser("world-check", help="find the .wld of an existing SWBF world folder")
    p.add_argument("world")
    p = sub.add_parser("beautify-scan", help="list the .msh files in a folder")
    p.add_argument("input")
    p.add_argument("--recursive", type=int, default=1)
    p = sub.add_parser("beautify-pick", help="check a .msh file selection")
    p.add_argument("input")
    p.add_argument("files")
    p.add_argument("--recursive", type=int, default=1)
    p = sub.add_parser("beautify", help="beautify .msh files: materials, textures, incans, collision / sv / LODs")
    p.add_argument("input", help="a .msh file or a folder")
    p.add_argument("--files", default="A", help="A for all, or numbers from 'beautify-scan': 1,3,5-9")
    p.add_argument("--recursive", type=int, default=1, help="also look in subfolders (1/0)")
    p.add_argument("--out", default="", help="output folder (default: 'beautified' next to each .msh)")
    p.add_argument("--overwrite", action="store_true", help="write over the originals (copy in _msh_backup)")
    p.add_argument("--no-backup", dest="no_backup", action="store_true", help="with --overwrite: no _msh_backup")
    p.add_argument("--platform", choices=("PC", "XBOX", "PS2", "PSP"), default="PC")
    p.add_argument("--steps", default=",".join(STEPS), help="comma list of: " + ", ".join(STEPS))
    p.add_argument("--collision", type=int, default=1, help="add collision_ copies (1/0)")
    p.add_argument("--lods", type=int, default=1, help="add _lod2 / _lod3 copies (1/0)")
    p.add_argument("--shadows", choices=("all", "none"), default="all", help="sv_ shadow volume copies")
    p.add_argument("--textures", type=int, default=1, help="write .tga textures (1/0)")
    p.add_argument("--keep-colors", dest="keep_colors", action="store_true", help="keep mask vertex colours")
    p.add_argument("--glow", default="", help="make these glow: .msh / material / texture names, comma separated")
    p = sub.add_parser("glow", help="make materials glow in the .msh files of a folder (by file / material / texture name)")
    p.add_argument("input")
    p.add_argument("--names", default="")
    p = sub.add_parser("fx-attach", help="put an effect on every surface textured with the given texture(s)")
    p.add_argument("world")
    p.add_argument("--textures", default="")
    p.add_argument("--fx", default="steam", help="steam, or a .fx file")
    p = sub.add_parser("world-brighten", help="brighten the baked vertex light of a world's .msh files (once)")
    p.add_argument("world")
    p.add_argument("--gamma", type=float, default=VCOL_GAMMA)
    p = sub.add_parser("dump", help="write the structure of .gto files to <name>_gto.txt")
    p.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd is None:
        ap.print_help()
        return 1
    if a.cmd in ("convert", "scene") and getattr(a, "world", "") and not find_world(a.world):
        print(red("   No .wld file found in %s - pick the world folder (Worlds\\ABC) or its .wld" % a.world))
        return 3
    if a.cmd in ("list", "pick", "convert") and not os.path.isdir(a.props):
        print(red("   Folder not found: %s" % a.props))
        return 3
    if a.cmd in ("scan", "scene", "scene-pick", "chars-scan", "chars-pick", "chars", "beautify",
                 "beautify-scan", "beautify-pick", "scale-msh") and not os.path.exists(a.input):
        print(red("   Not found: %s" % a.input))
        return 3
    return {"list": cmd_list, "pick": cmd_pick, "convert": cmd_convert, "scan": cmd_scan,
            "scene-pick": cmd_scene_pick, "scene": cmd_scene, "dump": cmd_dump, "x360": cmd_x360, "world-game": cmd_world_game, "world-link": cmd_world_link, "world-extra": cmd_world_extra, "world-merge": cmd_world_merge, "world-unname": cmd_world_unname, "world-rename": cmd_world_rename, "world-template": cmd_world_template, "retexture": cmd_retexture,
            "chars-scan": cmd_chars_scan, "chars-pick": cmd_chars_pick, "chars": cmd_chars, "tfu-players": cmd_tfu_players,
            "world-check": cmd_world_check, "scale-info": cmd_scale_info, "scale-hint": cmd_scale_hint, "lswtss": cmd_lswtss, "world-env": cmd_world_env, "scale-world": cmd_scale_world, "scale-msh": cmd_scale_msh, "beautify-scan": cmd_beautify_scan, "beautify-pick": cmd_beautify_pick, "beautify": cmd_beautify, "glow": cmd_glow,
            "world-brighten": cmd_world_brighten, "fx-attach": cmd_fx_attach,
            "swbf2": cmd_swbf2, "frostbite-scan": cmd_frostbite_scan, "frostbite": cmd_frostbite}[a.cmd](a)


def cmd_glow(a):
    """Make materials glow in the .msh files of a folder (in place, a copy goes to _msh_backup first)."""
    names = [re.sub(r"\.(tga|png|dds|msh)$", "", x.strip(), flags=re.I) for x in a.names.split(",") if x.strip()]
    if not names:
        print(red("   No names given"))
        return 1
    files = collect([a.input], True)
    n = 0
    for f in files:
        root = M.parse_bytes(open(f, "rb").read())
        m2 = M.msh2(root)
        if m2 is None:
            continue
        g = glow_materials(m2, names, os.path.splitext(os.path.basename(f))[0])
        if not g:
            continue
        bak = backup_dir(os.path.dirname(f), "_msh_backup")
        os.makedirs(bak, exist_ok=True)
        if not os.path.exists(os.path.join(bak, os.path.basename(f))):
            shutil.copy2(f, os.path.join(bak, os.path.basename(f)))
        M.save(root, f)
        n += 1
        print("   %s %-34s %s" % (green("✔"), os.path.basename(f), grey("glows: " + ", ".join(g))))
    print(("   %d file(s) changed" % n) if n else yellow("   nothing matched %s" % ", ".join(names)))
    return 0


def cmd_world_brighten(a):
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    log = Log()
    brighten_world(world, log, a.gamma)
    return 0



# ==========================================================================
# Object limit: merge plain props into combined "chunk" models, and layer-name repair
# ==========================================================================
# SWBF2 keeps every world object (base .wld + common layers + the mode layer) in one active object table of
# 1024 entries (2048 with BF2GameExt) that soldiers, vehicles and props spawned at runtime share too. Objects past
# the end of the table are simply not created, so in a big converted level (TFU 2 Palace: 3000+ objects) the props
# that come last in the files are invisible in game - no error anywhere. The engine draws any amount of geometry
# per object, so the way around it is fewer, bigger objects: the plain props (ClassLabel "prop", no extra ODF
# properties, not named in a mission script) of each area are baked into one chunk .msh (their visible meshes
# moved to world space, materials shared, collision meshes merged into one collision part). Doors, destructibles,
# turrets, vehicles, pickups, elevators, command posts, animated or scripted objects stay as they are.

MERGE_TARGET = 850              # world objects to stay under (vanilla table 1024 - room for units / vehicles)
MERGE_TAG = "_mrg"
MERGE_KEEP = re.compile(r"door|hatch|gate|turret|cannon|gun|elevator|lift|platform_mov|destruct|breakable|barrel|crate|"
                        r"health|medkit|holocron|ammo|powerup|force_?power|spawn|_cp\b|commandpost|controlzone|"
                        r"skydome|sky_dome|_dome|skybox|clouds|flag|switch|button|console|terminal|vehicle|ship|"
                        r"walker|speeder|fighter|mshify_sfx|hologram|_anim|animated|water", re.I)
MERGE_PLAIN_KEYS = {"classlabel", "geometryname", "geometryscale"}
_ROT_RE2 = re.compile(r"ChildRotation\(\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*\)")
_STD_CHILD = re.compile(r'^\s*(ChildRotation|ChildPosition|NetworkId|Team\(\s*0\s*\)|Label\(\s*""\s*\)|'
                        r'Name\(\s*""\s*\))', re.I)


def _q2m(w, x, y, z):
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    w, x, y, z = w / n, x / n, y / n, z / n
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def _m3v(R, v):
    return (R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2],
            R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2],
            R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2])


def _m3m(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _m2q(R):
    tr = R[0][0] + R[1][1] + R[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return (0.25 * s, (R[2][1] - R[1][2]) / s, (R[0][2] - R[2][0]) / s, (R[1][0] - R[0][1]) / s)
    if R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        s = math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2
        return ((R[2][1] - R[1][2]) / s, 0.25 * s, (R[0][1] + R[1][0]) / s, (R[0][2] + R[2][0]) / s)
    if R[1][1] > R[2][2]:
        s = math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2
        return ((R[0][2] - R[2][0]) / s, (R[0][1] + R[1][0]) / s, 0.25 * s, (R[1][2] + R[2][1]) / s)
    s = math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2
    return ((R[1][0] - R[0][1]) / s, (R[0][2] + R[2][0]) / s, (R[1][2] + R[2][1]) / s, 0.25 * s)


def _wld_to_msh_space(rot, pos):
    """(R, P) in .msh space of a ChildRotation / ChildPosition (the inverse of wld_location)."""
    a, b, c, d = rot
    return _q2m(c, -d, a, -b), (pos[0], pos[1], -pos[2])


def _odf_plain(odf_path):
    """(plain prop?, geometry name, scale) of an ODF."""
    try:
        text, _ = _read(odf_path)
    except OSError:
        return False, None, 1.0
    keys = {}
    for ln in text.splitlines():
        ln = ln.split("//")[0].strip()
        m = re.match(r"(\w+)\s*=\s*(.+)$", ln)
        if m:
            keys[m.group(1).lower()] = m.group(2).strip().strip('"')
    if keys.get("classlabel", "").lower() != "prop" or set(keys) - MERGE_PLAIN_KEYS or "classparent" in keys:
        return False, None, 1.0
    geo = re.sub(r"\.msh$", "", keys.get("geometryname", ""), flags=re.I)
    try:
        sc = float(keys.get("geometryscale", "1") or 1)
    except ValueError:
        sc = 1.0
    return bool(geo), geo, sc


def _tran_matrix(modl):
    t = modl.find(b"TRAN")
    if t is None or len(t.data) < 40:
        return [[1, 0, 0], [0, 1, 0], [0, 0, 1]], (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
    sx, sy, sz, qx, qy, qz, qw, tx, ty, tz = struct.unpack_from("<10f", t.data)
    R = _q2m(qw, qx, qy, qz)
    return R, (tx, ty, tz), (sx, sy, sz)


def _msh_parts(path):
    """Parts of a .msh for merging: dict(materials=[MATD chunks], visible=[(segments, R, t)], collision=[...],
    prims=[MODL chunks + world (R, t)], anim=bool). Segments: (mati, positions, normals, uvs, colors, tris)."""
    with open(path, "rb") as fh:
        root = M.parse_bytes(fh.read())
    m2 = M.msh2(root)
    if m2 is None:
        return None
    hedr_kids = [c.tag for c in (root[0].children or [])] if root else []
    out = dict(materials=[], visible=[], collision=[], prims=[], anim=False)
    matl = m2.find(b"MATL")
    if matl is not None:
        out["materials"] = matl.find_all(b"MATD")
    modls = m2.find_all(b"MODL")
    if any(t in (b"ANM2", b"SKL2", b"BLN2") for t in hedr_kids) or m2.find(b"ANM2") is not None:
        out["anim"] = True
    local, parent, byname = {}, {}, {}
    for md in modls:
        nm = md.find(b"NAME")
        n = nm.string() if nm is not None else ""
        byname[n] = md
        local[n] = _tran_matrix(md)
        pr = md.find(b"PRNT")
        parent[n] = pr.string() if pr is not None else ""
        mt = md.find(b"MTYP")
        if mt is not None and struct.unpack_from("<I", mt.data)[0] in (2, 3) and md.find(b"GEOM") is not None and \
                md.find(b"GEOM").find(b"ENVL") is not None:
            out["anim"] = True                       # skinned

    def world(n, depth=0):
        R, t, s = local.get(n, ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], (0, 0, 0), (1, 1, 1)))
        S = [[R[i][j] * s[j] for j in range(3)] for i in range(3)]
        p = parent.get(n)
        if p and p in local and p != n and depth < 32:
            PR, pt = world(p, depth + 1)
            return _m3m(PR, S), tuple(a + b for a, b in zip(_m3v(PR, t), pt))
        return S, tuple(t)

    for n, md in byname.items():
        low = n.lower()
        fl = md.find(b"FLGS")
        hidden = bool(fl is not None and struct.unpack_from("<I", fl.data)[0] & 1)
        g = md.find(b"GEOM")
        if g is None:
            continue
        if low.startswith("sv_") or low.endswith("_shadowvolume") or re.search(r"_(lod\d|lowrez|lowres)$", low):
            continue
        is_col = low.startswith(("collision", "c_")) or "collision" in low
        if g.find(b"SWCI") is not None or low.startswith("p_"):
            out["prims"].append((md, world(n)))
            continue
        if hidden and not is_col:
            continue
        segs = []
        for sg in g.find_all(b"SEGM"):
            pc = sg.find(b"POSL")
            if pc is None:
                continue
            cnt = M._count(pc)
            pos = struct.unpack_from("<%df" % (cnt * 3), pc.data, 4)
            pos = [pos[i:i + 3] for i in range(0, len(pos), 3)]
            nc = sg.find(b"NRML")
            nrm = struct.unpack_from("<%df" % (cnt * 3), nc.data, 4) if nc is not None and M._count(nc) == cnt else None
            nrm = [nrm[i:i + 3] for i in range(0, len(nrm), 3)] if nrm else [(0.0, 1.0, 0.0)] * cnt
            uc = sg.find(b"UV0L")
            uv = struct.unpack_from("<%df" % (cnt * 2), uc.data, 4) if uc is not None and M._count(uc) == cnt else None
            uv = [uv[i:i + 2] for i in range(0, len(uv), 2)] if uv else [(0.0, 0.0)] * cnt
            cc = sg.find(b"CLRL")
            col = list(struct.unpack_from("<%dI" % cnt, cc.data, 4)) if cc is not None and M._count(cc) == cnt else None
            if sg.find(b"NDXT") is not None:
                tris = M.read_ndxt(sg.find(b"NDXT"))
            elif sg.find(b"STRP") is not None:
                tris = M.read_strip(sg.find(b"STRP"))
            elif sg.find(b"NDXL") is not None:
                tris = []
                for p in M.read_ndxl(sg.find(b"NDXL")):
                    tris += [(p[0], p[k], p[k + 1]) for k in range(1, len(p) - 1)]
            else:
                tris = []
            tris = [tuple(t) for t in tris if max(t) < cnt]
            mi = sg.find(b"MATI")
            segs.append((struct.unpack_from("<I", mi.data)[0] if mi is not None else 0, pos, nrm, uv, col, tris))
        if segs:
            (out["collision"] if is_col else out["visible"]).append((segs, world(n)))
    return out


def _merge_write(path, name, mat_list, vis, col, prims):
    """mat_list: [MATD chunk]; vis / col: {mat index: [(pos, nrm, uv, col)], tris} merged geometry lists."""
    def segments(geo):
        out = []
        for mi in sorted(geo):
            seg = None
            for (pa, pb, pc) in geo[mi]:
                if seg is None or len(seg[0]) > MSH_MAX_VERTS - 3:
                    seg = ([], [])
                    out.append((mi, seg))
                base = len(seg[0])
                seg[0].extend((pa, pb, pc))
                seg[1].append((base, base + 1, base + 2))
        return out

    def write_geom(modl, segs):
        geom = modl.child("GEOM")
        pts = [v[0] for _, s in segs for v in s[0]]
        geom.child("BBOX").f32(*_bbox11(pts))
        for mi, (verts, tris) in segs:
            # weld identical vertices so strips stay short
            key, vv, remap = {}, [], []
            for v in verts:
                k = (tuple(round(c, 5) for c in v[0]), tuple(round(c, 4) for c in v[1]), tuple(round(c, 5) for c in v[2]), v[3])
                i = key.get(k)
                if i is None:
                    i = key[k] = len(vv)
                    vv.append(v)
                remap.append(i)
            tt = [(remap[a], remap[b], remap[c]) for a, b, c in tris if len({remap[a], remap[b], remap[c]}) == 3]
            segm = geom.child("SEGM")
            segm.child("MATI").u32(mi)
            segm.child("POSL").u32(len(vv)).f32(*[c for v in vv for c in v[0]])
            segm.child("NRML").u32(len(vv)).f32(*[c for v in vv for c in v[1]])
            if any(v[3] is not None for v in vv):
                segm.child("CLRL").u32(len(vv), *[(v[3] if v[3] is not None else 0xFFFFFFFF) for v in vv])
            segm.child("UV0L").u32(len(vv)).f32(*[c for v in vv for c in v[2]])
            ndxl = segm.child("NDXL").u32(len(tt))
            for t in tt:
                ndxl.u16(3, *t)
            segm.child("NDXT").u32(len(tt)).u16(*[i for t in tt for i in t])
            flat = []
            for s in _stripify(tt):
                flat += [s[0] | 0x8000, s[1] | 0x8000] + s[2:]
            segm.child("STRP").u32(len(flat)).u16(*flat)

    hedr = _Chunk("HEDR")
    msh2 = hedr.child("MSH2")
    vsegs = segments(vis)
    pts = [v[0] for _, s in vsegs for v in s[0]] or [(0.0, 0.0, 0.0)]
    sinf = msh2.child("SINF")
    sinf.child("NAME").string(name)
    sinf.child("FRAM").raw(struct.pack("<iif", 0, 1, 29.97003))
    sinf.child("BBOX").f32(*_bbox11(pts))
    matl = msh2.child("MATL").u32(len(mat_list))
    for md in mat_list:
        matl.raw(md.serialize())
    idx = 1

    def modl(nm, parent=None, hidden=False):
        nonlocal idx
        m = msh2.child("MODL")
        m.child("MTYP").u32(4 if nm != name or not vsegs else 4)
        m.child("MNDX").u32(idx)
        idx += 1
        m.child("NAME").string(nm)
        if parent:
            m.child("PRNT").string(parent)
        if hidden:
            m.child("FLGS").u32(1)
        m.child("TRAN").f32(1, 1, 1, 0, 0, 0, 1, 0, 0, 0)
        return m
    write_geom(modl(name), vsegs)
    if col:
        write_geom(modl("collision_" + name, name, True), segments(col))
    for i, (md, (R, t)) in enumerate(prims):
        m = msh2.child("MODL")
        for c in md.children or []:
            if c.tag in (b"MNDX",):
                m.child("MNDX").u32(idx)
                idx += 1
            elif c.tag == b"PRNT":
                m.child("PRNT").string(name)
            elif c.tag == b"TRAN":
                sx = math.sqrt(sum(R[k][0] ** 2 for k in range(3))) or 1.0
                sy = math.sqrt(sum(R[k][1] ** 2 for k in range(3))) or 1.0
                sz = math.sqrt(sum(R[k][2] ** 2 for k in range(3))) or 1.0
                Rn = [[R[r][0] / sx, R[r][1] / sy, R[r][2] / sz] for r in range(3)]
                w, x, y, z = _m2q(Rn)
                m.child("TRAN").f32(sx, sy, sz, x, y, z, w, *t)
            elif c.tag == b"NAME":
                m.child("NAME").string("p_%s_%d" % (name, i))
            else:
                m.raw(c.serialize())
        if md.find(b"PRNT") is None:
            m.child("PRNT").string(name)
    hedr.child("CL1L")
    with open(path, "wb") as f:
        f.write(hedr.encode())


def _script_names(world):
    """Quoted names in the mission scripts / region files of the data folder: objects a script can address."""
    names = set()
    data = os.path.dirname(os.path.dirname(world["root"]))
    sd = os.path.join(data, "Common", "scripts")
    for dp, dns, fns in os.walk(sd) if os.path.isdir(sd) else []:
        for f in fns:
            if f.lower().endswith(".lua"):
                try:
                    names |= {x.lower() for x in re.findall(r'"([A-Za-z0-9_\-]+)"', _read(os.path.join(dp, f))[0])}
                except OSError:
                    pass
    return names


def _world_object_files(world):
    """The .wld and every .lyr of the world folder."""
    out = [world["wld"]]
    for f in sorted(os.listdir(world["wld_dir"])):
        if f.lower().endswith(".lyr"):
            out.append(os.path.join(world["wld_dir"], f))
    return out


def count_world_objects(world):
    n = 0
    for f in _world_object_files(world):
        try:
            n += len(_OBJ_RE.findall(_read(f)[0]))
        except OSError:
            pass
    return n


def merge_props(world, log, target=MERGE_TARGET, cell=None, dry=False):
    """Bake plain props into chunk models until the world has at most `target` objects."""
    root, wdir = world["root"], world["wld_dir"]
    msh_dir, odf_dir = os.path.join(root, "msh"), os.path.join(root, "odf")
    total = count_world_objects(world)
    if total <= target:
        log(grey("   - %d world objects - under %d, nothing to merge" % (total, target)))
        return 0
    scripted = _script_names(world)
    odf_cache, msh_cache = {}, {}

    def plain(cls):
        if cls not in odf_cache:
            ok, geo, sc = False, None, 1.0
            if not MERGE_KEEP.search(cls) and not cls.lower().startswith(world["name"].lower() + MERGE_TAG):
                op = _find_ci(odf_dir, cls + ".odf")
                if os.path.exists(op):
                    ok, geo, sc = _odf_plain(op)
                if ok:
                    mp = _find_ci(msh_dir, geo + ".msh")
                    if not os.path.exists(mp) or os.path.exists(mp + ".option") and \
                            re.search(r"-(bump|keepall|vertexlighting|softskin)", open(mp + ".option").read(), re.I):
                        ok = False
            odf_cache[cls] = (ok, geo, sc)
        return odf_cache[cls]

    # candidates per file
    files = []
    for fp in _world_object_files(world):
        text, enc = _read(fp)
        cands = []
        for mo in _OBJ_RE.finditer(text):
            name, cls, seq = mo.group(1), mo.group(2), int(mo.group(3))
            body = mo.group(0)
            inner = body[body.find("{") + 1:body.rfind("}")]
            if name.lower() in scripted or any(ln.strip() and not _STD_CHILD.match(ln) for ln in inner.splitlines()):
                continue
            if not plain(cls)[0]:
                continue
            rm, pm = _ROT_RE2.search(body), _POS_RE.search(body)
            if not rm or not pm:
                continue
            rot = tuple(float(rm.group(i)) for i in range(1, 5))
            pos = (float(pm.group(2)), float(pm.group(3)), float(pm.group(4)))
            cands.append(dict(span=mo.span(), name=name, cls=cls, seq=seq, rot=rot, pos=pos))
        files.append(dict(path=fp, text=text, enc=enc, cands=cands))
    ncand = sum(len(f["cands"]) for f in files)
    if not ncand:
        log("   %s %d world objects, but none are plain props MSHIFY can merge" % (yellow("!"), total))
        return 0

    def plan(size):
        groups = []
        for fi, f in enumerate(files):
            cells = {}
            for c in f["cands"]:
                k = (int(math.floor(c["pos"][0] / size)), int(math.floor(c["pos"][2] / size)))
                cells.setdefault(k, []).append(c)
            for k, members in cells.items():
                if len(members) > 1:
                    groups.append((fi, k, members))
        return groups, total - sum(len(g[2]) - 1 for g in groups)
    size = cell or 24.0
    groups, after = plan(size)
    while not cell and after > target and size < 4096:
        size *= 1.5
        groups, after = plan(size)
    log("   %s %d world objects (target %d): %d plain props -> %d chunk model(s) of about %.0f m - %d objects after"
        % (cyan("i"), total, target, sum(len(g[2]) for g in groups), len(groups), size, after))
    if after > target:
        log("   %s still %d objects - the rest are doors, destructibles, scripted or special objects" % (yellow("!"), after))
    if dry or not groups:
        return 0
    # back up everything that changes
    bdir = backup_dir(wdir, "_mshify_merge_backup")
    os.makedirs(bdir, exist_ok=True)
    for f in files:
        b = os.path.join(bdir, os.path.basename(f["path"]))
        if not os.path.exists(b):
            shutil.copy2(f["path"], b)
    made = 0
    by_file = {}
    for fi, k, members in groups:
        by_file.setdefault(fi, []).append((k, members))
    for fi, glist in by_file.items():
        f = files[fi]
        stem = re.sub(r"\W", "", os.path.splitext(os.path.basename(f["path"]))[0])
        remove, add = [], []
        tag_ = stem[len(world["name"]):].strip("_") if stem.lower().startswith(world["name"].lower()) else stem
        nxt = 1
        for gi, (k, members) in enumerate(sorted(glist)):
            while True:
                cname = re.sub(r"_+", "_", "%s%s_%s_%d" % (world["name"], MERGE_TAG, tag_ or "base", nxt)).lower()
                nxt += 1
                if not os.path.exists(_find_ci(msh_dir, cname + ".msh")):
                    break
            mats, mat_key, vis, col, prims = [], {}, {}, {}, []
            used = []
            cx = sum(m["pos"][0] for m in members) / len(members)
            cy = min(m["pos"][1] for m in members)
            cz = sum(m["pos"][2] for m in members) / len(members)
            C = (cx, cy, -cz)
            for mem in members:
                ok, geo, sc = plain(mem["cls"])
                mp = _find_ci(msh_dir, geo + ".msh")
                if mp not in msh_cache:
                    try:
                        msh_cache[mp] = _msh_parts(mp)
                    except Exception:
                        msh_cache[mp] = None
                parts = msh_cache[mp]
                if not parts or parts["anim"] or not parts["visible"]:
                    continue
                R, P = _wld_to_msh_space(mem["rot"], mem["pos"])
                remap = {}
                for i, md in enumerate(parts["materials"]):
                    kb = md.serialize()
                    if kb not in mat_key:
                        mat_key[kb] = len(mats)
                        mats.append(md)
                    remap[i] = mat_key[kb]

                def bake(dst, plist, use_mat=True):
                    for segs, (MR, Mt) in plist:
                        A = _m3m(R, [[MR[i][j] * sc for j in range(3)] for i in range(3)])
                        tt = _m3v(R, tuple(x * sc for x in Mt))
                        off = (tt[0] + P[0] - C[0], tt[1] + P[1] - C[1], tt[2] + P[2] - C[2])
                        for mi, pos, nrm, uv, cl, tris in segs:
                            key = remap.get(mi, 0) if use_mat else 0
                            lst = dst.setdefault(key, [])
                            wp = [tuple(a + b for a, b in zip(_m3v(A, p), off)) for p in pos]
                            wn = []
                            for n_ in nrm:
                                v = _m3v(A, n_)
                                l_ = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
                                wn.append((v[0] / l_, v[1] / l_, v[2] / l_))
                            for a, b, c in tris:
                                lst.append(tuple((wp[i], wn[i], uv[i], cl[i] if cl else None) for i in (a, b, c)))
                bake(vis, parts["visible"])
                bake(col, parts["collision"])
                for md, (MR, Mt) in parts["prims"]:
                    A = _m3m(R, [[MR[i][j] * sc for j in range(3)] for i in range(3)])
                    tt = _m3v(R, tuple(x * sc for x in Mt))
                    prims.append((md, (A, (tt[0] + P[0] - C[0], tt[1] + P[1] - C[1], tt[2] + P[2] - C[2]))))
                used.append(mem)
            if len(used) < 2 or not vis:
                continue
            _merge_write(os.path.join(msh_dir, cname + ".msh"), cname, mats, vis, col, prims)
            write_odf(os.path.join(odf_dir, cname + ".odf"), cname)
            remove += [m["span"] for m in used]
            add.append('Object("%s", "%s", %d)\n{\n\tChildRotation(0.000000, -0.000000, 1.000000, -0.000000);\n'
                       '\tChildPosition(%.6f, %.6f, %.6f);\n\tTeam(0);\n\tNetworkId(-1);\n}\n\n'
                       % (cname + "_1", cname, min(m["seq"] for m in used), C[0], C[1], -C[2]))
            made += 1
        if not add:
            continue
        text = f["text"]
        for s, e in sorted(remove, reverse=True):
            text = text[:s] + text[e:]
        text = text.rstrip() + "\n\n" + "".join(add)
        _write(f["path"], text, f["enc"])
        log("   %s %s: %d props -> %d chunk model(s)" % (green("✔"), os.path.basename(f["path"]), len(remove), len(add)))
    after = count_world_objects(world)
    log("   %s world objects now: %d%s  %s" % (green("✔") if after <= target else yellow("!"), after,
                                               "" if after <= target else " (still over %d)" % target,
                                               grey("(originals: %s)" % bdir)))
    log(grey("     the merged props keep their own .msh / .odf; undo restores the .wld / .lyr from the backup"))
    return made


def unmerge_props(world, log):
    bdir = backup_dir(world["wld_dir"], "_mshify_merge_backup")
    if not os.path.isdir(bdir):
        log(grey("   - nothing to undo (no merge backup)"))
        return 0
    n = 0
    for f in os.listdir(bdir):
        dst = os.path.join(world["wld_dir"], f)
        shutil.copy2(os.path.join(bdir, f), dst)
        n += 1
    for d, ext in ((os.path.join(world["root"], "msh"), ".msh"), (os.path.join(world["root"], "odf"), ".odf")):
        for f in os.listdir(d) if os.path.isdir(d) else []:
            if f.lower().startswith((world["name"] + MERGE_TAG + "_").lower()) and f.lower().endswith(ext):
                os.remove(os.path.join(d, f))
    shutil.rmtree(bdir, ignore_errors=True)
    log("   %s merge undone: %d world file(s) restored" % (green("✔"), n))
    return n


def repair_layers(world, log):
    """Layer names in the .ldx that carry the world name (Layer("CAT_2") -> WorldEdit / ZeroEditor look for
    CAT_CAT_2.lyr): when <world>_<layer>.lyr is missing but <layer>.lyr exists, the layer is renamed to the
    name without the world prefix, in the .ldx, the world .req and the .mrq files; the empty files the editor
    made for the wrong name are removed."""
    wdir, w = world["wld_dir"], world["name"]
    files = {f.lower(): f for f in os.listdir(wdir)}
    ldx = files.get((w + ".ldx").lower())
    if not ldx:
        return []
    text, enc = _read(os.path.join(wdir, ldx))
    fixed = []
    for lay in dict.fromkeys(re.findall(r'Layer\("([^"]+)"', text)):
        if lay.startswith("["):
            continue
        want = ("%s_%s.lyr" % (w, lay)).lower()
        if want in files:
            continue
        if lay.lower().startswith(w.lower() + "_") and (lay + ".lyr").lower() in files:
            new = lay[len(w) + 1:]
            text = re.sub(r'Layer\("%s"' % re.escape(lay), 'Layer("%s"' % new, text)
            fixed.append((lay, new))
    if not fixed:
        return []
    _backup(os.path.join(wdir, ldx))
    _write(os.path.join(wdir, ldx), text, enc)
    for f in list(files.values()):
        low = f.lower()
        if low.endswith((".req", ".mrq")):
            p = os.path.join(wdir, f)
            t, e = _read(p)
            t2 = t
            for old, new in fixed:
                t2 = re.sub(r'"%s_%s"' % (re.escape(w), re.escape(old)), '"%s_%s"' % (w, new), t2, flags=re.I)
            if t2 != t:
                _backup(p)
                _write(p, t2, e)
        for old, new in fixed:
            if low.startswith(("%s_%s." % (w, old)).lower()):
                p = os.path.join(wdir, f)
                try:
                    if os.path.getsize(p) <= 64:
                        os.remove(p)
                    else:
                        os.replace(p, p + ".mshify.bak")
                except OSError:
                    pass
    log("   %s layer names fixed (the editor looked for %s): %s" % (
        green("✔"), ", ".join("%s_%s.lyr" % (w, o) for o, _ in fixed), ", ".join("%s -> %s" % f for f in fixed)))
    return fixed


def drop_low_duplicates(world, log):
    """Distance stand-ins (X_low / X_lowres / X_lod1 ... placed on top of X, the game swaps them by distance):
    SWBF2 draws both on top of each other, so the stand-in is removed where the full model sits."""
    removed = []
    for fp in _world_object_files(world):
        text, enc = _read(fp)
        objs = []
        for mo in _OBJ_RE.finditer(text):
            pm = _POS_RE.search(mo.group(0))
            if pm:
                objs.append((mo.span(), mo.group(1), mo.group(2).lower(),
                             (float(pm.group(2)), float(pm.group(3)), float(pm.group(4)))))
        full = {}
        for sp, n, c, p in objs:
            full.setdefault(c, []).append(p)
        cut = []
        for sp, n, c, p in objs:
            m = re.match(r"(.+?)_(low|lowres|lowrez|lod\d|lo)$", c)
            if m and any(max(abs(a - b) for a, b in zip(p, q)) < 1.0 for q in full.get(m.group(1), [])):
                cut.append(sp)
                removed.append(n)
        if cut:
            _backup(fp)
            for s, e in sorted(cut, reverse=True):
                text = text[:s] + text[e:]
            _write(fp, text, enc)
    if removed:
        log("   %s %d distance stand-in(s) removed (the full model is at the same spot): %s" % (
            green("✔"), len(removed), ", ".join(removed[:6]) + (" ..." if len(removed) > 6 else "")))
    return removed



UNNAME_LIST = "_mshify_unnamed.json"
UNNAME_AT = 900                 # more world objects than this: plain props get a blank name


def _prop_class(odf_path):
    """ClassLabel = "prop" (a static prop, not a building / door / turret / CP ...)."""
    try:
        text, _ = _read(odf_path)
    except OSError:
        return False
    m = re.search(r'^\s*ClassLabel\s*=\s*"?(\w+)', text, re.I | re.M)
    return bool(m and m.group(1).lower() == "prop" and not re.search(r"^\s*ClassParent\s*=", text, re.I | re.M))


def unname_props(world, log, dry=False):
    """SWBF2 only creates the first ~1024 (2048 with BF2GameExt) NAMED world objects - the rest are not loaded.
    Objects with a blank name are not counted, so plain props get Object("", ...). Names stay on objects
    that are not plain props (doors, turrets, CPs, destructibles ...) and on names the mission scripts use.
    The names are saved in _mshify_unnamed.json so world-unname --undo puts them back."""
    root = world["root"]
    odf_dir = os.path.join(root, "odf")
    scripted = _script_names(world)
    cache = {}

    def is_prop(cls):
        if cls not in cache:
            ok = False
            if not MERGE_KEEP.search(cls):
                op = _find_ci(odf_dir, cls + ".odf")
                ok = os.path.exists(op) and _prop_class(op)
            cache[cls] = ok
        return cache[cls]

    lp = os.path.join(root, UNNAME_LIST)
    try:
        with open(lp, encoding="utf-8") as f:
            saved = json.load(f)
    except Exception:
        saved = {}
    total = named = done = 0
    for fp in _world_object_files(world):
        text, enc = _read(fp)
        out, last, n_here = [], 0, 0
        rec = saved.setdefault(os.path.basename(fp).lower(), {})
        for mo in _OBJ_RE.finditer(text):
            total += 1
            name, cls, seq = mo.group(1), mo.group(2), mo.group(3)
            if not name:
                continue
            if name.lower() in scripted or not is_prop(cls):
                named += 1
                continue
            hs = mo.start(1) - 1                   # the opening quote of the name
            out.append(text[last:hs])
            out.append('""')
            last = mo.end(1) + 1
            rec[seq] = name
            n_here += 1
        if n_here and not dry:
            out.append(text[last:])
            _backup(fp)
            _write(fp, "".join(out), enc)
        done += n_here
    if not dry and done:
        with open(lp, "w", encoding="utf-8") as f:
            json.dump(saved, f, indent=1)
    log("   %s %d world objects: %d plain props %s a blank name, %d keep their name%s" % (
        green("✔") if done else grey("-"), total, done, "would get" if dry else "now have", named,
        "" if named <= 1024 else yellow("  (still over 1024 named - check the list above)")))
    return done


def rename_props(world, log):
    """Undo unname_props: give the props their names back (by their sequence number)."""
    lp = os.path.join(world["root"], UNNAME_LIST)
    try:
        with open(lp, encoding="utf-8") as f:
            saved = json.load(f)
    except Exception:
        log("   %s nothing to undo - no %s" % (yellow("!"), UNNAME_LIST))
        return 0
    back = [0]
    for fp in _world_object_files(world):
        rec = saved.get(os.path.basename(fp).lower()) or {}
        if not rec:
            continue
        text, enc = _read(fp)

        def sub(m):
            nm = rec.get(m.group(3))
            if m.group(1) or nm is None:
                return m.group(0)
            back[0] += 1
            return 'Object("%s", "%s", %s)' % (nm, m.group(2), m.group(3))
        text2 = re.sub(r'^Object\("([^"]*)",\s*"([^"]*)",\s*(-?\d+)\)', sub, text, flags=re.M)
        if text2 != text:
            _backup(fp)
            _write(fp, text2, enc)
    log("   %s %d prop name(s) put back" % (green("✔"), back[0]))
    return back[0]


def cmd_world_unname(a):
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    log = Log()
    log(bold(" ▶ %s  -  props with a blank name (not counted in SWBF2's named object limit)" % world["name"]))
    repair_layers(world, log)
    if a.undo:
        rename_props(world, log)
    else:
        unname_props(world, log, a.dry_run)
    log(bold(green(" ✔ Done")))
    return 0


RENAME_TEXT_EXT = {".wld", ".lyr", ".ldx", ".req", ".mrq", ".sky", ".fx", ".lgt", ".pth", ".rgn", ".hnt", ".bar",
                   ".bnd", ".pln", ".anm", ".msr", ".prp", ".pvs", ".cus", ".dcl", ".grp", ".blk", ".lua", ".odf",
                   ".json", ".worldedit", ".snd", ".mus", ".sfx", ".asfx", ".stm", ".tsr", ".lll", ".enc", ".cin",
                   ".lrg", ".ter.option", ".prp"}
RENAME_SKIP_DIRS = {"msh", "munged", "_mshify_merge_backup"}


def _rename_token(old):
    # the world id as a word: not inside a number (52.018 / 2018 / -018) or another name (rep_018_amb, TAT018)
    return re.compile(r"(?<![\w.\-])%s(?![0-9])" % re.escape(old), re.I)


def _rename_text(text, old, new, lua=False):
    tok = _rename_token(old)
    if not lua:
        return tok.sub(new, text)
    out = []
    for ln in text.splitlines(True):
        # sound banks / streams keep their names: they are inside the munged sound .lvl
        out.append(ln if re.search(r"sound|audio|music", ln, re.I) else tok.sub(new, ln))
    return "".join(out)


def _rename_file_name(fname, old, new):
    """018.wld / 018_conquest.lyr / 018c_con.lua / 018g_wave.req -> NAR...; other names stay."""
    m = re.match(r"%s(?=[._]|[a-z]{1,2}_)" % re.escape(old), fname, re.I)
    return new + fname[len(old):] if m else fname


def _is_text(path):
    low = path.lower()
    if not any(low.endswith(e) for e in RENAME_TEXT_EXT):
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        return False
    return b"\0" not in head


def _rewrite(path, old, new, log_list, lua=False, scope_only=False):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return False
    text, enc = None, None
    for e in ("utf-8", "cp1252", "latin-1"):
        try:
            text, enc = raw.decode(e), e
            break
        except UnicodeDecodeError:
            continue
    if scope_only:
        t2 = re.sub(r'(Scope\(\s*")%s("\s*\))' % re.escape(old), r"\g<1>%s\2" % new, text, flags=re.I)
    else:
        t2 = _rename_text(text, old, new, lua)
    if t2 == text:
        return False
    log_list.append(path)
    return t2, enc


def world_rename(world_dir, new, log, dry=False):
    """Rename a world (Worlds\\018 -> Worlds\\NAR) and everything in the data folder that points at it:
    the world's files and their contents, Common\\scripts\\<id>, Common\\mission\\<id>*.req, Common\\mission.req,
    addme\\addme.lua and the Scope("<id>") of the localize files. Sound banks keep their names."""
    world = find_world(world_dir)
    if not world:
        log(red("   No .wld found in %s" % world_dir))
        return 2
    root = world["root"]
    old = os.path.basename(os.path.normpath(root))
    if not re.match(r"^[A-Za-z0-9]{3}$", new):
        log(red("   The new name must be 3 letters / numbers (SWBF2 world ids are 3 long): %s" % new))
        return 2
    worlds = os.path.dirname(os.path.normpath(root))
    data = os.path.dirname(worlds)
    dest = os.path.join(worlds, new)
    if os.path.exists(dest) and os.path.normcase(dest) != os.path.normcase(root):
        log(red("   %s already exists" % dest))
        return 2
    log(bold(cyan(" ▶ rename world %s  ->  %s   (%s)" % (old, new, data))))
    edits, renames = [], []          # (path, text, enc) / (src, dst)

    def plan_file(p, lua=False, scope_only=False):
        if _is_text(p) or scope_only:
            r = _rewrite(p, old, new, [], lua or p.lower().endswith(".lua"), scope_only)
            if r:
                edits.append((p, r[0], r[1]))

    # the world folder
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d.lower() not in RENAME_SKIP_DIRS]
        for f in fns:
            if f.lower().endswith(".mshify.bak") or f.upper().startswith("MSHIFY_"):
                continue
            p = os.path.join(dp, f)
            plan_file(p)
            nf = _rename_file_name(f, old, new)
            if nf != f:
                renames.append((p, os.path.join(dp, nf)))
    # Common\scripts\<id>
    sdir = _find_ci(os.path.join(data, "Common", "scripts"), old)
    if os.path.isdir(sdir):
        for f in os.listdir(sdir):
            p = os.path.join(sdir, f)
            if os.path.isfile(p):
                plan_file(p, lua=True)
                nf = _rename_file_name(f, old, new)
                if nf != f:
                    renames.append((p, os.path.join(sdir, nf)))
    # Common\mission\<id>*.req + mission.req + addme
    mdir = os.path.join(data, "Common", "mission")
    if os.path.isdir(mdir):
        for f in os.listdir(mdir):
            nf = _rename_file_name(f, old, new)
            if nf != f and f.lower().endswith(".req"):
                p = os.path.join(mdir, f)
                plan_file(p)
                renames.append((p, os.path.join(mdir, nf)))
    for rel in (("Common", "mission.req"), ("addme", "addme.lua")):
        p = os.path.join(data, *rel)
        if os.path.exists(p):
            plan_file(p, lua=rel[1].endswith(".lua"))
    ldir = os.path.join(data, "Common", "Localize")
    if os.path.isdir(ldir):
        for f in os.listdir(ldir):
            if f.lower().endswith(".cfg"):
                plan_file(os.path.join(ldir, f), scope_only=True)
    dir_moves = [(root, dest)]
    if os.path.isdir(sdir):
        dir_moves.append((sdir, os.path.join(os.path.dirname(sdir), new)))

    for p, _, _ in edits:
        log("   ~ %s" % os.path.relpath(p, data))
    for a_, b_ in renames:
        log("   > %s  ->  %s" % (os.path.relpath(a_, data), os.path.basename(b_)))
    for a_, b_ in dir_moves:
        log("   > %s\\  ->  %s\\" % (os.path.relpath(a_, data), os.path.basename(b_)))
    if dry:
        log(grey("   (dry run - nothing changed)"))
        return 0
    stamp = os.path.join(root, "_mshify_rename_backup")
    os.makedirs(stamp, exist_ok=True)
    import shutil as _sh
    for p, text, enc in edits:
        bk = os.path.join(stamp, os.path.relpath(p, data).replace(os.sep, "__"))
        if not os.path.exists(bk):
            _sh.copy2(p, bk)
        with open(p, "w", encoding=enc, errors="replace", newline="") as f:
            f.write(text)
    for a_, b_ in renames:
        if os.path.exists(b_):
            log(yellow("   ! %s already exists - %s left as it is" % (os.path.basename(b_), os.path.basename(a_))))
            continue
        os.replace(a_, b_)
    with open(os.path.join(root, "_mshify_rename.json"), "w", encoding="utf-8") as f:
        json.dump({"old": old, "new": new, "edited": [os.path.relpath(p, data) for p, _, _ in edits],
                   "renamed": [[os.path.relpath(a_, data), os.path.relpath(b_, data)] for a_, b_ in renames]},
                  f, indent=1)
    for a_, b_ in dir_moves:
        try:
            os.rename(a_, b_)
        except OSError as e:
            log(red("   ! could not rename %s -> %s: %s (close WorldEdit / Explorer windows on it and run again)"
                    % (a_, b_, e)))
            return 1
    log(green("   ✔ %d file(s) edited, %d renamed - the world is now %s" % (len(edits), len(renames), dest)))
    log(grey("   The old munged %s files in _LVL_PC\\%s and the game's addon folder can be deleted; munge %s."
             % (old, old, new)))
    log(grey("   Originals of the edited files: %s" % os.path.join(dest, "_mshify_rename_backup")))
    return 0



# ==========================================================================
# World template: the files a stock world has around its .wld (terrain, sky + dome, fx, req, layers / game
# modes, boundary ...) made for a converted world, from a stock world1 folder (e.g. assets\worlds\GEO\world1)
# ==========================================================================
STOCK_TEMPLATES = {"geo": ("GEO", "world1"), "tat": ("TAT", "world1"), "kam": ("KAM", "world1"), "kas": ("KAS", "world2"),
                   "nab": ("NAB", "world1"), "yav": ("YAV", "world1"), "end": ("END", "world1"), "hot": ("HOT", "world1")}


def _template_dir(t):
    t = (t or "geo").strip().strip('"')
    if os.path.isdir(t):
        return t
    k = t.lower()[:3]
    roots = [r"C:\BF2_ModTools\assets\worlds", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                             "assets", "worlds")]
    for r in roots:
        sub, wd = STOCK_TEMPLATES.get(k, (t.upper(), "world1"))
        for w in (wd, "world1", "world2"):
            d = os.path.join(r, sub, w)
            if os.path.isdir(d) and any(f.lower().endswith(".wld") for f in os.listdir(d)):
                return d
    return None


def _ter_names(path):
    try:
        with open(path, "rb") as f:
            head = f.read(184 + 1 + 1024)
        hv = TER_HEADER.unpack_from(head, 0)
        o = 184 + (1 if hv[1] == 22 else 0)
        return (list(hv[7:23]), [x % 12 for x in hv[23:39]], list(hv[39:55]),
                [head[o + i * 32:o + i * 32 + 32].split(b"\0")[0] for i in range(32)])
    except Exception:
        return [0.1] * 16, [0] * 16, [0.0] * 16, [b""] * 32


def write_flat_ter(path, height, half_size, tex=None, L=256):
    """A flat SWBF2 .ter at `height` m covering +-half_size m (terrain + foliage on), textured like `tex`."""
    scales, axes, rot, names = tex or ([0.1] * 16, [0] * 16, [0.0] * 16, [b""] * 32)
    g = max(1.0, math.ceil(half_size * 2.0 / L))
    half = L // 2
    hs = max(0.01, abs(height) / 30000.0)
    hv = int(round(height / hs))
    out = bytearray(TER_HEADER.pack(b"TERR", 22, -half, -half, half, half, 164, *scales, *axes, *rot,
                                    hs, float(g), 0, L, 2))
    out.append(0b101)
    for nm in names:
        out += nm[:31].ljust(32, b"\0")
    out += bytes(16 * 68) + bytes(16 * 32) + struct.pack("<iii", 0, 0, 0)
    out += struct.pack("<h", hv) * (L * L)
    out += b"\xff" * (L * L * 4) * 2
    w = bytearray(L * L * 16)
    w[0::16] = b"\xff" * (L * L)
    out += w
    cn = L // 4
    out += struct.pack("<h", hv) * (cn * cn) * 2
    out += struct.pack("<I", 1) * (cn * cn)
    out += bytes(512 * 512 // 2) + bytes(262144 + 131072) + struct.pack("<II", 4, 0)
    with open(path, "wb") as f:
        f.write(out)
    return g * L


def _empty_layer_text(name, mode):
    return ("Version(3);\nSaveType(0);\n\nLightName(\"%s_%s.LGT\");\nControllerManager(\"StandardCtrlMgr\");\n\n"
            "WorldExtents()\n{\n\tMin(0.000000, 0.000000, 0.000000);\n\tMax(0.000000, 0.000000, 0.000000);\n}\n\n"
            "NextSequence(1);\n\n" % (name, mode))


def _boundary_pth(name, x0, x1, z0, z1, y):
    nodes = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    nd = "".join("\t\tNode()\n\t\t{\n\t\t\tPosition(%f, %f, %f);\n\t\t\tKnot(0.000000);\n\t\t\tData(0);\n"
                 "\t\t\tTime(1.000000);\n\t\t\tPauseTime(0.000000);\n\t\t\tRotation(1.000000, 0.000000, 0.000000, "
                 "0.000000);\n\t\t\tProperties(0)\n\t\t\t{\n\t\t\t}\n\t\t}\n\n" % (x, y, z) for x, z in nodes)
    return ("Version(10);\nPathCount(1);\n\nPath(\"boundary1\")\n{\n\tData(0);\n\tPathType(2);\n\tPathSpeedType(0);\n"
            "\tPathTime(0.000000);\n\tOffsetPath(0);\n\tSplineType(\"Hermite\");\n\n\tProperties(0)\n\t{\n\t}\n\n"
            "\tNodes(%d)\n\t{\n%s\t}\n}\n\n" % (len(nodes), nd))


def world_template(world, tdir, modes, log, ter_height=None):
    """Give a converted world the stock world files of a template world1 folder (renamed to the world)."""
    import shutil as _sh
    name, wdir = world["name"], world["wld_dir"]
    twld = sorted(f for f in os.listdir(tdir) if f.lower().endswith(".wld"))
    tname = os.path.splitext(twld[0])[0]
    tl = tname.lower()
    have = {f.lower() for f in os.listdir(wdir)}
    made = []

    def put(fn, text):
        p = os.path.join(wdir, fn)
        if os.path.exists(p):
            _backup(p)
        _write(p, text)
        made.append(fn)
    # 1. the template's own resources (terrain / sky textures, dome models + their .option files, also the PC\\
    #    folder's): copied with their names, since the .ter / .sky name them; only <template>_map becomes <world>_map
    res = 0
    for sub in ("", "PC"):
        src_dir = os.path.join(tdir, sub) if sub else tdir
        if sub:
            hit = [d for d in os.listdir(tdir) if d.lower() == "pc" and os.path.isdir(os.path.join(tdir, d))]
            if not hit:
                continue
            src_dir = os.path.join(tdir, hit[0])
        dst_dir = os.path.join(wdir, "PC") if sub else wdir
        os.makedirs(dst_dir, exist_ok=True)
        there = {f.lower() for f in os.listdir(dst_dir)}
        for f in sorted(os.listdir(src_dir)):
            fl = f.lower()
            if not os.path.isfile(os.path.join(src_dir, f)) or not fl.endswith((".tga", ".msh", ".option")) or \
                    fl.endswith((".ter.option", ".msh.option")) and fl.startswith(tl + "."):
                continue
            dst = f
            if fl.startswith(tl + "_map."):
                dst = name + f[len(tname):]
            if dst.lower() not in there:
                _sh.copy2(os.path.join(src_dir, f), os.path.join(dst_dir, dst))
                res += 1
    log("   %s %d terrain / sky textures and dome models from %s" % (green("✔"), res, tdir))
    # 2. sky: the template's .sky; dome models it names that are not here come from the template's msh folder
    tsky = [f for f in os.listdir(tdir) if f.lower() == tl + ".sky"]
    if tsky:
        sky, _ = _read(os.path.join(tdir, tsky[0]))
        tmsh = os.path.join(os.path.dirname(tdir), "msh")
        domes = re.findall(r'DomeModel\(\)\s*\{[^{}]*Geometry\("([^"]+)"\)', sky)   # (SkyObject ships come from the sides)
        for geo in sorted(set(domes)):
            if os.path.exists(os.path.join(wdir, geo + ".msh")):
                continue
            src = os.path.join(tmsh, geo + ".msh")
            if os.path.isfile(src):
                _sh.copy2(src, os.path.join(wdir, geo + ".msh"))
                for t in set(re.findall(rb"([A-Za-z0-9_ \-]+\.tga)", open(src, "rb").read())):
                    t = t.decode("latin-1")
                    for d in (tmsh, tdir):
                        if os.path.isfile(os.path.join(d, t)) and not os.path.exists(os.path.join(wdir, t)):
                            _sh.copy2(os.path.join(d, t), os.path.join(wdir, t))
                            if os.path.isfile(os.path.join(d, t + ".option")):
                                _sh.copy2(os.path.join(d, t + ".option"), os.path.join(wdir, t + ".option"))
            else:                                       # not found anywhere: drop that dome model
                sky = re.sub(r'DomeModel\(\)\s*\{[^{}]*Geometry\("%s"\)[^{}]*\}' % re.escape(geo), "", sky)
                log(grey("     dome model %s not found - left out of the .sky" % geo))
        put(name + ".sky", sky)
    for ext in (".fx", ".cus", ".dcl", ".enc", ".lrg"):
        t = [f for f in os.listdir(tdir) if f.lower() == tl + ext]
        if t and (name + ext).lower() not in have:
            put(name + ext, _read(os.path.join(tdir, t[0]))[0])
            if ext == ".fx":                            # the effect textures it names (fog clouds ...)
                tmsh = os.path.join(os.path.dirname(tdir), "msh")
                for tx in set(re.findall(r'Texture\("([^"]+)"\)', _read(os.path.join(tdir, t[0]))[0])):
                    for d in (tdir, tmsh):
                        src = os.path.join(d, tx + ".tga")
                        if os.path.isfile(src) and not os.path.exists(os.path.join(wdir, tx + ".tga")):
                            _sh.copy2(src, os.path.join(wdir, tx + ".tga"))
    # 3. where the level is: object positions (the ones left at the origin are pre-placed parts)
    text, _ = _read(world["wld"])
    P = [[float(v) for v in m.group(0)[14:-1].split(",")] for m in re.finditer(r"ChildPosition\([^)]*\)", text)]
    P = [p for p in P if abs(p[0]) + abs(p[1]) + abs(p[2]) > 1e-3] or [[0.0, 0.0, 0.0]]

    def pct(vals, q):
        vals = sorted(vals)
        return vals[min(len(vals) - 1, max(0, int(q * (len(vals) - 1))))]
    xs, ys, zs = [p[0] for p in P], [p[1] for p in P], [p[2] for p in P]
    x0, x1, z0, z1 = pct(xs, 0.02), pct(xs, 0.98), pct(zs, 0.02), pct(zs, 0.98)
    padx, padz = max(20.0, (x1 - x0) * 0.15), max(20.0, (z1 - z0) * 0.15)
    x0, x1, z0, z1 = x0 - padx, x1 + padx, z0 - padz, z1 + padz
    ground = pct(ys, 0.02)
    # 4. terrain: flat, just under the lowest objects, with the template's textures (option 8 fits it to the floors)
    tter = [f for f in os.listdir(tdir) if f.lower() == tl + ".ter"]
    tex = _ter_names(os.path.join(tdir, tter[0])) if tter else None
    terp = os.path.join(wdir, name + ".ter")
    if os.path.exists(terp):
        _backup(terp)
    h = (min(ys) - 1.0) if ter_height is None else ter_height
    across = write_flat_ter(terp, h, max(abs(x0), abs(x1), abs(z0), abs(z1)) + 50.0, tex)
    made.append(name + ".ter")
    topt = [f for f in os.listdir(tdir) if f.lower() == tl + ".ter.option"]
    if topt:
        _sh.copy2(os.path.join(tdir, topt[0]), os.path.join(wdir, name + ".ter.option"))
    log("   %s %s  %s" % (green("✔"), name + ".ter", grey("flat at %.1f m (under the lowest object), %.0f m across, "
                                                          "%s textures - option 8 'Terrain under the level' fits "
                                                          "it to the floors" % (h, across, tname))))
    # 5. the .wld header WorldEdit expects (camera, light / terrain / sky files, controller)
    if "LightName(" not in text or "Camera(" not in text:
        head = ("Version(3);\nSaveType(0);\n\nCamera(\"camera\")\n{\n\tRotation(0.924, -0.383, 0.000, 0.000);\n"
                "\tPosition(%f, %f, %f);\n\tFieldOfView(55.400);\n\tNearPlane(1.000);\n\tFarPlane(1000.000);\n"
                "\tZoomFactor(1.000);\n}\nLightName(\"%s.LGT\");\nTerrainName(\"%s.ter\");\nSkyName(\"%s.sky\");\n"
                "ScriptName(\"DummyScript.dll\");\nControllerManager(\"StandardCtrlMgr\");\n\nWorldExtents()\n{\n"
                "\tMin(0.000000, 0.000000, 0.000000);\n\tMax(0.000000, 0.000000, 0.000000);\n}\n\n" % (
                    (x0 + x1) / 2, ground + 60.0, -((z0 + z1) / 2) + 80.0, name, name, name))
        body = re.sub(r"\A\s*Version\(\d+\);\s*SaveType\(\d+\);\s*", "", text)
        body = re.sub(r'(?m)^(TerrainName|SkyName|LightName|ScriptName|ControllerManager)\("[^"]*"\);\s*\n', "", body)
        _backup(world["wld"])
        _write(world["wld"], head + body.lstrip())
        log("   %s %s  %s" % (green("✔"), os.path.basename(world["wld"]), grey("camera, LightName, TerrainName, "
                                                                            "SkyName, controller added")))
    if (name + ".lgt") not in have:
        t = [f for f in os.listdir(tdir) if f.lower() == tl + ".lgt"]
        if t:
            put(name + ".LGT", _read(os.path.join(tdir, t[0]))[0])
    # 6. boundary, regions, hints, planning (empty / around the level), layers and game modes
    put(name + ".pth", _boundary_pth(name, x0, x1, z0, z1, ground))
    put(name + ".bnd", 'Boundary()\n{\n\tPath("boundary1");\n}\n')
    for ext, t in ((".rgn", "Version(1);\nRegionCount(0);\n"), (".hnt", ""), (".pln", "")):
        if (name + ext).lower() not in have:
            put(name + ext, t)
    modes = [m for m in modes if m]
    lay = ['Layer("[Base]", 0, 8)\n{\n\tDescription("");\n}\n']
    gm = ['GameMode("Common")\n{\n\tLayer(0);\n}\n']
    for i, m in enumerate(modes, 1):
        lay.append('Layer("%s", %d, 0)\n{\n\tDescription("");\n}\n' % (m, i))
        gm.append('GameMode("%s")\n{\n\tLayer(%d);\n}\n' % (m.lower(), i))
        lp = os.path.join(wdir, "%s_%s.lyr" % (name, m))
        if not os.path.exists(lp):
            put("%s_%s.lyr" % (name, m), _empty_layer_text(name, m))
        for ext, t in ((".LGT", ""), (".PTH", "Version(10);\nPathCount(0);\n"), (".RGN", "Version(1);\nRegionCount(0);\n"),
                       (".HNT", "")):
            if not os.path.exists(os.path.join(wdir, "%s_%s%s" % (name, m, ext))):
                put("%s_%s%s" % (name, m, ext), t)
        put("%s_%s.mrq" % (name, m.lower()), 'ucft\n{\n\tREQN\n\t{\n\t\t"congraph"\n\t\t"%s_%s"\n\t}\n\tREQN\n\t{\n'
            '\t\t"world"\n\t\t"%s_%s"\n\t}\n}\n' % (name, m.lower(), name, m))
    put(name + ".ldx", "Version(1);\nNextID(%d);\n\n%s\n\n%s\n" % (len(modes) + 1, "\n".join(lay), "\n".join(gm)))
    put(name + ".LLL", "Version(1);\nNextID(1);\n\nGroup(\"Last Loaded\")\n{\n%s}\n" %
        "".join('\tLayer("%s");\n' % m for m in modes))
    put(name + ".grp", "Version(1);\nNextID(1);\n\nGroup(\"[Base]\", 0, 8)\n{\n\tLayer(\"[Base]\", 0);\n%s}\n" %
        "".join('\tLayer("%s", %d);\n' % (m, i) for i, m in enumerate(modes, 1)))
    req = ['ucft\n{\n']
    if os.path.exists(os.path.join(wdir, name + "_map.tga")) or os.path.exists(os.path.join(wdir, "PC", name + "_map.tga")):
        req.append('\tREQN\n\t{\n\t\t"texture"\n\t\t"%s_map"\n\t}\n' % name)
    for kind in ("path", "congraph", "envfx", "world", "boundary"):
        req.append('\tREQN\n\t{\n\t\t"%s"\n\t\t"%s"\n\t}\n' % (kind, name))
    if modes:
        req.append('\tREQN\n\t{\n\t\t"lvl"\n%s\t}\n' % "".join('\t\t"%s_%s"\n' % (name, m.lower()) for m in modes))
    req.append("}\n")
    put(name + ".req", "".join(req))
    log("   %s %d world files: .sky .fx .req .ldx .pth (boundary round the level) .bnd .rgn .hnt .pln, "
        "layers + .mrq for %s" % (green("✔"), len(made), ", ".join(modes) or "no game modes"))
    return made


def cmd_world_template(a):
    log = Log()
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    tdir = _template_dir(a.template)
    if not tdir:
        print(red("   Template world not found: %s (give a stock world1 folder, e.g. "
                  "C:\\BF2_ModTools\\assets\\worlds\\GEO\\world1)" % a.template))
        return 2
    log(bold(cyan(" ▶ %s  ←  template %s" % (world["name"], tdir))))
    world_template(world, tdir, [m.strip() for m in (a.modes or "").split(",")], log,
                   None if a.ter_height in ("", "auto") else float(a.ter_height))
    log("   Changed files keep a copy as <file>.mshify.bak (first time only).")
    log(bold(green(" ✔ Done - open %s in WorldEdit" % world["wld"])))
    log.save(os.path.join(world["root"], "MSHIFY_template_log.txt"))
    return 0


def cmd_world_rename(a):
    log = Log()
    rc = world_rename(a.world, a.new, log, a.dry_run)
    log(bold(green(" ✔ Done")) if rc == 0 else "")
    return rc


# ---------------------------------------------------------------------------------------------------------
# textures from a folder of loose textures (Endor DLC: the 360 pack has no texture data for its materials)
TEX_ROLE = {"diffuse": ("_c", "_d", "_diffuse", "_col", ""), "normal": ("_n", "_normal", "_nrm"),
            "spec": ("_sir", "_sira", "_s", "_spec")}


def _mat_base(name):
    """Game_DLC_Levels_Endor_Materials_END_Gantries_01_material -> END_Gantries_01"""
    n = re.sub(r"(_material|_mat|_matt)$", "", name, flags=re.I)
    m = re.search(r"materials?_(.+)$", n, re.I)
    if m:
        n = m.group(1)
    return n


def _tex_index(dirs):
    idx = {}
    for d in dirs:
        for r, _, fs in os.walk(d):
            for f in fs:
                st, ext = os.path.splitext(f)
                if ext.lower() in (".dds", ".tga", ".png", ".jpg", ".bmp", ".tif"):
                    idx.setdefault(st.lower(), os.path.join(r, f))
    return idx


def _tex_for(idx, base, role):
    b = base.lower()
    for sfx in TEX_ROLE[role]:
        if b + sfx in idx:
            return idx[b + sfx]
    if role != "diffuse":
        return None
    parts = b.split("_")
    bases = [b] + ["_".join(parts[:k]) for k in range(len(parts) - 1, 1, -1)]
    for bb in bases[1:]:              # END_Gantries_NoRef -> END_Gantries ...: drop trailing words
        for sfx in TEX_ROLE[role]:
            if sfx and bb + sfx in idx:
                return idx[bb + sfx]
    import difflib                    # a close name (_A / _01 / Blend ...) with a _C texture
    cands = [k for k in idx if k.endswith("_c")]
    for bb in bases[:3]:
        hit = difflib.get_close_matches(bb + "_c", cands, n=1, cutoff=0.88)
        if hit:
            return idx[hit[0]]
    return None


def _to_tga(src, folder, cache, log, keep_alpha=True):
    """Convert src to <folder>/<stem>.tga once; returns the tga file name."""
    name = os.path.splitext(os.path.basename(src))[0].lower() + ".tga"
    if name in cache:
        return cache[name]
    dst = os.path.join(folder, name)
    if not os.path.exists(dst):
        with open(src, "rb") as f:
            w, h, rgba = load_image(f.read(), src)
        alpha = keep_alpha and any(v < 250 for v in rgba[3::4])
        write_tga(dst, w, h, rgba, alpha)
    cache[name] = name
    return name


def retexture_folder(msh_dir, tex_dirs, log, only_missing=True):
    """Give materials with no texture (white.tga / missing file) the textures their material name points at."""
    idx = _tex_index(tex_dirs)
    if not idx:
        log(red("   No textures found in %s" % "; ".join(tex_dirs)))
        return 0
    log(grey("   %d textures indexed in %s" % (len(idx), "; ".join(tex_dirs))))
    have = {f.lower() for f in os.listdir(msh_dir)}
    cache, done_files, done_mats, miss = {}, 0, 0, {}
    for f in sorted(os.listdir(msh_dir)):
        if not f.lower().endswith(".msh"):
            continue
        p = os.path.join(msh_dir, f)
        try:
            rt = M.parse_bytes(open(p, "rb").read())
            m2 = M.msh2(rt)
        except Exception:
            continue
        matl = m2.find(b"MATL") if m2 is not None else None
        if matl is None:
            continue
        changed = False
        for md in matl.children:
            if md.tag != b"MATD":
                continue
            nm = md.find(b"NAME")
            t0 = md.find(b"TX0D")
            cur = (t0.string() if t0 is not None else "").lower()
            if only_missing and cur and cur != "white.tga" and cur in have:
                continue
            base = _mat_base(nm.string() if nm is not None else "")
            if cur and cur != "white.tga":
                base2 = re.sub(r"(_c|_d)$", "", os.path.splitext(cur)[0], flags=re.I)
                src = _tex_for(idx, base2, "diffuse") or _tex_for(idx, base, "diffuse")
            else:
                src = _tex_for(idx, base, "diffuse")
            if not src:
                miss[base] = miss.get(base, 0) + 1
                continue
            try:
                tex0 = _to_tga(src, msh_dir, cache, log)
            except Exception as e:
                log(yellow("   ! %s: %s" % (os.path.basename(src), e)))
                continue
            d_base = re.sub(r"(_c|_d|_diffuse|_col)$", "", os.path.splitext(os.path.basename(src))[0], flags=re.I)
            nrm = _tex_for(idx, d_base, "normal")
            tex1 = ""
            if nrm:
                try:
                    tex1 = _to_tga(nrm, msh_dir, cache, log, keep_alpha=False)
                except Exception:
                    tex1 = ""

            def setc(tag, val):
                c = md.find(tag)
                data = val.encode("latin-1") + b"\0"
                data += b"\0" * ((4 - len(data) % 4) % 4)
                if c is None:
                    md.children.append(M.Chunk(tag, data))
                else:
                    c.data = data
            setc(b"TX0D", tex0)
            if tex1:
                setc(b"TX1D", tex1)
                at = md.find(b"ATRB")
                if at is not None and len(at.data) >= 4:
                    b = bytearray(at.data)
                    b[1] = 27                       # bump map (normal map in TX1D)
                    b[0] |= 0x20                    # per-pixel lighting
                    at.data = bytes(b)
            changed = True
            done_mats += 1
        if changed:
            bak = backup_dir(msh_dir, "_msh_backup")
            os.makedirs(bak, exist_ok=True)
            if not os.path.exists(os.path.join(bak, f)):
                shutil.copy2(p, os.path.join(bak, f))
            M.save(rt, p)
            done_files += 1
    log("   %s %d material(s) in %d msh got textures (%d .tga written)" % (
        green("✔") if done_mats else yellow("!"), done_mats, done_files, len(cache)))
    if miss:
        log(yellow("   ! no texture found for %d material(s): %s" % (
            len(miss), ", ".join(sorted(miss)[:12]) + (" ..." if len(miss) > 12 else ""))))
    return done_mats


def cmd_retexture(a):
    log = Log()
    folder = a.input
    msh_dir = folder
    if not any(f.lower().endswith(".msh") for f in os.listdir(folder)):
        cand = _find_ci(folder, "msh")
        if os.path.isdir(cand):
            msh_dir = cand
    dirs = [d.strip().strip('"') for d in a.textures.split(";") if d.strip()]
    log(bold(cyan(" ▶ textures for %s" % msh_dir)))
    retexture_folder(msh_dir, dirs, log, only_missing=not a.all)
    log(bold(green(" ✔ Done")))
    log.save(os.path.join(msh_dir, "MSHIFY_retexture_log.txt"))
    return 0

def _auto_merge(world, opts, log):
    if world and getattr(opts, "unname_props", 1):
        try:
            if count_world_objects(world) > UNNAME_AT:
                log("   %s more than %d world objects - the plain props' names are stripped in the .wld" % (yellow("!"), UNNAME_AT))
                unname_props(world, log)
        except Exception as e:
            log("   %s blank prop names failed: %s  (run option 8 > Unname props, or world-unname)" % (yellow("!"), e))
    if not world or not getattr(opts, "merge_props", 1):
        return
    try:
        drop_low_duplicates(world, log)
        n = count_world_objects(world)
        if n > MERGE_TARGET:
            log("   %s %d world objects: SWBF2 only creates about 1000 (the rest are invisible in game) - "
                "merging plain props into chunk models" % (yellow("!"), n))
            merge_props(world, log)
    except Exception as e:
        log("   %s merging props failed: %s  (run option 8 > Merge props, or world-merge)" % (yellow("!"), e))


def cmd_world_merge(a):
    world = find_world(a.world)
    if not world:
        print(red("   No .wld found in %s" % a.world))
        return 2
    log = Log()
    log(bold(cyan(" ▶ %s  -  world objects" % world["name"])))
    repair_layers(world, log)
    if a.undo:
        unmerge_props(world, log)
        return 0
    if not a.dry_run:
        drop_low_duplicates(world, log)
    merge_props(world, log, a.target, a.cell or None, a.dry_run)
    return 0


def _main_guarded():
    """Run main(); if anything goes wrong, show it and keep a copy in MSHIFY_crash_log.txt instead of just closing."""
    try:
        return main()
    except SystemExit:
        raise
    except BaseException:
        import traceback
        tb = traceback.format_exc()
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "MSHIFY_crash_log.txt")
        try:
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write("\n==== %s  python %s  args: %s\n%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), sys.version.split()[0]
                                                                + (" 64-bit" if sys.maxsize > 2 ** 32 else " 32-bit"),
                                                                " ".join(sys.argv[1:]), tb))
        except OSError:
            log_path = ""
        try:
            print(red("\n   MSHIFY hit an error:"))
            print(tb)
            if log_path:
                print(yellow("   A copy is in %s - please send it over." % log_path))
        except Exception:
            pass
        return 9


if __name__ == "__main__":
    sys.exit(_main_guarded())
