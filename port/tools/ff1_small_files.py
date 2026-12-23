#!/usr/bin/env python3
r"""ff1_small_files.py <game_root> <out.pack> [--check <dump dir> <names.tsv>]

The Vita's small texture pack made straight from the game's files (resources.xpr, resources2.xpr), no playing needed.
Every image the game loads as a texture (.png and .jpg; a .jpg's "_name.png" alpha is a texture of its own), put
into a texture the way the game does (padded to the size rule below), shrunk with alpha-weighted area averaging (75 %, 50 %
when smooth, as the old runtime downscale chose; images under 128 a side or 8192 texels keep their size), then
compressed for the Vita's GPU: BC1 (DXT1) when every alpha is 0 or 255, BC3 (DXT5) otherwise; fonts stay RGBA8.
Key = XXH3-64 of the lower-case resource name; the entry keeps the game's texture size (checked at run time).
Colour variants: a fish definition (config\fish\*.xml) with hsvOffset="hue degrees, saturation, value" makes the game
recolour every image under its animPath when it loads them (one file -> several textures). Each image gets one entry
per offset of its folder (plus the plain one; identical results merged), all under the same key; each entry carries a
4x4 signature (mean B, G, R of the full-size texture's 16 cells) and the runtime takes the entry nearest to the game's
own texture (none when nothing is near: the game's texture at its own size).
Pack layout (version 2): header 'F1SM', 2, count, chunk; count x 40-byte entries (sorted by key, equal keys adjacent);
count x 48-byte signatures in the same order; then the chunk tables and LZ4 chunks. Made from the player's own files: ux0 only, never a repo or the VPK.
--check: compares, for every dumped texture whose name the PC trace gave (names.tsv: content-hash<TAB>name), the
texture this script builds against the game's own (the dump's small image at the dump's size) and prints the error.
"""
import io, os, struct, subprocess, sys
import numpy as np
from PIL import Image
import lz4.block, xxhash

DXTENC = os.environ.get("FF1_DXTENC") or "dxtenc"  # build.sh sets FF1_DXTENC to its own build of dxtenc/dxtenc.c
CHUNK = 256 << 10

def read_xpr(path):
    d = open(path, "rb").read()
    n = struct.unpack_from(">I", d, 12)[0]
    out = {}
    for i in range(n):
        typ, off, size, noff = struct.unpack_from(">4sIII", d, 16 + 16 * i)
        name = d[12 + noff:d.index(b"\0", 12 + noff)].decode("latin1")
        out[name.lower()] = d[12 + off:12 + off + size]
    return out

def pad_size(n):
    p = 1
    while p < n: p *= 2
    return p

def companion(name):
    d, b = name.rsplit("\\", 1)
    return d + "\\_" + b.rsplit(".", 1)[0] + ".png"

def load(files, name):
    """The image as the game's texture holds it: (H, W, 4) uint8 in the texture's byte order B, G, R, A (checked
    against the PC dumps), padded to powers of two with zeros. A .jpg is opaque (its "_<name>.png" alpha is a texture
    of its own, bound as the sprite draw's second texture)."""
    img = Image.open(io.BytesIO(files[name]))
    rgba = np.array(img.convert("RGBA"))
    h, w = rgba.shape[:2]
    out = np.zeros((pad_size(h), pad_size(w), 4), np.uint8)
    out[:h, :w] = rgba[:, :, [2, 1, 0, 3]]
    return out

def hsv_offsets(files):
    """{lower-case folder prefix with backslashes: set of (dh, ds, dv)} from every fish definition's hsvOffset."""
    import re
    out = {}
    for n, d in files.items():
        if not n.endswith(".xml"): continue
        t = d.decode("latin1")
        m = re.search(r'hsvOffset\s*=\s*"([^"]*)"', t); a = re.search(r'animPath\s*=\s*"([^"]*)"', t)
        if not m or not a: continue
        o = tuple(float(v) for v in m.group(1).split(","))
        out.setdefault(a.group(1).lower().replace("/", "\\"), set()).add(o)
    return out

def variants_of(name, offs):
    v = [(0.0, 0.0, 0.0)]
    for pre, os_ in offs.items():
        if name.startswith(pre):
            v += sorted(o for o in os_ if o != (0.0, 0.0, 0.0))
    return v

