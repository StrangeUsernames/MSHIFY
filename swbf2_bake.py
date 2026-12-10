"""Bakes a SWBF2 (2017) material's base colour into one texture by running its translated G-buffer shader on the CPU.

The add-on's translator (translate.py) turns the material's compiled shader into an expression graph; here that graph
is evaluated with numpy over a grid covering one repeat of the UV set the colour is read through. Engine inputs keep
the neutral values the translator gives them; vertex colour is white, the normal faces sideways (so top-projected
moss / cloud masks stay off), the object sits at the origin.
"""
import hashlib
import json
import math
import os
import sys
import types

import numpy as np

_translate = None


def translator(addon_dir):
    """The SWBF2 Map Importer add-on's shader translator (translate.py + shader_graph.py + dxbc.py), loaded without
    Blender: those three only need the standard library."""
    global _translate
    if _translate is not None:
        return _translate
    if not addon_dir or not all(os.path.isfile(os.path.join(addon_dir, f)) for f in ("translate.py", "shader_graph.py", "dxbc.py")):
        return None
    name = "_mshify_swbf2_addon"
    pkg = types.ModuleType(name)
    pkg.__path__ = [addon_dir]
    sys.modules[name] = pkg
    import importlib
    _translate = importlib.import_module(name + ".translate")
    return _translate


class _Everything:
    def __contains__(self, item):
        return True

_UN = {
    "neg": np.negative, "abs": np.abs, "sqrt": lambda x: np.sqrt(np.maximum(x, 0.0)),
    "rsq": lambda x: np.where(x > 0, 1.0 / np.sqrt(np.maximum(x, 1e-30)), 0.0), "exp2": lambda x: np.exp2(np.minimum(x, 60.0)),
    "log2": lambda x: np.where(x > 0, np.log2(np.maximum(x, 1e-30)), 0.0), "frc": lambda x: x - np.floor(x),
    "floor": np.floor, "ceil": np.ceil, "trunc": np.trunc, "round": np.round, "sat": lambda x: np.clip(x, 0.0, 1.0),
    "sin": np.sin, "cos": np.cos, "not": lambda x: np.where(x != 0, 0.0, 1.0),
}
_BIN = {
    "add": np.add, "mul": np.multiply, "div": lambda a, b: np.where(b != 0, a / np.where(b != 0, b, 1.0), 0.0),
    "min": np.minimum, "max": np.maximum, "lt": lambda a, b: np.where(a < b, 1.0, 0.0),
    "eq": lambda a, b: np.where(a == b, 1.0, 0.0),
    "pow": lambda a, b: np.where(a > 0, np.power(np.maximum(a, 1e-30), b), 0.0),
    "and": np.multiply, "or": lambda a, b: np.where((a != 0) | (b != 0), 1.0, 0.0),
}


def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


class Images:
    """Texture records -> float arrays (linear where the format is sRGB), loaded once."""

    def __init__(self, root, records, limit=1024, keep=40):
        import collections
        self.root, self.records, self.limit, self.keep = root, records, limit, keep
        self.cache = collections.OrderedDict()      # the most recently used images (float16), a few hundred MB at most

    def get(self, index):
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        from PIL import Image
        rec = self.records[index]
        a = None
        try:
            im = Image.open(os.path.join(self.root, rec["file"]))
            im.load()
            im = im.convert("RGBA")
            slices = max(1, int(rec.get("slices", 1)))
            # keep each slice at most `limit` wide (arrays are stored side by side)
            w = im.width // slices
            if max(w, im.height) > self.limit:
                k = self.limit / float(max(w, im.height))
                im = im.resize((max(1, int(w * k)) * slices, max(1, int(im.height * k))), Image.BILINEAR)
            a = np.asarray(im).astype(np.float32) / 255.0
            fmt = (rec.get("format") or "").upper()
            if rec.get("srgb") or fmt.endswith("SRGB"):
                a[..., :3] = srgb_to_linear(a[..., :3])
        except Exception:
            a = None
        if a is not None:
            a = a.astype(np.float16)
        self.cache[index] = a
        while len(self.cache) > self.keep:
            self.cache.popitem(last=False)
        return a


def sample(img, u, v, clamp=False):
    """Bilinear, repeating (or clamped) lookup; u, v arrays in 0..1 per repeat, v down (as stored)."""
    h, w = img.shape[:2]
    x = np.asarray(u, np.float64) * w - 0.5
    y = np.asarray(v, np.float64) * h - 0.5
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    x0, y0 = x0.astype(np.int64), y0.astype(np.int64)
    if clamp:
        xa, xb = np.clip(x0, 0, w - 1), np.clip(x0 + 1, 0, w - 1)
        ya, yb = np.clip(y0, 0, h - 1), np.clip(y0 + 1, 0, h - 1)
    else:
        xa, xb, ya, yb = x0 % w, (x0 + 1) % w, y0 % h, (y0 + 1) % h
    img = img if img.dtype == np.float32 else img
    top = img[ya, xa].astype(np.float32) * (1 - fx) + img[ya, xb] * fx
    bot = img[yb, xa] * (1 - fx) + img[yb, xb] * fx
    return top * (1 - fy) + bot * fy


