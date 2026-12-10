"""
rots_pak.py - Star Wars Episode III: Revenge of the Sith (Xbox) PAK reader.

Blender-independent core. Reverse-engineered from res_*.pak samples.

PAK layout (little endian)
--------------------------
header (0x30 bytes)
    u32 magic/version (0x000A0042)
    ...
    u32 [7]  name-table byte size
    u32 [11] name count
name offset table   : name_count * u32 (relative to name-table base)
name table          : NUL-terminated strings
u32 total_instances, u32 total_records, u32 folder_count
folders             : folder_count * {char name[34]; s16 parent; s16 unused}
type sections       : repeated {u32 idx; lstr ext; u32 ?; u32 nroots; lstr roots[];
                               u32 ninst; u32 nrec;
                               nrec * {u16 name; u16 type; u16 id; u32 cnt;
                                       cnt * {u16 folder; u16 id; u32 size}}}
data records        : self-describing, anywhere after the directory:
    u32 1; u32 abs_offset; u32 record_size; u32 payload_size; u32 0;
    u32 path_len; char path[path_len] (e.g. "meshes\\chars\\anakin\\anakin.msh")
    ... padding ...; 12 x 0xFF; payload

MSH vertex buffers
------------------
    u8 attr_offsets[11]   (0xFF = absent)  slot0 pos f32x3, slot1 normal u8x4 (biased 128),
                                           slot2 colour u8x4, slot3 uv0 f32x2, slot4 uv1 f32x2,
                                           slot6 weights u8x4, slot7 bone bytes u8x4 (/3 -> palette)
    u8 attr_count; u8 stride; u32 vertex_count; vertex data
Strip groups follow each vertex buffer:
    u32 palette_count; u16 palette[]; u32 n; u32 n; u16 strip_indices[n]
"""
import os
import re
import struct

_REC_RE = re.compile(rb'\x01\x00\x00\x00(.{4})(.{4})(.{4})\x00\x00\x00\x00(.{4})', re.S)


class PakError(Exception):
    pass


class Record:
    __slots__ = ("path", "offset", "payload_offset", "payload_size", "pak")

    def __init__(self, pak, path, offset, payload_offset, payload_size):
        self.pak, self.path, self.offset = pak, path, offset
        self.payload_offset, self.payload_size = payload_offset, payload_size

    @property
    def ext(self):
        return self.path.rsplit(".", 1)[-1].lower()

    @property
    def name(self):
        return self.path.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]

    def data(self):
        d = self.pak.data
        return d[self.payload_offset:self.payload_offset + self.payload_size]

    def __repr__(self):
        return f"<Record {self.path} @0x{self.offset:x} {self.payload_size}B>"