def hsv_shift(bgra, dh, ds, dv):
    """The fish recolour: hue + dh degrees, saturation + ds, value + dv (0..1, clamped), alpha kept. Standard HSV;
    measured against the game's own textures: mean colour error 1.5 levels after the downscale, as for plain ones."""
    if (dh, ds, dv) == (0.0, 0.0, 0.0): return bgra
    f = bgra[:, :, :3].astype(np.float64) / 255.0
    B, G, R = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    mx = f.max(2); mn = f.min(2); d = mx - mn
    h = np.zeros_like(mx); m = d > 0
    rm = m & (mx == R); gm = m & (mx == G) & ~rm; bm = m & ~rm & ~gm
    h[rm] = ((G - B)[rm] / d[rm]) % 6; h[gm] = (B - R)[gm] / d[gm] + 2; h[bm] = (R - G)[bm] / d[bm] + 4
    h = (h * 60.0 + dh) % 360
    s_ = np.clip(np.where(mx > 0, d / np.maximum(mx, 1e-12), 0) + ds, 0, 1); v = np.clip(mx + dv, 0, 1)
    c = v * s_; x = c * (1 - np.abs((h / 60) % 2 - 1)); mm = v - c; z = 0 * c
    k = (h // 60).astype(int) % 6
    r = np.choose(k, [c, x, z, z, x, c]); g = np.choose(k, [x, c, c, x, z, z]); b = np.choose(k, [z, z, x, c, c, x])
    out = bgra.copy()
    for i, ch in enumerate((b, g, r)):
        out[:, :, i] = np.clip(np.rint((ch + mm) * 255), 0, 255)
    return out

def signature(tex):
    """48 bytes: mean B, G, R of each cell of a 4x4 grid over the whole (padded) texture, row by row. The runtime
    computes the same from the game's texture (SmallSignature in textures.cpp)."""
    h, w = tex.shape[:2]
    out = bytearray()
    for cy in range(4):
        for cx in range(4):
            cell = tex[cy * h // 4:(cy + 1) * h // 4, cx * w // 4:(cx + 1) * w // 4, :3].reshape(-1, 3)
            out += bytes(int(v) for v in (cell.astype(np.uint64).sum(0) // max(1, len(cell))))
    return bytes(out)

def detail(p):
    """TexelDetail (textures.cpp): mean over 2x2 groups, all-zero groups left out, of the largest channel's
    difference from the group mean."""
    h, w = p.shape[:2]
    q = p[: h // 2 * 2, : w // 2 * 2].astype(np.int32)
    g = q.reshape(h // 2, 2, w // 2, 2, 4).transpose(0, 2, 1, 3, 4).reshape(h // 2, w // 2, 4, 4)
    nz = g.reshape(h // 2, w // 2, -1).any(axis=2)
    if not nz.any(): return 0.0
    mean = g.mean(axis=2, keepdims=True)
    worst = np.abs(g - mean).max(axis=(2, 3))
    return float(worst[nz].mean())

def shrink(p, dw, dh):
    """Area average to dw x dh; colour weighted by alpha (no dark fringes from transparent black)."""
    f = p.astype(np.float64)
    a = f[:, :, 3:4]
    def box(x):
        im = [Image.fromarray(x[:, :, c].astype(np.float32), "F").resize((dw, dh), Image.BOX) for c in range(x.shape[2])]
        return np.stack([np.array(i, np.float64) for i in im], axis=2)
    ca = box(f[:, :, :3] * a / 255.0)
    aa = box(a)
    cp = box(f[:, :, :3])
    col = np.where(aa > 0.5, ca * 255.0 / np.maximum(aa, 1e-9), cp)
    out = np.concatenate([col, aa], axis=2)
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)

def plan(name, tex):
    th, tw = tex.shape[:2]
    font = "font" in name
    if (tw < 128 and th < 128) or tw * th < 8192:
        f = 1.0
    else:
        f = 0.5 if (not font and detail(tex) < 2.5) else 0.75
    if font:
        return f, max(1, int(tw * f + 0.5)), max(1, int(th * f + 0.5)), 0
    dw = max(4, (int(tw * f + 0.5) + 3) // 4 * 4)
    dh = max(4, (int(th * f + 0.5) + 3) // 4 * 4)
    return f, dw, dh, None

def encode(small, kind):
    """small is in the game texture's byte order (B, G, R, A). Stored as R, G, B, A: the Vita draws the pack's
    BC1 / BC3 textures without the channel swap the game's own R8G8B8A8 textures get (first Vita test 2026-12-23:
    the whole screen orange, blue water shown red)."""
    small = np.ascontiguousarray(small[:, :, [2, 1, 0, 3]])
    if kind == 0:
        return small.tobytes()
    h, w = small.shape[:2]
    r = subprocess.run([DXTENC, str(w), str(h), "5" if kind == 3 else "1"], input=small.tobytes(),
                       stdout=subprocess.PIPE, check=True)
    return r.stdout

def images(files):
    """Every image the pack replaces. Left out (the game's own texture, full size): fonts (the game's font textures
    hold other colour data than the files) and resources\\menus\\ (the checks found the game's button textures
    brighter or sharper than the files; small, and seen outside play)."""
    for name in sorted(files):
        if not (name.endswith(".png") or name.endswith(".jpg")): continue
        if "font" in name or name.startswith("resources\\menus\\"): continue
        yield name

def main():
    root, out = sys.argv[1], sys.argv[2]
    files = {}
    for p in ("resources.xpr", "resources2.xpr"):
        files.update(read_xpr(os.path.join(root, "resources", p)))
    if len(sys.argv) > 3 and sys.argv[3] == "--check":
        return check(files, sys.argv[4], sys.argv[5])
    entries, blobs = [], []
    stats = {0: [0, 0], 1: [0, 0], 3: [0, 0]}
    guest_total = 0
    offs = hsv_offsets(files)
    nvar = 0
    for name in images(files):
        try:
            base = load(files, name)
        except Exception as e:
            print("skip", name, e); continue
        th, tw = base.shape[:2]
        if tw > 65535 or th > 65535: continue
        key = xxhash.xxh3_64_intdigest(name.encode("latin1"))
        seen = set()
        for o in variants_of(name, offs):
            tex = hsv_shift(base, *o)
            sig = signature(tex)
            f, dw, dh, kind = plan(name, tex)
            small = shrink(tex, dw, dh) if (dw, dh) != (tw, th) else tex
            if kind is None:
                a = small[:, :, 3]
                kind = 1 if np.all((a == 0) | (a == 255)) else 3
            if kind == 0 and f == 1.0:
                break  # a small font: nothing to gain
            raw = encode(small, kind)
            if raw in seen: continue  # e.g. a hue turn of a grey image
            seen.add(raw)
            if o != (0.0, 0.0, 0.0): nvar += 1
            entries.append((key, len(entries), raw, tw, th, dw, dh, sig))
            stats[kind][0] += 1; stats[kind][1] += len(raw); guest_total += tw * th * 4
    entries.sort(key=lambda e: (e[0], e[1]))
    header = 16 + (40 + 48) * len(entries)
    off, idx, data = header, [], []
    for key, _, raw, tw, th, dw, dh, sig in entries:
        sizes, parts = [], []
        for i in range(0, len(raw), CHUNK):
            c = raw[i:i + CHUNK]
            z = lz4.block.compress(c, store_size=False)
            if len(z) >= len(c): z = c
            sizes.append(len(z)); parts.append(z)
        blob = struct.pack("<%dI" % len(sizes), *sizes) + b"".join(parts)
        idx.append(struct.pack("<QQQII4H", key, off, xxhash.xxh3_64_intdigest(raw), len(raw), len(sizes), tw, th, dw, dh))
        data.append(blob); off += len(blob)
    with open(out, "wb") as fo:
        fo.write(struct.pack("<4I", 0x4D533146, 2, len(entries), CHUNK))
        for e in idx: fo.write(e)
        for e in entries: fo.write(e[7])
        for b in data: fo.write(b)
    gpu = sum(v[1] for v in stats.values())
    print("%d colour variants" % nvar)
    print("%d textures: RGBA8 %d, BC1 %d, BC3 %d; %.1f MB on the GPU in place of %.1f MB; file %.1f MB" % (
        len(entries), stats[0][0], stats[1][0], stats[3][0], gpu / 2**20, guest_total / 2**20, os.path.getsize(out) / 2**20))

def check(files, dump_dir, names_tsv):
    """Each dump = the runtime's 75/50 % image of the game's own texture: build ours at the dump's size, compare."""
    global OFFS
    OFFS = hsv_offsets(files)
    names = dict(l.rstrip("\n").split("\t") for l in open(names_tsv) if "\t" in l)
    n = bad = 0
    for fn in sorted(os.listdir(dump_dir)):
        if not fn.endswith(".f1sd"): continue
        h = fn.split("_")[0].upper().rjust(16, "0")
        if h not in names: continue
        d = open(os.path.join(dump_dir, fn), "rb").read()
        _, g, s, _ = struct.unpack_from("<4I", d, 0)
        gw, gh, sw, sh = g & 0xFFFF, g >> 16, s & 0xFFFF, s >> 16
        theirs = np.frombuffer(d[24:], np.uint8).reshape(sh, sw, 4).astype(np.int32)
        name = names[h]
        try:
            tex = load(files, name)
        except Exception as e:
            print("cannot load", name, e); bad += 1; continue
        n += 1
        if tex.shape[:2] != (gh, gw):
            print("SIZE %s: ours %dx%d, game %dx%d" % (name, tex.shape[1], tex.shape[0], gw, gh)); bad += 1; continue
        m = theirs[:, :, 3] > 32
        best = None
        for o in variants_of(name, OFFS):
            cand = shrink(hsv_shift(tex, *o), sw, sh).astype(np.int32)
            ev = float(np.abs(cand - theirs)[m][:, :3].mean()) if m.any() else float(np.abs(cand - theirs).mean())
            if best is None or ev < best[0]: best = (ev, o, cand)
        ours = best[2]
        if best[1] != (0.0, 0.0, 0.0): name = name + " hsv%s" % (best[1],)
        err = np.abs(ours - theirs)
        e_all = float(err.mean())
        # what shows: colour error weighted by the game's alpha (see-through texels count for nothing)
        wa = theirs[:, :, 3:4].astype(np.float64)
        e_vis = float((err[:, :, :3] * wa).sum() / max(1.0, 3 * wa.sum()))
        swap = float(np.abs(ours[:, :, [2, 1, 0, 3]] - theirs).mean())
        flag = "" if e_vis < 6 else "  <-- CHECK"
        if flag: bad += 1
        print("%-60s %4dx%-4d mean err %.2f (alpha-weighted colour %.2f; R/B swapped %.2f)%s" % (name, gw, gh, e_all, e_vis, swap, flag))
    print("checked %d, %d to look at" % (n, bad))

if __name__ == "__main__":
    main()