def evaluate(graph, roots, attr, tex, n):
    """Values of `roots` (node refs) over n points. attr(usage, component) and tex(name, u, v) give arrays."""
    nodes = graph.nodes
    val = {}
    samples = {}
    for ref in graph.reachable([r for r in roots if r is not None]):
        node = nodes[ref]
        op = node[0]
        if op == "c":
            v = node[1]
        elif op == "attr":
            v = attr(node[1], node[2])
        elif op in ("param", "cb", "ext", "etex", "ld", "unk"):
            v = 0.0
        elif op == "face":
            v = 1.0
        elif op == "view":
            v = (0.0, 10.0, 0.0)[node[1]]
        elif op in ("xpt", "xdir"):
            v = val[node[2 + node[1]]] if 2 + node[1] < len(node) else 0.0
        elif op == "cross":
            k = node[1]
            a, b = [val[r] for r in node[2:5]], [val[r] for r in node[5:8]]
            i, j = (k + 1) % 3, (k + 2) % 3
            v = a[i] * b[j] - a[j] * b[i]
        elif op == "tex":
            key = (node[1], node[2], node[3])
            s = samples.get(key)
            if s is None:
                s = samples[key] = tex(node[1], val[node[2]], val[node[3]])
            v = 0.0 if s is None else s[..., node[5]]
        elif op == "sel":
            v = np.where(np.asarray(val[node[1]]) != 0, val[node[2]], val[node[3]])
        elif op == "mad":
            v = np.add(np.multiply(val[node[1]], val[node[2]]), val[node[3]])
        elif op == "dp":
            m = (len(node) - 1) // 2
            v = 0.0
            for a, b in zip(node[1:1 + m], node[1 + m:]):
                v = v + np.multiply(val[a], val[b])
        elif op in _UN:
            with np.errstate(all="ignore"):
                v = _UN[op](np.asarray(val[node[1]], np.float64))
        elif op in _BIN:
            with np.errstate(all="ignore"):
                v = _BIN[op](np.asarray(val[node[1]], np.float64), np.asarray(val[node[2]], np.float64))
        else:
            v = 0.0
        val[ref] = v
    out = []
    for r in roots:
        x = val.get(r, 0.0) if r is not None else 0.0
        x = np.nan_to_num(np.broadcast_to(np.asarray(x, np.float64), (n,)).astype(np.float64), nan=0.0, posinf=1.0, neginf=0.0)
        out.append(x)
    return out


def _affine_channel(graph, ref, depth=0):
    """'TexCoordN' / 'Pos' when a texture coordinate is (scale x) that vertex element (+ offset); None otherwise."""
    node = graph.nodes[ref]
    if node[0] == "attr":
        return node[1], 1.0
    if node[0] in ("xpt", "xdir") and depth < 4:
        r = node[2 + node[1]] if 2 + node[1] < len(node) else None
        return _affine_channel(graph, r, depth + 1) if r is not None else None
    if node[0] in ("mul", "add", "mad", "div", "frc", "neg", "sat") and depth < 8:
        scale = 1.0
        found = None
        for a in node[1:]:
            if not isinstance(a, int):
                continue
            c = graph.value(a)
            if c is not None:
                if node[0] == "mul":
                    scale *= abs(c)
                elif node[0] == "div" and c:
                    scale /= abs(c)
                continue
            r = _affine_channel(graph, a, depth + 1)
            if r is not None and found is None:
                found = r
        if found:
            return found[0], found[1] * scale
    return None


def plan(surface, records):
    """(domain, uv repeat scales {texture param: scale}, size hint) for baking the surface's colour."""
    g = surface.graph
    roots = [r for r in (surface.color or []) if r is not None]
    counts, sizes = {}, {}
    for ref in g.reachable(roots):
        node = g.nodes[ref]
        if node[0] != "tex":
            continue
        ch = _affine_channel(g, node[2])
        if ch is None:
            continue
        usage, scale = ch
        idx = surface.textures.get(node[1])
        width = 256
        if idx is not None and 0 <= idx < len(records):
            rec = records[idx]
            width = int(rec.get("width", 256)) // max(1, int(rec.get("slices", 1)))
        counts[usage] = counts.get(usage, 0) + 1
        sizes[usage] = max(sizes.get(usage, 0), width * max(min(scale, 8.0), 0.0625))
    if not counts:
        return None, 0
    tc = {k: v for k, v in counts.items() if k.startswith("TexCoord")}
    if tc:
        domain = max(tc, key=lambda k: (tc[k], -int(k[8:] or 0)))
        return domain, sizes.get(domain, 512)
    if "Pos" in counts:
        return "Pos", sizes.get("Pos", 512)
    return None, 0


WORLD_TILE = 8.0        # metres one baked repeat covers, for colours projected from world position


