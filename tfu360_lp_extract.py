#!/usr/bin/env python3
"""tfu360_lp_extract.py - unpack Star Wars: The Force Unleashed (Xbox 360) level packs (*.lp)

    python tfu360_lp_extract.py <file.lp | folder> [output folder] [options]

    -l / --list         only list the files inside
    --no-gpu            skip the GPU blobs (section B: raw vertex/index/texture memory)
    -f / --filter TEXT  only extract names containing TEXT (repeatable), e.g. -f markerset -f .gto
    -j / --jobs N       decompression worker processes (default: CPU count)
    --raw               also save the decompressed APak as <name>.apak

Layout (worked out from trainingroom_stormtroopers_x360.lp):

  .lp   = XCompress container
          0x00  u32 BE 0x0FF512ED  (XCompress "LZXTDECODE"), u16 version 0x0100, u16 0
          0x08  header blob (not needed)
          then the compressed stream, cut into 128 KB physical blocks (0x20000-aligned; the
          first one starts right after the header). Every block is an independent LZX
          stream (window 2^17) in XMemCompress frames: u16 BE compressed size (or 0xFF,
          u16 uncompressed, u16 compressed) + data; 32 KB of output per frame, the last
          frame of a block is shorter. Frames fill each block exactly.
  APak  = the decompressed archive (big-endian), same layout as the TFU II .lp script:
          0x00 'APak', ver, files, ... more, names_size, table_off, then 3 data sections
          (offset, size, count) - section A: general files, B: GPU resources (textures...),
          C: streamed data. Names start at 0x50 + more; 64-byte records follow the names;
          the table (16 bytes per entry: record index, offset in section, 0, 0) lists the
          files that have data, section by section.

Files keep their original game paths (Scum/Levels/..., Scum/envArt/...). Level XML
(.markerset.xml, .region.xml, .world.xml, .prefab.xml, .actor.xml) is stored compiled
to a binary form on the 360; tfu360_xd.py reads it. Files refer to each other by a 32-bit
asset id (first field of each 64-byte record); _index.tsv maps those ids to paths.

Section B entries are the GPU half of a resource (index/vertex buffers, texture pixels in
the 360's tiled layout, no DDS header); they are saved as "<name>.gpu". The .gto files in
section A hold the model structure (names, materials, bounds, vertex layout) but their
vertex/index buffers live in GPU memory, so they do not load as meshes on their own.
Plain Python 3, no extra packages.
"""
import os
import sys
import struct
import argparse
from multiprocessing import Pool, cpu_count

XC_MAGIC = 0x0FF512ED
BLOCK = 0x20000
WINDOW_BITS = 17
FRAME = 0x8000

# ======================================================================== LZX (port of libmspack lzxd)
_EXTRA = []
_BASE = []
_j = 0
for _i in range(0, 52, 2):
    _EXTRA += [_j, _j]
    if _i != 0 and _j < 17:
        _j += 1
_j = 0
for _i in range(52):
    _BASE.append(_j)
    _j += 1 << _EXTRA[_i]

NUM_SLOTS = {15: 30, 16: 32, 17: 34, 18: 36, 19: 38, 20: 42, 21: 50}


class LZXError(Exception):
    pass


def _build_table(lens, nsyms):
    """16-bit direct lookup: entry = sym << 5 | codelen (0 = invalid)."""
    maxlen = 16
    count = [0] * 17
    for l in lens[:nsyms]:
        if l:
            if l > maxlen:
                raise LZXError("code too long")
            count[l] += 1
    code = 0
    nextcode = [0] * 17
    for b in range(1, 17):
        code = (code + count[b - 1]) << 1
        nextcode[b] = code
    tab = [0] * 65536
    any_code = False
    for s in range(nsyms):
        l = lens[s]
        if not l:
            continue
        any_code = True
        c = nextcode[l]
        nextcode[l] += 1
        if c >= (1 << l):
            raise LZXError("over-subscribed tree")
        shift = 16 - l
        start = c << shift
        v = (s << 5) | l
        tab[start:start + (1 << shift)] = [v] * (1 << shift)
    if not any_code:
        return None
    return tab


