"""jk_bsp.py - Star Wars Jedi Knight II: Jedi Outcast / Jedi Academy maps for MSHIFY.

Reads the game's files from any mix of folders and archives:
  * .pk3 / .zip (zip), .rar / .7z (extracted with 7-Zip, UnRAR or the Windows tar.exe), nested
    archives inside archives (a .rar holding a .pk3 ...) - searched recursively
  * the base game pk3s (assets0.pk3 ...) of Jedi Outcast / Jedi Academy for the textures, shaders,
    models and effects a map reuses (Steam / retail installs are found automatically)

and the map itself:
  * RBSP v1 .bsp (both games): planar faces, triangle soups, curved patches (tessellated), brush
    models (doors, func_static ...), the lightmaps (sampled into vertex colours) and the entities
  * .shader scripts: the texture each shader draws, alpha test / blending / additive, two-sided,
    scrolling, glow, nodraw / sky / nonsolid / water / lava surfaces, the sky box (skyParms) and
    the sun (q3map_sun / q3map_sunExt)
  * misc_model_static / misc_model_breakable / misc_model ... .md3 models (first frame)
  * light entities, fx_runner effects (.efx: Particle / OrientedParticle / Light primitives)

Pure Python 3; Pillow is used for .jpg textures.
"""
import io
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile

# ============================================================================== virtual file system
ARCHIVE_EXT = (".pk3", ".zip", ".pk4", ".rar", ".7z")
IMAGE_EXT = (".tga", ".jpg", ".jpeg", ".png", ".dds", ".bmp")


def _norm(p):
    return p.replace("\\", "/").lstrip("/").lower()


def _tools():
    """External extractors for .rar / .7z, best first."""
    out = []
    for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        r = os.environ.get(env)
        if r:
            out += [("7z", os.path.join(r, "7-Zip", "7z.exe")), ("unrar", os.path.join(r, "WinRAR", "UnRAR.exe")),
                    ("7z", os.path.join(r, "NanaZip", "7z.exe"))]
    for n in ("7z", "7za", "7zz"):
        w = shutil.which(n)
        if w:
            out.append(("7z", w))
    w = shutil.which("unrar")
    if w:
        out.append(("unrar", w))
    sysroot = os.environ.get("SystemRoot", r"C:\Windows")
    out.append(("tar", os.path.join(sysroot, "System32", "tar.exe")))
    for n in ("bsdtar", "tar"):
        w = shutil.which(n)
        if w:
            out.append(("tar", w))
    return [(k, p) for k, p in out if p and os.path.isfile(p)]


def extract_archive(path, dest):
    """.rar / .7z (or anything the tools read) -> dest folder. Returns True on success."""
    os.makedirs(dest, exist_ok=True)
    errs = []
    for kind, exe in _tools():
        if kind == "7z":
            cmd = [exe, "x", "-y", "-o" + dest, path]
        elif kind == "unrar":
            cmd = [exe, "x", "-o+", "-y", path, dest + os.sep]
        else:
            if path.lower().endswith(".7z") and "bsdtar" not in exe.lower() and os.name != "nt":
                continue
            cmd = [exe, "-xf", path, "-C", dest]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0 and any(os.scandir(dest)):
                return True
            errs.append("%s: %s" % (os.path.basename(exe), (r.stderr or r.stdout or "").strip()[-200:]))
        except OSError as e:
            errs.append("%s: %s" % (os.path.basename(exe), e))
    raise IOError("could not extract %s (%s) - install 7-Zip" % (os.path.basename(path),
                                                                  "; ".join(errs) or "no extractor found"))


class Source(object):
    """One mounted folder or zip: name -> reader."""

    def __init__(self, label):
        self.label, self.files = label, {}

    def read(self, key):
        raise NotImplementedError


class ZipSource(Source):
    def __init__(self, path_or_bytes, label):
        Source.__init__(self, label)
        self.z = zipfile.ZipFile(path_or_bytes if isinstance(path_or_bytes, str) else io.BytesIO(path_or_bytes))
        for info in self.z.infolist():
            if not info.is_dir():
                self.files[_norm(info.filename)] = info

    def read(self, key):
        return self.z.read(self.files[key])


