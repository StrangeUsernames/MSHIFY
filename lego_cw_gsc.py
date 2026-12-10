# LEGO Star Wars III: The Clone Wars (PC / NXG) .GSC importer for Blender
# Reads the big-endian serialized NU20 stream ("02UN"), the MESH ("HSEM") chunk
# with self-describing vertex buffers + shared index buffer, and the DDS
# textures appended at the end of the file.
bl_info = {
    "name": "LEGO Star Wars III Clone Wars Scene (.gsc)",
    "author": "reverse engineered from sample files",
    "version": (0, 6, 0),
    "blender": (3, 3, 0),
    "location": "File > Import > LEGO Clone Wars Scene (.gsc)",
    "description": "Imports mesh parts (positions, normals, UVs, vertex colours) and textures from Clone Wars NXG .GSC files",
    "category": "Import-Export",
}

import os, re, struct, tempfile
import numpy as np

# element type -> byte size
TYPE_SIZE = {3: 12, 5: 4, 6: 8, 8: 4, 9: 4, 0: 4, 1: 8, 2: 12, 4: 16, 7: 4, 10: 4, 11: 4}
# element usage ids seen: 0 pos, 1 normal, 2 colour, 3 tangent, 4 colour2, 5 uv set(s), 7 uv (extra),
# 11/12/13 unknown extras (skinning / lighting)


class _Reader:
    def __init__(self, d, o):
        self.d, self.o = d, o
    def u32(self):
        v = struct.unpack_from(">I", self.d, self.o)[0]; self.o += 4; return v
    def u16(self):
        v = struct.unpack_from(">H", self.d, self.o)[0]; self.o += 2; return v
    def f32(self, n):
        v = struct.unpack_from(">%df" % n, self.d, self.o); self.o += 4 * n; return v


