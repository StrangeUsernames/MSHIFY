# LEGO Star Wars: The Complete Saga (PC) .GSC importer for Blender
# Reads the PC TCS scene format: textures + vertex/index buffers followed by a
# pointer-relocated NU20 block (MS00 materials, DISP display list, GSNH header).
bl_info = {
    "name": "LEGO Star Wars TCS Scene (.gsc)",
    "author": "reverse engineered from sample files",
    "version": (0, 2, 0),
    "blender": (3, 3, 0),
    "location": "File > Import > LEGO TCS Scene (.gsc)",
    "description": "Imports level geometry, UVs, vertex colours and DDS textures from The Complete Saga PC .GSC files",
    "category": "Import-Export",
}

import os, struct, tempfile
import numpy as np

# ----------------------------------------------------------------------------
# Parsing (pure Python / numpy, no bpy needed)
# ----------------------------------------------------------------------------

MAT_STRIDE = 0x2C4
# Fallback vertex-format flags keyed by stride, used when a material's flags
# don't match the primitive's stride (e.g. shared shadow / special materials).
FALLBACK_FLAGS = {24: 0x109, 28: 0x901, 32: 0x909, 36: 0x1101, 40: 0x4000909,
                  48: 0x4001109, 52: 0x4001129, 56: 0x4001329, 64: 0x4001B29}


def vertex_layout(flags):
    """Return list of (name, offset, size) for the TCS PC vertex format flags."""
    lay, off = [], 0
    def add(n, s):
        nonlocal off
        lay.append((n, off, s)); off += s
    add("pos", 12)
    if flags & 0x8:   add("nrm", 4)
    if flags & 0x20:  add("tan", 4)
    add("unk", 4)
    add("col", 4)
    if flags & 0x200: add("extra", 4)
    for i in range((flags >> 11) & 3):
        add("uv%d" % i, 8)
    if flags & 0x4000000: add("ext8", 8)
    return lay, off


def dds_size(d, o):
    """Size of a DDS file (header + all mips) from its header, or None."""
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
        elif four in (b"DXT2", b"DXT3", b"DXT4", b"DXT5", b"ATI2"):
            total += max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4) * 16
        elif bits:
            total += mw * mh * bits // 8
        else:
            return None
    return 128 + total * faces