class Pak:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        self.names, self.folders, self.sections = [], [], []
        self.directory_error = None
        self.is_segment = False
        self.geometry = b""      # world-space sector geometry (segments only)
        self.lighting = b""      # per-vertex static lighting block (segments only)
        if self._try_segment():
            return
        try:
            self._parse_directory()
        except Exception as e:  # segment paks may have no/other directory; data records still index
            self.directory_error = str(e)
        self.records = self._index_records()
        self.by_bare = {}
        for r in self.records.values():
            self.by_bare.setdefault(r.path.lower().replace("/", "\\").rsplit("\\", 1)[-1], r)

    # ---------------- segment (_segNN.pak) -----------------
    def _try_segment(self):
        """Segment layout: u32 count; u32 records_end; u32 geom_start; u32 light_size; u32 geom_size;
        embedded header (0x000A0042) ...; records from 0x800, each 0x800-aligned:
        char name[36]; u32 next_offset; u32 size (incl. 0x30 header); u16 ?; u16 resource_id; payload."""
        d = self.data
        if len(d) < 0x830 or d[0x14:0x18] != b"\x42\x00\x0a\x00":
            return False
        count, rec_end, geom_start, light_size, geom_size = struct.unpack_from("<5I", d, 0)
        if not (0 < count < 100000 and rec_end <= len(d)):
            return False
        self.is_segment = True
        self.records, self.by_bare = {}, {}
        o = 0x800
        for _ in range(count):
            if o + 0x30 > len(d):
                break
            nm = d[o:o + 36].split(b"\0")[0]
            if not nm or not re.fullmatch(rb"[\x20-\x7e]+", nm):
                break
            nxt, size, _, rid = struct.unpack_from("<IIHH", d, o + 36)
            pay = d[o + 0x30:o + 0x34]
            ext = "stx" if pay[:3] == b"STX" else ("msh" if pay == b"\xa1\x03\xc2\xf8" else "bin")
            name = nm.decode("latin1")
            path = f"{name}.{ext}"
            rec = Record(self, path, o, o + 0x30, max(0, size - 0x30))
            self.records.setdefault(path.lower(), rec)
            self.by_bare.setdefault(path.lower(), rec)
            if nxt <= o:
                break
            o = nxt
        if rec_end + light_size <= geom_start + geom_size <= len(d):
            self.lighting = d[rec_end:rec_end + light_size]
            self.geometry = d[geom_start:geom_start + geom_size]
        return True

    # ---------------- directory -----------------
    def _parse_directory(self):
        d = self.data
        if len(d) < 0x30:
            raise PakError("file too small")
        h = struct.unpack_from("<12I", d, 0)
        name_size, name_count = h[7], h[11]
        base = 0x30 + name_count * 4
        if base + name_size > len(d):
            raise PakError("bad name table")
        offs = struct.unpack_from(f"<{name_count}I", d, 0x30)
        for o in offs:
            p = base + o
            self.names.append(d[p:d.index(b"\0", p)].decode("latin1"))
        o = base + name_size
        _, _, nf = struct.unpack_from("<3I", d, o); o += 12
        for _ in range(nf):
            nm = d[o:o + 34].split(b"\0")[0].decode("latin1")
            parent = struct.unpack_from("<h", d, o + 34)[0]
            self.folders.append((nm, parent)); o += 38
        # type sections (best effort; data records are indexed independently)
        try:
            while o < len(d) - 16:
                idx = struct.unpack_from("<I", d, o)[0]
                n = struct.unpack_from("<I", d, o + 4)[0]
                if idx > 200 or not 0 < n < 16:
                    break
                ext = d[o + 8:o + 8 + n].decode("latin1")
                if not ext.isprintable():
                    break
                o += 8 + n
                _, nroots = struct.unpack_from("<2I", d, o); o += 8
                roots = []
                for _ in range(nroots):
                    ln = struct.unpack_from("<I", d, o)[0]
                    roots.append(d[o + 4:o + 4 + ln].decode("latin1")); o += 4 + ln
                _, nrec = struct.unpack_from("<2I", d, o); o += 8
                recs = []
                for _ in range(nrec):
                    nm, ty, rid, cnt = struct.unpack_from("<HHHI", d, o); o += 10
                    inst = [struct.unpack_from("<HHI", d, o + 8 * j) for j in range(cnt)]
                    o += 8 * cnt
                    recs.append((self.names[nm] if nm < len(self.names) else str(nm), inst))
                self.sections.append({"ext": ext, "roots": roots, "records": recs})
        except (struct.error, UnicodeDecodeError, IndexError):
            pass

    def folder_path(self, i):
        parts = []
        while 0 <= i < len(self.folders):
            parts.append(self.folders[i][0]); i = self.folders[i][1]
        return "\\".join(reversed(parts))

    # ---------------- data records -----------------
    def _index_records(self):
        d, out = self.data, {}
        for m in _REC_RE.finditer(d):
            off = m.start()
            self_off, rec_size, pay_size = (struct.unpack("<I", m.group(i))[0] for i in (1, 2, 3))
            plen = struct.unpack("<I", m.group(4))[0]
            if not (4 < plen < 260) or rec_size < pay_size:
                continue
            ps = off + 24
            path = d[ps:ps + plen].split(b"\0")[0]
            if not re.fullmatch(rb"[\x20-\x7e]+\.[a-z_]{2,10}", path):
                continue
            # payload begins after twelve 0xFF bytes following the path
            ff = d.find(b"\xff" * 12, ps + len(path), ps + plen + 64)
            if ff < 0:
                continue
            pay = ff + 12
            path = path.decode("latin1")
            key = path.lower()
            if key not in out:  # first occurrence wins
                out[key] = Record(self, path, off, pay, pay_size)
        return out

    def by_ext(self, ext):
        ext = ext.lower().lstrip(".")
        return sorted((r for r in self.records.values() if r.ext == ext), key=lambda r: r.path.lower())

    def find(self, name, ext=None):
        name = name.lower()
        for r in self.records.values():
            if (ext is None or r.ext == ext) and (r.name.lower() == name or r.path.lower() == name):
                return r
        return None