class CWScene:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.d = d = f.read()
        if d[8:12] != b"02UN":
            raise ValueError("Not a Clone Wars NXG GSC (missing 02UN header)")
        self.tex_start = struct.unpack_from(">I", d, 0)[0] + 4
        self.textures = self._split_dds(self.tex_start)
        m = d.find(b"HSEM", 0, self.tex_start)
        if m < 0:
            raise ValueError("MESH chunk not found")
        self.objs = []
        self.parts = []
        self.mesh_error = None
        try:
            self._parse_mesh(m + 4)
        except Exception as e:      # keep what was read; textures still load
            self.mesh_error = str(e)
            print("CW GSC: mesh parse stopped early: %s" % e)
            if self.parts and self.parts[-1]["draw"] is False and len(self.parts) % 2:
                pass
        self._resolve_refs()
        self.long_parts = [p for p in self.parts if p["draw"]]
        try:
            self.mat_tex = self._material_textures()
        except Exception as e:
            print("CW GSC: material table not read: %s" % e)
            self.mat_tex = []
        try:
            self.draws = self._display_list()
        except Exception as e:
            print("CW GSC: display list not read: %s" % e)
            self.draws = []
        self.part_mat = {}
        for mat, _mtx, part in self.draws:
            self.part_mat.setdefault(part, mat)
        try:
            self.matrices = self._matrices()
        except Exception as e:
            print("CW GSC: instance matrices not read: %s" % e)
            self.matrices = None

    # -- per-draw instance transforms -------------------------------------
    def _matrices(self):
        """The SUPC chunk ends with a table of 4x3 affine matrices (rows r0, r1,
        r2, translation; row-vector convention), one per display-list 0x83 index."""
        idx = [x[1] for x in self.draws if x[1] is not None]
        if not idx:
            return None
        nm = max(idx) + 1
        d = self.d
        s = d.find(b"SUPC", 0, self.tex_start)
        e = d.find(b"TGLD", s, self.tex_start)
        if e < 0:
            e = self.tex_start
        pat = struct.pack(">I", nm)
        o = d.rfind(pat, s, e)
        while o > 0 and o + 4 + nm * 48 > e:
            o = d.rfind(pat, s, o)
        if o < 0:
            return None
        m = np.frombuffer(d, ">f4", count=nm * 12, offset=o + 4).reshape(nm, 12).astype(np.float64)
        if not np.all(np.isfinite(m)):
            return None
        return m

    # -- materials (UMTL chunk, tag stored reversed as "LTMU") -------------
    def _material_textures(self):
        """Diffuse texture index per material. Every material record holds 16
        s32 texture slots (slot 0 = diffuse) directly followed by a run of
        0x00000004 words; there is exactly one such run per material."""
        d, end_all = self.d, self.tex_start
        m = d.find(b"LTMU", 0, end_all)
        if m < 0:
            return []
        nmat = struct.unpack_from(">I", d, m + 8)[0]
        ends = [x for x in (d.find(b"HSCB", m, end_all), d.find(b"SUPC", m, end_all)) if x > 0]
        end = min(ends) if ends else end_all
        ntex = len(self.textures)
        out = []
        for hit in re.finditer(rb"(?:\x00\x00\x00\x04){4,}", d[m:end]):
            q = m + hit.start()
            slots = struct.unpack_from(">16i", d, q - 0x40)
            tex = slots[0] if 0 <= slots[0] < ntex else None
            if tex is None:           # fall back to the first valid slot
                tex = next((t for t in slots if 0 <= t < ntex), None)
            out.append(tex)
        if nmat and len(out) != nmat:
            print("CW GSC: expected %d materials, found %d" % (nmat, len(out)))
        return out

    # -- display list (SUPC chunk): material / matrix / draw commands -------
    def _display_list(self):
        d = self.d
        s = d.find(b"SUPC", 0, self.tex_start)
        p = d.find(b"PSID", s, s + 64) if s >= 0 else -1
        if p < 0:
            return []
        o = p + 4
        _ver, ln = struct.unpack_from(">II", d, o)
        o += 8 + ln
        n = struct.unpack_from(">I", d, o)[0]; o += 4
        mat = mtx = None
        draws = []
        for _ in range(n):
            op = struct.unpack_from("<H", d, o)[0]
            arg = struct.unpack_from(">I", d, o + 2)[0]
            o += 6
            c = op & 0xFF
            if c == 0x80:
                mat = arg
            elif c == 0x83:
                mtx = arg
            elif c == 0xB3:
                draws.append((mat, mtx, arg))
            elif c == 0x8E:
                break
        return draws

    def part_texture(self, long_index):
        mat = self.part_mat.get(long_index)
        if mat is None or mat >= len(self.mat_tex):
            return mat, None
        return mat, self.mat_tex[mat]

    # -- textures ----------------------------------------------------------
    def _split_dds(self, start):
        d, out, o = self.d, [], start
        while True:
            o = d.find(b"DDS ", o)
            if o < 0:
                break
            nxt = d.find(b"DDS ", o + 4)
            size = self._dds_size(o)
            if size and o + size <= len(d) and (nxt < 0 or o + size <= nxt):
                end = o + size
            else:
                end = nxt if nxt > 0 else len(d)
            out.append(d[o:end])
            o = end
        return out

    def _dds_size(self, o):
        d = self.d
        try:
            h, w = struct.unpack_from("<II", d, o + 12)
            mips = max(1, struct.unpack_from("<I", d, o + 28)[0])
            four = d[o + 84:o + 88]
            bits = struct.unpack_from("<I", d, o + 88)[0]
            caps2 = struct.unpack_from("<I", d, o + 112)[0]
        except struct.error:
            return None
        faces = 6 if caps2 & 0x200 else 1
        total = 0
        for i in range(mips):
            mw, mh = max(1, w >> i), max(1, h >> i)
            if four == b"DXT1":
                total += max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4) * 8
            elif four in (b"DXT3", b"DXT5", b"ATI2"):
                total += max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4) * 16
            elif bits:
                total += mw * mh * bits // 8
            else:
                return None
        return 128 + total * faces

    # -- mesh chunk --------------------------------------------------------
    def _read_vb(self, r):
        t = r.u32()
        if t & 0xC0000000 == 0xC0000000:
            r.u32(); return ("ref", t & 0xFFFFFF)
        if t == 0:
            return None
        if t != 1:
            raise ValueError("bad vertex buffer marker %08x at %x" % (t, r.o - 4))
        r.u32()  # version
        cnt, ne = r.u32(), r.u32()
        els = [tuple(self.d[r.o + 3 * i:r.o + 3 * i + 3]) for i in range(ne)]
        r.o += 3 * ne
        last = els[-1]
        if last[1] not in TYPE_SIZE:
            raise ValueError("unknown vertex element type %d" % last[1])
        stride = last[2] + TYPE_SIZE[last[1]]
        vb = dict(kind="vb", cnt=cnt, els=els, stride=stride, data=r.o, at=r.o, hw=0)
        r.o += cnt * stride
        self.objs.append(vb)
        return ("new", vb)

    def _read_ib(self, r):
        t = r.u32()
        if t & 0xC0000000 == 0xC0000000:
            r.u32(); return ("ref", t & 0xFFFFFF)
        if t != 1:
            raise ValueError("bad index buffer marker %08x" % t)
        r.u32()
        cnt = r.u32()
        ib = dict(kind="ib", cnt=cnt, data=r.o + 4)
        r.o += (cnt + 2) * 2
        self.objs.append(ib)
        return ("new", ib)

    def _peek_is_ib(self, r):
        """True if the next object slot looks like an index buffer
        (new: 00000001 00000000 <count>, or a c0xxxxxx reference)."""
        t, u = struct.unpack_from(">II", self.d, r.o)
        if t & 0xC0000000 == 0xC0000000:
            return True
        return t == 1 and u == 0

    def _parse_mesh(self, o):
        r = _Reader(self.d, o)
        r.u32()                    # version (0x2f in samples)
        n = r.u32()
        for i in range(2 * n):     # each mesh = full draw record + short (shadow) record
            st = r.o
            flags = r.u32()
            if flags == 0:
                # empty (null) record, seen after animated meshes: a run of zero words
                while r.o + 4 <= len(self.d) and struct.unpack_from(">I", self.d, r.o)[0] == 0:
                    r.o += 4
                self.parts.append(dict(index=i, at=st, flags=0, streams=[], frames=[], ib=None,
                                       start=0, count=0, draw=False))
                continue
            ns = flags & 3
            if not 0 < ns < 4:
                raise ValueError("unexpected stream count %x at %x (part %d)" % (flags, st, i))
            streams = []
            for _ in range(ns):
                vb = self._read_vb(r); off = r.u32(); streams.append((vb, off))
            x = r.u32()
            # Animated (morphing) meshes: position-less stream(s) followed by a
            # frame count (in place of the usual 0) and one position buffer per frame.
            frames = []
            if not self._peek_is_ib(r):
                nf, x = x, 0
                if not 0 < nf < 4096:
                    raise ValueError("unexpected frame count %x at %x (part %d)" % (nf, r.o - 4, i))
                for _ in range(nf):
                    fv = self._read_vb(r); r.u32()
                    if fv is not None and fv[0] == "new":
                        fv[1]["frame"] = True
                    frames.append(fv)
            ib = self._read_ib(r)
            start, count = r.u32(), r.u32()
            p = dict(index=i, at=st, flags=flags, streams=streams, frames=frames, ib=ib,
                     start=start, count=count)
            if x == 0:
                p["base"] = r.u32(); r.u32(); p["vcount"] = r.u16()
                r.o += 14
                r.u16()
                p["bbox"] = r.f32(9)
                p["draw"] = True
            else:
                r.u32()
                p["draw"] = False
            self.parts.append(p)

    def _resolve_refs(self):
        """Object references are numbered ids; map them to the buffers defined earlier.
        A reference is matched to the buffer whose used-vertex high-water mark equals
        the part's base vertex (parts are stored contiguously), falling back to the
        most recent buffer that is large enough."""
        ibs = [o for o in self.objs if o["kind"] == "ib"]
        idmap = {}
        for p in self.parts:
            if p["ib"] is not None and p["ib"][0] == "new":
                p["ibo"] = p["ib"][1]
            else:
                p["ibo"] = ibs[0] if ibs else None
            if not p["draw"]:
                continue
            v, off = p["streams"][0]
            vb = None
            if v is None:
                pass
            elif v[0] == "new":
                vb = v[1]
            elif v[1] in idmap:
                vb = idmap[v[1]]
            else:
                needpos = not p["frames"]
                cands = [o for o in self.objs if o["kind"] == "vb" and o["at"] < p["at"]
                         and not o.get("frame") and o not in idmap.values()
                         and (any(e[0] == 0 for e in o["els"]) or not needpos)]
                exact = [o for o in cands if o["hw"] == p["base"]]
                big = [o for o in cands if o["cnt"] >= p["base"] + p["vcount"]]
                vb = (exact or big or [None])[-1]
                if vb is not None:
                    idmap[v[1]] = vb
            p["vbo"] = vb
            p["posvb"] = None
            if p["frames"]:
                f = p["frames"][0]
                if f is not None and f[0] == "new":
                    p["posvb"] = f[1]
                elif f is not None and f[1] in idmap:
                    p["posvb"] = idmap[f[1]]
            if vb is not None:
                vb["hw"] = max(vb["hw"], p["base"] + p["vcount"])

    def build_part(self, p):
        vb, ib = p.get("vbo"), p.get("ibo")
        if vb is None or ib is None:
            raise ValueError("unresolved buffers")
        n, base = p["vcount"], p["base"]
        if p["start"] + p["count"] > ib["cnt"]:
            raise ValueError("index range out of buffer")
        sources = [vb]
        if p.get("posvb") is not None:
            sources.append(p["posvb"])     # first frame of an animated mesh
        out = {"uvs": []}
        for src in sources:
            stride = src["stride"]
            if base + n > src["cnt"]:
                raise ValueError("vertex range out of buffer")
            raw = np.frombuffer(self.d, dtype=np.uint8, count=n * stride,
                                offset=src["data"] + base * stride).reshape(n, stride)
            for usage, typ, off in src["els"]:
                col = np.ascontiguousarray(raw[:, off:off + TYPE_SIZE.get(typ, 4)])
                if usage == 0 and "pos" not in out:
                    if typ == 3:
                        out["pos"] = col.view(">f4").reshape(n, 3).astype(np.float64)
                    elif typ == 6:
                        out["pos"] = col.view(">f2").reshape(n, 4)[:, :3].astype(np.float64)
                elif usage == 1 and typ == 8 and "nrm" not in out:
                    out["nrm"] = col[:, :3].astype(np.float64) / 127.5 - 1.0
                elif usage == 2 and typ == 9 and "col" not in out:
                    c = col.astype(np.float64) / 255.0
                    out["col"] = np.c_[c[:, :3], np.ones(n)]
                elif usage in (5, 7) and src is vb:
                    if typ == 5:
                        out["uvs"].append(col.view(">f2").reshape(n, 2).astype(np.float64))
                    elif typ == 6:
                        h = col.view(">f2").reshape(n, 4).astype(np.float64)
                        out["uvs"] += [h[:, :2], h[:, 2:]]
        if "pos" not in out:
            raise ValueError("no position stream")
        idx = np.frombuffer(self.d, dtype=">u2", count=p["count"], offset=ib["data"] + p["start"] * 2).astype(np.int64)
        tris = idx[:len(idx) // 3 * 3].reshape(-1, 3)
        tris = tris[(tris < n).all(1)]
        tris = tris[(tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])]
        out["tris"] = tris
        return out