class TCSScene:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.d = d = f.read()
        self.nu = struct.unpack_from("<I", d, 0)[0] + 4
        if d[self.nu:self.nu + 4] != b"NU20":
            raise ValueError("Not a TCS PC GSC (no NU20 block at expected offset)")
        o = self._read_textures()
        self._read_buffers(o)
        # NU20 chunks
        self.chunks = {}
        p = self.nu + 16
        while p + 8 <= len(d):
            tag = d[p:p + 4]
            sz = struct.unpack_from("<I", d, p + 4)[0]
            if not tag.isalnum() or sz < 8:
                break
            self.chunks[tag.decode("latin1")] = p - self.nu
            if tag == b"PNTR":
                break
            p += sz
        for need in ("MS00", "DISP"):
            if need not in self.chunks:
                raise ValueError("Missing %s chunk" % need)
        ms = self.chunks["MS00"]
        self.nmat = self.u32(ms + 8)
        self.mat_base = ms + 0x10
        self.materials = []
        for i in range(self.nmat):
            m = self.mat_base + i * MAT_STRIDE
            tex = struct.unpack_from("<h", d, self.nu + m + 0x74)[0]
            flags = self.u32(m + 0x1F0)
            self.materials.append({"tex": tex, "flags": flags})
        self._read_display_list()


    # -- texture / buffer section (before the NU20 block) --------------------
    def _read_textures(self):
        """Strict parse of the texture table; falls back to scanning for DDS
        signatures if any entry doesn't look right (some levels use entry
        headers this parser doesn't know)."""
        d, nu = self.d, self.nu
        try:
            o = 4
            ntex = struct.unpack_from("<H", d, o)[0]; o += 2
            texs = []
            for _ in range(ntex):
                if o + 24 > nu:
                    raise ValueError
                sz = struct.unpack_from("<6I", d, o)[5]
                if sz == 0 or o + 24 + sz > nu or d[o + 24:o + 28] != b"DDS ":
                    raise ValueError
                texs.append(d[o + 24:o + 24 + sz]); o += 24 + sz
            self.textures = texs
            self.texture_mode = "table"
            return o
        except (ValueError, struct.error):
            pass
        # Fallback: scan
        texs, o, end = [], 6, 6
        while True:
            p = d.find(b"DDS ", o, nu)
            if p < 0:
                break
            nxt = d.find(b"DDS ", p + 4, nu)
            size = dds_size(d, p)
            if not size or p + size > nu or (nxt > 0 and p + size > nxt):
                size = (nxt if nxt > 0 else nu) - p
            texs.append(d[p:p + size])
            end = o = p + size
        self.textures = texs
        self.texture_mode = "scan"
        print("TCS GSC: texture table not recognised, found %d DDS textures by scanning "
              "(texture numbering may be off)" % len(texs))
        return end

    def _try_buffers(self, p):
        d, nu = self.d, self.nu
        try:
            nvb = struct.unpack_from("<H", d, p)[0]; p += 2
            if not 1 <= nvb <= 256:
                return None
            vbs = []
            for _ in range(nvb):
                sz = struct.unpack_from("<I", d, p)[0]
                if sz == 0 or p + 4 + sz > nu:
                    return None
                vbs.append((p + 4, sz)); p += 4 + sz
            nib = struct.unpack_from("<H", d, p)[0]; p += 2
            if not 1 <= nib <= 64:
                return None
            ibs = []
            for _ in range(nib):
                sz = struct.unpack_from("<I", d, p)[0]
                if sz == 0 or p + 4 + sz > nu:
                    return None
                ibs.append((p + 4, sz)); p += 4 + sz
        except struct.error:
            return None
        if not 0 <= nu - p <= 0x1000:
            return None
        return vbs, ibs

    def _read_buffers(self, o):
        r = self._try_buffers(o)
        if r is None:
            # scan forward for the vertex/index buffer table that ends just before NU20
            for p in range(o, min(self.nu, o + 0x400000)):
                r = self._try_buffers(p)
                if r is not None:
                    print("TCS GSC: buffer table found by scanning at 0x%x" % p)
                    break
        if r is None:
            raise ValueError("could not locate vertex/index buffers")
        self.vbs, self.ibs = r

    # NU20-relative helpers
    def u32(self, rel):
        return struct.unpack_from("<I", self.d, self.nu + rel)[0]

    def rp(self, rel):
        v = struct.unpack_from("<i", self.d, self.nu + rel)[0]
        return rel + v if v else 0

    def _read_display_list(self):
        d = self.d
        o = self.rp(self.chunks["DISP"] + 0x10)
        end = len(d) - self.nu - 16
        self.draws = []
        mat, mtx = None, None
        guard = 0
        while 0 < o < end and guard < 2000000:
            guard += 1
            op = self.u32(o)
            if op == 0x8E:
                break
            c = op & 0xFF
            if c == 0x80:
                t = self.rp(o + 4)
                mat = (t - self.mat_base) // MAT_STRIDE if t >= self.mat_base else None
                if mat is not None and not (0 <= mat < self.nmat):
                    mat = None
            elif c == 0x83:
                t = self.rp(o + 4)
                mtx = struct.unpack_from("<16f", d, self.nu + t) if t else None
            elif c == 0x82:
                t = self.rp(o + 4)
                if t:
                    self.draws.append((mat, mtx, t))
            o += 16

    def primitive(self, rel):
        d, b = self.d, self.nu + rel
        ptype, icount, stride = struct.unpack_from("<IIH", d, b)
        vstart, vcount, istart, ibi, vbi = struct.unpack_from("<5I", d, b + 0x14)
        return dict(type=ptype, icount=icount, stride=stride, vstart=vstart,
                    vcount=vcount, istart=istart, ib=ibi, vb=vbi)

    def build_mesh(self, prim, mat):
        """Returns dict with numpy arrays: pos, nrm, col, uvs(list), tris."""
        stride = prim["stride"]
        flags = self.materials[mat]["flags"] if mat is not None else 0
        lay, size = vertex_layout(flags)
        if size != stride:
            if stride not in FALLBACK_FLAGS:
                raise ValueError("Unknown vertex stride %d" % stride)
            lay, size = vertex_layout(FALLBACK_FLAGS[stride])
        vbo, vbsz = self.vbs[prim["vb"]]
        n = prim["vcount"]
        start = vbo + prim["vstart"] * stride
        if prim["vstart"] * stride + n * stride > vbsz:
            raise ValueError("vertex range out of buffer")
        raw = np.frombuffer(self.d, dtype=np.uint8, count=n * stride, offset=start).reshape(n, stride)
        out = {"uvs": []}
        for name, off, sz in lay:
            col = np.ascontiguousarray(raw[:, off:off + sz])
            if name == "pos":
                out["pos"] = col.view("<f4").reshape(n, 3).astype(np.float64)
            elif name == "nrm":
                out["nrm"] = col[:, :3].astype(np.float64) / 127.5 - 1.0
            elif name == "col":
                c = col.astype(np.float64)
                # D3DCOLOR little endian: B,G,R,A. TT uses 0x80 as "1.0"
                out["col"] = np.clip(np.stack([c[:, 2], c[:, 1], c[:, 0], c[:, 3]], 1) / 128.0, 0, 1)
            elif name.startswith("uv"):
                out["uvs"].append(col.view("<f4").reshape(n, 2).astype(np.float64))
        ibo, ibsz = self.ibs[prim["ib"] if prim["ib"] < len(self.ibs) else 0]
        idx = np.frombuffer(self.d, dtype="<u2", count=prim["icount"], offset=ibo + prim["istart"] * 2).astype(np.int64)
        if prim["type"] == 6:          # triangle strip
            tris = []
            for k in range(len(idx) - 2):
                a, b, c = idx[k], idx[k + 1], idx[k + 2]
                if a == b or b == c or a == c:
                    continue
                tris.append((b, a, c) if k & 1 else (a, b, c))
            tris = np.array(tris, dtype=np.int64).reshape(-1, 3)
        else:                          # assume triangle list
            tris = idx[:len(idx) // 3 * 3].reshape(-1, 3)
        tris = tris[(tris < n).all(1)]
        out["tris"] = tris
        return out


def auto_winding(pos, nrm, tris):
    """Flip triangle winding if face normals disagree with stored vertex normals."""
    if nrm is None or len(tris) == 0:
        return tris
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    vn = nrm[tris].sum(1)
    if (fn * vn).sum(1).mean() < 0:
        return tris[:, [0, 2, 1]]
    return tris


def texture_has_alpha(dds):
    if len(dds) < 88 or dds[:4] != b"DDS ":
        return False
    four = dds[84:88]
    if four in (b"DXT3", b"DXT5"):
        return True
    pf_flags = struct.unpack_from("<I", dds, 80)[0]
    return bool(pf_flags & 0x1)


# ----------------------------------------------------------------------------
# Blender side
# ----------------------------------------------------------------------------
try:
    import bpy
    from bpy.props import StringProperty, BoolProperty, FloatProperty
    from bpy_extras.io_utils import ImportHelper
    from mathutils import Matrix
except ImportError:  # allows the parser to be used outside Blender
    bpy = None

if bpy is not None:

    AXIS_FIX = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Y-up -> Z-up

    def mirror_matrix(op):
        """Global mirror applied on top of the axis conversion."""
        return Matrix.Diagonal((-1.0 if op.mirror_x else 1.0,
                                -1.0 if op.mirror_y else 1.0,
                                -1.0 if op.mirror_z else 1.0, 1.0))

    def make_mesh(name, m, flip_v):
        me = bpy.data.meshes.new(name)
        pos, tris = m["pos"], m["tris"]
        me.vertices.add(len(pos))
        me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
        nt = len(tris)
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
            n = m["nrm"]
            n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
            try:
                if hasattr(me, "use_auto_smooth"):
                    me.use_auto_smooth = True
                me.normals_split_custom_set_from_vertices([tuple(v) for v in n])
            except Exception:
                pass
        for p in me.polygons:
            p.use_smooth = True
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

    class IMPORT_OT_lego_tcs_gsc(bpy.types.Operator, ImportHelper):
        """Import a LEGO Star Wars: The Complete Saga PC .GSC scene"""
        bl_idname = "import_scene.lego_tcs_gsc"
        bl_label = "Import TCS GSC"
        bl_options = {"REGISTER", "UNDO"}
        filename_ext = ".gsc"
        filter_glob: StringProperty(default="*.gsc;*.GSC", options={"HIDDEN"})
        load_textures: BoolProperty(name="Load Textures", default=True)
        flip_v: BoolProperty(name="Flip V", description="DirectX -> Blender UV origin", default=True)
        z_up: BoolProperty(name="Convert Y-up to Z-up", default=True)
        scale: FloatProperty(name="Scale", default=1.0, min=0.0001)
        mirror_x: BoolProperty(name="Mirror X", description="Mirror the whole import along global X", default=False)
        mirror_y: BoolProperty(name="Mirror Y", description="Mirror the whole import along global Y", default=False)
        mirror_z: BoolProperty(name="Mirror Z", description="Mirror the whole import along global Z", default=False)

        def execute(self, context):
            try:
                sc = TCSScene(self.filepath)
            except Exception as e:
                self.report({"ERROR"}, "GSC parse failed: %s" % e)
                return {"CANCELLED"}
            base = os.path.splitext(os.path.basename(self.filepath))[0]
            coll = bpy.data.collections.new(base)
            context.scene.collection.children.link(coll)

            images = {}
            if self.load_textures:
                tmp = tempfile.mkdtemp(prefix="tcs_gsc_")
                for i, dds in enumerate(sc.textures):
                    if dds[:4] != b"DDS ":
                        continue
                    fp = os.path.join(tmp, "%s_tex%03d.dds" % (base, i))
                    with open(fp, "wb") as f:
                        f.write(dds)
                    try:
                        img = bpy.data.images.load(fp)
                        img.pack()
                        images[i] = img
                    except Exception:
                        pass
            mats = {}
            def get_mat(mi):
                if mi in mats:
                    return mats[mi]
                if mi is None:
                    mats[mi] = None
                    return None
                ti = sc.materials[mi]["tex"]
                img = images.get(ti)
                alpha = texture_has_alpha(sc.textures[ti]) if 0 <= ti < len(sc.textures) else False
                mats[mi] = make_material("%s_mat%03d" % (base, mi), img, alpha)
                return mats[mi]

            meshes, fails = {}, 0
            root = bpy.data.objects.new(base, None)
            coll.objects.link(root)
            M = AXIS_FIX if self.z_up else Matrix.Identity(4)
            root.matrix_world = mirror_matrix(self) @ Matrix.Scale(self.scale, 4) @ M
            for n, (mi, mtx, prel) in enumerate(sc.draws):
                key = (prel, mi)
                if key not in meshes:
                    try:
                        prim = sc.primitive(prel)
                        m = sc.build_mesh(prim, mi)
                        m["tris"] = auto_winding(m["pos"], m.get("nrm"), m["tris"])
                        if len(m["tris"]) == 0:
                            meshes[key] = None
                            continue
                        me = make_mesh("%s_prim%05x" % (base, prel), m, self.flip_v)
                        mat = get_mat(mi)
                        if mat:
                            me.materials.append(mat)
                        meshes[key] = me
                    except Exception as e:
                        print("TCS GSC: draw %d failed: %s" % (n, e))
                        meshes[key] = None; fails += 1
                me = meshes[key]
                if me is None:
                    continue
                ob = bpy.data.objects.new(me.name, me)
                coll.objects.link(ob)
                ob.parent = root
                if mtx:
                    # D3D row-major (row vectors) -> Blender column-major
                    ob.matrix_parent_inverse = Matrix.Identity(4)
                    ob.matrix_basis = Matrix([mtx[0:4], mtx[4:8], mtx[8:12], mtx[12:16]]).transposed()
            self.report({"INFO"}, "Imported %d draws (%d unique meshes, %d failed)" %
                        (len(sc.draws), sum(1 for v in meshes.values() if v), fails))
            return {"FINISHED"}

    def menu_func(self, context):
        self.layout.operator(IMPORT_OT_lego_tcs_gsc.bl_idname, text="LEGO TCS Scene (.gsc)")

    def register():
        bpy.utils.register_class(IMPORT_OT_lego_tcs_gsc)
        bpy.types.TOPBAR_MT_file_import.append(menu_func)

    def unregister():
        bpy.types.TOPBAR_MT_file_import.remove(menu_func)
        bpy.utils.unregister_class(IMPORT_OT_lego_tcs_gsc)

    if __name__ == "__main__":
        register()