class DirSource(Source):
    def __init__(self, root, label=None):
        Source.__init__(self, label or root)
        for r, ds, fs in os.walk(root):
            for f in fs:
                full = os.path.join(r, f)
                self.files[_norm(os.path.relpath(full, root))] = full

    def read(self, key):
        with open(self.files[key], "rb") as fh:
            return fh.read()


class VFS(object):
    """Game files from folders / archives; later mounts win (like the game's pk3 order)."""

    def __init__(self, cache_dir=None, log=None):
        self.sources = []
        self.index = {}
        self.cache_dir = cache_dir or os.path.join(tempfile.gettempdir(), "mshify_jk")
        self.log = log or (lambda s: None)
        self.notes = []

    def _add(self, src):
        self.sources.append(src)
        for k in src.files:
            self.index[k] = src

    def mount(self, path, depth=0):
        """A folder, .bsp, or archive (nested archives inside are mounted too). Returns the sources added."""
        added = []
        low = path.lower()
        if os.path.isdir(path):
            s = DirSource(path)
            self._add(s)
            added.append(s)
            inner = sorted(k for k in s.files if k.endswith(ARCHIVE_EXT))
            for k in inner:
                if depth < 4:
                    added += self.mount(s.files[k], depth + 1)
            return added
        if low.endswith((".pk3", ".zip", ".pk4")):
            try:
                s = ZipSource(path, path)
            except zipfile.BadZipFile:
                return self._mount_extracted(path, depth)
            self._add(s)
            added.append(s)
            added += self._mount_nested(s, depth)
            return added
        if low.endswith((".rar", ".7z")):
            return self._mount_extracted(path, depth)
        if low.endswith(".bsp"):
            s = Source(path)
            s.files[_norm("maps/" + os.path.basename(path))] = path
            s.read = lambda key, p=path: open(p, "rb").read()
            self._add(s)
            added.append(s)
        return added

    def _mount_nested(self, s, depth):
        added = []
        for k in sorted(s.files):
            if k.endswith(ARCHIVE_EXT) and depth < 4:
                data = s.read(k)
                if k.endswith((".pk3", ".zip", ".pk4")):
                    try:
                        z = ZipSource(data, "%s > %s" % (s.label, k))
                        self._add(z)
                        added.append(z)
                        added += self._mount_nested(z, depth + 1)
                        continue
                    except zipfile.BadZipFile:
                        pass
                tmp = os.path.join(self.cache_dir, "nested", "%08x_%s" % (abs(hash(s.label + k)) & 0xffffffff,
                                                                         os.path.basename(k)))
                os.makedirs(os.path.dirname(tmp), exist_ok=True)
                with open(tmp, "wb") as fh:
                    fh.write(data)
                added += self.mount(tmp, depth + 1)
        return added

    def _mount_extracted(self, path, depth):
        st = os.stat(path)
        dest = os.path.join(self.cache_dir, "x_%s_%d_%d" % (re.sub(r"[^\w.-]", "_", os.path.basename(path)),
                                                            st.st_size, int(st.st_mtime)))
        if not (os.path.isdir(dest) and any(os.scandir(dest))):
            if os.path.isdir(dest):
                shutil.rmtree(dest, ignore_errors=True)
            extract_archive(path, dest)
        return self.mount(dest, depth + 1)

    # --- lookups
    def exists(self, name):
        return _norm(name) in self.index

    def read(self, name):
        k = _norm(name)
        src = self.index.get(k)
        return src.read(k) if src else None

    def where(self, name):
        src = self.index.get(_norm(name))
        return src.label if src else None

    def list(self, prefix="", ext=None):
        prefix = _norm(prefix)
        out = [k for k in self.index if k.startswith(prefix)]
        if ext:
            out = [k for k in out if k.endswith(ext)]
        return sorted(out)

    def find_image(self, name):
        """(key, bytes) of a texture: the exact name, then the same stem with any image extension."""
        k = _norm(name)
        stem = re.sub(r"\.(tga|jpg|jpeg|png|dds|bmp)$", "", k)
        for cand in ([k] if k != stem else []) + [stem + e for e in IMAGE_EXT]:
            if cand in self.index:
                return cand, self.read(cand)
        return None, None


