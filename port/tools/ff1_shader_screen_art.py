#!/usr/bin/env python3
r"""ff1_shader_screen_art.py <game_root> <original resources dir> <out .bin> [--preview DIR]

The first-launch shader screen's pictures (ff1-vita 2026-12-23, the user: "make the screen ... mimic the style of
screen ... like the bj3 version"). Bejeweled 3's screen shows its title screen with the gem dark, filling with its own
light as the shaders are compiled; this is Feeding Frenzy's: the game's splash (splash\hd_gameSplash.jpg) dimmed,
the logo left bright, Andy the angelfish dark and filling with his colour from the bottom, two lines of text in the
game's own fonts (HUD textFont, menus infoText14) at the bottom over a soft dark band.
Made on the PC from the player's own files (as vita_shaders.pack, which the screen waits for); ux0 only:
ux0:data/feedingfrenzy/cache/shader_screen.bin, read by app/src/feedingfrenzy_shader_screen.cpp. Never a repo or VPK.

File (little endian): 'FFSS', u32 version 1, then blocks of u32 raw size, u32 zlib size, zlib data:
  1 the background, 960 x 544 RGBA (the game's frame is 960 x 540 at y 2: two black rows above and below)
  2 the lit fish: u16 x, y, w, h then w x h RGBA (straight alpha) -- in the block's raw data
  3, 4 the fonts: u16 height, ascent, atlas w, atlas h, 256 x (u16 x, u16 y, u8 b, i8 a, i8 c, u8 present), then the
       atlas as alpha (w x h).
"""
import io, os, re, struct, sys, zlib
from collections import deque
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ff1_vita_ui as U  # noqa: E402  (read_xpr / files_of)

W, H, TOP = 960, 544, 2
K = 0.75  # 1280 -> 960
FISH_BOX = (840, 370, 1010, 530)  # the angelfish in hd_gameSplash.jpg (1280 x 720)
LOGO_C, LOGO_R = (650, 190), (300, 165)  # an ellipse round the logo, kept bright
SCENE, FISH_DARK = 0.5, (0.16, 0.2, 0.34)