# ======================= MSH ===========================
class VertexBuffer:
    def __init__(self):
        self.offsets, self.stride, self.count = [], 0, 0
        self.positions, self.normals, self.uvs, self.uv2 = [], [], [], []
        self.colors, self.weights, self.bones = [], [], []
        self.groups = []  # list of (palette, triangles)
        self.end = 0


def _find_vertex_buffers(p):
    """Locate vertex declarations: 11 offsets, attr count, stride, u32 count."""
    found, i, n = [], 0, len(p)
    while i < n - 17:
        if p[i] == 0:  # position always at offset 0
            offs = list(p[i:i + 11])
            cnt, stride = p[i + 11], p[i + 12]
            present = [o for o in offs if o != 0xFF]
            if (len(present) == cnt and 12 <= stride <= 96 and max(present) < stride
                    and len(set(present)) == len(present) and p[i + 11] <= 11
                    and (offs[1] == 0xFF or offs[1] >= 12) and all(o >= 12 for o in present[1:])):
                vc = struct.unpack_from("<I", p, i + 13)[0]
                start = i + 17
                if 3 <= vc <= 65535 and start + vc * stride <= n:
                    x, y, z = struct.unpack_from("<3f", p, start)
                    if all(abs(t) < 1e5 for t in (x, y, z)):
                        found.append((i, offs, stride, vc, start))
                        i = start + vc * stride
                        continue
        i += 1
    return found


def _strip_to_tris(idx):
    tris = []
    for k in range(len(idx) - 2):
        a, b, c = idx[k], idx[k + 1], idx[k + 2]
        if a == b or b == c or a == c:
            continue
        tris.append((a, b, c) if k % 2 == 0 else (b, a, c))
    return tris