def bake(surface, records, images, size=None, limit=1024, extensions=None):
    """-> (rgba uint8 image HxWx4 (sRGB), domain) or (None, None). domain: 'TexCoord0' / 'TexCoord1' / 'Pos'
    (the mesh's own UVs are then x, z of its position / WORLD_TILE) / 'flat' (one colour)."""
    if surface is None or not surface.color:
        return None, None
    domain, hint = plan(surface, records)
    if domain is None:
        n = 1
        attr = lambda usage, c: 0.0 if not usage.startswith("Color") else 1.0
        cols = evaluate(surface.graph, list(surface.color), attr, lambda *a: None, n)
        rgb = linear_to_srgb(np.stack(cols, -1).reshape(1, 1, 3))
        img = np.concatenate([rgb, np.ones((1, 1, 1))], -1)
        return np.clip(np.repeat(np.repeat(img, 4, 0), 4, 1) * 255 + 0.5, 0, 255).astype(np.uint8), "flat"
    res = int(size or min(max(hint, 64), limit))
    res = 1 << int(round(math.log2(max(res, 16))))
    res = min(res, limit)
    ys, xs = np.mgrid[0:res, 0:res]
    u = ((xs + 0.5) / res).ravel()
    v = ((ys + 0.5) / res).ravel()
    n = u.size

    def attr(usage, c):
        if usage.startswith("TexCoord"):
            if domain == "Pos":
                return (u, v)[c] if c < 2 else 0.0
            return (u, v)[c] if c < 2 else 0.0
        if usage == "Pos":
            if domain == "Pos":
                return (u * WORLD_TILE, 0.0, v * WORLD_TILE, 1.0)[c] if c < 4 else 0.0
            return (0.0, 0.0, 0.0, 1.0)[c] if c < 4 else 0.0
        if usage == "Normal":
            return ((0.0, 1.0, 0.0, 0.0) if domain == "Pos" else (0.0, 0.0, 1.0, 0.0))[c] if c < 4 else 0.0
        if usage == "Tangent":
            return (1.0, 0.0, 0.0, 1.0)[c] if c < 4 else 0.0
        if usage == "BinormalSign":
            return 1.0
        if usage.startswith("Color"):
            return 1.0
        return 0.0

    ext = extensions or {}

    def tex(name, tu, tv):
        idx = surface.textures.get(name)
        if idx is None:
            return None
        img = images.get(idx)
        if img is None:
            return None
        tu = np.broadcast_to(np.asarray(tu, np.float64), (n,))
        tv = np.broadcast_to(np.asarray(tv, np.float64), (n,))
        return sample(img, tu, tv, clamp=ext.get(name) in ("EXTEND", "CLIP"))

    roots = list(surface.color)
    if surface.alpha is not None:
        roots.append(surface.alpha)
    vals = evaluate(surface.graph, roots, attr, tex, n)
    rgb = np.stack(vals[:3], -1)
    a = vals[3] if len(vals) > 3 else np.ones(n)
    rgb = linear_to_srgb(rgb).reshape(res, res, 3)
    a = np.clip(a, 0.0, 1.0).reshape(res, res, 1)
    img = np.concatenate([rgb, a], -1)
    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8), domain


def material_key(record, programs):
    """A stable name for a material's bake: its record and the programs it can use."""
    progs = [programs[i] for i in (record.get("candidates") or [record.get("program", -1)]) if 0 <= i < len(programs)]
    text = json.dumps([record, progs], sort_keys=True)
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


def bake_material(addon_dir, cache_root, scene, record, images, out_dir, limit=1024, label=""):
    """-> (tga path, domain) or (None, reason). Cached in out_dir by material_key."""
    from PIL import Image
    key = material_key(record, scene.get("programs") or [])
    label = "".join(c if c.isalnum() or c == "_" else "_" for c in (label or "mat").lower())[:40].strip("_") or "mat"
    tga = os.path.join(out_dir, "%s_bk%s.tga" % (label, key[:6]))
    side = tga + ".json"
    if os.path.isfile(tga) and os.path.isfile(side):
        try:
            with open(side) as f:
                d = json.load(f)
            if d.get("limit") == limit:
                return tga, d["domain"]
        except (OSError, ValueError, KeyError):
            pass
    T = translator(addon_dir)
    if T is None:
        return None, "the add-on's shader translator was not found"
    program, surf, problem = T.choose(cache_root, scene, record, _Everything())
    if surf is None:
        return None, problem or "no shader"
    if surf.kind != "gbuffer":
        return None, "forward shader"
    img, domain = bake(surf, scene.get("textures") or [], images, limit=limit, extensions=surf.extensions)
    if img is None:
        return None, "nothing to bake"
    os.makedirs(out_dir, exist_ok=True)
    alpha = bool((img[..., 3] < 250).any())
    Image.fromarray(img if alpha else img[..., :3], "RGBA" if alpha else "RGB").save(tga)
    with open(side, "w") as f:
        json.dump({"domain": domain, "limit": limit, "shader": record.get("shader")}, f)
    return tga, domain
