#!/usr/bin/env python3
"""LiveArea art for the Feeding Frenzy Vita build, composed from the game's own art (no image generator, no drawing
by hand), in the layout of the Bejeweled 3 port's tools/vita_livearea_art.py.

Sources (the player's own copy of the game):
  splash/hd_gameSplash.jpg            the Feeding Frenzy logo and Andy the angelfish, cut out of the water
  resources/resources.xpr             resources\\menus\\mainBg.png (the title screen's sea, no logos) and the menus'
                                      font resources\\menus\\menuFont_figs (with resources2.xpr's .xml table)
Text: the game's own menu font, its own colours (the buttons of the main menu).

Outputs (sce_sys layout):
  icon0.png                          128x128  the bubble: Andy over the sea
  pic0.png                           960x544  the boot / info picture
  livearea/contents/bg0.png           840x500  LiveArea background
  livearea/contents/startup.png      280x158  the gate: the exact part of bg0.png under it (no seam)
  livearea/contents/template.xml

Gate position (style a1): 280x158 at (280, 139) of the 840x500 background (Vita3K's live_area_widget.cpp).
LiveArea art and the trophy pack may ship in the VPK (the user, 2026-12-16 / 2026-12-21); never in a repo.

usage: ff1_livearea_art.py GAME_ROOT RESOURCES_DIR OUT_SCE_SYS --credit "Ported by NAME"
  (RESOURCES_DIR: the folder with the game's original resources.xpr and resources2.xpr)
"""
import argparse, io, os, re, sys
from collections import deque

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ff1_vita_ui as U  # noqa: E402  (files_of)

GATE = (280, 139, 280, 158)
LOGO_BOX = (370, 40, 940, 330)    # the logo in hd_gameSplash.jpg (1280 x 720), with water round it
FISH_BOX = (840, 370, 1010, 530)  # Andy the angelfish in the same picture


def cut(im, box, hue=(170, 250), sat=0.22, close=3):
    """The largest not-water piece of the box (water: cyan to blue and saturated), closed, its holes filled, with a
    soft edge. The logo's slab is purple and its letters dark: neither is taken for water once the holes are filled."""
    c = np.asarray(im.crop(box).convert('HSV')).astype(np.float32)
    h, s = c[..., 0] * 360 / 255, c[..., 1] / 255
    m = ~((h >= hue[0]) & (h <= hue[1]) & (s > sat))
    H, W = m.shape
    lab = np.zeros((H, W), np.int32)
    best, bestn, cur = 0, 0, 0
    for sy in range(H):
        for sx in range(W):
            if not m[sy, sx] or lab[sy, sx]:
                continue
            cur += 1
            q, n = deque([(sy, sx)]), 0
            lab[sy, sx] = cur
            while q:
                y, x = q.popleft()
                n += 1
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not lab[ny, nx]:
                        lab[ny, nx] = cur
                        q.append((ny, nx))
            if n > bestn:
                best, bestn = cur, n
    m = lab == best

    def grow(a, k):
        o = a.copy()
        for dy in range(-k, k + 1):
            for dx in range(-k, k + 1):
                if dy * dy + dx * dx <= k * k:
                    o |= np.roll(np.roll(a, dy, 0), dx, 1)
        return o

    m = ~grow(~grow(m, close), close)
    out = np.zeros_like(m)  # water reachable from the box's edge
    q = deque()
    for y in range(H):
        for x in (0, W - 1):
            if not m[y, x] and not out[y, x]:
                out[y, x] = True
                q.append((y, x))
    for x in range(W):
        for y in (0, H - 1):
            if not m[y, x] and not out[y, x]:
                out[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < H and 0 <= nx < W and not out[ny, nx] and not m[ny, nx]:
                out[ny, nx] = True
                q.append((ny, nx))
    r = im.crop(box).convert('RGBA')
    r.putalpha(Image.fromarray((~out * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)))
    return trim(r)


def trim(im, pad=1):
    l, t, r, b = im.getchannel('A').point(lambda v: 255 if v > 6 else 0).getbbox()
    return im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))