def fish_mask(im, box):
    """Not-water pieces of the box (water: blue over red and green), the big ones, closed and without holes."""
    c = np.asarray(im.crop(box)).astype(np.float32) / 255
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mask = ~((b > r + 0.08) & (b > g - 0.02))
    h, w = mask.shape
    seen = np.zeros_like(mask)
    m = np.zeros_like(mask)
    for sy in range(h):
        for sx in range(w):
            if not mask[sy, sx] or seen[sy, sx]:
                continue
            q, pts = deque([(sy, sx)]), []
            seen[sy, sx] = True
            while q:
                y, x = q.popleft()
                pts.append((y, x))
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            if len(pts) > 150:
                for y, x in pts:
                    m[y, x] = True

    def grow(a, k):
        o = a.copy()
        for dy in range(-k, k + 1):
            for dx in range(-k, k + 1):
                if dy * dy + dx * dx <= k * k:
                    o |= np.roll(np.roll(a, dy, 0), dx, 1)
        return o

    m = grow(m, 4)
    m = ~grow(~m, 4)
    out = np.zeros_like(mask)  # water reachable from the edge
    q = deque([(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for x in range(w) for y in (0, h - 1)])
    for y, x in list(q):
        out[y, x] = not m[y, x]
    q = deque(p for p in q if out[p])
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and not out[ny, nx] and not m[ny, nx]:
                out[ny, nx] = True
                q.append((ny, nx))
    return ~out


def font(get, base):
    xml = get(base + ".xml").decode("utf-8", "replace")
    head = re.search(r"<font[^>]*>", xml).group()
    attr = dict(re.findall(r'(\w+)="([^"]*)"', head))
    height, ascent, gap = int(attr["height"]), int(attr["ascent"]), int(attr.get("gap", 2))
    atlas = Image.open(io.BytesIO(get(base + ".png"))).convert("RGBA")
    alpha = np.asarray(atlas)[..., 3].copy()
    table = [(0, 0, 0, 0, 0, 0)] * 256
    for row, part in enumerate(re.split(r"<!--\s*row \d+\s*-->", xml)[1:]):
        x = 0
        for ch, a, b, c in re.findall(r'char="(\d+)" a="(-?\d+)" b="(\d+)" c="(-?\d+)"', part):
            ch, a, b, c = int(ch), int(a), int(b), int(c)
            if ch < 256:
                table[ch] = (x, row * (height + gap) + gap, b, a, c, 1)  # each row band starts with the gap
            x += b + gap
    return height, ascent, alpha, table


def font_block(f):
    height, ascent, alpha, table = f
    out = struct.pack("<4H", height, ascent, alpha.shape[1], alpha.shape[0])
    out += b"".join(struct.pack("<HHBbbB", *t) for t in table)
    return out + alpha.astype(np.uint8).tobytes()


def draw_text(frame, f, text, cx, y, colour=(255, 255, 255)):
    """As the Vita draws it: glyph alpha, a one-pixel shadow first."""
    height, ascent, alpha, table = f
    width = sum(table[ord(c)][3] + table[ord(c)][2] + table[ord(c)][4] for c in text if ord(c) < 256)
    for (ox, oy, col, k) in ((1, 1, (0, 0, 0), 0.7), (0, 0, colour, 1.0)):
        x = cx - width // 2 + ox
        for ch in text:
            gx, gy, b, a, c, ok = table[ord(ch)] if ord(ch) < 256 else (0,) * 6
            x += a
            if ok and b:
                g = alpha[gy:gy + height, gx:gx + b].astype(np.float32) / 255 * k
                region = frame[y + oy:y + oy + height, x:x + b, :3]
                g = g[:region.shape[0], :region.shape[1], None]
                region[:] = region * (1 - g) + np.array(col, np.float32) * g
            x += b + c


def make(game_root, res):
    f1, f2 = U.files_of(os.path.join(res, "resources.xpr")), U.files_of(os.path.join(res, "resources2.xpr"))
    get = lambda n: f1.get(n.lower(), f2.get(n.lower()))
    splash = Image.open(os.path.join(game_root, "splash", "hd_gameSplash.jpg")).convert("RGB")
    scene = np.asarray(splash.resize((W, H - 2 * TOP), Image.LANCZOS)).astype(np.float32)
    yy, xx = np.mgrid[0:H - 2 * TOP, 0:W].astype(np.float32)
    e = ((xx - LOGO_C[0] * K) / (LOGO_R[0] * K)) ** 2 + ((yy - LOGO_C[1] * K) / (LOGO_R[1] * K)) ** 2
    light = SCENE + (1 - SCENE) * np.clip(1.6 - e, 0, 1)
    band = np.clip((yy - 410) / 40, 0, 1) * 0.55  # the text's dark band
    bg = scene * (light * (1 - band))[..., None]
    # the fish: its own picture at 960 and its mask
    m = fish_mask(splash, FISH_BOX)
    mask = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    fw, fh = round((FISH_BOX[2] - FISH_BOX[0]) * K), round((FISH_BOX[3] - FISH_BOX[1]) * K)
    fx, fy = round(FISH_BOX[0] * K), round(FISH_BOX[1] * K) + TOP
    fish = splash.crop(FISH_BOX).convert("RGBA")
    fish.putalpha(mask)
    fish = fish.resize((fw, fh), Image.LANCZOS)
    fa = np.asarray(fish).astype(np.float32)
    a = fa[..., 3:4] / 255
    lum = (fa[..., 0] * 2 + fa[..., 1] * 5 + fa[..., 2]) / 8
    dark = np.stack([lum * FISH_DARK[0], lum * FISH_DARK[1], lum * FISH_DARK[2]], -1)
    reg = bg[fy - TOP:fy - TOP + fh, fx:fx + fw]
    reg[:] = reg * (1 - a) + dark * a
    frame = np.zeros((H, W, 4), np.float32)
    frame[..., 3] = 255
    frame[TOP:H - TOP, :, :3] = bg
    fonts = [font(get, "resources\\hud\\textfont_figs"), font(get, "resources\\menus\\infotext14_figs")]
    return frame, (fx, fy, fish), fonts


def write(path, frame, fishpart, fonts):
    fx, fy, fish = fishpart
    blocks = [frame.clip(0, 255).astype(np.uint8).tobytes(),
              struct.pack("<4H", fx, fy, fish.width, fish.height) + fish.tobytes()]
    blocks += [font_block(f) for f in fonts]
    out = b"FFSS" + struct.pack("<I", 1)
    for b in blocks:
        z = zlib.compress(b, 9)
        out += struct.pack("<II", len(b), len(z)) + z
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path + ".tmp", "wb").write(out)
    os.replace(path + ".tmp", path)
    return len(out)


def preview(frame, fishpart, fonts, part, line, small):
    """The screen at progress `part` (0..1), drawn as the Vita does (feedingfrenzy_shader_screen.cpp)."""
    fx, fy, fish = fishpart
    f = frame.copy()
    fa = np.asarray(fish).astype(np.float32)
    cut = fish.height - int(fish.height * part + 0.5)
    for y in range(fish.height):
        k = np.clip((y - cut + 3) / 6, 0, 1)  # a soft edge, 6 rows
        if k <= 0:
            continue
        a = fa[y, :, 3:4] / 255 * k
        row = f[fy + y, fx:fx + fish.width, :3]
        row[:] = row * (1 - a) + fa[y, :, :3] * a
    draw_text(f, fonts[0], line, W // 2, 446)
    draw_text(f, fonts[1], small, W // 2, 482, (225, 235, 245))
    return Image.fromarray(f.clip(0, 255).astype(np.uint8))


def main():
    game_root, res, out = sys.argv[1:4]
    frame, fishpart, fonts = make(game_root, res)
    n = write(out, frame, fishpart, fonts)
    print(f"{out}: {n} bytes")
    if len(sys.argv) > 5 and sys.argv[4] == "--preview":
        d = sys.argv[5]
        os.makedirs(d, exist_ok=True)
        preview(frame, fishpart, fonts, 0.45, "Preparing shaders  11 of 25", "This only happens the first time").save(os.path.join(d, "shader_screen.png"))
        preview(frame, fishpart, fonts, 0, "The shader compiler is missing", "Install it with ShaRKBR33D, then start the game again").save(os.path.join(d, "shader_screen_missing.png"))


if __name__ == "__main__":
    main()
