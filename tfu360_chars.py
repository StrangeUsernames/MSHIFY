"""tfu360_chars.py - The Force Unleashed (Xbox 360) character packs for MSHIFY.

LevelPacks\\player\\*.actor.xml_x360.lp hold one playable costume each (the model with its rig, LODs,
materials, textures, the lightsaber and the animations it uses). This module:

  * decompresses a .lp (XCompress / LZX, the decoder in tfu360_lp_extract.py) and reads the APak inside,
    with the GPU data of every model and texture (sections B / C)
  * finds the character rigs (Scum\\characters\\PCDX\\<body>\\rigs\\<rig>\\<rig>.gto) and hand-held models
  * decodes a skinned .gto: skeleton (names, parents, bind matrices), sub-meshes with positions, normals,
    UVs and up to 4 bone weights (through each sub-mesh's bone palette), and the materials (texture paths)
  * decodes the 360 textures (tiled DXT1 / DXT3 / DXT5 / DXN / CTX1 / ARGB ...) to RGBA

Pure Python 3 (+ the LZX decoder next to it). Pillow decodes the DXT blocks when it is installed.
"""
import io
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

GTO_MAGIC = 0x29F
TSIZE = {0: 4, 1: 4, 2: 8, 3: 2, 4: 4, 5: 1, 6: 2, 7: 1}
DECL_SIZE = {0: 4, 4: 4, 5: 4, 6: 4, 8: 4, 9: 4, 11: 4, 13: 4, 14: 4, 16: 4, 1: 8, 7: 8, 10: 8, 12: 8, 15: 8, 2: 12,
             3: 16}
U_POS, U_BW, U_BI, U_NRM, U_UV, U_COL = 1, 2, 4, 8, 32, 1024


# ============================================================================== packs
def _lzx():
    import importlib
    try:
        return importlib.import_module("tfu360_lp_extract")
    except ImportError:
        raise ImportError("tfu360_lp_extract.py (the .lp decoder) must be next to mshify.py")


class Asset(object):
    __slots__ = ("id", "name", "rec", "data", "gpu", "section")

    def __init__(self):
        self.data = self.gpu = None


def parse_apak(d):
    """{lower name: Asset} from a decompressed APak (port of the TFU360 exporter's apak.go)."""
    if d[:4] != b"APak":
        raise ValueError("not an APak archive")
    u = lambda o: struct.unpack_from(">I", d, o)[0]
    files, more, names_size, table_off = u(0x08), u(0x18), u(0x1C), u(0x20)
    sec = [(u(0x24), u(0x28), u(0x2C)), (u(0x34), u(0x38), u(0x3C))]
    n_pools, pool_tab, c_off, c_size = u(0x40), u(0x44), u(0x48), u(0x4C)
    name_base = 0x50 + more
    rec_base = name_base + names_size
    size_field = 11 if u(4) >= 6 else 10
    assets = []
    for i in range(files):
        a = Asset()
        a.rec = struct.unpack_from(">16I", d, rec_base + i * 64)
        a.id = a.rec[0]
        no = name_base + a.rec[5]
        a.name = d[no:d.index(b"\0", no)].decode("latin-1")
        a.section = None
        assets.append(a)
    t = table_off
    for si, (soff, ssize, scount) in enumerate(sec):
        if scount > files:
            continue
        for _ in range(scount):
            num, off = struct.unpack_from(">2I", d, t)
            t += 16
            if num >= files:
                continue
            a = assets[num]
            start = soff + off
            size = a.rec[size_field] if si == 0 else a.rec[12]
            size = max(0, min(size, len(d) - start))
            if si == 0:
                a.data, a.section = d[start:start + size], "A"
            else:
                a.gpu = d[start:start + size]
                a.section = a.section or "B"
    if pool_tab and 0 < n_pools < 4096 and pool_tab + n_pools * 0x120 <= len(d) and c_size:
        hdr, pools = pool_tab, []
        for _ in range(n_pools):
            pools.append((u(hdr), u(hdr + 4), u(hdr + 8)))
            hdr += 0x120
        lst = hdr
        for size_, count, base in pools:
            for j in range(count):
                rid, off = struct.unpack_from(">2I", d, lst + 16 * j)
                if rid >= files:
                    continue
                a = assets[rid]
                size = a.rec[12]
                start = c_off + base + off
                if size <= 0 or start >= len(d):
                    continue
                a.gpu = d[start:min(len(d), start + size)]
            lst += 16 * count
    return {a.name.lower().replace("\\", "/"): a for a in assets}