def resize(im, w=None, h=None):
    """Premultiplied Lanczos resize (no dark fringes round soft edges)."""
    if w is None:
        w = round(im.width * h / im.height)
    if h is None:
        h = round(im.height * w / im.width)
    a = np.asarray(im.convert('RGBA'), np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    ch = [np.asarray(Image.fromarray(a[..., k], 'F').resize((w, h), Image.LANCZOS)) for k in range(4)]
    o = np.clip(np.stack(ch, -1), 0, 1)
    rgb = np.where(o[..., 3:4] > 1e-4, o[..., :3] / np.maximum(o[..., 3:4], 1e-4), 0)
    return Image.fromarray((np.concatenate([np.clip(rgb, 0, 1), o[..., 3:4]], -1) * 255 + 0.5).astype(np.uint8), 'RGBA')


def shadow(im, radius, opacity, offset=(0, 0)):
    m = 3 * radius
    a = Image.new('L', (im.width + 2 * m, im.height + 2 * m))
    a.paste(im.getchannel('A'), (m + offset[0], m + offset[1]))
    a = a.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: int(v * opacity))
    s = Image.new('RGBA', a.size, (0, 0, 0, 0))
    s.putalpha(a)
    return s, m


def place(canvas, im, x, y, shade=None):
    if shade:
        s, m = shadow(im, *shade)
        canvas.alpha_composite(s, (x - m, y - m))
    canvas.alpha_composite(im, (x, y))


def font_text(get, base, text):
    """`text` in one of the game's bitmap fonts with the atlas' own colours. Its .xml: <font height ascent gap>, then
    rows of <char char a b c>: a glyph is b wide at the row's running x (each glyph followed by the gap), rows
    height + gap apart, each row band starting with the gap; the pen moves a + b + c."""
    xml = get(base + '.xml').decode('utf-8', 'replace')
    attr = dict(re.findall(r'(\w+)="([^"]*)"', re.search(r'<font[^>]*>', xml).group()))
    height, gap = int(attr['height']), int(attr.get('gap', 2))
    atlas = Image.open(io.BytesIO(get(base + '.png'))).convert('RGBA')
    table = {}
    for row, part in enumerate(re.split(r'<!--\s*row \d+\s*-->', xml)[1:]):
        x = 0
        for ch, a, b, c in re.findall(r'char="(\d+)" a="(-?\d+)" b="(\d+)" c="(-?\d+)"', part):
            ch, a, b, c = int(ch), int(a), int(b), int(c)
            table[chr(ch)] = (x, row * (height + gap) + gap, a, b, c)
            x += b + gap
    width = sum(table[ch][2] + table[ch][3] + table[ch][4] for ch in text)
    pad = 8
    canvas = Image.new('RGBA', (width + 2 * pad, height + 2 * pad))
    x = pad
    for ch in text:
        gx, gy, a, b, c = table[ch]
        x += a
        if b:
            canvas.alpha_composite(atlas.crop((gx, gy, gx + b, gy + height)), (x, pad))
        x += b + c
    return trim(canvas)


def scene_fill(scene, w, h, focus_y=0.5):
    s = max(w / scene.width, h / scene.height)
    im = resize(scene, round(scene.width * s), round(scene.height * s)).convert('RGB')
    x = (im.width - w) // 2
    y = int((im.height - h) * focus_y)
    return im.crop((x, y, x + w, y + h)).convert('RGBA')


def bottom_shade(w, h, start, strength):
    ys = np.arange(h, dtype=np.float32)
    t = np.clip((ys - start) / (h - start), 0, 1)
    g = np.repeat((t * t * (3 - 2 * t) * strength)[:, None], w, 1)
    s = Image.new('RGBA', (w, h), (2, 10, 34, 0))
    s.putalpha(Image.fromarray((g * 255).astype(np.uint8)))
    return s