def find_base_folders(hints=()):
    """GameData\\base folders of installed Jedi Outcast / Jedi Academy (Steam / retail / GOG)."""
    roots = list(hints)
    pf = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432")]
    pf = [p for p in pf if p] + [r"C:\Program Files (x86)", r"C:\Program Files"]
    steam_libs = []
    for p in pf:
        steam_libs.append(os.path.join(p, "Steam"))
    for lib in list(steam_libs):
        vdf = os.path.join(lib, "steamapps", "libraryfolders.vdf")
        try:
            for m in re.finditer(r'"path"\s+"([^"]+)"', open(vdf, encoding="utf-8", errors="replace").read()):
                steam_libs.append(m.group(1).replace("\\\\", "\\"))
        except OSError:
            pass
    for lib in steam_libs:
        for g in ("Jedi Academy", "Jedi Outcast"):
            roots.append(os.path.join(lib, "steamapps", "common", g, "GameData", "base"))
    for p in pf:
        for g in (r"LucasArts\Star Wars Jedi Knight Jedi Academy\GameData\base",
                  r"LucasArts\Star Wars JK II Jedi Outcast\GameData\base", r"GOG Galaxy\Games\Jedi Academy\GameData\base",
                  r"GOG Galaxy\Games\Jedi Outcast\GameData\base"):
            roots.append(os.path.join(p, g))
    out = []
    for r in roots:
        if r and os.path.isdir(r) and os.path.normcase(os.path.abspath(r)) not in [os.path.normcase(os.path.abspath(x))
                                                                                 for x in out]:
            out.append(r)
    return out


def game_of_base(folder):
    f = folder.lower()
    return "jo" if "outcast" in f or "jk2" in f or "jk ii" in f else "ja"


# ============================================================================== shaders
SURF_NODRAW, SURF_SKY = 0x80, 0x2000          # JK surfaceFlags (bsp shader lump)


class Shader(object):
    def __init__(self, name):
        self.name = name
        self.texture = None              # image path (no extension needed)
        self.anim = []                   # animMap frames
        self.editor = None               # qer_editorimage
        self.blend = None                # None | "blend" | "add" | "filter"
        self.alpha_test = False
        self.two_sided = False
        self.scroll = None               # (s, t) per second
        self.glow = False
        self.params = set()              # surfaceparm names
        self.sky_box = None              # env/name from skyParms
        self.sun = None                  # (r, g, b), intensity, degrees, elevation
        self.lightmapped = False
        self.from_file = None

    @property
    def nodraw(self):
        return bool(self.params & {"nodraw", "sky", "areaportal", "hint", "skip", "clip", "playerclip",
                                   "monsterclip", "botclip", "shotclip", "origin", "lightfilter"})

    @property
    def nonsolid(self):
        return bool(self.params & {"nonsolid", "water", "fog", "lava", "slime"})

    def image(self):
        return self.texture or (self.anim[0] if self.anim else None) or self.editor


def _tokens(text):
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for line in text.split("\n"):
        yield re.findall(r'"[^"]*"|\{|\}|[^\s{}]+', line)