def load_pack(path, log=None):
    L = _lzx()
    data = L.decompress_lp(path, None, log=log or (lambda s: None))
    return parse_apak(data)


def character_rigs(assets):
    """[(rig gto name)] - the costume models: characters/PCDX/<body>/rigs/<rig>/<file>.gto (no LODs, with a
    skeleton), largest first."""
    out = []
    for n, a in assets.items():
        if not n.endswith(".gto") or not re.search(r"/characters/pcdx/[^/]+/rigs/", n) or re.search(r"_lod\d", n):
            continue
        if a.data and b"Skeleton" in a.data[:4096 + len(a.data) // 8] and a.gpu:
            out.append(n)
    out.sort(key=lambda n: -len(assets[n].data))
    return out


def handheld_models(assets):
    return [n for n, a in assets.items() if n.endswith(".gto") and "/handheld/pcdx/" in n and "/fx/" not in n
            and not re.search(r"_lod\d", n) and a.gpu]


# ============================================================================== GTO
class _Prop(object):
    __slots__ = ("name", "typ", "count", "off")


class _Comp(object):
    def __init__(self, name):
        self.name, self.props = name, []

    def prop(self, n):
        for p in self.props:
            if p.name == n:
                return p
        return None


class _Obj(object):
    def __init__(self, name, protocol):
        self.name, self.protocol, self.comps = name, protocol, []

    def comp(self, n):
        for c in self.comps:
            if c.name == n:
                return c
        return None


class GTO(object):
    def __init__(self, d):
        err = None
        for ph in (12, 8):
            try:
                self._parse(d, ph)
                return
            except ValueError as e:
                err = e
        raise err

    def _parse(self, d, ph):
        if struct.unpack_from("<I", d)[0] == GTO_MAGIC:
            e = "<"
        elif struct.unpack_from(">I", d)[0] == GTO_MAGIC:
            e = ">"
        else:
            raise ValueError("gto: bad magic")
        self.e, self.d = e, d
        nstr, nobj = struct.unpack_from(e + "II", d, 4)
        p, self.strings = 20, []
        for _ in range(nstr):
            z = d.index(b"\0", p)
            self.strings.append(d[p:z].decode("latin-1"))
            p = z + 1
        S = lambda i: self.strings[i] if i < len(self.strings) else ""
        self.objs, ncs = [], []
        for _ in range(nobj):
            a, b, _c, n = struct.unpack_from(e + "4H", d, p)
            self.objs.append(_Obj(S(a), S(b)))
            ncs.append(n)
            p += 8
        nps = []
        for o, n in zip(self.objs, ncs):
            for _ in range(n):
                a, k = struct.unpack_from(e + "2H", d, p)
                c = _Comp(S(a))
                o.comps.append(c)
                nps.append((c, k))
                p += 4
        for c, k in nps:
            for _ in range(k):
                if p + ph > len(d):
                    raise ValueError("gto: truncated")
                pr = _Prop()
                pr.name = S(struct.unpack_from(e + "H", d, p)[0])
                if ph == 12:
                    size = struct.unpack_from(e + "I", d, p + 4)[0]
                    pr.typ, width = d[p + 8], d[p + 9]
                else:
                    pr.typ, width = d[p + 2], d[p + 3]
                    size = struct.unpack_from(e + "I", d, p + 4)[0]
                if pr.typ not in TSIZE:
                    raise ValueError("gto: property type %d" % pr.typ)
                pr.count = size * width
                c.props.append(pr)
                p += ph
        for c, _ in nps:
            for pr in c.props:
                pr.off = p
                p += pr.count * TSIZE[pr.typ]
        if p > len(d):
            raise ValueError("gto: data runs past the end")

    def ints(self, pr):
        if pr is None:
            return []
        fmt = {0: "i", 4: "I", 6: "H", 5: "B", 7: "B", 3: "H"}.get(pr.typ)
        if fmt is None:
            return [int(x) for x in self.floats(pr)]
        return list(struct.unpack_from(self.e + fmt * pr.count, self.d, pr.off))

    def floats(self, pr):
        if pr is None:
            return []
        fmt = {1: "f", 2: "d", 0: "i"}.get(pr.typ)
        return list(struct.unpack_from(self.e + fmt * pr.count, self.d, pr.off)) if fmt else []

    def str(self, pr):
        if pr is None or pr.typ != 4 or not pr.count:
            return ""
        i = struct.unpack_from(self.e + "I", self.d, pr.off)[0]
        return self.strings[i] if i < len(self.strings) else ""

    def strs(self, pr):
        return [self.strings[i] if i < len(self.strings) else "" for i in self.ints(pr)] if pr is not None else []

    def val(self, c, n, default=0):
        v = self.ints(c.prop(n)) if c is not None else []
        return v[0] if v else default


def _half(u):
    s, e, m = (u >> 15) & 1, (u >> 10) & 0x1F, u & 0x3FF
    if e == 0:
        v = m / 1024.0 / 16384.0
    elif e == 31:
        v = float("inf")
    else:
        v = (1.0 + m / 1024.0) * 2.0 ** (e - 15)
    return -v if s else v


def _elem(b, o, t):
    """One vertex element (big-endian) as a tuple of floats."""
    if t in (1, 2, 3):
        return struct.unpack_from(">%df" % (t + 1), b, o)
    if t == 0:
        return struct.unpack_from(">f", b, o)
    if t in (4, 8):
        return tuple(x / 255.0 for x in b[o:o + 4])            # raw bytes in memory order
    if t == 9:
        return tuple(x / 32767.0 for x in struct.unpack_from(">2h", b, o))
    if t == 10:
        return tuple(x / 32767.0 for x in struct.unpack_from(">4h", b, o))
    if t == 11:
        return tuple(x / 65535.0 for x in struct.unpack_from(">2H", b, o))
    if t == 13:
        v = struct.unpack_from(">I", b, o)[0]
        x = (v & 0x7FF) - ((v & 0x400) << 1)
        y = ((v >> 11) & 0x7FF) - (((v >> 11) & 0x400) << 1)
        z = ((v >> 22) & 0x3FF) - (((v >> 22) & 0x200) << 1)
        return (x / 1023.0, y / 1023.0, z / 511.0)
    if t == 14:
        return tuple(_half(x) for x in struct.unpack_from(">2H", b, o))
    if t == 15:
        return tuple(_half(x) for x in struct.unpack_from(">4H", b, o))
    return ()


class Skeleton(object):
    def __init__(self, names, parents, local):
        self.names, self.parents, self.local = names, parents, local      # local: 4x4 row-major, row vectors
        self.world = []
        for i, p in enumerate(parents):
            L = local[i]
            self.world.append(_mm(L, self.world[p]) if 0 <= p < i else L)

    def pos(self, i):
        W = self.world[i]
        return (W[3][0], W[3][1], W[3][2])

    def index(self, name):
        for i, n in enumerate(self.names):
            if n.lower() == name.lower():
                return i
        return -1


def _mm(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


class SubMesh(object):
    def __init__(self):
        self.name = self.material = ""
        self.pos, self.nrm, self.uv, self.weights, self.tris = [], [], [], [], []
        self.cloth = False


class Model(object):
    def __init__(self, name):
        self.name = name
        self.skeleton = None
        self.subs = []
        self.materials = {}        # material name -> {property: value} (textures as paths)
        self.issues = []


def _mat_props(xml):
    out = {}
    for m in re.finditer(r'<property\s+name="([^"]+)"\s+type="([^"]+)"\s+default="([^"]*)"', xml or ""):
        out[m.group(1)] = m.group(3)
    return out


def decode_model(name, data, gpu):
    g = GTO(data)
    m = Model(name)
    for o in g.objs:
        if o.protocol == "Materials":
            for c in o.comps:
                if c.name == "Material":
                    m.materials[g.str(c.prop("Name"))] = _mat_props(g.str(c.prop("Data")))
        elif o.protocol == "Skeleton":
            c = o.comp("Skeleton")
            names = g.strs(c.prop("BoneNames"))
            parents = g.ints(c.prop("BoneParents"))
            mats = g.floats(c.prop("BasePoseMatrices"))
            local = [[mats[i * 16 + r * 4:i * 16 + r * 4 + 4] for r in range(4)] for i in range(len(names))]
            m.skeleton = Skeleton(names, parents, local)
    pos = [0]

    def align():
        pos[0] = (pos[0] + 4095) & ~4095
    blocks = []
    info = None
    for o in g.objs:
        if o.protocol == "RenderMesh":
            info = o.comp("MeshInfo")
            continue
        if o.protocol != "PlatformGeometry":
            continue
        gi, ind = o.comp("GeometryInfo"), o.comp("Indices")
        decls = [(g.val(c, "Stream"), g.val(c, "Offset"), g.val(c, "Type"), g.val(c, "Usage"), g.val(c, "UsageIndex"))
                 for c in o.comps if c.name == "VertexDecl"]
        nv, prim = g.val(gi, "NumVerts"), g.val(gi, "PrimitiveType", 4)
        ni, isz, ioff = 0, 2, 0
        if ind is not None and ind.prop("IndexData") is not None:
            ni = g.val(ind, "NumIndices")
            if ind.prop("IndexData").typ in (0, 4):
                isz = 4
            if ni:
                align()
                ioff = pos[0]
                pos[0] += ni * isz
        streams = {}
        for c in o.comps:
            if not c.name.startswith("Stream"):
                continue
            try:
                si = int(c.name[6:])
            except ValueError:
                si = 0
            if c.prop("VertexData") is not None:
                stride = max([d[1] + DECL_SIZE.get(d[2], 0) for d in decls if d[0] == si] or [0])
                n = g.val(c, "NumBufferVerts", nv)
                align()
                streams[si] = (pos[0], n, stride)
                pos[0] += n * stride
            elif c.prop("SharedVertexData") is not None:
                src = g.ints(c.prop("SharedVertexData"))[0]
                if 0 <= src < len(blocks) and si in blocks[src]:
                    streams[si] = blocks[src][si]
        blocks.append(streams)
        sm = SubMesh()
        pal = []
        if info is not None:
            sm.material = g.str(info.prop("MaterialName"))
            sm.name = g.str(info.prop("UniqueSubmeshName"))
            pal = g.ints(info.prop("BonePalette"))
            sm.cloth = g.val(info, "ClothRender", 0) == 1
        info = None
        if not ni or not decls or pos[0] > len(gpu):
            if pos[0] > len(gpu):
                m.issues.append("GPU data too short")
                break
            continue
        fmt = ">%d%s" % (ni, "H" if isz == 2 else "I")
        idx = struct.unpack_from(fmt, gpu, ioff)
        restart = 0xFFFF if isz == 2 else 0xFFFFFFFF
        tris = []
        if prim == 5:
            start = 0
            for i in range(len(idx) + 1):
                if i == len(idx) or idx[i] == restart:
                    for k in range(start, i - 2):
                        a, b, c = idx[k], idx[k + 1], idx[k + 2]
                        if (k - start) & 1:
                            b, c = c, b
                        if a != b and b != c and a != c:
                            tris.append((a, b, c))
                    start = i + 1
        else:
            tris = [tuple(idx[i:i + 3]) for i in range(0, len(idx) - 2, 3)]
        if not tris:
            continue
        lo = min(min(t) for t in tris)
        hi = max(max(t) for t in tris)
        cnt = hi - lo + 1

        def column(usage, uidx=0):
            for (s, off, typ, us, ui) in decls:
                if us == usage and ui == uidx and s in streams:
                    base, n, stride = streams[s]
                    if hi >= n:
                        return None
                    return [_elem(gpu, base + (lo + v) * stride + off, typ) for v in range(cnt)]
            return None
        P = column(U_POS)
        if P is None:
            m.issues.append("%s: no positions" % sm.name)
            continue
        sm.pos = [tuple(p[:3]) for p in P]
        N = column(U_NRM)
        sm.nrm = [tuple(n[:3]) for n in N] if N else [(0.0, 1.0, 0.0)] * cnt
        UV = column(U_UV, 0)
        sm.uv = [tuple(u[:2]) for u in UV] if UV else [(0.0, 0.0)] * cnt
        W, I = column(U_BW), column(U_BI)
        for v in range(cnt):
            ws = []
            if W and I and pal:
                wv, iv = W[v], I[v]
                for k in range(4):
                    w = wv[k]
                    bi = int(round(iv[k] * 255))
                    if w > 0.0 and bi < len(pal):
                        ws.append((pal[bi], w))
            elif len(pal) == 1:
                ws = [(pal[0], 1.0)]
            sm.weights.append(ws)
        sm.tris = [(a - lo, b - lo, c - lo) for a, b, c in tris]
        m.subs.append(sm)
    return m


# ============================================================================== textures
_TEX_SIG = bytes([0, 0, 0, 3, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 0, 0, 0xff, 0xff, 0, 0])
TEX_FORMATS = {2: ("L8", 1, 1), 3: ("1555", 2, 1), 4: ("565", 2, 1), 6: ("8888", 4, 1), 10: ("88", 2, 1),
               15: ("4444", 2, 1), 18: ("DXT1", 8, 4), 19: ("DXT3", 16, 4), 20: ("DXT5", 16, 4), 49: ("DXN", 16, 4),
               58: ("DXT3A", 8, 4), 59: ("DXT5A", 8, 4), 60: ("CTX1", 8, 4)}


def _tiled(x, y, aw, lb):
    macro = ((x >> 5) + (y >> 5) * (aw >> 5)) << (lb + 7)
    micro = ((x & 7) + ((y & 0xE) << 2)) << lb
    off = macro + ((micro & ~0xF) << 1) + (micro & 0xF) + ((y & 1) << 4)
    o = ((off & ~0x1FF) << 3) + ((y & 16) << 7) + ((off & 0x1C0) << 2) + (((((y & 8) >> 2) + (x >> 3)) & 3) << 6) + \
        (off & 0x3F)
    return o >> lb


def texture_info(gpu):
    i = gpu.rfind(_TEX_SIG)
    if i < 0 or i + 52 > len(gpu):
        return None
    f = [struct.unpack_from(">I", gpu, i + 28 + 4 * k)[0] for k in range(6)]
    return dict(fmt=f[1] & 0x3F, endian=(f[1] >> 6) & 3, w=(f[2] & 0x1FFF) + 1, h=((f[2] >> 13) & 0x1FFF) + 1,
                tiled=f[0] >> 31 == 1, pitch=((f[0] >> 22) & 0x1FF) * 32, base=f[1] & ~0xFFF, dim=(f[5] >> 9) & 3)


def _swap(b, mode):
    b = bytearray(b)
    if mode == 1:
        b[0::2], b[1::2] = b[1::2], b[0::2]
    elif mode == 2:
        a0, a1, a2, a3 = b[0::4], b[1::4], b[2::4], b[3::4]
        b[0::4], b[1::4], b[2::4], b[3::4] = a3, a2, a1, a0
    elif mode == 3:
        a0, a1, a2, a3 = b[0::4], b[1::4], b[2::4], b[3::4]
        b[0::4], b[1::4], b[2::4], b[3::4] = a2, a3, a0, a1
    return bytes(b)


def _dds(w, h, fourcc, data):
    hdr = b"DDS " + struct.pack("<I", 124) + struct.pack("<6I", 0x1007 | 0x80000, h, w, len(data), 0, 1) + \
        b"\0" * 44 + struct.pack("<2I4s5I", 32, 4, fourcc, 0, 0, 0, 0, 0) + struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    return hdr + data


def _c565(v):
    return ((v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31)


def _bc4(b):
    a0, a1 = b[0], b[1]
    pal = [a0, a1]
    if a0 > a1:
        pal += [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
    else:
        pal += [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
    bits = int.from_bytes(b[2:8], "little")
    return [pal[(bits >> (3 * i)) & 7] for i in range(16)]


def decode_texture(gpu):
    """(w, h, rgba bytes top row first, format name) of the top mip, or None."""
    t = texture_info(gpu)
    if t is None or t["fmt"] not in TEX_FORMATS:
        return None
    name, bpb, bsz = TEX_FORMATS[t["fmt"]]
    wb, hb = (t["w"] + bsz - 1) // bsz, (t["h"] + bsz - 1) // bsz
    src = gpu[t["base"]:] if 0 < t["base"] < len(gpu) else gpu
    lin = bytearray(wb * hb * bpb)
    if t["tiled"]:
        aw = (wb + 31) & ~31
        lb = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4}[bpb]
        for y in range(hb):
            row = y * wb * bpb
            for x in range(wb):
                s = _tiled(x, y, aw, lb) * bpb
                lin[row + x * bpb:row + x * bpb + bpb] = src[s:s + bpb]
    else:
        pb = max(t["pitch"] // bsz, wb)
        for y in range(hb):
            s = y * pb * bpb
            lin[y * wb * bpb:(y + 1) * wb * bpb] = src[s:s + wb * bpb].ljust(wb * bpb, b"\0")
    lin = _swap(lin, t["endian"])
    W, H = wb * bsz, hb * bsz
    rgba = None
    if name in ("DXT1", "DXT3", "DXT5"):
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(_dds(W, H, name.encode(), lin))).convert("RGBA")
            rgba = im.tobytes()
        except Exception:
            rgba = None
    if rgba is None:
        out = bytearray(W * H * 4)

        def put(x, y, c):
            o = (y * W + x) * 4
            out[o:o + 4] = bytes(c)
        if bsz == 4:
            for by in range(hb):
                for bx in range(wb):
                    blk = lin[(by * wb + bx) * bpb:(by * wb + bx + 1) * bpb]
                    px = _block(name, blk)
                    for i, c in enumerate(px):
                        put(bx * 4 + (i & 3), by * 4 + (i >> 2), c)
        else:
            for y in range(hb):
                for x in range(wb):
                    p = lin[(y * wb + x) * bpb:(y * wb + x + 1) * bpb]
                    if name == "8888":
                        c = (p[1], p[2], p[3], p[0])
                    elif name == "565":
                        c = _c565((p[0] << 8) | p[1]) + (255,)
                    elif name == "1555":
                        v = (p[0] << 8) | p[1]
                        c = (((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, (v & 31) * 255 // 31,
                             (v >> 15) * 255)
                    elif name == "4444":
                        v = (p[0] << 8) | p[1]
                        c = (((v >> 8) & 15) * 17, ((v >> 4) & 15) * 17, (v & 15) * 17, (v >> 12) * 17)
                    elif name == "L8":
                        c = (p[0], p[0], p[0], 255)
                    else:
                        c = (p[1], p[1], p[1], p[0])
                    put(x, y, c)
        rgba = bytes(out)
    if (W, H) != (t["w"], t["h"]):
        rows = [rgba[y * W * 4:y * W * 4 + t["w"] * 4] for y in range(t["h"])]
        rgba = b"".join(rows)
    return t["w"], t["h"], rgba, name


def _block(name, b):
    def nrm(x, y):
        fx, fy = x / 127.5 - 1, y / 127.5 - 1
        return (x, y, int(math.sqrt(max(0.0, 1 - fx * fx - fy * fy)) * 127.5 + 127.5), 255)
    if name in ("DXT1", "DXT3", "DXT5"):
        cb = b if name == "DXT1" else b[8:]
        c0, c1 = struct.unpack_from("<2H", cb)
        p0, p1 = _c565(c0), _c565(c1)
        if c0 > c1 or name != "DXT1":
            pal = [p0 + (255,), p1 + (255,), tuple((2 * a + c) // 3 for a, c in zip(p0, p1)) + (255,),
                   tuple((a + 2 * c) // 3 for a, c in zip(p0, p1)) + (255,)]
        else:
            pal = [p0 + (255,), p1 + (255,), tuple((a + c) // 2 for a, c in zip(p0, p1)) + (255,), (0, 0, 0, 0)]
        bits = struct.unpack_from("<I", cb, 4)[0]
        px = [pal[(bits >> (2 * i)) & 3] for i in range(16)]
        if name == "DXT3":
            px = [c[:3] + ((((b[i // 2] >> (4 * (i & 1))) & 15) * 17),) for i, c in enumerate(px)]
        elif name == "DXT5":
            a = _bc4(b)
            px = [c[:3] + (a[i],) for i, c in enumerate(px)]
        return px
    if name == "DXT5A":
        return [(v, v, v, 255) for v in _bc4(b)]
    if name == "DXT3A":
        return [((((b[i // 2] >> (4 * (i & 1))) & 15) * 17),) * 3 + (255,) for i in range(16)]
    if name == "DXN":
        a, c = _bc4(b), _bc4(b[8:])
        return [nrm(a[i], c[i]) for i in range(16)]
    if name == "CTX1":
        x0, y0, x1, y1 = b[0], b[1], b[2], b[3]
        bits = struct.unpack_from(">I", b, 4)[0]
        pal = [(x0, y0), (x1, y1), ((2 * x0 + x1) // 3, (2 * y0 + y1) // 3), ((x0 + 2 * x1) // 3, (y0 + 2 * y1) // 3)]
        return [nrm(*pal[(bits >> (2 * i)) & 3]) for i in range(16)]
    return [(255, 0, 255, 255)] * 16


def material_files(assets):
    """[(name, {property: value})] of the runtime .material files in a pack."""
    out = []
    for n, a in assets.items():
        if n.endswith(".material") and a.data:
            try:
                out.append((n, _mat_props(a.data.decode("latin-1"))))
            except Exception:
                pass
    return out


def runtime_material(props, mats):
    """The .material that shares the most texture files with a model's inline material (or None)."""
    def texset(p):
        return {os.path.basename(v.lower().replace("\\", "/")) for v in p.values() if v.lower().endswith(".dds")}
    mine = texset(props)
    best, score = None, 0
    for n, p in mats:
        sc = len(mine & texset(p))
        if sc > score:
            best, score = p, sc
    return best