# ----------------------------------------------------------------------------
# Lighting (.LED) files: level-editor object streams. DeferredLight objects hold
# a placement matrix followed by position / direction / up, radii, spot
# settings and colour + intensities.
# ----------------------------------------------------------------------------

def find_lighting_led(gsc_path):
    folder = os.path.dirname(gsc_path)
    stem = os.path.splitext(os.path.basename(gsc_path))[0]
    for suf in ("_NXG", "_LR", "_PC", "_HR"):
        if stem.upper().endswith(suf):
            stem = stem[:-len(suf)]
            break
    want = (stem + "_LIGHTING.LED").upper()
    try:
        for f in os.listdir(folder):
            if f.upper() == want:
                return os.path.join(folder, f)
    except OSError:
        pass
    return None


def _led_name(d, p, limit=96):
    """First length-prefixed printable string after position p."""
    for q in range(p, min(len(d) - 5, p + limit)):
        n = struct.unpack_from("<I", d, q)[0]
        if 2 <= n <= 64 and q + 4 + n <= len(d):
            s = d[q + 4:q + 4 + n]
            if s.endswith(b"\x00") and all(32 <= c < 127 for c in s[:-1]) and s[:-1] not in (b"PRM",):
                return s[:-1].decode("latin1"), q + 4 + n
    return None, p


