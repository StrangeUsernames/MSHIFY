bl_info = {
    "name": "Republic Commando Map Importer (.ctm)",
    "author": "Claude",
    "version": (1, 0, 0),
    "blender": (3, 6, 0),
    "location": "File > Import > Republic Commando Map (.ctm)",
    "description": "Imports Star Wars Republic Commando .ctm maps: BSP world geometry, "
                   "static mesh actors, materials/shaders, lights, volumes and actors",
    "category": "Import-Export",
}

"""
What lives where
----------------
A .ctm map is an Unreal Engine 2 package (version 159, licensee 1). It contains
the BSP world (UModel), every placed actor (static mesh actors, lights, zones,
volumes, gameplay actors) and *references* to assets that live in other
packages:  StaticMeshes/*.usx, Textures/*.utx.

The importer locates the StaticMeshes and Textures folders (next to the map's
Maps folder, or under the "Game Folder" you set) and reads meshes, textures
and materials straight out of the .usx/.utx packages. A UModel export folder
can still be given as a fallback. Anything it can't find or read is replaced
with a named placeholder and listed in the text block "RC_CTM_Import_Report".
"""

import os
import re
import math
import struct
import collections

try:
    import bpy
    from bpy.props import StringProperty, FloatProperty, BoolProperty, IntProperty
    from bpy_extras.io_utils import ImportHelper
    from mathutils import Matrix
except ImportError:          # allows the parsers to be used / tested outside Blender
    bpy = None
    ImportHelper = object


# ============================================================================
#  Low level reader
# ============================================================================