def parse_shaders(text, origin=None):
    """{lower name: Shader} from a .shader file."""
    out = {}
    lines = list(_tokens(text))
    i, n = 0, len(lines)
    while i < n:
        t = lines[i]
        i += 1
        if not t or t[0] in ("{", "}"):
            continue
        name = t[0].strip('"')
        # find the opening brace
        while i < n and not lines[i]:
            i += 1
        if len(t) > 1 and t[1] == "{":
            pass
        elif i < n and lines[i] and lines[i][0] == "{":
            i += 1
        else:
            continue
        sh = Shader(name)
        sh.from_file = origin
        depth, stage = 1, None
        while i < n and depth > 0:
            t = lines[i]
            i += 1
            for tok in t:
                if tok == "{":
                    depth += 1
                    if depth == 2:
                        stage = {"map": None, "blend": None, "alpha": False, "tc": [], "glow": False, "anim": []}
                elif tok == "}":
                    if depth == 2 and stage is not None:
                        _finish_stage(sh, stage)
                        stage = None
                    depth -= 1
            words = [w.strip('"') for w in t if w not in ("{", "}")]
            if not words:
                continue
            k = words[0].lower()
            a = words[1:]
            if depth == 1:
                if k == "surfaceparm" and a:
                    sh.params.add(a[0].lower())
                elif k == "qer_editorimage" and a:
                    sh.editor = a[0]
                elif k == "cull" and a and a[0].lower() in ("none", "twosided", "disable"):
                    sh.two_sided = True
                elif k == "skyparms" and a and a[0] != "-":
                    sh.sky_box = a[0]
                elif k in ("q3map_sun", "q3map_sunext") and len(a) >= 6:
                    try:
                        sh.sun = (tuple(float(x) for x in a[0:3]), float(a[3]), float(a[4]), float(a[5]))
                    except ValueError:
                        pass
            elif depth == 2 and stage is not None:
                if k in ("map", "clampmap") and a:
                    stage["map"] = a[0]
                elif k == "animmap" and len(a) > 1:
                    stage["anim"] = a[1:]
                elif k == "blendfunc" and a:
                    stage["blend"] = [x.lower() for x in a]
                elif k == "alphafunc":
                    stage["alpha"] = True
                elif k == "tcmod" and a:
                    stage["tc"].append([x.lower() for x in a])
                elif k == "glow":
                    stage["glow"] = True
        out[name.lower()] = sh
    return out


def _finish_stage(sh, st):
    m = st["map"]
    if m and m.lower() in ("$lightmap",):
        sh.lightmapped = True
        return
    if m and m.lower().startswith("$") and not st["anim"]:
        return
    if not m and not st["anim"]:
        return
    if st["glow"]:
        sh.glow = True
    bl = st["blend"]
    kind = None
    if bl:
        b = " ".join(bl)
        if b in ("add", "gl_one gl_one"):
            kind = "add"
        elif b in ("blend", "gl_src_alpha gl_one_minus_src_alpha"):
            kind = "blend"
        elif b in ("filter", "gl_dst_color gl_zero", "gl_zero gl_src_color", "gl_dst_color gl_src_color"):
            kind = "filter"
        elif "gl_one" in b and "gl_src_alpha" in b:
            kind = "add"
        else:
            kind = "blend"
    if sh.texture is None and not sh.anim:
        if m:
            sh.texture = m
        sh.anim = st["anim"]
        sh.blend = None if kind == "filter" else kind
        sh.alpha_test = st["alpha"]
        for tc in st["tc"]:
            if tc[0] == "scroll" and len(tc) >= 3:
                try:
                    sh.scroll = (float(tc[1]), float(tc[2]))
                except ValueError:
                    pass
    elif kind == "add" and st["glow"]:
        sh.glow = True


def load_shaders(vfs):
    out = {}
    for k in vfs.list("shaders/", ".shader"):
        try:
            out.update(parse_shaders(vfs.read(k).decode("latin-1"), k))
        except Exception:
            continue
    return out


# ============================================================================== BSP (RBSP v1)
LUMPS = ("entities", "shaders", "planes", "nodes", "leafs", "leafsurfaces", "leafbrushes", "models", "brushes",
         "brushsides", "drawverts", "drawindexes", "fogs", "surfaces", "lightmaps", "lightgrid", "visibility",
         "lightarray")
MST_PLANAR, MST_PATCH, MST_TRISOUP, MST_FLARE = 1, 2, 3, 4