def compose(scene, logo, fish, credit_im, w, h, gate):
    """One layout for the 840x500 background and the 960x544 picture (scaled by height), as Bejeweled 3's: the hero
    in the gate, the title below it (the system draws its buttons over the top of the LiveArea), the credit in the
    lower right."""
    k = h / 500
    c = scene_fill(scene, w, h, 0.5)
    c.alpha_composite(bottom_shade(w, h, int(h * 0.6), 0.55))
    gx, gy, gw, gh = gate
    f = resize(fish, h=round(gh * 0.94))
    place(c, f, gx + (gw - f.width) // 2, gy + (gh - f.height) // 2, (round(9 * k), 0.45, (0, round(6 * k))))
    lg = resize(logo, h=round((h - (gy + gh) - 40 * k) * 0.92))
    if lg.width > round(380 * k):
        lg = resize(logo, w=round(380 * k))
    place(c, lg, (w - lg.width) // 2, gy + gh + round(2 * k), (round(6 * k), 0.55, (0, round(4 * k))))
    m = round(16 * k)
    t = resize(credit_im, h=round(24 * k))
    place(c, t, w - m - t.width, h - m - t.height, (round(3 * k), 0.6, (0, round(2 * k))))
    return c


def save8(im, path):
    """LiveArea images as 8-bit indexed PNGs (what the Vita's shell takes; 24-bit ones can fail to show)."""
    from PIL import features
    method = Image.Quantize.LIBIMAGEQUANT if features.check('libimagequant') else Image.Quantize.MEDIANCUT
    q = im.convert('RGB').quantize(256, method=method, dither=Image.Dither.FLOYDSTEINBERG)
    q.save(path, optimize=True)
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('game_root')
    ap.add_argument('resources')
    ap.add_argument('out')
    ap.add_argument('--credit', required=True)
    args = ap.parse_args()

    f1 = U.files_of(os.path.join(args.resources, 'resources.xpr'))
    f2 = U.files_of(os.path.join(args.resources, 'resources2.xpr'))
    get = lambda n: f1.get(n.lower(), f2.get(n.lower()))  # noqa: E731
    splash = Image.open(os.path.join(args.game_root, 'splash', 'hd_gameSplash.jpg')).convert('RGB')
    scene = Image.open(io.BytesIO(get('resources\\menus\\mainBg.png'))).convert('RGB').crop((0, 0, 640, 480))
    logo = cut(splash, LOGO_BOX)
    fish = cut(splash, FISH_BOX, close=4)
    credit = font_text(get, 'resources\\menus\\menuFont_figs', args.credit)

    live = os.path.join(args.out, 'livearea', 'contents')
    os.makedirs(live, exist_ok=True)
    q = save8(compose(scene, logo, fish, credit, 840, 500, GATE), os.path.join(live, 'bg0.png'))
    x, y, w, h = GATE
    q.crop((x, y, x + w, y + h)).save(os.path.join(live, 'startup.png'), optimize=True)  # the same pixels: no seam
    k = 544 / 500
    pg = (round((960 - 280 * k) / 2), round(139 * k), round(280 * k), round(158 * k))
    save8(compose(scene, logo, fish, credit, 960, 544, pg), os.path.join(args.out, 'pic0.png'))

    # icon0: the sea, Andy over it.
    ic = scene_fill(scene, 256, 256, 0.3)
    f = resize(fish, w=212)
    place(ic, f, (256 - f.width) // 2, (256 - f.height) // 2 + 4, (6, 0.45, (0, 5)))
    save8(resize(ic, 128, 128), os.path.join(args.out, 'icon0.png'))

    with open(os.path.join(live, 'template.xml'), 'w') as fo:
        fo.write('<?xml version="1.0" encoding="utf-8"?>\n\n'
                 '<livearea style="a1" format-ver="01.00" content-rev="1">\n'
                 '\t<livearea-background>\n\t\t<image>bg0.png</image>\n\t</livearea-background>\n\n'
                 '\t<gate>\n\t\t<startup-image>startup.png</startup-image>\n\t</gate>\n'
                 '</livearea>\n')
    print('wrote', args.out)


if __name__ == '__main__':
    main()