class Reader:
    __slots__ = ("d", "p")

    def __init__(self, data, pos=0):
        self.d = data
        self.p = pos

    def u8(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def u16(self):
        v = struct.unpack_from("<H", self.d, self.p)[0]
        self.p += 2
        return v

    def i32(self):
        v = struct.unpack_from("<i", self.d, self.p)[0]
        self.p += 4
        return v

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def f32(self):
        v = struct.unpack_from("<f", self.d, self.p)[0]
        self.p += 4
        return v

    def vec(self):
        v = struct.unpack_from("<3f", self.d, self.p)
        self.p += 12
        return v

    def floats(self, n):
        v = struct.unpack_from("<%df" % n, self.d, self.p)
        self.p += 4 * n
        return v

    def idx(self):
        """Unreal compact index."""
        b0 = self.u8()
        v = b0 & 0x3F
        if b0 & 0x40:
            shift = 6
            while True:
                b = self.u8()
                v |= (b & 0x7F) << shift
                shift += 7
                if not (b & 0x80) or shift > 27:
                    break
        return -v if b0 & 0x80 else v

    def fstring(self):
        n = self.idx()
        if n == 0:
            return ""
        if n < 0:
            n = -n * 2
            s = self.d[self.p:self.p + n].decode("utf-16-le", "replace")
            self.p += n
            return s.rstrip("\x00")
        s = self.d[self.p:self.p + n]
        self.p += n
        return s.rstrip(b"\x00").decode("latin-1")


# ============================================================================
#  Unreal package
# ============================================================================

RF_HasStack = 0x02000000

NATIVE_STRUCTS = {"Vector": 12, "Rotator": 12, "Color": 4, "Plane": 16,
                  "Sphere": 16, "Quat": 16, "Guid": 16, "Box": 25, "Range": 8,
                  "Vector2D": 8, "IntPoint": 8}

PROP_SIZES = (1, 2, 4, 12, 16)


class UPackage:
    def __init__(self, path):
        self.path = path
        self.pkg_name = os.path.splitext(os.path.basename(path))[0]
        self._by_name = None
        with open(path, "rb") as f:
            self.data = f.read()
        r = Reader(self.data)
        if r.u32() != 0x9E2A83C1:
            raise ValueError("Not an Unreal package: %s" % path)
        self.version = r.u16()
        self.licensee = r.u16()
        self.flags = r.u32()
        nc, no, ec, eo, ic, io = (r.u32() for _ in range(6))
        # names
        r.p = no
        self.names = []
        for _ in range(nc):
            self.names.append(r.fstring())
            r.u32()  # flags
        # imports
        r.p = io
        self.imports = []
        for _ in range(ic):
            cpkg = r.idx()
            cname = r.idx()
            pkg = r.i32()
            oname = r.idx()
            self.imports.append({"class_pkg": self.names[cpkg], "class": self.names[cname],
                                 "pkg": pkg, "name": self.names[oname]})
        self.exports = self._read_exports(ec, eo)

    # Republic Commando adds an extra int32 to each export entry and stores
    # SerialSize/SerialOffset as plain int32. Several layouts are tried and the
    # one that yields a consistent, non-overlapping export table wins.
    EXPORT_LAYOUTS = (
        ("repcom", "c s x p n f S O"),
        ("ue2", "c s P n f si oi"),
        ("int-serial", "c s P n f S O"),
        ("idx-pkg", "c s p n f si oi"),
        ("repcom-idx", "c s x p n f si oi"),
        ("pkg-extra", "c s P x n f S O"),
        ("repcom-2x", "c s x x p n f S O"),
        ("repcom-b", "c s x p n f x S O"),
    )

    def _read_exports(self, count, offset):
        errors = []
        for layout, spec in self.EXPORT_LAYOUTS:
            try:
                exps = self._try_exports(count, offset, spec.split())
                self.export_layout = layout
                return exps
            except Exception as ex:   # noqa
                errors.append("%s: %s" % (layout, ex))
        raise ValueError("Could not read export table (%s) [ver %d/%d, %d names, %d imports, "
                         "%d exports @%d, first names %s, table bytes %s]"
                         % ("; ".join(errors), self.version, self.licensee, len(self.names),
                            len(self.imports), count, offset, self.names[:4],
                            self.data[offset:offset + 64].hex()))

    def _try_exports(self, count, offset, spec):
        r = Reader(self.data, offset)
        n_names, n_imp = len(self.names), len(self.imports)
        exps = []
        for _ in range(count):
            e = {"pkg": 0, "size": 0, "offset": 0, "flags": 0}
            name = -1
            for tok in spec:
                if tok == "c":
                    e["class"] = r.idx()
                elif tok == "s":
                    e["super"] = r.idx()
                elif tok == "x":
                    r.i32()
                elif tok == "P":
                    e["pkg"] = r.i32()
                elif tok == "p":
                    e["pkg"] = r.idx()
                elif tok == "n":
                    name = r.idx()
                elif tok == "f":
                    e["flags"] = r.u32()
                elif tok == "S":
                    e["size"] = r.i32()
                elif tok == "O":
                    e["offset"] = r.i32()
                elif tok == "si":
                    e["size"] = r.idx()
                elif tok == "oi":
                    e["offset"] = r.idx() if e["size"] > 0 else 0
            if not (0 <= name < n_names):
                raise ValueError("bad name index")
            e["name"] = self.names[name]
            exps.append(e)
        n_exp = len(exps)
        for e in exps:
            if not (-n_imp <= e["class"] <= n_exp):
                raise ValueError("bad class index")
            if not (-n_imp <= e["pkg"] <= n_exp):
                raise ValueError("bad package index")
            if e["size"] < 0 or e["offset"] < 0 or e["offset"] + e["size"] > len(self.data):
                raise ValueError("bad serial range")
        spans = sorted((e["offset"], e["size"]) for e in exps if e["size"] > 0)
        for (o1, s1), (o2, _s2) in zip(spans, spans[1:]):
            if o1 + s1 > o2:
                raise ValueError("overlapping objects")
        if spans and r.p > spans[0][0] and offset < spans[0][0]:
            raise ValueError("export table overlaps data")
        return exps

    # --- object reference helpers (1-based exports, negative imports) -----
    def obj_name(self, ref):
        if ref > 0:
            return self.exports[ref - 1]["name"]
        if ref < 0:
            return self.imports[-ref - 1]["name"]
        return "None"

    def obj_class(self, ref):
        if ref > 0:
            c = self.exports[ref - 1]["class"]
            return self.obj_name(c) if c else "Class"
        if ref < 0:
            return self.imports[-ref - 1]["class"]
        return "None"

    def obj_package(self, ref):
        """Outermost package name of an object reference."""
        guard = 0
        top = None
        while ref and guard < 32:
            guard += 1
            if ref < 0:
                imp = self.imports[-ref - 1]
                top = imp["name"]
                ref = imp["pkg"]
            else:
                exp = self.exports[ref - 1]
                top = exp["name"]
                ref = exp["pkg"]
        return top

    def obj_group_path(self, ref):
        parts = []
        guard = 0
        while ref and guard < 32:
            guard += 1
            parts.append(self.obj_name(ref))
            ref = self.imports[-ref - 1]["pkg"] if ref < 0 else self.exports[ref - 1]["pkg"]
        return ".".join(reversed(parts))

    def find_export(self, name, cls=None, groups=()):
        if self._by_name is None:
            self._by_name = collections.defaultdict(list)
            for k, e in enumerate(self.exports):
                self._by_name[e["name"].lower()].append(k)
        cands = self._by_name.get(name.lower(), [])
        if not cands:
            return None
        if cls:
            typed = [k for k in cands if self.export_class(k).lower() == cls.lower()]
            cands = typed or cands
        if len(cands) > 1 and groups:
            want = ".".join(groups).lower()
            for k in cands:
                path = self.obj_group_path(k + 1).split(".")[1:-1]
                if ".".join(path).lower() == want:
                    return k
        return cands[0]

    def export_class(self, i):
        c = self.exports[i]["class"]
        return self.obj_name(c) if c else "Class"

    # --- tagged properties ---------------------------------------------------
    def read_props(self, r, end):
        props = collections.OrderedDict()
        names = self.names
        while r.p < end:
            ni = r.idx()
            if not (0 <= ni < len(names)):
                raise ValueError("bad property name")
            name = names[ni]
            if name == "None":
                return props, True
            info = r.u8()
            ptype = info & 0x0F
            sc = (info >> 4) & 7
            is_arr = info & 0x80
            sname = None
            if ptype == 10:
                sname = names[r.idx()]
            if sc < 5:
                size = PROP_SIZES[sc]
            elif sc == 5:
                size = r.u8()
            elif sc == 6:
                size = r.u16()
            else:
                size = r.u32()
            aidx = 0
            if is_arr and ptype != 3:
                b = r.u8()
                if b < 0x80:
                    aidx = b
                elif (b & 0xC0) == 0x80:
                    aidx = ((b & 0x7F) << 8) | r.u8()
                else:
                    aidx = ((b & 0x3F) << 24) | (r.u8() << 16) | (r.u8() << 8) | r.u8()
            raw = r.d[r.p:r.p + size]
            if len(raw) != size:
                raise ValueError("property overruns object")
            r.p += size
            value = self._decode_prop(ptype, sname, raw, bool(is_arr))
            props.setdefault(name, {})[aidx] = value
        return props, False

    def _decode_prop(self, ptype, sname, raw, bool_val):
        try:
            if ptype == 1:
                return raw[0]
            if ptype == 2:
                return struct.unpack("<i", raw)[0]
            if ptype == 3:
                return bool_val
            if ptype == 4:
                return struct.unpack("<f", raw)[0]
            if ptype in (5, 8):
                return ("ref", Reader(raw).idx())
            if ptype == 6:
                return self.names[Reader(raw).idx()]
            if ptype == 13:
                return Reader(raw).fstring()
            if ptype == 9:
                return ("array", raw)
            if ptype == 10:
                if sname in ("Vector", "Vector2D") and len(raw) in (8, 12):
                    return struct.unpack("<%df" % (len(raw) // 4), raw)
                if sname in ("Rotator", "IntPoint") and len(raw) in (8, 12):
                    return struct.unpack("<%di" % (len(raw) // 4), raw)
                if sname == "Color" and len(raw) == 4:
                    return tuple(raw)   # R, G, B, A
                if sname in ("Plane", "Quat", "Sphere", "Range") and len(raw) in (8, 16):
                    return struct.unpack("<%df" % (len(raw) // 4), raw)
                # RC stores non-native structs as nested tagged properties
                sub, ok = self.read_props(Reader(raw), len(raw))
                if ok:
                    return ("struct", sname, sub)
                return ("raw", sname, raw)
        except Exception:
            pass
        return ("raw", sname, raw)

    def object_props(self, i):
        """Return (props, end_offset) for export index i (0-based)."""
        e = self.exports[i]
        start, end = e["offset"], e["offset"] + e["size"]
        if e["size"] <= 0:
            return {}, start
        candidates = [start]
        if e["flags"] & RF_HasStack:
            try:
                r = Reader(self.data, start)
                node = r.idx()
                r.idx()        # state node
                r.p += 8       # probe mask
                r.p += 2       # latent action (RC)
                if node:
                    r.idx()    # code offset
                candidates = [r.p] + [start + k for k in range(8, 24)]
            except Exception:
                candidates = [start + k for k in range(8, 24)]
        for c in candidates:
            try:
                r = Reader(self.data, c)
                props, ok = self.read_props(r, end)
                if ok:
                    return props, r.p
            except Exception:
                continue
        return {}, start

    def array_of_refs(self, value):
        if not (isinstance(value, tuple) and value and value[0] == "array"):
            return []
        r = Reader(value[1])
        try:
            n = r.idx()
            return [r.idx() for _ in range(n)]
        except Exception:
            return []


def prop(props, name, default=None, index=0):
    v = props.get(name)
    if v is None:
        return default
    return v.get(index, default)


def ref_of(v):
    if isinstance(v, tuple) and v and v[0] == "ref":
        return v[1]
    return 0


def struct_field(v, field, default=None):
    if isinstance(v, tuple) and v and v[0] == "struct":
        return prop(v[2], field, default)
    return default


# ============================================================================
#  UModel (BSP) and UPolys
# ============================================================================

PF_Invisible = 0x00000001
PF_Masked = 0x00000002
PF_Translucent = 0x00000004
PF_Modulated = 0x00000040
PF_FakeBackdrop = 0x00000080
PF_TwoSided = 0x00000100
PF_Unlit = 0x00400000
PF_Portal = 0x04000000


class BspModel:
    def __init__(self):
        self.vectors = []
        self.points = []
        self.nodes = []
        self.surfs = []
        self.verts = []
        self.polys_ref = 0


def read_model(pkg, i):
    e = pkg.exports[i]
    _, p = pkg.object_props(i)
    end = e["offset"] + e["size"]
    r = Reader(pkg.data, p)
    r.p += 25 + 16            # BoundingBox, BoundingSphere
    m = BspModel()
    n = r.idx()
    m.vectors = [r.vec() for _ in range(n)]
    n = r.idx()
    m.points = [r.vec() for _ in range(n)]
    n = r.idx()
    for _ in range(n):
        plane = r.floats(4)
        r.p += 8              # zone mask
        flags = r.u8()
        vpool = r.idx()
        surf = r.idx()
        r.idx()               # back
        r.idx()               # front
        r.idx()               # coplanar
        r.idx()               # collision bound
        r.idx()               # render bound
        r.p += 16             # exclusive sphere bound
        r.p += 2              # zones
        nverts = r.u8()
        r.p += 8              # leaves
        r.p += 12             # section, first vertex, lightmap
        m.nodes.append((plane, flags, vpool, surf, nverts))
    n = r.idx()
    for _ in range(n):
        mat = r.idx()
        pflags = r.u32()
        pbase = r.idx()
        vnorm = r.idx()
        vu = r.idx()
        vv = r.idx()
        r.idx()               # brush poly
        actor = r.idx()
        r.p += 16             # plane
        r.p += 4              # lightmap scale
        m.surfs.append({"mat": mat, "flags": pflags, "base": pbase, "normal": vnorm,
                        "u": vu, "v": vv, "actor": actor})
    n = r.idx()
    m.verts = [(r.idx(), r.idx()) for _ in range(n)]
    # shared sides, zones, then the Polys reference
    try:
        r.i32()
        nz = r.i32()
        if 0 <= nz <= 64:
            for _ in range(nz):
                r.idx()
                r.p += 8 + 8 + 4
            for k in range(3):
                rr = Reader(pkg.data, r.p + k)
                ref = rr.idx()
                if ref > 0 and pkg.export_class(ref - 1) == "Polys":
                    m.polys_ref = ref
                    break
    except Exception:
        pass
    if r.p > end:
        raise ValueError("Model %s overran its data" % e["name"])
    return m


def read_polys(pkg, i):
    e = pkg.exports[i]
    _, p = pkg.object_props(i)
    r = Reader(pkg.data, p)
    out = []
    n = r.idx()
    for _ in range(n):
        nv = r.idx()
        verts = [r.vec() for _ in range(nv)]
        base = r.vec()
        normal = r.vec()
        tu = r.vec()
        tv = r.vec()
        pflags = r.u32()
        r.idx()                # actor
        mat = r.idx()
        r.idx()                # item name
        r.idx()                # link
        r.idx()                # brush poly
        r.f32()                # lightmap scale
        out.append({"verts": verts, "base": base, "normal": normal, "u": tu, "v": tv,
                    "flags": pflags, "mat": mat})
    return out


# ============================================================================
#  PSK / PSKX (UModel export)
# ============================================================================

def read_psk(path):
    with open(path, "rb") as f:
        data = f.read()
    r = Reader(data)
    pts, wedges, faces, mats, extra_uvs, colors = [], [], [], [], [], []
    while r.p + 32 <= len(data):
        cid = data[r.p:r.p + 20].split(b"\x00")[0].decode("latin-1")
        r.p += 20
        r.i32()
        dsize = r.i32()
        dcount = r.i32()
        start = r.p
        if cid.startswith("PNTS"):
            pts = [struct.unpack_from("<3f", data, start + k * dsize) for k in range(dcount)]
        elif cid.startswith("VTXW"):
            big = len(pts) > 65536
            for k in range(dcount):
                o = start + k * dsize
                if big:
                    pi = struct.unpack_from("<I", data, o)[0]
                else:
                    pi = struct.unpack_from("<H", data, o)[0]
                u, v = struct.unpack_from("<2f", data, o + 4)
                mi = data[o + 12]
                wedges.append((pi, u, v, mi))
        elif cid.startswith("FACE3200"):
            for k in range(dcount):
                o = start + k * dsize
                w0, w1, w2 = struct.unpack_from("<3I", data, o)
                faces.append((w0, w1, w2, data[o + 12]))
        elif cid.startswith("FACE"):
            for k in range(dcount):
                o = start + k * dsize
                w0, w1, w2 = struct.unpack_from("<3H", data, o)
                faces.append((w0, w1, w2, data[o + 6]))
        elif cid.startswith("MATT"):
            for k in range(dcount):
                o = start + k * dsize
                mats.append(data[o:o + 64].split(b"\x00")[0].decode("latin-1"))
        elif cid.startswith("EXTRAUVS"):
            extra_uvs.append([struct.unpack_from("<2f", data, start + k * dsize)
                              for k in range(dcount)])
        elif cid.startswith("VERTEXCOLOR"):
            colors = [tuple(data[start + k * dsize:start + k * dsize + 4]) for k in range(dcount)]
        r.p = start + dsize * dcount
    return {"points": pts, "wedges": wedges, "faces": faces, "materials": mats,
            "extra_uvs": extra_uvs, "colors": colors}


# ============================================================================
#  Native UE2 asset readers (.usx static meshes, .utx textures / materials)
# ============================================================================

def _finite(*vals):
    return all(v == v and abs(v) < 1e7 for v in vals)


def _sm_sections(d, pos, end, stride):
    r = Reader(d, pos)
    n = r.idx()
    if not (1 <= n <= 512) or r.p + n * stride > end:
        return None
    secs = []
    for _ in range(n):
        base = r.p
        strip = struct.unpack_from("<I", d, base)[0]
        if strip > 1:
            return None
        fi, mn, mx, ntri, nprim = struct.unpack_from("<5H", d, base + 4)
        if mn > mx:
            return None
        secs.append({"strip": strip, "first": fi, "min": mn, "max": mx,
                     "ntri": ntri, "nprim": nprim})
        r.p = base + stride
    return secs, r.p


def _sm_vertices(d, pos, end, secs):
    """Yield (verts, normals, next_pos) for plausible vertex-stream layouts."""
    r = Reader(d, pos)
    try:
        n = r.idx()
    except IndexError:
        return
    if not (3 <= n <= 1000000):
        return
    need = max(s["max"] for s in secs)
    if need >= n:
        return
    start = r.p
    for stride in (24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64):
        stop = start + n * stride
        if stop + 4 > end:
            break
        good = 0
        sample = min(n, 48)
        for k in range(sample):
            o = start + (k * (n // sample)) * stride
            px, py, pz, nx, ny, nz = struct.unpack_from("<6f", d, o)
            if not _finite(px, py, pz, nx, ny, nz):
                good = -999
                break
            if 0.9 < nx * nx + ny * ny + nz * nz < 1.1:
                good += 1
        if good < sample * 0.8:
            continue
        verts = [struct.unpack_from("<3f", d, start + k * stride) for k in range(n)]
        norms = [struct.unpack_from("<3f", d, start + k * stride + 12) for k in range(n)]
        yield verts, norms, stop + 4          # + Revision


def _sm_colors(d, pos, end, n, streams):
    r = Reader(d, pos)
    cols = []
    for _ in range(streams):
        m = r.idx()
        if m not in (0, n) or r.p + 4 * m + 4 > end:
            return None
        cols.append(d[r.p:r.p + 4 * m])
        r.p += 4 * m + 4
    return cols, r.p


def _sm_uvs(d, pos, end, n, extra_ints):
    r = Reader(d, pos)
    k = r.idx()
    if not (1 <= k <= 8):
        return None
    streams = []
    for _ in range(k):
        m = r.idx()
        if m != n or r.p + 8 * m + 4 * extra_ints > end:
            return None
        uv = struct.unpack_from("<%df" % (2 * m), d, r.p)
        if not _finite(*uv[:64]):
            return None
        streams.append(uv)
        r.p += 8 * m + 4 * extra_ints
    return streams, r.p


def _sm_indices(d, pos, end, n):
    r = Reader(d, pos)
    c = r.idx()
    if not (3 <= c <= 3000000) or r.p + 2 * c > end:
        return None
    idx = struct.unpack_from("<%dH" % c, d, r.p)
    if max(idx) >= n:
        return None
    return idx, r.p + 2 * c + 4


def _cidx_bytes(v):
    neg = v < 0
    v = abs(v)
    b0 = (0x80 if neg else 0) | (v & 0x3F)
    v >>= 6
    out = bytearray()
    if v:
        b0 |= 0x40
    out.append(b0)
    while v:
        b = v & 0x7F
        v >>= 7
        if v:
            b |= 0x80
        out.append(b)
    return bytes(out)


def _expected_index_counts(secs):
    counts = []
    lst = [s for s in secs if not s["strip"]]
    if lst:
        counts.append(max(s["first"] + 3 * (s["ntri"] or s["nprim"]) for s in lst))
        counts.append(sum(3 * (s["ntri"] or s["nprim"]) for s in lst))
    st = [s for s in secs if s["strip"]]
    if st:
        counts.append(max(s["first"] + s["nprim"] + 2 for s in st))
    out = []
    for c in counts:
        if c >= 3 and c not in out:
            out.append(c)
    return out


def _find_index_stream(d, lo, end, n, counts):
    for c in counts:
        enc = _cidx_bytes(c)
        pos = d.find(enc, lo, end)
        guard = 0
        while pos != -1 and guard < 20000:
            guard += 1
            q = pos + len(enc)
            if q + 2 * c <= end:
                idx = struct.unpack_from("<%dH" % c, d, q)
                mx = max(idx)
                if mx < n and mx >= n // 2:
                    return pos, idx
            pos = d.find(enc, pos + 1, end)
    return None, None


def _find_uv_streams(d, lo, idx_pos, n):
    enc = _cidx_bytes(n)
    for tail in (8, 4, 12, 0, 16):
        streams = []
        pos_end = idx_pos
        while len(streams) < 8:
            ds = pos_end - tail - 8 * n
            cp = ds - len(enc)
            if cp < lo or d[cp:ds] != enc:
                break
            uv = struct.unpack_from("<%df" % (2 * n), d, ds)
            if not all(v == v and abs(v) < 1e4 for v in uv[::max(1, n // 32)]):
                break
            streams.insert(0, uv)
            pos_end = cp
        if streams:
            if pos_end - 1 >= lo and d[pos_end - 1] == len(streams):
                return streams, pos_end - 1
            return streams, pos_end
    return None, None


def _positions_ok(d, vstart, n, stride, box):
    mn, mx = box
    ext = max(mx[i] - mn[i] for i in range(3))
    tol = 0.02 * ext + 1.0
    samples = min(n, 96)
    tiny = 0
    for k in range(samples):
        vi = (k * (n - 1)) // max(1, samples - 1)
        x, y, z = struct.unpack_from("<3f", d, vstart + vi * stride)
        if not _finite(x, y, z):
            return False
        if not (mn[0] - tol <= x <= mx[0] + tol and mn[1] - tol <= y <= mx[1] + tol
                and mn[2] - tol <= z <= mx[2] + tol):
            return False
        if abs(x) <= 1.01 and abs(y) <= 1.01 and abs(z) <= 1.01:
            tiny += 1
    return not (ext > 20 and tiny > samples // 2)


def _decode_normals(d, vstart, n, stride):
    """Try float / packed normal encodings at offset 12 of each vertex."""
    if stride < 16:
        return None
    decoders = []
    if stride >= 24:
        decoders.append(("f32", lambda o: struct.unpack_from("<3f", d, o)))

    def dec3n(o):
        v = struct.unpack_from("<I", d, o)[0]
        x, y, z = v & 0x7FF, (v >> 11) & 0x7FF, (v >> 22) & 0x3FF
        x = x - 0x800 if x & 0x400 else x
        y = y - 0x800 if y & 0x400 else y
        z = z - 0x400 if z & 0x200 else z
        return (x / 1023.0, y / 1023.0, z / 511.0)

    def dec1010(o):
        v = struct.unpack_from("<I", d, o)[0]
        c = [(v >> (10 * k)) & 0x3FF for k in range(3)]
        return tuple((x - 0x400 if x & 0x200 else x) / 511.0 for x in c)

    def dec_u1010(o):
        v = struct.unpack_from("<I", d, o)[0]
        return tuple(((v >> (10 * k)) & 0x3FF) / 511.5 - 1.0 for k in range(3))

    decoders += [("dec3n", dec3n), ("s10", dec1010), ("u10", dec_u1010),
                 ("s8", lambda o: tuple(b / 127.0 for b in struct.unpack_from("<3b", d, o))),
                 ("u8", lambda o: tuple(b / 127.5 - 1.0 for b in struct.unpack_from("<3B", d, o)))]
    samples = min(n, 64)
    for name, fn in decoders:
        good = 0
        for k in range(samples):
            vi = (k * (n - 1)) // max(1, samples - 1)
            x, y, z = fn(vstart + vi * stride + 12)
            if _finite(x, y, z) and 0.8 < x * x + y * y + z * z < 1.2:
                good += 1
        if good >= samples * 0.85:
            out = []
            for k in range(n):
                x, y, z = fn(vstart + k * stride + 12)
                l = math.sqrt(x * x + y * y + z * z) or 1.0
                out.append((x / l, y / l, z / l))
            return out
    return None


def _sm_rest(d, q, end, secs, box):
    r = Reader(d, q)
    n = r.idx()
    if not (max(s["max"] for s in secs) < n <= 2000000):
        return None
    vstart = r.p
    idx_pos, indices = _find_index_stream(d, vstart + 12 * n, end, n,
                                          _expected_index_counts(secs))
    if idx_pos is None:
        return None
    uvs, uv_head = _find_uv_streams(d, vstart + 12 * n, idx_pos, n)
    stride = None
    colors = []
    if uvs is not None:
        # vertex data + revision + colour streams must end exactly at the UV header
        for st in range(12, 132, 4):
            vend = vstart + n * st
            if vend > uv_head:
                break
            if box and not _positions_ok(d, vstart, n, st, box):
                continue
            for rev in (4, 0, 8):
                pos = vend + rev
                found = False
                cols = []
                for _ in range(5):
                    if pos == uv_head:
                        found = True
                        break
                    try:
                        rr = Reader(d, pos)
                        m = rr.idx()
                    except IndexError:
                        break
                    if m not in (0, n) or rr.p + 4 * m + 4 > uv_head:
                        break
                    if m:
                        cols.append(d[rr.p:rr.p + 4 * m])
                    pos = rr.p + 4 * m + 4
                if found or pos == uv_head:
                    stride, colors = st, cols
                    break
            if stride:
                break
        if stride is None:        # no exact fit: best stride whose positions look right
            for st in range(((uv_head - vstart) // n) // 4 * 4, 11, -4):
                if box is None or _positions_ok(d, vstart, n, st, box):
                    stride = st
                    break
    else:
        uvs = []
        for st in range(((idx_pos - vstart) // n) // 4 * 4, 11, -4):
            if box is None or _positions_ok(d, vstart, n, st, box):
                stride = st
                break
    if stride is None:
        return None
    verts = [struct.unpack_from("<3f", d, vstart + k * stride) for k in range(n)]
    normals = _decode_normals(d, vstart, n, stride)
    return {"sections": secs, "verts": verts, "normals": normals, "uvs": uvs or [],
            "colors": colors, "indices": indices, "stride": stride}


def parse_static_mesh_binary(d, p, end):
    """Locate the UE2 static mesh data after the properties (p)."""
    starts = [p + 41] + [p + k for k in range(0, 200) if k != 41]
    for s in starts:
        for sec_stride in (14, 16, 18, 12):
            try:
                sr = _sm_sections(d, s, end, sec_stride)
            except (IndexError, struct.error):
                sr = None
            if not sr:
                continue
            secs, q0 = sr
            for bbox in (25, 0, 24, 28, 29):
                box = None
                if bbox >= 24:
                    try:
                        mn = struct.unpack_from("<3f", d, q0)
                        mx = struct.unpack_from("<3f", d, q0 + 12)
                    except struct.error:
                        continue
                    if not (_finite(*mn, *mx) and all(mn[i] <= mx[i] + 1e-3 for i in range(3))):
                        continue
                    box = (mn, mx)
                try:
                    res = _sm_rest(d, q0 + bbox, end, secs, box)
                except (IndexError, struct.error):
                    res = None
                if res:
                    res["layout"] = (s - p, sec_stride, bbox, res["stride"],
                                     len(res["uvs"]), res["normals"] is not None)
                    return res
    return None


def sm_triangles(sm):
    """Return list of (a, b, c, section_index)."""
    idx = sm["indices"]
    tris = []
    ok = True
    for si, s in enumerate(sm["sections"]):
        f = s["first"]
        if s["strip"]:
            cnt = s["nprim"] + 2
            if f + cnt > len(idx):
                ok = False
                break
            st = idx[f:f + cnt]
            for k in range(len(st) - 2):
                a, b, c = st[k], st[k + 1], st[k + 2]
                if k & 1:
                    a, b = b, a
                tris.append((a, b, c, si))
        else:
            nt = s["ntri"] or s["nprim"]
            if f + nt * 3 > len(idx):
                ok = False
                break
            for k in range(nt):
                o = f + 3 * k
                tris.append((idx[o], idx[o + 1], idx[o + 2], si))
    if not ok or not tris:
        tris = [(idx[k], idx[k + 1], idx[k + 2], 0) for k in range(0, len(idx) - 2, 3)]
    return tris


def sm_material_refs(pkg, props):
    """StaticMesh 'Materials' property -> list of object refs (per section)."""
    v = props.get("Materials")
    if not v:
        return []
    if len(v) > 1 or not (isinstance(v.get(0), tuple) and v.get(0)[0] == "array"):
        out = []
        for k in sorted(v):
            item = v[k]
            out.append(ref_of(struct_field(item, "Material")) if isinstance(item, tuple) else 0)
        return out
    raw = v[0][1]
    # 1) elements stored as tagged property lists
    try:
        r = Reader(raw)
        n = r.idx()
        out = []
        for _ in range(n):
            sub, ok = pkg.read_props(r, len(raw))
            if not ok:
                raise ValueError
            out.append(ref_of(prop(sub, "Material")))
        if r.p == len(raw):
            return out
    except Exception:
        pass
    # 2) native elements: ref + bool of 4 / 1 / 0 bytes
    for tail in (4, 1, 0, 8):
        try:
            r = Reader(raw)
            n = r.idx()
            out = []
            for _ in range(n):
                out.append(r.idx())
                r.p += tail
            if r.p == len(raw):
                return out
        except Exception:
            continue
    return []


TEXF = {0: "P8", 1: "RGBA7", 2: "RGB16", 3: "DXT1", 4: "RGB8", 5: "RGBA8", 6: "NODATA",
        7: "DXT3", 8: "DXT5", 9: "L8", 10: "G16", 11: "RRRGGGBBB"}


def _expected_size(fmt, w, h):
    bw, bh = max(1, (w + 3) // 4), max(1, (h + 3) // 4)
    return {"DXT1": bw * bh * 8, "DXT3": bw * bh * 16, "DXT5": bw * bh * 16,
            "RGBA8": w * h * 4, "RGB8": w * h * 3, "P8": w * h, "L8": w * h,
            "G16": w * h * 2, "RGB16": w * h * 2}.get(fmt)


def read_texture(pkg, i):
    e = pkg.exports[i]
    props, p = pkg.object_props(i)
    end = e["offset"] + e["size"]
    d = pkg.data
    fmt = TEXF.get(prop(props, "Format", 0), "P8")
    best = None
    for strict in (True, False):
        for k in range(0, 128):
            try:
                r = Reader(d, p + k)
                n = r.idx()
                if not (1 <= n <= 16):
                    continue
                skip = r.i32()
                cnt = r.idx()
                if not (1 <= cnt <= 64 * 1024 * 1024):
                    continue
                ds = r.p
                if ds + cnt + 10 > end:
                    continue
                if strict and skip != ds + cnt:
                    continue
                r.p = ds + cnt
                w, h = r.i32(), r.i32()
                ub, vb = r.u8(), r.u8()
                if not (1 <= w <= 8192 and 1 <= h <= 8192):
                    continue
                if (1 << ub) != w or (1 << vb) != h:
                    if strict:
                        continue
                best = (ds, cnt, w, h)
                break
            except (IndexError, struct.error):
                continue
        if best:
            break
    if not best:
        raise ValueError("no mip data found")
    ds, cnt, w, h = best
    exp = _expected_size(fmt, w, h)
    if exp != cnt:                               # format property missing / RC variant
        guess = {w * h // 2: "DXT1", w * h * 4: "RGBA8", w * h * 3: "RGB8", w * h * 2: "G16"}
        if cnt == w * h:
            fmt = "P8" if "Palette" in props else ("DXT5" if fmt in ("DXT3", "DXT5") else "L8")
        elif cnt in guess:
            fmt = guess[cnt]
    return {"name": e["name"], "format": fmt, "width": w, "height": h,
            "data": d[ds:ds + cnt], "palette": ref_of(prop(props, "Palette")),
            "masked": bool(prop(props, "bMasked", False)),
            "alpha": bool(prop(props, "bAlphaTexture", False)), "props": props}


def read_palette(pkg, i):
    _, p = pkg.object_props(i)
    r = Reader(pkg.data, p)
    n = r.idx()
    raw = pkg.data[r.p:r.p + 4 * n]
    return [tuple(raw[k * 4:k * 4 + 4]) for k in range(n)]


def write_dds(path, fmt, w, h, data):
    lin = len(data)
    head = b"DDS " + struct.pack("<7I", 124, 0x81007, h, w, lin, 0, 0) + b"\0" * 44
    head += struct.pack("<2I4s5I", 32, 4, fmt.encode(), 0, 0, 0, 0, 0)
    head += struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(head + data)


def decode_uncompressed(tex, palette):
    """-> flat list/array of RGBA floats, bottom row first (Blender order)."""
    import numpy as np
    w, h, fmt = tex["width"], tex["height"], tex["format"]
    raw = np.frombuffer(tex["data"], dtype=np.uint8)
    if fmt == "RGBA8":
        px = raw.reshape(h, w, 4)[:, :, [2, 1, 0, 3]].astype(np.float32)
        if not (tex["alpha"] or tex["masked"]) and px[:, :, 3].max() == 0:
            px[:, :, 3] = 255
    elif fmt == "RGB8":
        px = np.concatenate([raw.reshape(h, w, 3)[:, :, [2, 1, 0]],
                             np.full((h, w, 1), 255, np.uint8)], axis=2).astype(np.float32)
    elif fmt == "P8":
        pal = np.array(palette or [(k, k, k, 255) for k in range(256)], dtype=np.float32)
        if len(pal) < 256:
            pal = np.concatenate([pal, np.zeros((256 - len(pal), 4), np.float32)])
        pal[:, 3] = 255
        if tex["masked"]:
            pal[0, 3] = 0
        px = pal[raw.reshape(h, w)]
    elif fmt == "L8":
        g = raw.reshape(h, w, 1).astype(np.float32)
        px = np.concatenate([g, g, g, np.full((h, w, 1), 255, np.float32)], axis=2)
    elif fmt == "G16":
        g = (np.frombuffer(tex["data"], dtype="<u2").reshape(h, w, 1) / 257.0).astype(np.float32)
        px = np.concatenate([g, g, g, np.full((h, w, 1), 255, np.float32)], axis=2)
    else:
        raise ValueError("unsupported texture format %s" % fmt)
    return (px[::-1] / 255.0).ravel()


# ============================================================================
#  Game package resolver
# ============================================================================

PACKAGE_EXTS = (".usx", ".utx", ".ukx", ".uax", ".ctm", ".u")
ASSET_DIR_NAMES = ("staticmeshes", "textures")


def find_game_asset_dirs(map_path, game_dir=""):
    roots = []
    if game_dir and os.path.isdir(game_dir):
        roots.append(os.path.abspath(game_dir))
    d = os.path.dirname(os.path.abspath(map_path))
    for _ in range(4):
        roots.append(d)
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    found = []
    for root in roots:
        if os.path.basename(root).lower() in ASSET_DIR_NAMES and root not in found:
            found.append(root)
        try:
            for name in os.listdir(root):
                full = os.path.join(root, name)
                if name.lower() in ASSET_DIR_NAMES and os.path.isdir(full) and full not in found:
                    found.append(full)
        except OSError:
            pass
    if game_dir and os.path.isdir(game_dir):
        base_depth = game_dir.rstrip("\\/").count(os.sep)
        for root, dirs, _files in os.walk(game_dir):
            if root.count(os.sep) - base_depth > 3:
                dirs[:] = []
                continue
            if os.path.basename(root).lower() in ASSET_DIR_NAMES and root not in found:
                found.append(root)
    return found


class GameAssets:
    def __init__(self, dirs, map_pkg, extra_dirs=()):
        self.dirs = list(dirs)
        self.paths = {}
        for folder in list(dirs) + list(extra_dirs):
            for root, _d, files in os.walk(folder):
                for fn in files:
                    stem, ext = os.path.splitext(fn)
                    if ext.lower() in (".usx", ".utx"):
                        self.paths.setdefault(stem.lower(), os.path.join(root, fn))
        self.loaded = {"mylevel": map_pkg}
        self.failed = {}
        self.map_pkg = map_pkg

    def package(self, name):
        key = (name or "").lower()
        if key in self.loaded:
            return self.loaded[key]
        pkg = None
        path = self.paths.get(key)
        if path:
            try:
                pkg = UPackage(path)
            except Exception as ex:
                self.failed[key] = str(ex)
        self.loaded[key] = pkg
        return pkg

    def resolve(self, pkg, ref):
        """(package, export_index) for an object reference, or (None, None)."""
        guard = 0
        while ref < 0 and guard < 8:
            guard += 1
            imp = pkg.imports[-ref - 1]
            top = pkg.obj_package(ref)
            groups = pkg.obj_group_path(ref).split(".")[1:-1]
            target = self.package(top)
            if target is None:
                return None, None
            i = target.find_export(imp["name"], imp["class"], groups)
            if i is None:
                return None, None
            pkg, ref = target, i + 1
        if ref > 0:
            return pkg, ref - 1
        return None, None


# ============================================================================
#  Native material graph -> simple description
# ============================================================================
#  Colour/alpha expressions:
#    ("tex", (pkg, export_index), (uscale, vscale))
#    ("mul"|"add"|"sub", A, B)      ("lerp", A, B, mask_alpha_expr)
#    ("const", (r, g, b, a))

OB_MODES = {1: "clip", 2: "mod", 3: "blend", 4: "invisible", 5: "add"}
FB_MODES = {1: "mod", 2: "blend", 3: "blend", 4: "add", 5: "mod", 6: "add", 7: "invisible"}


def _scale_expr(expr, su, sv):
    if expr is None:
        return None
    if expr[0] == "tex":
        a, b = expr[2]
        return ("tex", expr[1], (a * su, b * sv))
    if expr[0] == "const":
        return expr
    return (expr[0],) + tuple(_scale_expr(x, su, sv) for x in expr[1:])


def _refs_in_props(props):
    out = []
    for name, vals in props.items():
        for k, v in vals.items():
            if isinstance(v, tuple) and v and v[0] == "ref" and v[1]:
                out.append((name, v[1]))
    return out


class MaterialResolver:
    def __init__(self, assets, log):
        self.assets = assets
        self.log = log
        self.cache = {}
        self.unknown = collections.defaultdict(set)

    def info(self, pkg, ref, depth=0):
        P, i = self.assets.resolve(pkg, ref) if ref else (None, None)
        if P is None:
            return None
        return self.info_export(P, i, depth)

    def info_export(self, P, i, depth=0):
        key = (P.path, i)
        if key in self.cache:
            return self.cache[key]
        if depth > 16:
            return None
        self.cache[key] = None           # cycle guard
        try:
            res = self._resolve(P, i, depth)
        except Exception as ex:
            self.log.append("Material %s.%s failed: %s" % (P.pkg_name, P.exports[i]["name"], ex))
            res = None
        self.cache[key] = res
        return res

    def _sub(self, P, props, name, depth, index=0):
        ref = ref_of(prop(props, name, index=index))
        return self.info(P, ref, depth + 1) if ref else None

    def _resolve(self, P, i, depth):
        cls = P.export_class(i)
        props, _ = P.object_props(i)
        base = {"color": None, "alpha": None, "normal": None, "spec": None, "emit": None,
                "blend": None, "two_sided": bool(prop(props, "TwoSided", False)),
                "size": None, "class": cls}
        lc = cls.lower()

        if lc in ("texture", "cubemap") or lc.endswith("texture") and "Format" in props:
            if lc == "cubemap":
                return None
            t = ("tex", (P, i), (1.0, 1.0))
            w = prop(props, "USize")
            h = prop(props, "VSize")
            base["color"] = t
            base["size"] = (w, h) if isinstance(w, int) and isinstance(h, int) else None
            if prop(props, "bMasked", False):
                base["alpha"], base["blend"] = t, "clip"
            elif prop(props, "bAlphaTexture", False):
                base["alpha"], base["blend"] = t, "blend"
            return base

        if lc == "shader":
            d = self._sub(P, props, "Diffuse", depth) or {}
            o = self._sub(P, props, "Opacity", depth)
            s = self._sub(P, props, "SpecularityMask", depth)
            e = self._sub(P, props, "SelfIllumination", depth)
            base.update({"color": d.get("color"), "size": d.get("size"), "normal": d.get("normal")})
            base["alpha"] = (o.get("alpha") or o.get("color")) if o else d.get("alpha")
            base["spec"] = s.get("color") if s else None
            base["emit"] = e.get("color") if e else None
            ob = prop(props, "OutputBlending", 0)
            base["blend"] = OB_MODES.get(ob) or ("blend" if o else d.get("blend"))
            base["two_sided"] = base["two_sided"] or d.get("two_sided", False)
            return base

        if lc == "combiner":
            m1 = self._sub(P, props, "Material1", depth) or {}
            m2 = self._sub(P, props, "Material2", depth) or {}
            mk = self._sub(P, props, "Mask", depth)
            op = prop(props, "CombineOperation", 0)
            a, b = m1.get("color"), m2.get("color")
            mask_a = (mk.get("alpha") or mk.get("color")) if mk else (m2.get("alpha") or m1.get("alpha"))
            if op == 1:
                col = b
            elif op == 2 and a and b:
                col = ("mul", a, b)
            elif op == 3 and a and b:
                col = ("add", a, b)
            elif op == 4 and a and b:
                col = ("sub", a, b)
            elif op == 5 and a and b and mask_a:
                col = ("lerp", a, b, mask_a)
            elif op == 6 and a and b:
                col = ("add", a, ("mul", b, mask_a) if mask_a else b)
            elif op == 7 and mk:
                col = mk.get("color")
            else:
                col = a or b
            ao = prop(props, "AlphaOperation", 0)
            alpha = {3: m1.get("alpha"), 4: m2.get("alpha")}.get(ao, mask_a if mk else None)
            base.update({"color": col, "alpha": alpha,
                         "size": m1.get("size") or m2.get("size"),
                         "normal": m1.get("normal") or m2.get("normal"),
                         "blend": m1.get("blend") if alpha is None else "clip"})
            return base

        if lc == "finalblend":
            sub = self._sub(P, props, "Material", depth) or {}
            base.update({k: sub.get(k) for k in ("color", "alpha", "normal", "spec", "emit", "size")})
            fb = prop(props, "FrameBufferBlending", 0)
            base["blend"] = FB_MODES.get(fb) or ("clip" if prop(props, "AlphaTest", False) else sub.get("blend"))
            base["two_sided"] = base["two_sided"] or sub.get("two_sided", False)
            return base

        if lc == "constantcolor":
            c = prop(props, "Color", (255, 255, 255, 255))
            if isinstance(c, tuple) and len(c) == 4 and all(isinstance(x, int) for x in c):
                base["color"] = ("const", tuple(x / 255.0 for x in c))
            return base

        if lc.startswith("tex") and "Material" in props:     # TexScaler/Panner/Rotator/...
            sub = self._sub(P, props, "Material", depth) or {}
            su, sv = 1.0, 1.0
            if lc == "texscaler":
                su = float(prop(props, "UScale", 1.0) or 1.0)
                sv = float(prop(props, "VScale", 1.0) or 1.0)
            out = dict(sub)
            for k in ("color", "alpha", "normal", "spec", "emit"):
                out[k] = _scale_expr(sub.get(k), su, sv)
            out["class"] = cls
            return out

        # Unknown / game specific (HsBumpDiffBlend, MaterialSwitch, ...): guess from names
        refs = _refs_in_props(props)
        refs += [("Materials", r) for r in P.array_of_refs(prop(props, "Materials"))]
        self.unknown[cls].add(", ".join(sorted(props.keys())))
        for name, ref in refs:
            ln = name.lower()
            if any(t in ln for t in ("fallback", "palette", "detail", "cube", "env")):
                continue
            sub = self.info(P, ref, depth + 1)
            if not sub:
                continue
            if any(t in ln for t in ("bump", "normal", "nrm")):
                base["normal"] = base["normal"] or sub.get("color")
            elif "spec" in ln or "gloss" in ln:
                base["spec"] = base["spec"] or sub.get("color")
            elif any(t in ln for t in ("opac", "alpha", "mask")):
                base["alpha"] = base["alpha"] or sub.get("alpha") or sub.get("color")
            elif "illum" in ln or "emis" in ln or "glow" in ln:
                base["emit"] = base["emit"] or sub.get("color")
            elif base["color"] is None:
                for k in ("color", "size", "normal", "spec", "blend"):
                    base[k] = base[k] or sub.get(k)
                if sub.get("alpha") is not None and base["alpha"] is None:
                    base["alpha"] = sub["alpha"]
        return base


# ============================================================================
#  Math helpers (UE is left handed: we mirror Y)
# ============================================================================

U2R = math.pi * 2.0 / 65536.0
MIRROR = (1.0, -1.0, 1.0)


def ue_rot_matrix(pitch, yaw, roll):
    """3x3 rotation (column vectors) matching Unreal's FRotationMatrix."""
    sp, cp = math.sin(pitch * U2R), math.cos(pitch * U2R)
    sy, cy = math.sin(yaw * U2R), math.cos(yaw * U2R)
    sr, cr = math.sin(roll * U2R), math.cos(roll * U2R)
    ax = (cp * cy, cp * sy, sp)
    ay = (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp)
    az = (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp)
    return [[ax[0], ay[0], az[0]],
            [ax[1], ay[1], az[1]],
            [ax[2], ay[2], az[2]]]


def mirror_rot(m):
    return [[m[i][j] * MIRROR[i] * MIRROR[j] for j in range(3)] for i in range(3)]


def to_bl(v, g):
    return (v[0] * g, -v[1] * g, v[2] * g)


def actor_matrix(loc, rot, scale3, prepivot, g, post_scale=(1, 1, 1)):
    """World = Loc + PostScale * R * (Scale * (v - PrePivot)), converted to Blender."""
    R = mirror_rot(ue_rot_matrix(*rot))
    L = to_bl(loc, g)
    P = to_bl(prepivot, g)
    M = [[post_scale[i] * R[i][j] * scale3[j] for j in range(3)] for i in range(3)]
    t = [L[i] - sum(M[i][j] * P[j] for j in range(3)) for i in range(3)]
    return [[M[0][0], M[0][1], M[0][2], t[0]],
            [M[1][0], M[1][1], M[1][2], t[1]],
            [M[2][0], M[2][1], M[2][2], t[2]],
            [0.0, 0.0, 0.0, 1.0]]


def ue_light_color(hue, sat):
    h = float(hue)
    if h < 86:
        c = ((85 - h) / 85.0, h / 85.0, 0.0)
    elif h < 171:
        c = (0.0, (170 - h) / 85.0, (h - 85) / 85.0)
    else:
        c = ((h - 170) / 85.0, 0.0, (255 - h) / 84.0)
    s = sat / 255.0     # Unreal: 255 = white, 0 = full colour
    return tuple(max(0.0, min(1.0, ci + s * (1.0 - ci))) for ci in c)


# ============================================================================
#  Asset index (UModel export folders)
# ============================================================================

IMAGE_EXTS = (".tga", ".png", ".dds", ".bmp", ".jpg", ".jpeg", ".tif", ".tiff")
MESH_EXTS = (".pskx", ".psk")


class AssetIndex:
    def __init__(self, folders):
        self.images = collections.defaultdict(list)
        self.meshes = collections.defaultdict(list)
        self.mats = collections.defaultdict(list)
        self.props = collections.defaultdict(list)
        self.folders = [f for f in folders if f and os.path.isdir(f)]
        for folder in self.folders:
            for root, _dirs, files in os.walk(folder):
                for fn in files:
                    low = fn.lower()
                    full = os.path.join(root, fn)
                    if low.endswith(".props.txt"):
                        self.props[low[:-10]].append(full)
                        continue
                    stem, ext = os.path.splitext(low)
                    if ext in IMAGE_EXTS:
                        self.images[stem].append(full)
                    elif ext in MESH_EXTS:
                        self.meshes[stem].append(full)
                    elif ext == ".mat":
                        self.mats[stem].append(full)

    @staticmethod
    def _pick(paths, pkg, prefer_ext=None):
        if not paths:
            return None
        def score(p):
            s = 0
            parts = [x.lower() for x in re.split(r"[\\/]", p)]
            if pkg and pkg.lower() in parts:
                s -= 10
            if prefer_ext:
                ext = os.path.splitext(p)[1].lower()
                if ext in prefer_ext:
                    s += prefer_ext.index(ext)
            return s
        return sorted(paths, key=score)[0]

    def image(self, name, pkg=None):
        return self._pick(self.images.get(name.lower()), pkg, IMAGE_EXTS)

    def mesh(self, name, pkg=None):
        return self._pick(self.meshes.get(name.lower()), pkg, MESH_EXTS)

    def mat(self, name, pkg=None):
        return self._pick(self.mats.get(name.lower()), pkg)

    def props_txt(self, name, pkg=None):
        return self._pick(self.props.get(name.lower()), pkg)


def read_mat_file(path):
    params = {}
    try:
        with open(path, "r", errors="replace") as f:
            for line in f:
                if "=" in line:
                    k, v = line.split("=", 1)
                    v = v.strip().strip("'\"")
                    if "." in v and "'" not in v:
                        v = v.split(".")[-1]
                    if v and v.lower() != "none":
                        params[k.strip().lower()] = v
    except OSError:
        pass
    return params


def blend_from_props_text(path):
    try:
        with open(path, "r", errors="replace") as f:
            t = f.read()
    except OSError:
        return None, False
    two_sided = bool(re.search(r"\bb?TwoSided\s*=\s*(true|1)", t, re.I))
    mode = None
    if re.search(r"OB_Brighten|FB_Brighten|FB_Add", t):
        mode = "add"
    elif re.search(r"OB_Modulate|FB_Modulate", t):
        mode = "mod"
    elif re.search(r"OB_Translucent|FB_Translucent|FB_AlphaBlend|OB_Normal.*Opacity", t):
        mode = "blend"
    elif re.search(r"OB_Masked|bMasked\s*=\s*(true|1)|bAlphaTest\s*=\s*(true|1)", t, re.I):
        mode = "clip"
    return mode, two_sided


# ============================================================================
#  Blender side
# ============================================================================

def _socket(node, *names):
    for n in names:
        s = node.inputs.get(n)
        if s is not None:
            return s
    return None


def _set_blend(mat, mode):
    if mode is None:
        return
    if hasattr(mat, "surface_render_method"):          # Blender 4.2+
        try:
            mat.surface_render_method = "DITHERED" if mode == "clip" else "BLENDED"
        except Exception:
            pass
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = {"clip": "CLIP", "blend": "BLEND",
                                "add": "BLEND", "mod": "BLEND"}[mode]
        except Exception:
            try:
                mat.blend_method = "HASHED"
            except Exception:
                pass
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = "CLIP" if mode == "clip" else "HASHED"
        except Exception:
            pass


class CtmImporter:
    def __init__(self, op, context):
        self.op = op
        self.context = context
        self.g = op.scale
        self.missing = collections.defaultdict(set)      # package -> {(class, name)}
        self.mat_cache = {}
        self.mesh_cache = {}
        self.image_cache = {}
        self.log = []
        self.counts = collections.Counter()
        self.missing_pkgs = set()

    # ---------------------------------------------------------------- setup
    def run(self, filepath):
        self.pkg = UPackage(filepath)
        folders = [f.strip() for f in re.split(r"[;|\n]", self.op.asset_dirs) if f.strip()]
        if self.op.use_map_folder_assets:
            folders.append(os.path.dirname(filepath))
        self.files = AssetIndex(folders)                 # optional UModel exports
        self.map_name = os.path.splitext(os.path.basename(filepath))[0]

        # native game packages: <GameData>/StaticMeshes/*.usx, <GameData>/Textures/*.utx
        self.game_dirs = find_game_asset_dirs(filepath, bpy.path.abspath(self.op.game_dir))
        self.assets = GameAssets(self.game_dirs, self.pkg)
        self.assets.loaded[self.pkg.pkg_name.lower()] = self.pkg
        self.resolver = MaterialResolver(self.assets, self.log)
        import tempfile
        self.cache_dir = os.path.join(tempfile.gettempdir(), "rc_ctm_textures")
        os.makedirs(self.cache_dir, exist_ok=True)

        root = bpy.data.collections.new(self.map_name)
        self.context.scene.collection.children.link(root)
        self.root = root
        self.cols = {}

        # gather actors
        self.actors = []
        for i, e in enumerate(self.pkg.exports):
            if not (e["flags"] & RF_HasStack) or e["size"] <= 0:
                continue
            props, _ = self.pkg.object_props(i)
            if "Location" not in props and "Level" not in props:
                continue
            self.actors.append((i, self.pkg.export_class(i), e["name"], props))

        if self.op.import_bsp:
            self.import_bsp()
        self.import_actors()
        if self.op.set_world:
            self.setup_world()
        self.write_report()
        return self.counts

    def col(self, name, hidden=False):
        c = self.cols.get(name)
        if c is None:
            c = bpy.data.collections.new("%s_%s" % (self.map_name, name))
            self.root.children.link(c)
            if hidden:
                c.hide_render = True
                c.hide_viewport = True
            self.cols[name] = c
        return c

    # ---------------------------------------------------------- textures
    def load_image(self, name, pkg=None, non_color=False):
        """Image from a UModel export folder, by name."""
        key = ("file", name.lower())
        if key in self.image_cache:
            return self.image_cache[key]
        path = self.files.image(name, pkg)
        img = None
        if path:
            try:
                img = bpy.data.images.load(path, check_existing=True)
            except Exception as ex:
                self.log.append("Failed to load image %s: %s" % (path, ex))
        self.image_cache[key] = img
        return img

    def native_image(self, P, i):
        key = (P.path, i)
        if key in self.image_cache:
            return self.image_cache[key]
        res = None
        name = P.exports[i]["name"]
        try:
            tex = read_texture(P, i)
            fmt, w, h = tex["format"], tex["width"], tex["height"]
            if fmt in ("DXT1", "DXT3", "DXT5"):
                path = os.path.join(self.cache_dir, "%s_%s.dds" % (P.pkg_name, name))
                write_dds(path, fmt, w, h, tex["data"])
                img = bpy.data.images.load(path, check_existing=False)
                img.name = name
            else:
                pal = None
                if fmt == "P8" and tex["palette"]:
                    PP, pi = self.assets.resolve(P, tex["palette"])
                    if PP is not None:
                        pal = read_palette(PP, pi)
                px = decode_uncompressed(tex, pal)
                img = bpy.data.images.new(name, w, h, alpha=True)
                try:
                    img.pixels.foreach_set(px)
                except Exception:
                    img.pixels[:] = list(px)
            try:
                img.pack()
            except Exception:
                try:
                    img.pack(as_png=True)
                except Exception:
                    pass
            img["rc_format"] = fmt
            img["rc_package"] = P.pkg_name
            has_alpha = fmt in ("DXT3", "DXT5", "RGBA8") or tex["masked"] or tex["alpha"]
            res = (img, has_alpha, fmt in ("L8", "G16"), (w, h))
            self.counts["textures"] += 1
        except Exception as ex:
            self.log.append("Texture %s.%s unreadable: %s" % (P.pkg_name, name, ex))
            self.missing[P.pkg_name].add(("Texture (unreadable)", name))
        self.image_cache[key] = res
        return res

    def tex_lookup(self, texkey):
        """-> (image, has_alpha, is_gray, (w, h)) or None"""
        if texkey[0] == "file":
            img = self.load_image(texkey[1], texkey[2])
            if img is None:
                return None
            return (img, img.channels == 4, img.channels == 1, tuple(img.size))
        P, i = texkey
        return self.native_image(P, i)

    # --------------------------------------------------------- materials
    def material_for(self, pkg, ref, hint_flags=0):
        if not ref:
            return self.named_material("RC_Default", "Material", None, hint_flags)
        name = pkg.obj_name(ref)
        cls = pkg.obj_class(ref)
        pkgname = pkg.obj_package(ref) if ref < 0 else pkg.pkg_name
        if self.op.import_native:
            P, i = self.assets.resolve(pkg, ref)
            if P is not None:
                key = ("native", P.path, i)
                if key in self.mat_cache:
                    return self.mat_cache[key]
                info = self.resolver.info_export(P, i)
                if info and (info.get("color") or info.get("alpha") or info.get("normal")):
                    mat = self.new_material(P.exports[i]["name"], info, hint_flags,
                                            P.export_class(i), P.pkg_name)
                    self.mat_cache[key] = mat
                    return mat
            elif self.assets.package(pkgname) is None:
                self.missing_pkgs.add(pkgname)
        return self.named_material(name, cls, pkgname, hint_flags)

    def named_material(self, name, cls, pkgname, hint_flags=0):
        """Material from a UModel export (.mat / image by name), or a placeholder."""
        key = ("named", name.lower())
        if key in self.mat_cache:
            return self.mat_cache[key]
        info = {"color": None, "alpha": None, "normal": None, "spec": None, "emit": None,
                "blend": None, "two_sided": False, "size": None}
        mpath = self.files.mat(name, pkgname)
        params = read_mat_file(mpath) if mpath else {}
        ppath = self.files.props_txt(name, pkgname)
        if ppath:
            info["blend"], info["two_sided"] = blend_from_props_text(ppath)
        if not params and self.files.image(name, pkgname):
            params = {"diffuse": name}
        def t(slot):
            v = params.get(slot)
            return ("tex", ("file", v, pkgname), (1.0, 1.0)) if v and self.files.image(v, pkgname) else None
        info["color"] = t("diffuse")
        info["alpha"] = t("opacity") or t("mask")
        info["normal"] = t("normal")
        info["spec"] = t("specular")
        info["emit"] = t("emissive")
        if info["alpha"] and info["blend"] is None:
            info["blend"] = "blend" if params.get("opacity") else "clip"
        if info["color"] is None and name != "RC_Default":
            self.missing[pkgname or "?"].add((cls or "Material", name))
        mat = self.new_material(name, info, hint_flags, cls, pkgname)
        self.mat_cache[key] = mat
        return mat

    def new_material(self, name, info, hint_flags, cls, pkgname):
        mat = bpy.data.materials.new(name)
        mat["rc_class"] = cls or ""
        mat["rc_package"] = pkgname or ""
        mat.use_nodes = True
        self.counts["materials"] += 1
        mode = info.get("blend")
        if mode is None:
            if hint_flags & PF_Masked:
                mode = "clip"
            elif hint_flags & PF_Modulated:
                mode = "mod"
            elif hint_flags & PF_Translucent:
                mode = "blend"
        unlit = bool(hint_flags & PF_Unlit)
        two_sided = bool(info.get("two_sided")) or bool(hint_flags & PF_TwoSided)
        size = self._build_info_nodes(mat, info, mode, unlit)
        size = info.get("size") or size
        if size and size[0] and size[1]:
            mat["rc_tex_size"] = (int(size[0]), int(size[1]))
        else:
            fs = self.op.fallback_tex_size
            mat["rc_tex_size"] = (fs, fs)
            h = (hash(name) & 0xFFFFFF)
            mat.diffuse_color = (((h >> 16) & 255) / 255.0, ((h >> 8) & 255) / 255.0,
                                 (h & 255) / 255.0, 1.0)
        mat["rc_blend"] = mode or "opaque"
        mat["rc_two_sided"] = two_sided
        mat.use_backface_culling = False
        return mat

    def _mix(self, nodes, links, blend, a, b, fac=None):
        try:
            n = nodes.new("ShaderNodeMix")
            n.data_type = "RGBA"
            n.blend_type = blend
            ins = [s for s in n.inputs if s.type == "RGBA"]
            A, B, F = ins[0], ins[1], n.inputs[0]
            out = [s for s in n.outputs if s.type == "RGBA"][0]
        except Exception:
            n = nodes.new("ShaderNodeMixRGB")
            n.blend_type = blend
            F, A, B, out = n.inputs[0], n.inputs[1], n.inputs[2], n.outputs[0]
        if fac is None:
            F.default_value = 1.0
        else:
            links.new(fac, F)
        links.new(a, A)
        links.new(b, B)
        return out

    def _build_info_nodes(self, mat, info, mode, unlit):
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        nodes.clear()
        out = nodes.new("ShaderNodeOutputMaterial")
        out.location = (700, 0)
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (350, 0)
        texnodes = {}
        state = {"y": 400, "size": None}

        def tex(expr, non_color=False):
            texkey, uvx = expr[1], expr[2]
            k = (id(texkey[0]), texkey[1], uvx)
            if k in texnodes:
                return texnodes[k]
            found = self.tex_lookup(texkey)
            if not found:
                texnodes[k] = None
                return None
            img, has_alpha, gray, size = found
            if non_color:
                try:
                    img.colorspace_settings.name = "Non-Color"
                except Exception:
                    pass
            n = nodes.new("ShaderNodeTexImage")
            n.image = img
            n.label = img.name
            n.location = (-500, state["y"])
            state["y"] -= 280
            if uvx != (1.0, 1.0):
                uv = nodes.new("ShaderNodeTexCoord")
                uv.location = (-1000, state["y"] + 280)
                mp = nodes.new("ShaderNodeMapping")
                mp.location = (-800, state["y"] + 280)
                mp.inputs["Scale"].default_value = (uvx[0], uvx[1], 1.0)
                links.new(uv.outputs["UV"], mp.inputs["Vector"])
                links.new(mp.outputs["Vector"], n.inputs["Vector"])
            if state["size"] is None:
                state["size"] = size
            texnodes[k] = (n, has_alpha, gray)
            return texnodes[k]

        def color(expr, non_color=False):
            if expr is None:
                return None
            kind = expr[0]
            if kind == "tex":
                t = tex(expr, non_color)
                return t[0].outputs["Color"] if t else None
            if kind == "const":
                n = nodes.new("ShaderNodeRGB")
                n.outputs[0].default_value = tuple(expr[1][:3]) + (1.0,)
                return n.outputs[0]
            a, b = color(expr[1]), color(expr[2])
            if a is None or b is None:
                return a or b
            if kind == "lerp":
                return self._mix(nodes, links, "MIX", a, b, alpha(expr[3]))
            return self._mix(nodes, links, {"mul": "MULTIPLY", "add": "ADD", "sub": "SUBTRACT"}[kind], a, b)

        def alpha(expr):
            if expr is None:
                return None
            if expr[0] == "tex":
                t = tex(expr)
                if not t:
                    return None
                return t[0].outputs["Alpha"] if t[1] else t[0].outputs["Color"]
            return color(expr)

        col = color(info.get("color"))
        if col is not None:
            links.new(col, bsdf.inputs["Base Color"])
        alp = alpha(info.get("alpha"))
        if mode == "invisible":
            bsdf.inputs["Alpha"].default_value = 0.0
            mode = "blend"
        elif alp is not None:
            links.new(alp, bsdf.inputs["Alpha"])
            if mode is None:
                mode = "clip"

        nexpr = info.get("normal")
        if nexpr and nexpr[0] == "tex":
            t = tex(nexpr, non_color=True)
            if t:
                if t[2]:       # grey-scale -> height map
                    bn = nodes.new("ShaderNodeBump")
                    bn.location = (0, -350)
                    links.new(t[0].outputs["Color"], bn.inputs["Height"])
                    links.new(bn.outputs["Normal"], bsdf.inputs["Normal"])
                else:
                    nm = nodes.new("ShaderNodeNormalMap")
                    nm.location = (0, -350)
                    links.new(t[0].outputs["Color"], nm.inputs["Color"])
                    links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

        sp = color(info.get("spec"))
        ss = _socket(bsdf, "Specular IOR Level", "Specular")
        if sp is not None and ss is not None:
            links.new(sp, ss)

        em = color(info.get("emit"))
        es = _socket(bsdf, "Emission Color", "Emission")
        if em is not None and es is not None:
            links.new(em, es)
            st = bsdf.inputs.get("Emission Strength")
            if st is not None:
                st.default_value = 1.0

        surface = bsdf.outputs["BSDF"]
        if unlit or mode in ("add", "mod"):
            if mode == "mod":
                tr = nodes.new("ShaderNodeBsdfTransparent")
                tr.location = (350, 300)
                if col is not None:
                    links.new(col, tr.inputs["Color"])
                surface = tr.outputs["BSDF"]
            else:
                emn = nodes.new("ShaderNodeEmission")
                emn.location = (350, 300)
                if col is not None:
                    links.new(col, emn.inputs["Color"])
                surface = emn.outputs["Emission"]
                if mode == "add":
                    tr = nodes.new("ShaderNodeBsdfTransparent")
                    add = nodes.new("ShaderNodeAddShader")
                    add.location = (550, 300)
                    links.new(tr.outputs["BSDF"], add.inputs[0])
                    links.new(emn.outputs["Emission"], add.inputs[1])
                    surface = add.outputs["Shader"]
                elif alp is not None:
                    tr = nodes.new("ShaderNodeBsdfTransparent")
                    mix = nodes.new("ShaderNodeMixShader")
                    mix.location = (550, 300)
                    links.new(alp, mix.inputs["Fac"])
                    links.new(tr.outputs["BSDF"], mix.inputs[1])
                    links.new(emn.outputs["Emission"], mix.inputs[2])
                    surface = mix.outputs["Shader"]
        links.new(surface, out.inputs["Surface"])
        _set_blend(mat, mode)
        return state["size"]

    # ---------------------------------------------------------------- BSP
    def import_bsp(self):
        pkg = self.pkg
        model_idx = None
        # the main world model is the largest Model export
        models = [i for i, e in enumerate(pkg.exports) if pkg.export_class(i) == "Model"]
        if models:
            model_idx = max(models, key=lambda i: pkg.exports[i]["size"])
        if model_idx is None:
            return
        try:
            m = read_model(pkg, model_idx)
        except Exception as ex:
            self.log.append("BSP read failed: %s" % ex)
            return
        g = self.g
        skip = PF_Portal
        if not self.op.import_invisible:
            skip |= PF_Invisible
        if not self.op.import_backdrop:
            skip |= PF_FakeBackdrop

        # aggregate polyflags per material for blend hints
        flags_per_mat = collections.defaultdict(int)
        for s in m.surfs:
            flags_per_mat[s["mat"]] |= s["flags"]

        slot_of = {}
        materials = []
        vmap = {}
        verts, faces, face_mat, uvs = [], [], [], []
        for plane, nflags, vpool, si, nv in m.nodes:
            if nv < 3 or not (0 <= si < len(m.surfs)):
                continue
            s = m.surfs[si]
            if s["flags"] & skip:
                continue
            ids = []
            for k in range(nv):
                pi = m.verts[vpool + k][0]
                if not ids or ids[-1] != pi:
                    ids.append(pi)
            if len(ids) > 1 and ids[0] == ids[-1]:
                ids.pop()
            if len(set(ids)) < 3:
                continue
            ids.reverse()                       # mirrored Y -> flip winding
            mref = s["mat"]
            if mref not in slot_of:
                mat = self.material_for(self.pkg, mref, flags_per_mat[mref])
                slot_of[mref] = len(materials)
                materials.append(mat)
            mat = materials[slot_of[mref]]
            tw, th = mat.get("rc_tex_size", (256, 256))
            base = m.points[s["base"]]
            tu = m.vectors[s["u"]]
            tv = m.vectors[s["v"]]
            face = []
            for pi in ids:
                if pi not in vmap:
                    vmap[pi] = len(verts)
                    verts.append(to_bl(m.points[pi], g))
                face.append(vmap[pi])
                P = m.points[pi]
                dx = (P[0] - base[0], P[1] - base[1], P[2] - base[2])
                u = (dx[0] * tu[0] + dx[1] * tu[1] + dx[2] * tu[2]) / max(tw, 1)
                v = (dx[0] * tv[0] + dx[1] * tv[1] + dx[2] * tv[2]) / max(th, 1)
                uvs.extend((u, -v))
            faces.append(face)
            face_mat.append(slot_of[mref])

        if not faces:
            return
        me = bpy.data.meshes.new(self.map_name + "_BSP")
        me.from_pydata(verts, [], faces)
        for mat in materials:
            me.materials.append(mat)
        me.polygons.foreach_set("material_index", face_mat)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", uvs)
        me.validate(clean_customdata=False)
        me.update()
        ob = bpy.data.objects.new(self.map_name + "_BSP", me)
        ob["rc_class"] = "Model"
        self.col("BSP").objects.link(ob)
        self.counts["bsp_faces"] += len(faces)

    # ------------------------------------------------------- static meshes
    def get_static_mesh(self, pkg, ref):
        name = pkg.obj_name(ref)
        pkgname = pkg.obj_package(ref) if ref < 0 else pkg.pkg_name
        P, i = self.assets.resolve(pkg, ref) if self.op.import_native else (None, None)
        key = (P.path, i) if P is not None else ("file", (pkgname or "").lower(), name.lower())
        if key in self.mesh_cache:
            return self.mesh_cache[key]
        me = None
        if P is not None:
            try:
                me = self.build_native_mesh(P, i)
                self.counts["static_meshes"] += 1
            except Exception as ex:
                self.log.append("StaticMesh %s.%s unreadable: %s" % (P.pkg_name, name, ex))
        elif self.op.import_native and self.assets.package(pkgname) is None:
            self.missing_pkgs.add(pkgname)
        if me is None:
            path = self.files.mesh(name, pkgname)
            if path:
                try:
                    me = self.build_psk_mesh(name, read_psk(path), pkgname)
                    self.counts["static_meshes"] += 1
                except Exception as ex:
                    self.log.append("Failed to read %s: %s" % (path, ex))
        if me is None:
            what = "StaticMesh (unreadable)" if P is not None else "StaticMesh"
            self.missing[pkgname or "?"].add((what, name))
        self.mesh_cache[key] = me
        return me

    def build_native_mesh(self, P, i):
        e = P.exports[i]
        props, p = P.object_props(i)
        end = e["offset"] + e["size"]
        sm = parse_static_mesh_binary(P.data, p, end)
        if sm is None:
            raise ValueError("layout not recognised (size %d, props end +%d, bytes %s)"
                             % (e["size"], p - e["offset"], P.data[p:p + 240].hex()))
        g = self.g
        raw_v, raw_n = sm["verts"], sm["normals"]
        tris = sm_triangles(sm)
        # Decide winding from the stored vertex normals (BSP convention if none)
        agree = 0 if raw_n else 1
        for a, b, c, _ in (tris[:4000] if raw_n else []):
            A, B, C = raw_v[a], raw_v[b], raw_v[c]
            u = (B[0] - A[0], B[1] - A[1], B[2] - A[2])
            v = (C[0] - A[0], C[1] - A[1], C[2] - A[2])
            cr = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            nn = [raw_n[a][k] + raw_n[b][k] + raw_n[c][k] for k in range(3)]
            dp = cr[0] * nn[0] + cr[1] * nn[1] + cr[2] * nn[2]
            agree += 1 if dp > 0 else (-1 if dp < 0 else 0)
        reverse = (agree >= 0) != self.op.flip_static_winding

        verts = [to_bl(v, g) for v in raw_v]
        faces, fmat, seen = [], [], set()
        for a, b, c, si in tris:
            if a == b or b == c or a == c:
                continue
            f = (a, c, b) if reverse else (a, b, c)
            kk = tuple(sorted(f)) + (f[(f.index(min(f)) + 1) % 3],)
            if kk in seen:
                continue
            seen.add(kk)
            faces.append(f)
            fmat.append(si)
        me = bpy.data.meshes.new(e["name"])
        me.from_pydata(verts, [], faces)

        refs = sm_material_refs(P, props)
        nsec = max(1, len(sm["sections"]))
        for si in range(nsec):
            ref = refs[si] if si < len(refs) else 0
            if ref:
                mat = self.material_for(P, ref)
            else:
                mat = self.named_material("%s_Section%d" % (e["name"], si), "Material", P.pkg_name)
            me.materials.append(mat)
        me.polygons.foreach_set("material_index", [min(m, nsec - 1) for m in fmat])

        for n, stream in enumerate(sm["uvs"]):
            ul = me.uv_layers.new(name="UVMap" if n == 0 else "UVMap%d" % (n + 1))
            data = []
            for f in faces:
                for vi in f:
                    data.extend((stream[2 * vi], 1.0 - stream[2 * vi + 1]))
            ul.data.foreach_set("uv", data)

        if sm["colors"] and self.op.import_vertex_colors:
            try:
                raw = sm["colors"][0]
                ca = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
                data = []
                for k in range(len(verts)):
                    b, gg, r, a = raw[4 * k:4 * k + 4]     # FColor in memory is BGRA
                    data.extend((r / 255.0, gg / 255.0, b / 255.0, a / 255.0))
                ca.data.foreach_set("color", data)
            except Exception:
                pass

        me.validate(clean_customdata=False)
        if self.op.smooth_static:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            try:
                if hasattr(me, "use_auto_smooth"):
                    me.use_auto_smooth = True
                if raw_n:
                    me.normals_split_custom_set_from_vertices([(n[0], -n[1], n[2]) for n in raw_n])
            except Exception:
                pass
        me.update()
        me["rc_package"] = P.pkg_name
        me["rc_layout"] = str(sm["layout"])
        return me

    def build_psk_mesh(self, name, psk, pkgname):
        g = self.g
        pts, wedges = psk["points"], psk["wedges"]
        verts = [to_bl(p, g) for p in pts]
        faces, uvs, fmat, colors, extra = [], [], [], [], []
        seen = set()
        flip = self.op.flip_static_winding
        for w0, w1, w2, mi in psk["faces"]:
            order = (w0, w2, w1) if flip else (w0, w1, w2)
            try:
                pidx = tuple(wedges[w][0] for w in order)
            except IndexError:
                continue
            if len(set(pidx)) < 3:
                continue
            k = tuple(sorted(pidx)) + (pidx[0] < pidx[1],)
            if k in seen:            # identical duplicate face
                continue
            seen.add(k)
            faces.append(pidx)
            fmat.append(mi)
            for w in order:
                uvs.extend((wedges[w][1], 1.0 - wedges[w][2]))
                if psk["colors"] and w < len(psk["colors"]):
                    c = psk["colors"][w]
                    colors.extend((c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, c[3] / 255.0))
            extra.append(order)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        mat_names = psk["materials"] or [name + "_mat"]
        for mn in mat_names:
            me.materials.append(self.named_material(mn, "Material", None))
        me.polygons.foreach_set("material_index",
                                [min(m, len(mat_names) - 1) for m in fmat])
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", uvs)
        for n, layer in enumerate(psk["extra_uvs"]):
            ul = me.uv_layers.new(name="UVMap%d" % (n + 1))
            data = []
            for order in extra:
                for w in order:
                    u, v = layer[w] if w < len(layer) else (0.0, 0.0)
                    data.extend((u, 1.0 - v))
            ul.data.foreach_set("uv", data)
        if colors and self.op.import_vertex_colors:
            try:
                ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
                ca.data.foreach_set("color", colors)
            except Exception:
                pass
        if self.op.smooth_static:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.validate(clean_customdata=False)
        me.update()
        me["rc_package"] = pkgname or ""
        return me

    # --------------------------------------------------------------- actors
    def import_actors(self):
        pkg = self.pkg
        for i, cls, name, props in self.actors:
            try:
                if prop(props, "StaticMesh") is not None and self.op.import_static_meshes:
                    self.make_mesh_actor(i, cls, name, props)
                elif self.is_light(cls, props):
                    if self.op.import_lights:
                        self.make_light(cls, name, props)
                elif prop(props, "Brush") is not None and (cls.endswith("Volume") or cls in ("Brush",) or "Volume" in cls):
                    if cls == "Brush":
                        if self.op.import_csg_brushes:
                            self.make_brush(cls, name, props, "CSGBrushes")
                    elif self.op.import_volumes:
                        self.make_brush(cls, name, props, "Volumes")
                elif self.op.import_actors:
                    self.make_empty(cls, name, props, "Actors")
            except Exception as ex:
                self.log.append("Actor %s (%s) failed: %s" % (name, cls, ex))

    def common(self, ob, cls, name, props):
        ob["rc_class"] = cls
        ob["rc_name"] = name
        for key in ("Tag", "Event", "Group"):
            v = prop(props, key)
            if isinstance(v, str) and v and v != "None":
                ob["rc_" + key.lower()] = v

    def transform(self, props, with_scale=True):
        loc = prop(props, "Location", (0.0, 0.0, 0.0))
        rot = prop(props, "Rotation", (0, 0, 0))
        pp = prop(props, "PrePivot", (0.0, 0.0, 0.0))
        s = 1.0
        s3 = (1.0, 1.0, 1.0)
        if with_scale:
            ds = prop(props, "DrawScale", 1.0)
            s = ds if isinstance(ds, float) else 1.0
            d3 = prop(props, "DrawScale3D", (1.0, 1.0, 1.0))
            if isinstance(d3, tuple) and len(d3) == 3 and isinstance(d3[0], float):
                s3 = d3
        scale3 = (s * s3[0], s * s3[1], s * s3[2])
        return Matrix(actor_matrix(loc, rot, scale3, pp, self.g))

    def make_mesh_actor(self, i, cls, name, props):
        ref = ref_of(prop(props, "StaticMesh"))
        me = self.get_static_mesh(self.pkg, ref) if ref else None
        mesh_name = self.pkg.obj_name(ref) if ref else "None"
        if me is None:
            ob = bpy.data.objects.new("%s [%s]" % (name, mesh_name), None)
            ob.empty_display_type = "CUBE"
            ob.empty_display_size = 32 * self.g
            coll = self.col("MissingMeshes")
            self.counts["placeholders"] += 1
        else:
            ob = bpy.data.objects.new(name, me)
            coll = self.col("StaticMeshes")
            self.counts["mesh_actors"] += 1
        ob.matrix_world = self.transform(props)
        ob["rc_static_mesh"] = self.pkg.obj_group_path(ref) if ref else ""
        self.common(ob, cls, name, props)
        if prop(props, "bUnlit"):
            ob["rc_unlit"] = True
        if prop(props, "bHidden"):
            ob.hide_render = True
        coll.objects.link(ob)
        # material overrides
        skins = self.pkg.array_of_refs(prop(props, "Skins"))
        if me is not None and skins:
            for si, sref in enumerate(skins):
                if sref and si < len(ob.material_slots):
                    ob.material_slots[si].link = "OBJECT"
                    ob.material_slots[si].material = self.material_for(self.pkg, sref)

    @staticmethod
    def is_light(cls, props):
        if "light" in cls.lower() and ("LightBrightness" in props or "LightRadius" in props
                               or cls in ("Light", "Sunlight", "Spotlight")):
            return True
        lt = prop(props, "LightType")
        return isinstance(lt, int) and lt > 0 and "LightBrightness" in props

    def make_light(self, cls, name, props):
        g = self.g
        lt = prop(props, "LightType", 1)
        if lt == 0:
            return
        bright = float(prop(props, "LightBrightness", 64.0))
        radius = float(prop(props, "LightRadius", 400.0))
        hue = prop(props, "LightHue", 0)
        sat = prop(props, "LightSaturation", 255)
        cone = prop(props, "LightCone")
        color = ue_light_color(hue, sat)
        if "Sun" in cls or "Directional" in cls:
            ld = bpy.data.lights.new(name, "SUN")
            ld.energy = bright / 255.0 * self.op.sun_strength
            ld.angle = math.radians(1.0)
        elif cone is not None and self.op.spot_from_cone:
            ld = bpy.data.lights.new(name, "SPOT")
            ld.spot_size = math.radians(max(1.0, min(180.0, cone / 255.0 * 180.0)))
            inner = prop(props, "LightRadiusInner")
            ld.spot_blend = 0.5 if inner is None else max(0.0, min(1.0, 1.0 - inner / 255.0))
        else:
            ld = bpy.data.lights.new(name, "POINT")
        if ld.type != "SUN":
            r_m = min(radius * g, self.op.light_radius_cap)
            ld.energy = bright / 255.0 * self.op.light_power * r_m * r_m
            ld.shadow_soft_size = 4.0 * g
            if hasattr(ld, "use_custom_distance"):
                ld.use_custom_distance = True
                ld.cutoff_distance = radius * g
        ld.color = color
        ld["rc_brightness"] = bright
        ld["rc_radius"] = radius
        ld["rc_hue"] = int(hue)
        ld["rc_saturation"] = int(sat)
        ld["rc_light_type"] = int(lt)
        if cone is not None:
            ld["rc_cone"] = int(cone)
        ob = bpy.data.objects.new(name, ld)
        # Unreal lights shine along +X, Blender lights along -Z
        fix = Matrix.Rotation(-math.pi / 2.0, 4, "Y")
        ob.matrix_world = self.transform(props, with_scale=False) @ fix
        self.common(ob, cls, name, props)
        self.col("Lights").objects.link(ob)
        self.counts["lights"] += 1

    def make_brush(self, cls, name, props, colname):
        pkg = self.pkg
        mref = ref_of(prop(props, "Brush"))
        if mref <= 0:
            return
        model = read_model(pkg, mref - 1)
        if model.polys_ref <= 0:
            return
        polys = read_polys(pkg, model.polys_ref - 1)
        g = self.g
        verts, faces = [], []
        for p in polys:
            if len(p["verts"]) < 3:
                continue
            base = len(verts)
            verts.extend(to_bl(v, g) for v in p["verts"])
            faces.append(list(range(base + len(p["verts"]) - 1, base - 1, -1)))
        if not faces:
            return
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(name, me)
        main = struct_field(prop(props, "MainScale"), "Scale", (1.0, 1.0, 1.0))
        post = struct_field(prop(props, "PostScale"), "Scale", (1.0, 1.0, 1.0))
        loc = prop(props, "Location", (0.0, 0.0, 0.0))
        rot = prop(props, "Rotation", (0, 0, 0))
        pp = prop(props, "PrePivot", (0.0, 0.0, 0.0))
        ob.matrix_world = Matrix(actor_matrix(loc, rot, main, pp, g, post))
        ob.display_type = "WIRE"
        ob.hide_render = True
        csg = prop(props, "CsgOper")
        if csg is not None:
            ob["rc_csg_oper"] = int(csg)
        self.common(ob, cls, name, props)
        self.col(colname, hidden=(colname == "CSGBrushes")).objects.link(ob)
        self.counts["brushes"] += 1

    def make_empty(self, cls, name, props, colname):
        if "Location" not in props:
            return
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_type = "ARROWS" if "Rotation" in props else "PLAIN_AXES"
        ob.empty_display_size = 24 * self.g
        ob.matrix_world = self.transform(props, with_scale=False)
        self.common(ob, cls, name, props)
        self.col(colname).objects.link(ob)
        self.counts["actors"] += 1

    # ---------------------------------------------------------------- world
    def setup_world(self):
        info = next((p for i, c, n, p in self.actors if c == "LevelInfo"), None)
        if info is None:
            return
        world = self.context.scene.world or bpy.data.worlds.new(self.map_name)
        self.context.scene.world = world
        amb_b = prop(info, "AmbientBrightness", 0)
        col = ue_light_color(prop(info, "AmbientHue", 0), prop(info, "AmbientSaturation", 255))
        k = max(0.02, amb_b / 255.0)
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        fog = prop(info, "DistanceFogColor")
        if bg:
            if isinstance(fog, tuple) and len(fog) == 4:
                bg.inputs["Color"].default_value = (fog[0] / 255.0, fog[1] / 255.0, fog[2] / 255.0, 1.0)
            else:
                bg.inputs["Color"].default_value = (col[0], col[1], col[2], 1.0)
            bg.inputs["Strength"].default_value = max(0.1, k * 4.0)
        for key in ("AmbientBrightness", "AmbientHue", "AmbientSaturation",
                    "DistanceFogStart", "DistanceFogEnd"):
            v = prop(info, key)
            if isinstance(v, (int, float)):
                world["rc_" + key] = v
        if isinstance(fog, tuple):
            world["rc_DistanceFogColor"] = list(fog[:3])

    # --------------------------------------------------------------- report
    def write_report(self):
        lines = ["Republic Commando CTM import: %s" % self.map_name, ""]
        for k, v in sorted(self.counts.items()):
            lines.append("%-16s %d" % (k, v))
        lines.append("")
        lines.append("Game asset folders found (StaticMeshes / Textures):")
        for f in self.game_dirs or ["(none - set 'Game Folder' to your GameData folder)"]:
            lines.append("  " + f)
        lines.append("  %d .usx/.utx packages indexed" % len(self.assets.paths))
        if self.files.folders:
            lines.append("UModel export folders:")
            for f in self.files.folders:
                lines.append("  " + f)
        if self.missing_pkgs:
            lines += ["", "PACKAGES NOT FOUND (no matching .usx/.utx):"]
            lines += ["  " + p for p in sorted(x for x in self.missing_pkgs if x)]
        if self.assets.failed:
            lines += ["", "PACKAGES THAT FAILED TO OPEN:"]
            lines += ["  %s: %s" % kv for kv in sorted(self.assets.failed.items())]
        if self.resolver.unknown:
            lines += ["", "MATERIAL CLASSES HANDLED BY GUESSWORK (properties seen):"]
            for cls in sorted(self.resolver.unknown):
                for ps in sorted(self.resolver.unknown[cls])[:3]:
                    lines.append("  %s: %s" % (cls, ps))
        if self.missing:
            lines += ["", "MISSING ASSETS (by package):"]
            for pkg in sorted(self.missing):
                items = sorted(self.missing[pkg])
                label = pkg if pkg != "?" else "(package unknown - referenced by imported meshes)"
                lines.append("  %s  (%d)" % (label, len(items)))
                for cls, n in items:
                    lines.append("      %-12s %s" % (cls, n))
            lines += ["",
                      "If a package above was not found, check the Game Folder setting.",
                      "As a fallback you can export them with UModel (https://www.gildor.org/en/projects/umodel),",
                      "then re-import with the export folder set as an asset folder.",
                      "The game tag for Republic Commando can be checked with 'umodel -taglist'.",
                      ""]
            for pkg in sorted(p for p in self.missing if p and p != "?"):
                lines.append('umodel -game=repcom -path="<RC>\\GameData" -export -out="<ExportDir>" %s' % pkg)
        if self.log:
            lines += ["", "LOG:"] + ["  " + l for l in self.log]
        txt = bpy.data.texts.get("RC_CTM_Import_Report") or bpy.data.texts.new("RC_CTM_Import_Report")
        txt.clear()
        txt.write("\n".join(lines))


# ============================================================================
#  Operator / registration
# ============================================================================

if bpy is not None:

    class IMPORT_OT_rc_ctm(bpy.types.Operator, ImportHelper):
        """Import a Star Wars Republic Commando map (.ctm)"""
        bl_idname = "import_scene.rc_ctm"
        bl_label = "Import Republic Commando Map"
        bl_options = {"REGISTER", "UNDO", "PRESET"}

        filename_ext = ".ctm"
        filter_glob: StringProperty(default="*.ctm", options={"HIDDEN"})

        game_dir: StringProperty(
            name="Game Folder", subtype="DIR_PATH", default="",
            description="Republic Commando GameData folder (contains StaticMeshes and Textures). "
                        "Leave empty to search upward from the map's folder")
        import_native: BoolProperty(
            name="Read .usx / .utx", default=True,
            description="Load static meshes, textures and materials directly from the game packages")
        asset_dirs: StringProperty(
            name="UModel Export Folders",
            description="UModel export folder(s) with .pskx/.tga/.dds/.mat files. "
                        "Separate several folders with ';'",
            default="")
        use_map_folder_assets: BoolProperty(
            name="Search Map Folder for Exports", default=False,
            description="Search the folder containing the .ctm for assets too")
        scale: FloatProperty(
            name="Scale", default=0.02, min=0.0001, max=10.0,
            description="Unreal units to Blender units (0.02 ≈ 1 m per 50 uu)")

        import_bsp: BoolProperty(name="BSP World Geometry", default=True)
        import_static_meshes: BoolProperty(name="Static Mesh Actors", default=True)
        import_lights: BoolProperty(name="Lights", default=True)
        import_volumes: BoolProperty(name="Volumes", default=True)
        import_csg_brushes: BoolProperty(
            name="CSG Source Brushes", default=False,
            description="The editor brushes the BSP was built from (hidden collection)")
        import_actors: BoolProperty(
            name="Other Actors as Empties", default=True,
            description="Path nodes, triggers, spawn points, etc.")
        import_backdrop: BoolProperty(
            name="Sky Backdrop Surfaces", default=False,
            description="Include BSP surfaces flagged FakeBackdrop")
        import_invisible: BoolProperty(name="Invisible Surfaces", default=False)

        smooth_static: BoolProperty(name="Smooth Static Meshes", default=True)
        flip_static_winding: BoolProperty(
            name="Flip Static Mesh Normals", default=False,
            description="Use if imported static meshes appear inside out")
        import_vertex_colors: BoolProperty(name="Vertex Colors", default=True)
        fallback_tex_size: IntProperty(
            name="Fallback Texture Size", default=256, min=1, max=8192,
            description="Texture size used for BSP UVs when the texture isn't found")

        spot_from_cone: BoolProperty(
            name="LightCone → Spot", default=True,
            description="Lights with a LightCone value become spot lights")
        light_power: FloatProperty(
            name="Light Power", default=30.0, min=0.0,
            description="Point/spot watts per (brightness/255 × radius²)")
        light_radius_cap: FloatProperty(
            name="Radius Cap", default=40.0, min=0.1,
            description="Clamp radius used in the power formula (Blender units)")
        sun_strength: FloatProperty(name="Sun Strength", default=4.0, min=0.0)
        set_world: BoolProperty(name="Set World From LevelInfo", default=True)

        def draw(self, context):
            l = self.layout
            b = l.box()
            b.label(text="Game Assets")
            b.prop(self, "game_dir")
            b.prop(self, "import_native")
            b.prop(self, "asset_dirs")
            b.prop(self, "use_map_folder_assets")
            l.prop(self, "scale")
            b = l.box()
            b.label(text="Include")
            for p in ("import_bsp", "import_static_meshes", "import_lights", "import_volumes",
                      "import_csg_brushes", "import_actors", "import_backdrop", "import_invisible"):
                b.prop(self, p)
            b = l.box()
            b.label(text="Meshes")
            for p in ("smooth_static", "flip_static_winding", "import_vertex_colors", "fallback_tex_size"):
                b.prop(self, p)
            b = l.box()
            b.label(text="Lighting")
            for p in ("spot_from_cone", "light_power", "light_radius_cap", "sun_strength", "set_world"):
                b.prop(self, p)

        def execute(self, context):
            try:
                imp = CtmImporter(self, context)
                counts = imp.run(self.filepath)
            except Exception as ex:
                import traceback
                traceback.print_exc()
                self.report({"ERROR"}, "CTM import failed: %s" % ex)
                return {"CANCELLED"}
            msg = ", ".join("%s: %d" % kv for kv in sorted(counts.items()))
            if imp.missing:
                n = sum(len(v) for v in imp.missing.values())
                msg += " | %d assets missing (see text 'RC_CTM_Import_Report')" % n
                self.report({"WARNING"}, msg)
            else:
                self.report({"INFO"}, msg)
            return {"FINISHED"}

    def menu_func(self, context):
        self.layout.operator(IMPORT_OT_rc_ctm.bl_idname, text="Republic Commando Map (.ctm)")

    def register():
        bpy.utils.register_class(IMPORT_OT_rc_ctm)
        bpy.types.TOPBAR_MT_file_import.append(menu_func)

    def unregister():
        bpy.types.TOPBAR_MT_file_import.remove(menu_func)
        bpy.utils.unregister_class(IMPORT_OT_rc_ctm)

    if __name__ == "__main__":
        register()
