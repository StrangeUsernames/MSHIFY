#!/usr/bin/env python3
"""MSHIFY: run the LSWTSS Level Exporter's prepare_level.py with support for LOOSE game files.

Some Skywalker Saga installs keep the levels (LEVELS\\...\\*.SCENE_BAKED and friends) as loose files in the game
folder instead of only inside GAME*.DAT. The exporter only lists / extracts what is in the archives, so it finds
no levels there. This wrapper (run with your own Python, Pillow needed) adds the loose files to the exporter's
catalog and copies them into its cache before ArchiveReader is asked for the rest.

  python lswtss_prepare.py --internal "<exporter>\\_internal" <prepare_level.py arguments>
"""
import json
import os
import shutil
import subprocess as _real_subprocess
import sys
import types

SKIP_TOP = {"_redist", "_update", "nodvd", "autotest", "__pycache__"}
SKIP_EXT = (".exe", ".dll", ".dat", ".bat", ".ini", ".txt", ".xml")


def _arg(argv, name, default=None):
    for i, a in enumerate(argv):
        if a == name and i + 1 < len(argv):
            return argv[i + 1]
    return default


def loose_index(game, cache):
    """{lower posix path: posix path as on disk} of the loose files under the game folder (cached)."""
    stamp = os.path.join(cache, "_mshify_loose_index.json")
    try:
        with open(stamp, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("game") == os.path.normcase(os.path.abspath(game)) and \
                abs(d.get("mtime", 0) - os.path.getmtime(game)) < 2:
            return d["files"]
    except Exception:
        pass
    files = {}
    for top in os.listdir(game):
        full = os.path.join(game, top)
        if not os.path.isdir(full) or top.lower() in SKIP_TOP:
            continue
        for r, ds, fs in os.walk(full):
            for f in fs:
                if f.lower().endswith(SKIP_EXT):
                    continue
                rel = os.path.relpath(os.path.join(r, f), game).replace("\\", "/")
                files[rel.lower()] = rel
    try:
        os.makedirs(cache, exist_ok=True)
        with open(stamp, "w", encoding="utf-8") as fh:
            json.dump({"game": os.path.normcase(os.path.abspath(game)), "mtime": os.path.getmtime(game),
                       "files": files}, fh)
    except Exception:
        pass
    return files


def main():
    argv = sys.argv[1:]
    internal = _arg(argv, "--internal")
    if not internal:
        sys.exit("give --internal <exporter>\\_internal")
    i = argv.index("--internal")
    argv = argv[:i] + argv[i + 2:]
    game = _arg(argv, "--game")
    reader = _arg(argv, "--archive-reader")
    out = _arg(argv, "--output")
    cache = _arg(argv, "--cache-dir") or os.path.join(out, "game_cache")
    listing = "--list-levels" in argv or "--list-planets" in argv
    loose = loose_index(game, cache)
    nlevels = sum(1 for k in loose if k.startswith("levels/") and k.endswith(".scene_baked"))
    log = sys.stderr
    print("MSHIFY: %d loose game files (%d level scenes) in %s" % (len(loose), nlevels, game), file=log)

    made_empty = []

    def run(cmd, *a, **k):
        cmd = [str(c) for c in cmd]
        if len(cmd) >= 4 and cmd[3] == "__LSWTSS_INDEX_ONLY__":
            try:
                return _real_subprocess.run(cmd, *a, **k)
            except Exception as e:                      # no readable archives: carry on with the loose files
                print("MSHIFY: ArchiveReader could not index GAME*.DAT (%s) - using the loose files only" % e,
                      file=log)
                idx = os.path.join(cmd[2], "archive_index.json")
                if not os.path.exists(idx):
                    with open(idx, "w", encoding="utf-8") as fh:
                        json.dump([], fh)
                    made_empty.append(idx)          # removed afterwards, so a later run tries the archives again
                return _real_subprocess.CompletedProcess(cmd, 0)
        if len(cmd) >= 5 and cmd[4] == "extract" and cmd[3].startswith("@"):
            listpath = cmd[3][1:]
            with open(listpath, encoding="utf-8") as fh:
                paths = json.load(fh)
            root = os.path.join(cmd[2], "files")
            rest, copied = [], 0
            for p in paths:
                src = loose.get(p.replace("\\", "/").strip("/").lower())
                if src and os.path.isfile(os.path.join(game, src)):
                    dst = os.path.join(root, p)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copyfile(os.path.join(game, src), dst)
                    copied += 1
                else:
                    rest.append(p)
            if copied:
                print("MSHIFY: %d loose files copied, %d from the archives" % (copied, len(rest)), file=log)
            if not rest:
                return _real_subprocess.CompletedProcess(cmd, 0)
            with open(listpath, "w", encoding="utf-8") as fh:
                json.dump(rest, fh)
            try:
                return _real_subprocess.run(cmd, *a, **k)
            except Exception as e:
                print("MSHIFY: ArchiveReader could not extract %d files (%s) - continuing without them" % (
                    len(rest), e), file=log)
                return _real_subprocess.CompletedProcess(cmd, 0)
        return _real_subprocess.run(cmd, *a, **k)

    shim = types.ModuleType("subprocess")
    shim.__dict__.update({k: getattr(_real_subprocess, k) for k in dir(_real_subprocess) if not k.startswith("__")})
    shim.run = run

    sys.path.insert(0, internal)
    sys.argv = [os.path.join(internal, "prepare_level.py")] + argv
    import prepare_level as P
    P.subprocess = shim
    orig_load = P.load_index

    def load_index(path):
        rows, catalog = orig_load(path)
        added = 0
        for k, v in loose.items():
            if k not in catalog:
                catalog[k] = v
                rows.append({"path": v, "mshify_loose": True})
                added += 1
        if added:
            print("MSHIFY: %d loose files added to the catalog (%d were already in GAME*.DAT)" % (
                added, len(loose) - added), file=log)
        return rows, catalog
    P.load_index = load_index
    try:
        P.main()
    finally:
        for f in made_empty:
            try:
                os.remove(f)
            except OSError:
                pass


if __name__ == "__main__":
    main()