def lzx_decode(src, window_bits=WINDOW_BITS):
    """Decode one LZX stream (XMem frame headers already removed). Returns bytes.
    The output length is whatever the LZX block headers declare, so the last, partial
    frame of a block decodes to its real size."""
    n = len(src)
    pos = 0
    bb = 0          # bit buffer
    bl = 0          # bits in buffer
    out = bytearray()
    nslots = NUM_SLOTS[window_bits]
    main_n = 256 + nslots * 8
    main_lens = [0] * main_n
    len_lens = [0] * 249
    R0 = R1 = R2 = 1
    EXTRA, BASE = _EXTRA, _BASE

    def need(k):
        nonlocal bb, bl, pos
        while bl < k:
            if pos + 1 < n:
                bb = (bb << 16) | src[pos] | (src[pos + 1] << 8)
                pos += 2
            elif pos < n:
                bb = (bb << 16) | src[pos]
                pos += 1
            else:
                bb <<= 16       # read past end: zeros (like libmspack's padding)
            bl += 16

    def bits(k):
        nonlocal bb, bl
        if k == 0:
            return 0
        need(k)
        bl -= k
        v = (bb >> bl) & ((1 << k) - 1)
        bb &= (1 << bl) - 1
        return v

    def sym(tab):
        nonlocal bb, bl
        need(16)
        e = tab[(bb >> (bl - 16)) & 0xFFFF]
        if not e:
            raise LZXError("bad huffman code")
        bl -= e & 31
        bb &= (1 << bl) - 1
        return e >> 5

    def read_lens(lens, first, last):
        pl = [bits(4) for _ in range(20)]
        pt = _build_table(pl, 20)
        if pt is None:
            raise LZXError("empty pretree")
        x = first
        while x < last:
            z = sym(pt)
            if z == 17:
                y = min(bits(4) + 4, last - x)
                lens[x:x + y] = [0] * y
                x += y
            elif z == 18:
                y = min(bits(5) + 20, last - x)
                lens[x:x + y] = [0] * y
                x += y
            elif z == 19:
                y = min(bits(1) + 4, last - x)
                z = sym(pt)
                z = lens[x] - z
                if z < 0:
                    z += 17
                lens[x:x + y] = [z] * y
                x += y
            else:
                z = lens[x] - z
                if z < 0:
                    z += 17
                lens[x] = z
                x += 1

    # ---- stream header: intel E8 flag
    intel = bits(1)
    intel_size = 0
    if intel:
        intel_size = (bits(16) << 16) | bits(16)

    frame_end = FRAME
    block_type = 0
    block_rem = 0
    block_len = 0
    main_tab = len_tab = al_tab = None
    total_len = None
    while True:
        if pos >= n and bl < 16 and block_rem == 0:
            break
        # frame boundary: realign the input to 16 bits (libmspack does this after each frame)
        if len(out) >= frame_end:
            if bl > 0:
                need(16)
            r = bl & 15
            if r:
                bl -= r
                bb &= (1 << bl) - 1
            frame_end += FRAME
        if block_rem == 0:
            if block_type == 3 and (block_len & 1):
                pos += 1                       # padding byte after an odd uncompressed block
            if pos >= n and bl == 0:
                break
            if pos >= n and bl < 16 and not (bb & ((1 << bl) - 1)):
                break
            block_type = bits(3)
            block_len = (bits(16) << 8) | bits(8)
            block_rem = block_len
            if block_len == 0 and block_type == 0:
                break
            if block_type == 2:
                al = [bits(3) for _ in range(8)]
                al_tab = _build_table(al, 8)
            if block_type in (1, 2):
                read_lens(main_lens, 0, 256)
                read_lens(main_lens, 256, main_n)
                while len(main_lens) < main_n:
                    main_lens.append(0)
                main_tab = _build_table(main_lens, main_n)
                read_lens(len_lens, 0, 249)
                while len(len_lens) < 249:
                    len_lens.append(0)
                len_tab = _build_table(len_lens, 249)
            elif block_type == 3:
                need(16)
                if bl > 16:
                    pos -= 2
                bb = 0
                bl = 0
                R0, R1, R2 = struct.unpack_from("<3I", src, pos)
                pos += 12
            else:
                raise LZXError("bad block type %d" % block_type)

        # decode up to the end of this block or this frame
        this_run = min(block_rem, frame_end - len(out))
        if this_run <= 0:
            continue
        target = len(out) + this_run
        if block_type == 3:
            chunk = src[pos:pos + this_run]
            if len(chunk) < this_run:
                raise LZXError("truncated uncompressed block")
            out += chunk
            pos += this_run
            block_rem -= this_run
            continue
        aligned = block_type == 2
        mt, lt = main_tab, len_tab
        while len(out) < target:
            # --- main symbol (inlined)
            if bl < 16:
                need(16)
            e = mt[(bb >> (bl - 16)) & 0xFFFF]
            if not e:
                raise LZXError("bad main code")
            bl -= e & 31
            bb &= (1 << bl) - 1
            s = e >> 5
            if s < 256:
                out.append(s)
                continue
            s -= 256
            mlen = s & 7
            if mlen == 7:
                if lt is None:
                    raise LZXError("no length tree")
                mlen += sym(lt)
            mlen += 2
            mo = s >> 3
            if mo > 2:
                if not aligned:
                    if mo != 3:
                        ex = EXTRA[mo]
                        mo = BASE[mo] - 2 + (bits(ex) if ex else 0)
                    else:
                        mo = 1
                else:
                    ex = EXTRA[mo]
                    mo = BASE[mo] - 2
                    if ex > 3:
                        mo += bits(ex - 3) << 3
                        mo += sym(al_tab)
                    elif ex == 3:
                        mo += sym(al_tab)
                    elif ex > 0:
                        mo += bits(ex)
                    else:
                        mo = 1
                R2, R1, R0 = R1, R0, mo
            elif mo == 0:
                mo = R0
            elif mo == 1:
                mo, R1, R0 = R1, R0, R1
            else:
                mo, R2, R0 = R2, R0, R2
            L = len(out)
            if mo > L:
                raise LZXError("match before start")
            if mo >= mlen:
                st = L - mo
                out += out[st:st + mlen]
            else:
                pat = out[L - mo:]
                rep = (mlen + mo - 1) // mo
                out += (pat * rep)[:mlen]
        block_rem -= this_run
        if len(out) > target:              # a match may run past the frame/block end
            over = len(out) - target
            block_rem -= over
    if intel and intel_size:
        _e8_undo(out, intel_size)
    return bytes(out)