class Surface(object):
    __slots__ = ("shader", "fog", "type", "first_vert", "num_verts", "first_index", "num_indexes", "lm_num",
                 "patch_w", "patch_h", "model")


class BSP(object):
    def __init__(self, data):
        if data[:4] == b"IBSP":
            raise ValueError("Quake 3 IBSP map - MSHIFY reads the Jedi Knight RBSP format")
        if data[:4] != b"RBSP":
            raise ValueError("not a Jedi Knight .bsp (RBSP)")
        ver = struct.unpack_from("<i", data, 4)[0]
        self.version = ver
        L = {}
        for i, nm in enumerate(LUMPS):
            off, ln = struct.unpack_from("<ii", data, 8 + 8 * i)
            L[nm] = data[off:off + ln]
        self.raw = L
        self.entities = parse_entities(L["entities"].split(b"\0")[0].decode("latin-1"))
        sh = L["shaders"]
        self.shaders = []
        for o in range(0, len(sh) - 71, 72):
            name = sh[o:o + 64].split(b"\0")[0].decode("latin-1")
            sf, cf = struct.unpack_from("<ii", sh, o + 64)
            self.shaders.append((name, sf, cf))
        dv = L["drawverts"]
        n = len(dv) // 80
        self.verts = []
        for i in range(n):
            o = i * 80
            x, y, z, s, t = struct.unpack_from("<5f", dv, o)
            lm = struct.unpack_from("<2f", dv, o + 20)
            nx, ny, nz = struct.unpack_from("<3f", dv, o + 52)
            col = dv[o + 64:o + 68]
            self.verts.append(((x, y, z), (s, t), lm, (nx, ny, nz), (col[0], col[1], col[2], col[3])))
        di = L["drawindexes"]
        self.indexes = list(struct.unpack("<%di" % (len(di) // 4), di))
        sf = L["surfaces"]
        self.surfaces = []
        for o in range(0, len(sf) - 147, 148):
            v = struct.unpack_from("<7i", sf, o)
            s = Surface()
            s.shader, s.fog, s.type, s.first_vert, s.num_verts, s.first_index, s.num_indexes = v
            s.lm_num = struct.unpack_from("<i", sf, o + 36)[0]
            s.patch_w, s.patch_h = struct.unpack_from("<2i", sf, o + 140)
            s.model = 0
            self.surfaces.append(s)
        md = L["models"]
        self.models = []
        for o in range(0, len(md) - 39, 40):
            mins = struct.unpack_from("<3f", md, o)
            maxs = struct.unpack_from("<3f", md, o + 12)
            fs, ns, fb, nb = struct.unpack_from("<4i", md, o + 24)
            self.models.append((mins, maxs, fs, ns))
            for k in range(fs, fs + ns):
                if 0 <= k < len(self.surfaces):
                    self.surfaces[k].model = len(self.models) - 1
        lm = L["lightmaps"]
        self.lightmaps = [lm[o:o + 128 * 128 * 3] for o in range(0, len(lm) - 128 * 128 * 3 + 1, 128 * 128 * 3)]

    def lightmap_sample(self, num, st):
        if num < 0 or num >= len(self.lightmaps):
            return None
        page = self.lightmaps[num]
        x = min(127.0, max(0.0, st[0] * 128.0 - 0.5))
        y = min(127.0, max(0.0, st[1] * 128.0 - 0.5))
        x0, y0 = int(x), int(y)
        x1, y1 = min(127, x0 + 1), min(127, y0 + 1)
        fx, fy = x - x0, y - y0
        out = []
        for c in range(3):
            a = page[(y0 * 128 + x0) * 3 + c]
            b = page[(y0 * 128 + x1) * 3 + c]
            d = page[(y1 * 128 + x0) * 3 + c]
            e = page[(y1 * 128 + x1) * 3 + c]
            out.append((a * (1 - fx) + b * fx) * (1 - fy) + (d * (1 - fx) + e * fx) * fy)
        return out


def parse_entities(text):
    ents, cur = [], None
    for m in re.finditer(r'\{|\}|"([^"]*)"\s+"([^"]*)"', text):
        if m.group(0) == "{":
            cur = {}
        elif m.group(0) == "}":
            if cur is not None:
                ents.append(cur)
            cur = None
        elif cur is not None:
            cur[m.group(1).lower()] = m.group(2)
    return ents


def vec(s, default=(0.0, 0.0, 0.0)):
    try:
        v = [float(x) for x in s.split()]
        return tuple(v[:3]) if len(v) >= 3 else default
    except (AttributeError, ValueError):
        return default


def angles_matrix(ent):
    """3x3 rotation (columns = forward, left, up) from 'angles' (pitch yaw roll) or 'angle' (yaw)."""
    if "angles" in ent:
        p, y, r = vec(ent["angles"])
    else:
        try:
            y = float(ent.get("angle", "0"))
        except ValueError:
            y = 0.0
        p = r = 0.0
    p, y, r = math.radians(p), math.radians(y), math.radians(r)
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    fwd = (cp * cy, cp * sy, -sp)
    right = (-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp)
    up = (cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp)
    left = (-right[0], -right[1], -right[2])
    return [[fwd[0], left[0], up[0]], [fwd[1], left[1], up[1]], [fwd[2], left[2], up[2]]]


# ---- curved patches
def _bez(a, b, c, t):
    u = 1.0 - t
    return tuple(a[i] * u * u + 2 * b[i] * u * t + c[i] * t * t for i in range(len(a)))


def tessellate_patch(ctrl, w, h, level=6):
    """ctrl: w*h control vertices (tuples of floats); returns (grid verts, rows, cols)."""
    out_rows = []
    nx, ny = (w - 1) // 2, (h - 1) // 2
    cols = nx * level + 1
    rows = ny * level + 1
    grid = [[None] * cols for _ in range(rows)]
    for py in range(ny):
        for px in range(nx):
            c = [[ctrl[(py * 2 + j) * w + (px * 2 + i)] for i in range(3)] for j in range(3)]
            for j in range(level + 1):
                tv = j / float(level)
                col = [_bez(c[0][i], c[1][i], c[2][i], tv) for i in range(3)]
                for i in range(level + 1):
                    tu = i / float(level)
                    grid[py * level + j][px * level + i] = _bez(col[0], col[1], col[2], tu)
    return grid, rows, cols


# ============================================================================== MD3
def read_md3(data):
    """[(shader name, positions, normals, uvs, tris)] of frame 0."""
    if data[:4] != b"IDP3":
        raise ValueError("not an MD3")
    nsurf = struct.unpack_from("<i", data, 84)[0]
    ofs = struct.unpack_from("<i", data, 100)[0]
    out = []
    for _ in range(nsurf):
        if data[ofs:ofs + 4] != b"IDP3":
            break
        nshad, nverts, ntris = struct.unpack_from("<3i", data, ofs + 76)
        ot, osh, ost, ox, oend = struct.unpack_from("<5i", data, ofs + 88)
        shader = data[ofs + osh:ofs + osh + 64].split(b"\0")[0].decode("latin-1") if nshad else ""
        if not shader:
            shader = data[ofs + 4:ofs + 68].split(b"\0")[0].decode("latin-1")
        tris = [struct.unpack_from("<3i", data, ofs + ot + 12 * i) for i in range(ntris)]
        uvs = [struct.unpack_from("<2f", data, ofs + ost + 8 * i) for i in range(nverts)]
        P, N = [], []
        for i in range(nverts):
            x, y, z, nrm = struct.unpack_from("<3hH", data, ofs + ox + 8 * i)
            P.append((x / 64.0, y / 64.0, z / 64.0))
            lat, lng = (nrm >> 8) * 2 * math.pi / 255.0, (nrm & 255) * 2 * math.pi / 255.0
            N.append((math.cos(lat) * math.sin(lng), math.sin(lat) * math.sin(lng), math.cos(lng)))
        out.append((shader, P, N, uvs, tris))
        ofs += oend
    return out


def md3_skin_shaders(vfs, model_path, skin=None):
    """{surface name: shader} from a .skin next to the model (model_default.skin)."""
    base = re.sub(r"\.md3$", "", _norm(model_path))
    cands = ([skin] if skin else []) + [base + "_default.skin", base + ".skin"]
    for c in cands:
        d = vfs.read(c)
        if d:
            out = {}
            for line in d.decode("latin-1").splitlines():
                if "," in line:
                    a, b = line.split(",", 1)
                    if b.strip():
                        out[a.strip().lower()] = b.strip()
            return out
    return {}


# ============================================================================== effects (.efx)
def parse_efx(text):
    """{repeatDelay, primitives: [dict(kind, keys...)]} - values as lists of floats / strings."""
    toks = re.findall(r'"[^"]*"|\{|\}|\[|\]|[^\s{}\[\]]+', re.sub(r"//[^\n]*", "", text))
    pos = [0]

    def block():
        d = {}
        while pos[0] < len(toks):
            t = toks[pos[0]]
            pos[0] += 1
            if t == "}":
                return d
            if t == "{":
                continue
            key = t.lower()
            if pos[0] < len(toks) and toks[pos[0]] == "{":
                pos[0] += 1
                sub = block()
                d.setdefault(key, []).append(sub) if key in ("particle", "orientedparticle", "light", "tail",
                                                              "cylinder", "electricity", "line", "sound",
                                                              "fxrunner", "decal", "emitter", "flash",
                                                              "camerashake") else d.__setitem__(key, sub)
            elif pos[0] < len(toks) and toks[pos[0]] == "[":
                pos[0] += 1
                vals = []
                while pos[0] < len(toks) and toks[pos[0]] != "]":
                    vals.append(toks[pos[0]].strip('"'))
                    pos[0] += 1
                pos[0] += 1
                d[key] = vals
            else:
                vals = []
                while pos[0] < len(toks) and toks[pos[0]] not in ("{", "}", "[", "]") and \
                        re.match(r"^-?[\d.]+(e-?\d+)?$|^\"", toks[pos[0]]):
                    vals.append(toks[pos[0]].strip('"'))
                    pos[0] += 1
                if not vals and pos[0] < len(toks) and toks[pos[0]] not in ("{", "}"):
                    vals.append(toks[pos[0]].strip('"'))
                    pos[0] += 1
                d[key] = vals
        return d
    top = block()
    prims = []
    for k in ("particle", "orientedparticle", "light", "tail", "cylinder", "electricity", "line", "sound",
              "fxrunner", "decal", "emitter", "flash"):
        for p in top.get(k, []) if isinstance(top.get(k), list) and top.get(k) and isinstance(top[k][0], dict) else []:
            p = dict(p)
            p["kind"] = k
            prims.append(p)
    rd = top.get("repeatdelay")
    return {"repeat": float(rd[0]) if rd and re.match(r"^-?[\d.]+$", rd[0]) else 0.0, "primitives": prims}


def efx_range(p, key, n, default):
    """A [min.., max..] range of n values from an efx key ('origin -1 -1 0 1 1 2' -> mins, maxs)."""
    v = p.get(key)
    if not v or isinstance(v, dict):
        return default
    try:
        f = [float(x) for x in v]
    except ValueError:
        return default
    if len(f) >= 2 * n:
        return f[:n], f[n:2 * n]
    if len(f) >= n:
        return f[:n], f[:n]
    return default


def efx_startend(p, key, n, default):
    """size / rgb / alpha blocks: (start, end) as n-tuples (the midpoint of start ranges)."""
    b = p.get(key)
    if not isinstance(b, dict):
        return default
    def val(k):
        v = b.get(k)
        if not v:
            return None
        try:
            f = [float(x) for x in v]
        except ValueError:
            return None
        if len(f) >= 2 * n:
            return tuple((f[i] + f[n + i]) / 2 for i in range(n))
        return tuple(f[:n]) if len(f) >= n else None
    s = val("start") or default[0]
    e = val("end") or s
    return s, e