def _read_groups(p, o, end, vcount):
    """Scan for {u32 npal; u16 pal[]; u32 n; u32 n; u16 idx[n]} groups.

    Each index array is followed by a trailer {u32 is_strip; u32 ?; u16 nverts; u16 ntris}:
    is_strip 1 = triangle strip (characters), 0 = triangle list (most level geometry)."""
    groups = []
    while o < end - 12:
        npal = struct.unpack_from("<I", p, o)[0]
        ok = False
        if 0 <= npal <= 96:
            q = o + 4 + 2 * npal
            if q + 8 <= end:
                n1, n2 = struct.unpack_from("<2I", p, q)
                if n1 == n2 and 3 <= n1 <= 200000 and q + 8 + 2 * n1 <= end:
                    idx = struct.unpack_from(f"<{n1}H", p, q + 8)
                    if max(idx) < vcount:
                        pal = struct.unpack_from(f"<{npal}H", p, o + 4)
                        t = q + 8 + 2 * n1
                        flag, ntris = 1, None
                        if t + 12 <= len(p):
                            flag = struct.unpack_from("<I", p, t)[0]
                            ntris = struct.unpack_from("<H", p, t + 10)[0]
                        as_list = n1 % 3 == 0 and (flag == 0 or (flag != 1 and ntris == n1 // 3))
                        tris = _list_to_tris(idx) if as_list else _strip_to_tris(idx)
                        groups.append((list(pal), tris))
                        o = t
                        ok = True
        if not ok:
            o += 2
    return groups


def _list_to_tris(idx):
    return [(idx[k], idx[k + 1], idx[k + 2]) for k in range(0, len(idx) - 2, 3)
            if idx[k] != idx[k + 1] and idx[k + 1] != idx[k + 2] and idx[k] != idx[k + 2]]


def parse_msh(payload):
    bufs = []
    found = _find_vertex_buffers(payload)
    for k, (i, offs, stride, vc, start) in enumerate(found):
        vb = VertexBuffer()
        vb.offsets, vb.stride, vb.count = offs, stride, vc
        g = lambda slot: offs[slot] if slot < len(offs) and offs[slot] != 0xFF else None
        pos, nrm, col, uv0, uv1, wgt, bon = g(0), g(1), g(2), g(3), g(4), g(6), g(7)
        for v in range(vc):
            b = start + v * stride
            vb.positions.append(struct.unpack_from("<3f", payload, b + pos))
            if nrm is not None:
                nx, ny, nz = payload[b + nrm:b + nrm + 3]
                vb.normals.append(((nx - 128) / 127.0, (ny - 128) / 127.0, (nz - 128) / 127.0))
            if col is not None:
                vb.colors.append(tuple(c / 255.0 for c in payload[b + col:b + col + 4]))
            if uv0 is not None:
                u, w = struct.unpack_from("<2f", payload, b + uv0)
                vb.uvs.append((u, 1.0 - w))
            if uv1 is not None:
                u, w = struct.unpack_from("<2f", payload, b + uv1)
                vb.uv2.append((u, 1.0 - w))
            if wgt is not None and bon is not None:
                vb.weights.append(tuple(x / 255.0 for x in payload[b + wgt:b + wgt + 4]))
                vb.bones.append(tuple(payload[b + bon:b + bon + 4]))
        vend = start + vc * stride
        nxt = found[k + 1][0] if k + 1 < len(found) else len(payload)
        vb.groups = _read_groups(payload, vend, nxt, vc)
        vb.end = nxt
        bufs.append(vb)
    return bufs


# ======================= CAP (skeleton) ===========================
def parse_cap(payload):
    """Return list of (name, parent_index, (x,y,z)) from a .xbl_cap/.cap record.
    Layout: u32 ?, u32 ?, u32 bone_count, then per bone
            lstr 'D'+name, lstr name, 12 floats-ish transform ... (partially decoded)."""
    bones, o = [], 0
    try:
        _, _, n = struct.unpack_from("<3I", payload, 0); o = 12
        if not 0 < n < 512:
            return bones
        for _ in range(n):
            l1 = struct.unpack_from("<I", payload, o)[0]; o += 4 + l1
            l2 = struct.unpack_from("<I", payload, o)[0]
            name = payload[o + 4:o + 4 + l2].decode("latin1"); o += 4 + l2
            vals = struct.unpack_from("<7f", payload, o); o += 28
            bones.append((name, vals))
    except struct.error:
        pass
    return bones


if __name__ == "__main__":
    import sys
    pk = Pak(sys.argv[1])
    print(len(pk.records), "records")
    for r in pk.by_ext("msh")[:10]:
        vbs = parse_msh(r.data())
        print(r.path, [(vb.count, vb.stride, len(vb.groups), sum(len(t) for _, t in vb.groups)) for vb in vbs])


# ======================= STX -> DDS ===========================
STX_DATA_OFFSET = 0x184


def stx_to_dds(payload):
    """Convert an STX record to DDS bytes (top mip). Returns (dds_bytes, w, h, fourcc) or None."""
    if payload[:3] != b"STX" or len(payload) < STX_DATA_OFFSET:
        return None
    _, fmt, w, h = struct.unpack_from("<4I", payload, 4)
    if not (w and h) or fmt not in (3, 4):
        return None
    fourcc, bs = (b"DXT1", 8) if fmt == 3 else (b"DXT5", 16)
    size = max(1, w // 4) * max(1, h // 4) * bs
    pix = payload[STX_DATA_OFFSET:STX_DATA_OFFSET + size]
    if len(pix) < size:
        return None
    hdr = struct.pack("<4s7I44x", b"DDS ", 124, 0x81007, h, w, size, 0, 1)
    hdr += struct.pack("<2I4s5I", 32, 0x4, fourcc, 0, 0, 0, 0, 0)
    hdr += struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    return hdr + pix, w, h, fourcc.decode()


# ======================= MSH materials ===========================
def parse_msh_textures(payload):
    names = _msh_textures_packed(payload)
    return names if names else _msh_textures_entries(payload)


_ENTRY_RE = re.compile(rb"(.{4})\x00\x00\x00\x00\1\x04\x00\x00\x00(.{4})\x00\x00\x00\x00", re.S)


def _msh_textures_entries(payload):
    """Second layout (most prop meshes): per entry
    u32 len; u32 0; u32 len; u32 4; u32 count; u32 0; char name[len] (NUL padded).
    Texture entries come first; material names ('...SG') follow and are skipped."""
    names = []
    for m in _ENTRY_RE.finditer(payload):
        ln = struct.unpack("<I", m.group(1))[0]
        if not 2 <= ln <= 128:
            continue
        raw = payload[m.end():m.end() + ln].split(b"\0")[0]
        if not re.fullmatch(rb"[\x20-\x7e]{1,127}", raw):
            continue
        nm = raw.decode("latin1")
        if nm.lower().endswith("sg"):
            continue
        names.append(nm)
    return names


def _msh_textures_packed(payload):
    """Texture-name string table: u32 n; u32 offs[n] (first 0, ascending); NUL strings."""
    for m in re.finditer(rb"[\x02-\x40]\x00\x00\x00\x00\x00\x00\x00", payload):
        o = m.start()
        n = payload[o]
        if o + 4 + 4 * n > len(payload):
            continue
        offs = struct.unpack_from(f"<{n}I", payload, o + 4)
        if any(b <= a for a, b in zip(offs, offs[1:])):
            continue
        base = o + 4 + 4 * n
        names, ok = [], True
        for k, off in enumerate(offs):
            s = base + off
            e = payload.find(b"\0", s)
            if e < 0 or (k + 1 < n and e + 1 != base + offs[k + 1]):
                ok = False
                break
            nm = payload[s:e]
            if not re.fullmatch(rb"[\x20-\x7e]{1,80}", nm):
                ok = False
                break
            names.append(nm.decode("latin1"))
        if ok and names:
            return names
    return []


def buffer_texture(payload, decl_offset, tex_names):
    """Diffuse texture for a vertex buffer: 1-based string index stored 0x45 bytes before its declaration."""
    o = decl_offset - 0x45
    if o < 0 or not tex_names:
        return None
    idx = struct.unpack_from("<I", payload, o)[0]
    if 1 <= idx <= len(tex_names):
        nm = tex_names[idx - 1]
        if "specularmap" not in nm.lower():
            return nm.replace("\\", "/").rsplit("/", 1)[-1]
    return None


# ======================= SLP (level) ===========================
class LevelObject:
    __slots__ = ("cls", "name", "matrix", "props", "mesh_path", "scale")

    def __init__(self, cls, name, matrix, props, mesh_path=None, scale=1.0):
        self.cls, self.name, self.matrix, self.props = cls, name, matrix, props
        self.mesh_path, self.scale = mesh_path, scale


def _lstr(b, o):
    n = struct.unpack_from("<I", b, o)[0]
    return b[o + 4:o + 4 + n].decode("latin1"), o + 4 + n


def _sub_props(buf):
    """Nested property list: u32 count; {lstr name; u32 size; value[size-4]}."""
    out, o = {}, 4
    try:
        n = struct.unpack_from("<I", buf, 0)[0]
        for _ in range(min(n, 256)):
            nm, o = _lstr(buf, o)
            sz = struct.unpack_from("<I", buf, o)[0]
            out[nm] = buf[o + 4:o + sz]
            o += sz
    except (struct.error, UnicodeDecodeError):
        pass
    return out


def _mesh_path(name, folder):
    folder = folder.strip("\\")
    return f"meshes\\{folder}\\{name}.msh".lower()


def parse_level(payload):
    """Return (objects, statics). Matrices are 12 floats: 3 basis rows + translation (D3D row-vector)."""
    p = payload
    objects = []
    for m in re.finditer(rb"(.{4})(I[A-Z][A-Za-z0-9_]{2,40})", p, re.S):
        if struct.unpack("<I", m.group(1))[0] != len(m.group(2)):
            continue
        o = m.end()
        try:
            size, cnt = struct.unpack_from("<2I", p, o)
        except struct.error:
            continue
        if not (0 < cnt < 200 and size < len(p)):
            continue
        q, props, ok = o + 8, {}, True
        try:
            for _ in range(cnt):
                ln = struct.unpack_from("<I", p, q)[0]
                if not 0 < ln < 64:
                    ok = False; break
                nm = p[q + 4:q + 4 + ln]
                if not re.fullmatch(rb"[\x20-\x7e]+", nm):
                    ok = False; break
                sz = struct.unpack_from("<I", p, q + 4 + ln)[0]
                if sz < 4 or q + 4 + ln + sz > len(p):
                    ok = False; break
                props[nm.decode()] = p[q + 8 + ln:q + 4 + ln + sz]
                q += 4 + ln + sz
        except struct.error:
            ok = False
        if not ok or "Transform" not in props or len(props["Transform"]) < 48:
            continue
        mat = struct.unpack_from("<12f", props["Transform"], 0)
        name = ""
        if "Name" in props and len(props["Name"]) >= 4:
            try:
                name = _lstr(props["Name"], 0)[0]
            except Exception:
                pass
        mesh = None
        if "MeshName" in props:
            try:
                mn, oo = _lstr(props["MeshName"], 0)
                fd, _ = _lstr(props["MeshName"], oo)
                mesh = _mesh_path(mn, fd)
            except Exception:
                pass
        objects.append(LevelObject(m.group(2).decode(), name, mat, props, mesh))

    # stripped statics baked into the static manager
    statics = []
    i = p.find(b"MGR_ManagedMeshData")
    table = []
    if i >= 0:
        o = i + len(b"MGR_ManagedMeshData")
        sz, _, npairs = struct.unpack_from("<3I", p, o)
        q = o + 12
        for _ in range(npairs):
            try:
                nm, q = _lstr(p, q)
                fd, q = _lstr(p, q)
                table.append(_mesh_path(nm, fd))
            except Exception:
                break
    for m in re.finditer(rb"MGR_WorldPosition", p):
        o = m.end()
        if struct.unpack_from("<I", p, o)[0] != 0x34:
            continue
        mat = struct.unpack_from("<12f", p, o + 4)
        nxt = p.find(b"MGR_WorldPosition", o)
        j = p.find(b"MGR_ManagedMeshID", o, nxt if nxt > 0 else len(p))
        if j < 0:
            continue
        mid = struct.unpack_from("<I", p, j + len(b"MGR_ManagedMeshID") + 4)[0]
        k = p.rfind(b"MGR_ScalingFactor", max(0, m.start() - 1200), m.start())
        scale = struct.unpack_from("<f", p, k + len(b"MGR_ScalingFactor") + 4)[0] if k >= 0 else 1.0
        path = table[mid] if mid < len(table) else None
        statics.append(LevelObject("MGR_Static", f"static_{len(statics):04d}", mat, {}, path, scale))
    return objects, statics


def light_settings(obj):
    s = _sub_props(obj.props.get("Settings", b""))
    out = {"intensity": 1.0, "color": (1, 1, 1), "range": 0.0, "type": "Point"}
    if len(s.get("Intensity", b"")) >= 4:
        out["intensity"] = struct.unpack_from("<f", s["Intensity"])[0]
    if len(s.get("Color", b"")) >= 12:
        out["color"] = struct.unpack_from("<3f", s["Color"])
    if len(s.get("Range", b"")) >= 4:
        out["range"] = float(struct.unpack_from("<I", s["Range"])[0])
    if "Light Type" in s:
        try:
            out["type"] = _lstr(s["Light Type"], 0)[0]
        except Exception:
            pass
    return out


# ======================= multi-PAK library ===========================
class PakLibrary:
    """Every *.pak near the primary file (main packages + _segNN segments), opened lazily.

    Search order: primary, its own segments, other segments, other packages.
    Looks in the primary's folder recursively and in its parent folder (ISO layouts).
    Lookup is by full internal path first, then by bare file name (like the game does)."""

    ALIASES = {".msh": (".msh", ".xbl_msh"), ".stx": (".stx", ".xbl_stx")}

    def __init__(self, primary_path, extra_dirs=()):
        self.primary_path = os.path.abspath(primary_path)
        self.folder = os.path.dirname(self.primary_path)
        self._paks, self.log = {}, []
        self.primary = self._open(self.primary_path)
        if self.primary is None:
            raise PakError("could not read " + self.primary_path)
        stem = os.path.basename(self.primary_path)[:-4].lower()
        core = stem[4:] if stem.startswith("res_") else stem
        found = []
        roots = [self.folder, os.path.dirname(self.folder)] + list(extra_dirs)
        seen = set()
        for root in roots:
            if not root or not os.path.isdir(root):
                continue
            for dp, dn, fn in os.walk(root):
                if dp.count(os.sep) - root.count(os.sep) > 3:
                    dn[:] = []
                for f in fn:
                    fp = os.path.abspath(os.path.join(dp, f))
                    if f.lower().endswith(".pak") and fp not in seen and fp != self.primary_path:
                        seen.add(fp)
                        found.append(fp)

        def rank(fp):
            n = os.path.basename(fp).lower()
            if core in n and "_seg" in n:
                return 0
            if "_seg" in n:
                return 1
            return 2
        self.search = [self.primary_path] + sorted(found, key=lambda f: (rank(f), f.lower()))
        self.log.append(f"search order: {len(self.search)} pak files")

    def _open(self, path):
        if path not in self._paks:
            try:
                pk = Pak(path)
                self._paks[path] = pk
                self.log.append(f"{os.path.basename(path)}: {len(pk.records)} records"
                                + (f" (directory: {pk.directory_error})" if pk.directory_error else ""))
            except Exception as e:
                self._paks[path] = None
                self.log.append(f"{os.path.basename(path)}: FAILED {e}")
        return self._paks[path]

    def _candidates(self, path):
        key = path.lower().replace("/", "\\")
        base, ext = os.path.splitext(key)
        return [base + e for e in self.ALIASES.get(ext, (ext,))]

    def find(self, path):
        cands = self._candidates(path)
        bares = [c.rsplit("\\", 1)[-1] for c in cands]
        for fp in self.search:  # exact internal path
            pk = self._open(fp)
            if pk:
                for c in cands:
                    r = pk.records.get(c)
                    if r and r.payload_size > 0:
                        return r
        for fp in self.search:  # bare-name fallback
            pk = self._open(fp)
            if pk:
                for b in bares:
                    r = pk.by_bare.get(b)
                    if r and r.payload_size > 0:
                        return r
        return None

    def find_texture(self, name):
        return self.find(name + ".stx")