def _e8_undo(buf, fsize):
    """Reverse the Intel E8 call translation, per 32 KB frame (rarely used on 360 data)."""
    for fs in range(0, len(buf), FRAME):
        fe = min(fs + FRAME, len(buf))
        if fe - fs <= 10:
            continue
        i = fs
        end = fe - 10
        while i < end:
            if buf[i] != 0xE8:
                i += 1
                continue
            cur = i
            absv = struct.unpack_from("<i", buf, i + 1)[0]
            if -cur <= absv < fsize:
                rel = absv - cur if absv >= 0 else absv + fsize
                struct.pack_into("<i", buf, i + 1, rel)
            i += 5


# ======================================================================== .lp container
def _frames(d, start, end):
    p = start
    out = []
    while p + 2 <= end:
        if d[p] == 0xFF:
            if p + 5 > end:
                break
            c = (d[p + 3] << 8) | d[p + 4]
            h = 5
        else:
            c = (d[p] << 8) | d[p + 1]
            h = 2
        if c == 0 or p + h + c > end:
            break
        out.append(d[p + h:p + h + c])
        p += h + c
    return out, p


def _first_block_start(d):
    """The first block starts after a variable header; it is the offset whose frame
    chain ends exactly on the next 128 KB boundary (or the end of a small file)."""
    lim = min(len(d), BLOCK)
    for s in range(8, min(0x4000, lim), 1):
        fr, p = _frames(d, s, lim)
        if fr and p == lim and (len(fr) > 1 or lim == len(d)):
            try:
                out = lzx_decode(b"".join(fr))
            except (LZXError, IndexError, struct.error, ValueError):
                continue
            if out[:4] in (b"APak", b"kaPA", b"LWAD"):
                return s
    raise ValueError("could not find the compressed stream start")


def _decode_block(args):
    path, start, end = args
    with open(path, "rb") as f:
        f.seek(start)
        d = f.read(end - start)
    fr, p = _frames(d, 0, len(d))
    return lzx_decode(b"".join(fr))


def decompress_lp(path, jobs=None, log=print):
    with open(path, "rb") as f:
        d = f.read()
    if struct.unpack_from(">I", d, 0)[0] != XC_MAGIC:
        if d[:4] in (b"APak", b"kaPA"):
            return d
        raise ValueError("not an XCompress .lp (magic %08X)" % struct.unpack_from(">I", d, 0)[0])
    s0 = _first_block_start(d)
    ranges = [(path, s0, min(BLOCK, len(d)))]
    for b in range(BLOCK, len(d), BLOCK):
        ranges.append((path, b, min(b + BLOCK, len(d))))
    log("  %d compressed blocks" % len(ranges))
    jobs = jobs or cpu_count()
    if jobs > 1 and len(ranges) > 4:
        with Pool(jobs) as pool:
            parts = pool.map(_decode_block, ranges, chunksize=4)
    else:
        parts = [_decode_block(r) for r in ranges]
    return b"".join(parts)