def read_led_lights(path):
    with open(path, "rb") as f:
        d = f.read()
    lights = []
    p = 0
    while True:
        p = d.find(b"MOBJ", p + 4)
        if p < 0:
            break
        name, q0 = _led_name(d, p + 4)
        # name is stored twice; skip the second copy too
        name2, q1 = _led_name(d, q0)
        if name2 == name:
            q0 = q1
        # placement matrix (4x4, row vectors, translation in last row)
        mo = None
        for q in range(q0, min(len(d) - 64, q0 + 64)):
            m = struct.unpack_from("<16f", d, q)
            if m[15] == 1.0 and abs(m[3]) < 1e-6 and abs(m[7]) < 1e-6 and abs(m[11]) < 1e-6:
                rows_ok = all(0.25 < (m[i] ** 2 + m[i + 1] ** 2 + m[i + 2] ** 2) < 16 for i in (0, 4, 8))
                if rows_ok:
                    mo, mtx = q, m
                    break
        if mo is None:
            continue
        tb = struct.pack("<3f", *mtx[12:15])
        k = d.find(tb, mo + 64, mo + 64 + 64)
        if k < 0:
            continue
        pos = mtx[12:15]
        dirv = struct.unpack_from("<3f", d, k + 12)
        up = struct.unpack_from("<3f", d, k + 24)
        ln = lambda v: (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5
        if not (0.9 < ln(dirv) < 1.1):
            continue
        o = k + 36
        inner, outer, fov, cone, near, aspect, negd = struct.unpack_from("<7f", d, o)
        o += 28
        sl = struct.unpack_from("<I", d, o)[0]
        if sl > 256:
            continue
        o += 4 + sl
        color = struct.unpack_from("<3f", d, o); o += 12
        ambient, diffuse, specular, shadow = struct.unpack_from("<4f", d, o)
        if not all(0 <= c <= 16 for c in color):
            continue
        lname = (name or "Light").lower()
        if "direct" in lname or "sun" in lname:
            kind = "SUN"
        elif "spot" in lname:
            kind = "SPOT"
        else:
            kind = "POINT"
        lights.append(dict(name=name or "Light", kind=kind, pos=pos, dir=dirv, up=up,
                           inner=inner, outer=outer, fov=fov, cone=cone, color=color,
                           ambient=ambient, diffuse=diffuse, specular=specular, shadow=shadow))
    return lights


def auto_winding(pos, nrm, tris):
    if nrm is None or len(tris) == 0:
        return tris
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    if (fn * nrm[tris].sum(1)).sum(1).mean() < 0:
        return tris[:, [0, 2, 1]]
    return tris


# ----------------------------------------------------------------------------
# Blender side
# ----------------------------------------------------------------------------
try:
    import bpy
    from bpy.props import StringProperty, BoolProperty, FloatProperty
    from bpy_extras.io_utils import ImportHelper
    from mathutils import Matrix
except ImportError:
    bpy = None

if bpy is not None:

    AXIS_FIX = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))

    def mirror_matrix(op):
        """Global mirror applied on top of the axis conversion."""
        return Matrix.Diagonal((-1.0 if op.mirror_x else 1.0,
                                -1.0 if op.mirror_y else 1.0,
                                -1.0 if op.mirror_z else 1.0, 1.0))

    def make_mesh(name, m, flip_v):
        me = bpy.data.meshes.new(name)
        pos, tris = m["pos"], m["tris"]
        nt = len(tris)
        me.vertices.add(len(pos))
        me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
        me.loops.add(nt * 3)
        me.polygons.add(nt)
        me.loops.foreach_set("vertex_index", tris.astype(np.int32).ravel())
        me.polygons.foreach_set("loop_start", np.arange(0, nt * 3, 3, dtype=np.int32))
        if bpy.app.version < (3, 6, 0):
            me.polygons.foreach_set("loop_total", np.full(nt, 3, dtype=np.int32))
        loops = tris.ravel()
        for i, uv in enumerate(m["uvs"]):
            layer = me.uv_layers.new(name="UVMap" if i == 0 else "UVMap.%d" % i)
            u = uv[loops].copy()
            if flip_v:
                u[:, 1] = 1.0 - u[:, 1]
            layer.data.foreach_set("uv", u.astype(np.float32).ravel())
        if "col" in m:
            try:
                ca = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
                ca.data.foreach_set("color", m["col"].astype(np.float32).ravel())
            except AttributeError:
                pass
        me.update(calc_edges=True)
        me.validate(clean_customdata=False)
        if "nrm" in m:
            n = m["nrm"] / (np.linalg.norm(m["nrm"], axis=1, keepdims=True) + 1e-9)
            try:
                if hasattr(me, "use_auto_smooth"):
                    me.use_auto_smooth = True
                me.normals_split_custom_set_from_vertices([tuple(v) for v in n])
            except Exception:
                pass
        for poly in me.polygons:
            poly.use_smooth = True
        return me

    def make_material(name, img, alpha):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if img is not None and bsdf is not None:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.location = (-400, 250)
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "Col"
            vc.location = (-400, -50)
            mix = nt.nodes.new("ShaderNodeMixRGB")
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 0.0   # raise to use baked vertex lighting
            mix.location = (-150, 200)
            nt.links.new(tex.outputs["Color"], mix.inputs[1])
            nt.links.new(vc.outputs["Color"], mix.inputs[2])
            nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
            if alpha:
                nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
                for attr, val in (("blend_method", "HASHED"), ("surface_render_method", "DITHERED")):
                    try:
                        setattr(mat, attr, val)
                    except Exception:
                        pass
        return mat

    def add_lights(path, coll, root, strength=1.0):
        import math
        from mathutils import Vector
        n = 0
        for L in read_led_lights(path):
            ld = bpy.data.lights.new(L["name"], L["kind"])
            ld.color = tuple(min(1.0, max(0.0, c)) for c in L["color"])
            if L["kind"] == "SUN":
                ld.energy = 3.0 * max(L["diffuse"], 0.0) * strength
            else:
                ld.energy = 500.0 * max(L["diffuse"], 0.0) * max(L["outer"], 1.0) ** 2 * strength
                ld.shadow_soft_size = max(L["inner"], 0.05) * 0.25
                if hasattr(ld, "use_custom_distance"):
                    ld.use_custom_distance = True
                    ld.cutoff_distance = max(L["outer"], 0.1)
            if L["kind"] == "SPOT":
                ld.spot_size = math.radians(max(1.0, min(179.0, L["fov"])))
                if L["fov"] > 0:
                    ld.spot_blend = max(0.0, min(1.0, 1.0 - L["cone"] / L["fov"]))
            ob = bpy.data.objects.new(L["name"], ld)
            coll.objects.link(ob)
            ob.parent = root
            q = Vector(L["dir"]).normalized().to_track_quat("-Z", "Y")
            ob.rotation_mode = "QUATERNION"
            ob.rotation_quaternion = q
            ob.location = L["pos"]
            ob["led_ambient"] = L["ambient"]
            ob["led_outer_radius"] = L["outer"]
            n += 1
        return n

    class IMPORT_OT_lego_cw_gsc(bpy.types.Operator, ImportHelper):
        """Import a LEGO Star Wars III: The Clone Wars NXG .GSC scene"""
        bl_idname = "import_scene.lego_cw_gsc"
        bl_label = "Import Clone Wars GSC"
        bl_options = {"REGISTER", "UNDO"}
        filename_ext = ".gsc"
        filter_glob: StringProperty(default="*.gsc;*.GSC", options={"HIDDEN"})
        load_textures: BoolProperty(name="Load Textures", default=True)
        skip_huge: FloatProperty(name="Skip parts larger than", default=0.0, min=0.0,
                                 description="Skip parts whose size exceeds this (e.g. sky domes). 0 = import everything")
        flip_v: BoolProperty(name="Flip V", default=True)
        z_up: BoolProperty(name="Convert Y-up to Z-up", default=True)
        scale: FloatProperty(name="Scale", default=1.0, min=0.0001)
        place_instances: BoolProperty(name="Place Instances", default=True,
                                      description="Use the level's draw list to position props and create every placed copy")
        import_lights: BoolProperty(name="Import Lights", default=True,
                                    description="Read lights from the level's _LIGHTING.LED file if it is next to the GSC")
        lighting_file: StringProperty(name="Lighting .LED", subtype="FILE_PATH", default="",
                                      description="Optional: pick the _LIGHTING.LED file manually")
        light_scale: FloatProperty(name="Light Strength", default=1.0, min=0.0)
        mirror_x: BoolProperty(name="Mirror X", description="Mirror the whole import along global X", default=False)
        mirror_y: BoolProperty(name="Mirror Y", description="Mirror the whole import along global Y", default=False)
        mirror_z: BoolProperty(name="Mirror Z", description="Mirror the whole import along global Z", default=False)

        def execute(self, context):
            try:
                sc = CWScene(self.filepath)
            except Exception as e:
                self.report({"ERROR"}, "GSC parse failed: %s" % e)
                return {"CANCELLED"}
            base = os.path.splitext(os.path.basename(self.filepath))[0]
            coll = bpy.data.collections.new(base)
            context.scene.collection.children.link(coll)
            images = {}
            if self.load_textures:
                tmp = tempfile.mkdtemp(prefix="cw_gsc_")
                for i, dds in enumerate(sc.textures):
                    fp = os.path.join(tmp, "%s_tex%03d.dds" % (base, i))
                    with open(fp, "wb") as f:
                        f.write(dds)
                    try:
                        img = bpy.data.images.load(fp)
                        img.pack()
                        images[i] = img
                    except Exception as e:
                        print("CW GSC: texture %d failed to load: %s" % (i, e))
            default_mat = bpy.data.materials.new(base + "_default")
            mats = {}
            def get_mat(mi, ti):
                if mi is None:
                    return default_mat
                if mi not in mats:
                    img = images.get(ti) if ti is not None else None
                    alpha = ti is not None and sc.textures[ti][84:88] in (b"DXT3", b"DXT5")
                    mats[mi] = make_material("%s_mat%03d" % (base, mi), img, alpha)
                return mats[mi]
            root = bpy.data.objects.new(base, None)
            coll.objects.link(root)
            root.matrix_world = mirror_matrix(self) @ Matrix.Scale(self.scale, 4) @ (AXIS_FIX if self.z_up else Matrix.Identity(4))
            made = fails = 0
            meshes = {}
            def mesh_for(li, mi):
                key = (li, mi)
                if key in meshes:
                    return meshes[key]
                me = None
                try:
                    p = sc.long_parts[li]
                    m = sc.build_part(p)
                    if self.skip_huge > 0 and np.ptp(m["pos"], 0).max() > self.skip_huge:
                        meshes[key] = None
                        return None
                    m["tris"] = auto_winding(m["pos"], m.get("nrm"), m["tris"])
                    if len(m["tris"]):
                        me = make_mesh("%s_part%03d" % (base, li), m, self.flip_v)
                        ti = sc.mat_tex[mi] if mi is not None and mi < len(sc.mat_tex) else None
                        me.materials.append(get_mat(mi, ti))
                except Exception as e:
                    print("CW GSC: part %d failed: %s" % (li, e))
                meshes[key] = me
                return me

            def add_obj(me, name, mtx=None):
                ob = bpy.data.objects.new(name, me)
                coll.objects.link(ob)
                ob.parent = root
                if mtx is not None:
                    r = mtx
                    ob.matrix_basis = Matrix(((r[0], r[3], r[6], r[9]),
                                              (r[1], r[4], r[7], r[10]),
                                              (r[2], r[5], r[8], r[11]),
                                              (0.0, 0.0, 0.0, 1.0)))
                return ob

            use_inst = self.place_instances and sc.matrices is not None and sc.draws
            drawn = set()
            if use_inst:
                for n, (mi, xi, li) in enumerate(sc.draws):
                    if li is None or li >= len(sc.long_parts):
                        continue
                    drawn.add(li)
                    mt = sc.matrices[xi] if xi is not None and xi < len(sc.matrices) else None
                    if mt is not None and abs(np.linalg.det(mt[:9].reshape(3, 3))) < 1e-8:
                        continue              # collapsed (hidden) instance
                    me = mesh_for(li, mi)
                    if me is None:
                        continue
                    add_obj(me, "%s_draw%04d" % (base, n), mt)
                    made += 1
            # parts not referenced by the draw list (or instancing off): place as stored
            for li in range(len(sc.long_parts)):
                if li in drawn:
                    continue
                me = mesh_for(li, sc.part_mat.get(li))
                if me is None:
                    fails += 1 if (li, sc.part_mat.get(li)) in meshes and meshes[(li, sc.part_mat.get(li))] is None else 0
                    continue
                add_obj(me, me.name)
                made += 1
            nl = 0
            if self.import_lights:
                led = self.lighting_file or find_lighting_led(self.filepath)
                if led and os.path.exists(led):
                    try:
                        nl = add_lights(led, coll, root, self.light_scale)
                    except Exception as e:
                        print("CW GSC: lighting import failed: %s" % e)
                else:
                    print("CW GSC: no _LIGHTING.LED file found next to the GSC")
            self.report({"INFO"}, "Imported %d objects, %d lights, %d textures%s" % (
                made, nl, len(sc.textures), (" (mesh read stopped early: %s)" % sc.mesh_error) if sc.mesh_error else ""))
            return {"FINISHED"}

    def menu_func(self, context):
        self.layout.operator(IMPORT_OT_lego_cw_gsc.bl_idname, text="LEGO Clone Wars Scene (.gsc)")

    def register():
        bpy.utils.register_class(IMPORT_OT_lego_cw_gsc)
        bpy.types.TOPBAR_MT_file_import.append(menu_func)

    def unregister():
        bpy.types.TOPBAR_MT_file_import.remove(menu_func)
        bpy.utils.unregister_class(IMPORT_OT_lego_cw_gsc)

    if __name__ == "__main__":
        register()