# ======================================================================== APak
class Entry:
    __slots__ = ("name", "offset", "size", "section", "record", "hash")


def parse_apak(d):
    if d[:4] != b"APak":
        raise ValueError("not an APak archive")
    h = struct.unpack_from(">20I", d, 4)
    ver, files = h[0], h[1]
    more, names_size, table_off = h[5], h[6], h[7]
    sections = [(h[8], h[9], h[10]), (h[12], h[13], h[14]), (h[16], h[17], h[18])]
    name_base = 0x50 + more
    rec_base = name_base + names_size
    recs = []
    for i in range(files):
        r = struct.unpack_from(">16I", d, rec_base + i * 0x40)
        no = name_base + r[5]
        e = d.find(b"\0", no)
        recs.append((d[no:e].decode("latin-1"), r))
    entries = []
    t = table_off
    for si, (soff, ssize, scount) in enumerate(sections):
        if scount > files:            # third field set is not always a section
            break
        for k in range(scount):
            num, off, a, b = struct.unpack_from(">4I", d, t)
            t += 16
            if num >= files:
                continue
            e = Entry()
            e.name, r = recs[num]
            e.record = r
            e.size = r[10]
            e.offset = soff + off
            e.section = "ABC"[si]
            entries.append(e)
    for e in entries:
        e.hash = e.record[0]
    have = set(e.name for e in entries)
    missing = [(n, r[0]) for n, r in recs if n not in have]
    return ver, entries, missing


def main():
    ap = argparse.ArgumentParser(description="Extract Star Wars: The Force Unleashed Xbox 360 .lp level packs")
    ap.add_argument("input", help=".lp file or a folder of them")
    ap.add_argument("output", nargs="?", help="output folder (default: <lp name>_extracted next to it)")
    ap.add_argument("-l", "--list", action="store_true")
    ap.add_argument("-f", "--filter", action="append", default=[])
    ap.add_argument("-j", "--jobs", type=int, default=0)
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--no-gpu", action="store_true")
    a = ap.parse_args()

    if os.path.isdir(a.input):
        lps = sorted(os.path.join(r, f) for r, ds, fs in os.walk(a.input) for f in fs if f.lower().endswith(".lp"))
    else:
        lps = [a.input]
    for lp in lps:
        print(os.path.basename(lp))
        data = decompress_lp(lp, a.jobs or None)
        print("  APak: %d bytes" % len(data))
        ver, entries, missing = parse_apak(data)
        flt = [x.lower() for x in a.filter]
        sel = [e for e in entries if not flt or any(x in e.name.lower() for x in flt)]
        if a.list:
            for e in sel:
                print("  %s %10d  %s" % (e.section, e.size, e.name))
            print("  %d files (%d named without data)" % (len(sel), len(missing)))
            continue
        out = a.output or os.path.splitext(lp)[0] + "_extracted"
        if len(lps) > 1 and a.output:
            out = os.path.join(a.output, os.path.splitext(os.path.basename(lp))[0])
        if a.raw:
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, os.path.basename(lp) + ".apak"), "wb") as f:
                f.write(data)
        n = 0
        for e in sel:
            if e.section == "B" and a.no_gpu:
                continue
            size = e.size
            name = e.name
            if e.section == "B":
                # GPU blob: its size is not stored; take it up to the next entry in the section
                nxt = [x.offset for x in entries if x.section == "B" and x.offset > e.offset]
                end = min(nxt) if nxt else len(data)
                size = end - e.offset
                name = e.name + ".gpu"
            if e.offset + size > len(data):
                print("  ! out of range:", e.name)
                continue
            p = os.path.join(out, *name.replace("\\", "/").split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data[e.offset:e.offset + size])
            n += 1
        with open(os.path.join(out, "_filelist.txt"), "w", encoding="utf-8") as f:
            for e in entries:
                f.write("%s\t%d\t%d\t%s\n" % (e.section, e.offset, e.size, e.name))
            for m, h in missing:
                f.write("-\t-\t-\t%s\n" % m)
        with open(os.path.join(out, "_index.tsv"), "w", encoding="utf-8") as f:
            f.write("# asset_id\tsection\toffset\tsize\tpath\n")
            inA = set(x.name for x in entries if x.section == "A")
            for e in entries:
                if e.section == "A" or e.name not in inA:
                    f.write("%08X\t%s\t%d\t%d\t%s\n" % (e.hash, e.section, e.offset, e.size, e.name))
            for m, h in missing:
                f.write("%08X\t-\t0\t0\t%s\n" % (h, m))
        print("  %d files -> %s" % (n, out))


if __name__ == "__main__":
    main()
