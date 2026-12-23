#!/usr/bin/env python3
r"""ff1_vita_ui.py <original resources dir> <out resources dir> [--preview DIR]

PlayStation Vita prompts for Feeding Frenzy (ff1-vita 2026-12-23, the user: "change all the prompt button to playstation
buttons, and modify the help screen for controlling (keeping the style) for the vita as well").

Writes patched copies of resources.xpr / resources2.xpr where these entries point at new data (every other entry keeps
its bytes; the new data is appended):
  resources\menus\{a,b,x,y}_32.png                  glossy face glyphs: Cross, Circle, Square, Triangle (our own art)
  resources\menus\*genericbutton*{a,b,x,y}.png      the shell buttons: the letter disk redrawn with the PlayStation
                                                    symbol, in the disk's own brightness and saturation (from the
                                                    player's files)
  resources\menus\gamepad.png                       a Vita drawn in code (vita_controls_art.py), white leader lines,
                                                    1024 x 512 (the 360 picture was 512 x 512: room for labels on both sides)
  config\controllerconfig*.xml                      the labels and the picture's place moved to the Vita's buttons
  localisation\strings_en.xml                       "press A" -> "press Cross" etc. (other languages unchanged)
  config\optionscreen*.xml, localisation\strings_*.xml  the Options screen's 60 FPS row (all languages)
  resources\menus\mainreturntoarcade*.png          the main menu's Return to Arcade button says Exit (all languages)
  config\removed\{mainmenu2,xoptionscreen,highscoreentry}.xml  the Achievements pages (strings ff1_ach* in every
                                                    strings_*.xml; app/src/cpu/hot/h_achievements_menu.h)
Xbox -> Vita: A Cross, B Circle, X Square, Y Triangle, LT L, RT R (the SDL driver feeds L / R to the triggers).
The pack (ff1_small_files.py) leaves resources\menus\ out, so no pack rebuild is needed.
Made from the player's own files: ux0 / assets only, never a repo or the VPK. The glyphs and the Vita picture alone
are our own art (code + assets/buttons)."""
import colorsys, io, os, re, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vita_controls_art as A  # noqa: E402

PACK = os.path.join(HERE, "..", "assets", "buttons")
XBOX_TO_PS = {"a": "cross", "b": "circle", "x": "square", "y": "triangle"}
PS_RGB = {k: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) for k, v in A.PS_COLOURS.items()}


def read_xpr(d):
    magic, rest, data_size, n = struct.unpack_from(">4sIII", d, 0)
    assert magic == b"XPR2" and data_size == 0 and 12 + rest == len(d), "not the XPR2 layout this tool knows"
    ents = []
    for i in range(n):
        typ, off, size, noff = struct.unpack_from(">4sIII", d, 16 + 16 * i)
        name = d[12 + noff:d.index(b"\0", 12 + noff)]
        ents.append([typ, off, size, noff, name])
    return ents


def xpr_replace(src, dst, blobs):
    """Copy src to dst with the entries named in blobs (lower-case name -> bytes) pointing at new data at the end;
    every other entry is checked to read back its original bytes."""
    orig = open(src, "rb").read()
    d = bytearray(orig)
    ents = read_xpr(orig)
    done = set()
    for i, (typ, off, size, noff, name) in enumerate(ents):
        key = name.decode("latin1").lower()
        if key not in blobs:
            continue
        while len(d) % 16:
            d.append(0)
        new_off = len(d) - 12
        d += blobs[key]
        struct.pack_into(">4sIII", d, 16 + 16 * i, typ, new_off, len(blobs[key]), noff)
        done.add(key)
    struct.pack_into(">I", d, 4, len(d) - 12)
    chk = read_xpr(bytes(d))
    for a, b in zip(ents, chk):
        key = a[4].decode("latin1").lower()
        if key in done:
            assert bytes(d[12 + b[1]:12 + b[1] + b[2]]) == blobs[key]
        else:
            assert d[12 + b[1]:12 + b[1] + b[2]] == orig[12 + a[1]:12 + a[1] + a[2]]
    open(dst + ".tmp", "wb").write(d)
    os.replace(dst + ".tmp", dst)
    return done


def files_of(path):
    d = open(path, "rb").read()
    return {e[4].decode("latin1").lower(): d[12 + e[1]:12 + e[1] + e[2]] for e in read_xpr(d)}


def png_bytes(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def glyph32(ps, size=32):
    """The 360 glyph's look (a_32.png): a glossy ball in the button's colour with a dark rim and a top highlight, the
    symbol in white with a dark edge; here the PlayStation symbol and colour."""
    sym = A.cut_symbol(PACK, ps + ".svg")
    rgb = PS_RGB[ps]
    mix = lambda t, to: "#%02x%02x%02x" % tuple(int(a + (b - a) * t) for a, b in zip(rgb, to))
    c, r = size / 2, size / 2 - 1.6
    k = (2 * r * {"circle": 1.2, "square": 0.92}.get(ps, 1.0)) / 64
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">
  <defs>
    <radialGradient id="g" cx="0.42" cy="0.62" r="0.62">
      <stop offset="0" stop-color="{mix(0.25, (255, 255, 255))}"/><stop offset="0.55" stop-color="{mix(0.05, (0, 0, 0))}"/>
      <stop offset="1" stop-color="{mix(0.45, (0, 0, 0))}"/>
    </radialGradient>
    <linearGradient id="hl" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.85"/><stop offset="1" stop-color="#ffffff" stop-opacity="0.05"/>
    </linearGradient>
  </defs>
  <circle cx="{c}" cy="{c}" r="{r + 1.1}" fill="{mix(0.75, (0, 0, 0))}"/>
  <circle cx="{c}" cy="{c}" r="{r}" fill="url(#g)"/>
  <g transform="translate({c} {c}) scale({k}) translate(-32 -32)">
    <path d="{sym}" fill="#ffffff" fill-rule="evenodd" stroke="{mix(0.6, (0, 0, 0))}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"/>
  </g>
  <ellipse cx="{c - r * 0.18}" cy="{c - r * 0.55}" rx="{r * 0.55}" ry="{r * 0.3}" fill="url(#hl)"/>
</svg>'''
    return A.render(svg, size, size)


def shell_disk(png, ps, cx, cy, r):
    """A shell button with its letter disk redrawn: the disk's mean colour (letter left out) taken to the
    PlayStation hue at the same saturation and brightness, the symbol in the letter's colour."""
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= (r - 1.5) ** 2
    px = a[inside][:, :3]
    lum = px.mean(1)
    disk = px[lum < np.percentile(lum, 70)].mean(0)
    letter = px[lum >= np.percentile(lum, 88)].mean(0)
    _, s, v = colorsys.rgb_to_hsv(*(disk / 255))
    h, _, _ = colorsys.rgb_to_hsv(*(np.array(PS_RGB[ps]) / 255))
    s = max(s, 0.35)
    fill = tuple(int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, s, v))
    edge = tuple(int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, min(1.0, s * 1.1), v * 0.7))
    sym = A.cut_symbol(PACK, ps + ".svg")
    W, H = im.size
    # As big and bold as the letter it replaces (the letters fill about 70 % of the disk's height): the symbol's box
    # scaled to a share of the radius, centred on its own box, thickened by an outline in its own colour.
    v = [float(t) for t in re.findall(r"-?[0-9.]+", sym)]
    x0, x1, y0, y1 = min(v[0::2]), max(v[0::2]), min(v[1::2]), max(v[1::2])
    k = r * {"circle": 1.22, "square": 1.02, "triangle": 1.3}.get(ps, 1.14) / max(x1 - x0, y1 - y0)
    sx, sy = (x0 + x1) / 2, (y0 + y1) / 2
    col = "#%02x%02x%02x" % tuple(int(x) for x in letter)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  <circle cx="{cx}" cy="{cy}" r="{r + 0.9}" fill="rgb{edge}"/>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="rgb{fill}"/>
  <g transform="translate({cx} {cy}) scale({k}) translate({-sx} {-sy})"><path d="{sym}" fill="{col}" fill-rule="evenodd"
     stroke="{col}" stroke-width="{1.1 / k:.2f}" stroke-linejoin="round"/></g>
</svg>'''
    im.alpha_composite(A.render(svg, W, H))
    return im


SHELL_DISKS = [  # disk centre and radius per shell (measured: the letter variants differ only there)
    (re.compile(r"resources\\menus\\genericbutton(higha|highb|highx|highy|y|normala)\.png$"), (18.5, 28.5, 12.4)),
    (re.compile(r"resources\\menus\\smallgenericbutton(higha|highb|highx|highy|b)\.png$"), (13.0, 20.0, 9.4)),
    (re.compile(r"resources\\menus\\widesmallgenericbutton(higha|highb|highx|highy)\.png$"), (14.0, 20.0, 9.4)),
]


def shell_letter(name):
    return name.rsplit("\\", 1)[1][:-4][-1]  # ...higha -> a, genericbuttony -> y, ...normala -> a


# The popup's coordinates (config\controllerconfig.xml, group "popUp" at 92, 50; the panel is popupBG, 590 x 391 at
# 25, 70 on the screen: -67..523 x 20..411 here). The picture is drawn at its group's place, scaled 0.55.
IMG_W, IMG_H, IMG_SCALE = 1024, 512, 0.55
GROUP = (-40, 100)            # the picture's group (was 100, 140 with the 512 x 512 360 picture)
VITA_C = (228, 222)           # the console's centre, popup coordinates (the panel's middle is 228)
MM = 2.25 * IMG_SCALE         # popup units per millimetre
LABELS = [  # (string id, x, top y, xAlign), in the XML's order of its text elements. Text is 26 high in the game's
    # Fink-Heavy; the widest labels (counting the font's 2 px gap per glyph): Move Fish 187 (fr), Fish Special
    # Ability 219 (sp), Fish Dash 129 (it), Pause 80 (kr). The panel is -67..523 here and the Vita 115..341, so no
    # side column fits "Move Fish" or "Special": those sit above / below, the lines end under or over a label's inner
    # part (as the 360 picture's did) and one picture serves every language.
    ("Text1", 60, 292, "center"),     # Move Fish: d-pad and left stick, below left
    ("Text2", 300, 292, "center"),    # Move Fish: right stick, below right
    ("Text3", 370, 116, "center"),    # Fish Special Ability: R and Square, top right
    ("Text3", -2000, -2000, "center"),  # the 360's second Special (X): one label serves R and Square, this one off-screen
    ("Text4", 120, 116, "center"),    # Fish Dash: L, top left
    ("Text5", 352, 258, "left"),      # Pause: START, right column
    ("Text4", 352, 213, "left"),      # Fish Dash: Cross, right column
]


def part(name, dx=0.0, dy=0.0):
    x, y = A.PARTS[name]
    return VITA_C[0] + (x + dx) * MM, VITA_C[1] + (y + dy) * MM


def face(n):
    fx, fy = A.PARTS["face"]
    ox, oy = A.FACE_OFF[n]
    return VITA_C[0] + (fx + ox) * MM, VITA_C[1] + (fy + oy) * MM


RING = 4.3 * MM + 2.2


def routes():
    """(polyline in popup units, mark at the first point, mark at the last point); a mark is "dot", "ring" (around a
    face button; the line stops at the ring) or None."""
    return [
        ([(104, 288), (104, 233), part("lstick")], None, "dot"),                 # to "Move Fish" below left
        ([(104, 233), (104, 205), part("dpad")], None, "dot"),
        ([(305, 288), part("rstick")], None, "dot"),                             # to "Move Fish" below right
        ([(130, 146), part("l", 0, 1.5)], None, "dot"),
        ([(330, 146), part("r", 0, 1.5)], None, "dot"),
        ([(400, 146), (400, 184), (face("square")[0], 184), face("square")], None, "ring"),  # over the triangle
        ([(346, 226), face("cross")], None, "ring"),
        ([(346, 271), part("start")], None, "dot"),
    ]


def to_img(p):
    return (p[0] - GROUP[0]) / IMG_SCALE, (p[1] - GROUP[1]) / IMG_SCALE


def help_picture():
    s = MM / IMG_SCALE  # picture pixels per millimetre
    cx, cy = to_img(VITA_C)
    out = Image.new("RGBA", (IMG_W, IMG_H), (0, 0, 0, 0))
    vita = A.render(A.vita_svg(PACK, s, cx, cy, IMG_W, IMG_H), IMG_W, IMG_H, ss=2)
    out.alpha_composite(A.glow(vita.getchannel("A"), 9, (10, 20, 40), 0.55), (0, 6))  # a soft shadow under it
    out.alpha_composite(vita)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{IMG_W}" height="{IMG_H}" viewBox="0 0 {IMG_W} {IMG_H}">']
    edge = 'stroke="#33465e" stroke-opacity="0.55"'
    for pts, m0, m1 in routes():
        pts = [to_img(p) for p in pts]
        if m1 == "ring":  # stop at the ring
            ring = RING
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            rr = ring / IMG_SCALE
            dist = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            pts[-1] = (x1 - (x1 - x0) * rr / dist, y1 - (y1 - y0) * rr / dist)
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        svg.append(f'<path d="{d}" fill="none" {edge} stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>')
        svg.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>')
    for pts, m0, m1 in routes():
        for m, p in ((m0, pts[0]), (m1, pts[-1])):
            x, y = to_img(p)
            if m == "ring":
                rr = RING / IMG_SCALE
                svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.1f}" fill="none" {edge} stroke-width="7"/>')
                svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.1f}" fill="none" stroke="#ffffff" stroke-width="4"/>')
            elif m == "dot":
                svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#ffffff" {edge} stroke-width="2"/>')
    svg.append("</svg>")
    out.alpha_composite(A.render("".join(svg), IMG_W, IMG_H, ss=2))
    return out


def patch_controller_xml(raw):
    s = raw.decode("latin1")
    s, n = re.subn(r'(<group name="gamepad" )x="-?\d+" y="-?\d+"', f'\\1x="{GROUP[0]}" y="{GROUP[1]}"', s)
    assert n == 1, "gamepad group not found"
    it = iter(LABELS)

    def lab(m):
        sid, x, y, align = next(it)
        assert m.group(2) == sid, (m.group(2), sid)
        head, n = re.subn(r'xAlign="\w+"', f'xAlign="{align}"', m.group(1))
        assert n == 1
        return f'{head}x="{x}" y="{y}"'
    s, n = re.subn(r'(<text name="(Text\d)"[^>]*?)x="-?\d+" y="-?\d+"', lab, s)
    assert n == len(LABELS), n
    return s.encode("latin1")


STRING_FIXES = [  # (locID suffix, old, new): English only
    ("DontEatTheGreenFish_startScreen_para2", "rapidly tap A", "rapidly tap Cross"),
    ("FishInBarrel_startScreen_para2", "(press A)", "(press Cross)"),
    ("HearMeRoar_startScreen_para2", "Press X to", "Press Square to"),
    ("HiddenTreasure_startScreen_para2", "press A.", "press Cross."),
    ("SchoolsOut_startScreen_para2", "by pressing A!", "by pressing Cross!"),
    ("YoSpike_startScreen_para1", "press A to", "press Square to"),
    ("poisonedTip_toolTipText", "Click the left mouse button rapidly", "Rapidly tap Cross"),
    ("startscreen_pressa", "Press A to start", "Press Cross to start"),
    ("mumissing_text1", "press A to", "press Cross to"),
    ("mumissing_text2", "press A to", "press Cross to"),
]


def patch_strings_en(s):
    for sid, old, new in STRING_FIXES:
        pat = re.compile(rb'(_locID="[^"]*' + re.escape(sid.encode()) + rb'"[^>]*?string=")([^"]*)(")')
        m = pat.search(s)
        assert m, "string not found: " + sid
        text = m.group(2)
        assert old.encode() in text, (sid, text[:120])
        s = s[:m.start(2)] + text.replace(old.encode(), new.encode(), 1) + s[m.end(2):]
    return s


# ------------------------------------------------------------------------- the Options screen's 60 FPS row
# config\optionscreen*.xml (popUp at 92, 50; optionsGroup at 50, -50): Sound / Music / Help Bubbles rows 45 apart instead
# of 50 (menuFont is 40 high), a fourth row "60 FPS" with the game's own check box (frameRateCheck, action
# optionToggleFrameRate: app/src/cpu/hot/h_options_fps.h switches frame_cap and checks the box when the screen opens),
# a small note under it (infoText14, the BJ3 box's "Recommended CPU: up to 500 MHz") and the Back button 20 lower (as
# the Controls screen's).
OPTION_MOVES = [
    ('x="200" y="200"', 'x="200" y="190"'), ('x="200" y="250"', 'x="200" y="235"'), ('x="200" y="300"', 'x="200" y="280"'),
    ('x="210" y="207"', 'x="210" y="197"'), ('x="210" y="257"', 'x="210" y="242"'),
    ('x="208" y="200"', 'x="208" y="190"'), ('x="208" y="250"', 'x="208" y="235"'),
    ('<group x="129" y="314">', '<group x="129" y="334">'),
]
OPTION_TIPS_BOX_UP = 20  # the Help Bubbles check box (x 240; y 300, the Korean file's 296) moves with its row
OPTION_ROW = [
    '<!-- ff1-vita (2026-12-23): the frame rate (app/src/cpu/hot/h_options_fps.h) -->',
    '<text string="config_optionScreen_ff1FrameRate" font="resources/menus/menuFont" xAlign="right" x="200" y="325" />',
    '<checkBox name="frameRateCheck" uncheckedImg="resources/menus/checkButtonNormal.png" '
    'checkedImg="resources/menus/checkButtonCheckedNormal.png" uncheckedOverImg="resources/menus/checkButtonHigh.png" '
    'checkedOverImg="resources/menus/checkButtonCheckedHigh.png" x="240" y="325" action="optionToggleFrameRate" '
    'overSound="resources/sounds/mouseOver.wav" activeSound="resources/sounds/mouseDown.wav" />',
    '<text string="config_optionScreen_ff1FrameRateNote" font="resources/menus/infoText14" xAlign="center" x="187" y="363" />',
]
OPTION_NOTE = {  # the note in the languages whose small font has the letters; the others English
    "en": "60 FPS: recommended CPU up to 500 MHz", "de": "60 FPS: empfohlene CPU bis 500 MHz",
    "fr": "60 FPS : CPU recommandé jusqu'à 500 MHz", "it": "60 FPS: CPU consigliata fino a 500 MHz",
    "sp": "60 FPS: CPU recomendada hasta 500 MHz",
}


def patch_options_xml(raw):
    s = raw.decode("latin1")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in OPTION_MOVES:
        assert s.count(old) == 1, old
        s = s.replace(old, new)
    s, n = re.subn(r'x="240" y="(\d+)"', lambda m: f'x="240" y="{int(m.group(1)) - OPTION_TIPS_BOX_UP}"', s)
    assert n == 1, n
    at = s.index('action="optionToggleToolTips"')
    at = s.index("/>", at) + 2
    s = s[:at] + "".join(nl + "\t\t\t" + line for line in OPTION_ROW) + s[at:]
    return s.encode("latin1")


def add_option_strings(raw, lang):
    s = raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    m = re.search(r'<string _locID="config_optionScreen_soundErrorText"[^>]*>', s)
    assert m and "ff1FrameRate" not in s, lang
    note = OPTION_NOTE.get(lang, OPTION_NOTE["en"])
    add = (nl + '<string _locID="config_optionScreen_ff1FrameRate" string="60 FPS" font="resources/menus/menuFont.xml"/>' +
           nl + f'<string _locID="config_optionScreen_ff1FrameRateNote" string="{note}" font="resources/menus/infoText14.xml"/>')
    return (s[:m.end()] + add + s[m.end():]).encode("utf-8")


# --------------------------------------------------------------------- "Return to Arcade" -> "Exit" (main menu)
# The main menu's quit button is a picture (resources\menus\mainReturnToArcade{Normal,High}[_lang].png, 238 x 45 in
# English, 262 x 45 in the others). The word Exit is put together from letters of the game's own buttons, in their own
# font and look: E from "Erfolge" (German Achievements), x and i from "Xbox Live" (German Return to Arcade), t from
# "to" (English Return to Arcade); the same columns of the normal and the high pictures. The high picture: those
# letters kept where the normal word has its letters and outline, a new glow from the word's shape in the original
# glow's colour, and the original's two bubbles moved beside the shorter word at the original's distance. The game
# quits to LiveArea (sdk xam_info.cpp, VitaQuitToLiveArea).
EXIT_LETTERS = [("mainachievements{}_de", 99, 113), ("mainreturntoarcade{}_de", 90, 102),
                ("mainreturntoarcade{}_de", 117, 123), ("mainreturntoarcade{}", 108, 116)]
EXIT_LANGS = ["", "_ch", "_de", "_fr", "_it", "_jp", "_kr", "_sp"]


def exit_buttons(get):
    from PIL import ImageFilter
    img = lambda n: Image.open(io.BytesIO(get("resources\\menus\\" + n + ".png"))).convert("RGBA")

    def word(kind):
        parts = [img(n.format(kind)).crop((a, 0, b, 45)) for n, a, b in EXIT_LETTERS]
        out, x = Image.new("RGBA", (sum(p.width for p in parts), 45)), 0
        for p in parts:
            out.alpha_composite(p, (x, 0))
            x += p.width
        return out

    wn, wh = word("normal"), word("high")
    made = {}
    for sfx in EXIT_LANGS:
        on, oh = img("mainreturntoarcadenormal" + sfx), img("mainreturntoarcadehigh" + sfx)
        W, H = on.size
        x0 = (W - wn.width) // 2
        normal = Image.new("RGBA", (W, H))
        normal.alpha_composite(wn, (x0, 0))
        na = np.asarray(wn)[..., 3].astype(np.float32) / 255
        ha = np.asarray(wh).astype(np.float32)
        ha[..., 3] *= na
        letters = Image.fromarray(ha.clip(0, 255).astype(np.uint8))
        o_h, o_n = np.asarray(oh).astype(np.float32), np.asarray(on).astype(np.float32)
        cols = np.where(o_n[..., 3].max(0) > 0)[0]
        t0, t1 = int(cols.min()), int(cols.max()) + 1
        ring = (o_n[..., 3] < 10) & (o_h[..., 3] > 20)
        ring[:, :t0 - 6] = False
        ring[:, t1 + 6:] = False
        gcol, ref = o_h[ring][:, :3].mean(0), np.percentile(o_h[ring][:, 3], 90)
        mask = Image.new("L", (W, H))
        mask.paste(Image.fromarray((na * 255).astype(np.uint8)), (x0, 0))
        g = np.asarray(mask.filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255
        glow = np.zeros((H, W, 4), np.float32)
        glow[..., :3], glow[..., 3] = gcol, np.clip(g * 2.4, 0, 1) * ref
        high = Image.fromarray(glow.clip(0, 255).astype(np.uint8))
        hb = o_h[..., 3].max(0)
        l1 = max(x for x in range(0, t0 - 1) if hb[x] > 230) + 3  # the bubbles: opaque, the text's glow is not
        r0 = min(x for x in range(t1 + 1, W) if hb[x] > 230) - 3
        high.alpha_composite(oh.crop((0, 0, l1, H)), (x0 - t0, 0))
        high.alpha_composite(oh.crop((r0, 0, W, H)), (x0 + wn.width + (r0 - t1), 0))
        high.alpha_composite(letters, (x0, 0))
        made[f"resources\\menus\\mainreturntoarcadenormal{sfx}.png"] = normal
        made[f"resources\\menus\\mainreturntoarcadehigh{sfx}.png"] = high
    return made


# --------------------------------------------------------------------- the Achievements pages (main menu)
# Three pages of four (app/src/cpu/hot/h_achievements_menu.h shows them): the Help and Options popup, the title in
# menuFont, per achievement the game's 64 x 64 icon, its name (ach_N) in textFont and its text in infoText14, broken
# into lines here with the font's own widths (ff1_achDN: every language's ach_dN, English with its typos mended), and
# a dimmed copy of the three for a locked one (the hook shows one set). Buttons: Continue (the next page, round) and
# Back, the credits' own strings. The pages replace three screens the game never loads (config\removed\*).
ACH_FILES = ["config\\removed\\mainmenu2.xml", "config\\removed\\xoptionscreen.xml", "config\\removed\\highscoreentry.xml"]
ACH_ICON = {n: f"resources\\achievements\\{'ach' if n < 3 else 'Ach'}_{n:02d}.png" for n in range(1, 13)}
ACH_TITLE = {"en": "Achievements", "de": "Erfolge", "fr": "Succès", "it": "Obiettivi", "sp": "Logros",
             "jp": "実績", "ch": "成就", "kr": "업적"}
ACH_TEXT_X, ACH_TEXT_W, ACH_ROW0, ACH_ROW = 112, 480, 134, 62
ACH_FONT_SFX = {"ch": "ch", "jp": "jp", "kr": "kr"}  # the others: _figs
EN_FIXES = [(r"completion (?!of )", "completion of "), (r"\bOrvill\b", "Orville"), (r"eatin of 1000 Sharks", "eating 1000 sharks")]


def ach_page(p):
    L = ['<screen name="FF1 Achievements">',
         '\t<image name="background" file="resources\\menus\\popupBG.jpg" x="25" y="70" />',
         '\t<text name="achTitle" string="ff1_achTitle" font="resources/menus/menuFont" xAlign="center" yAlign="top" x="320" y="82" />',
         f'\t<text name="achPage" string="ff1_achPage{p + 1}" font="resources/menus/infoText14" xAlign="right" yAlign="top" x="598" y="96" />']
    for k in range(4):
        n, y = p * 4 + k + 1, ACH_ROW0 + ACH_ROW * k
        for pre, oi, ot in (("ach", None, None), ("lck", "0.3", "0.45")):
            io_ = f' opacity="{oi}"' if oi else ""
            ot_ = f' opacity="{ot}"' if ot else ""
            L += [f'\t<image name="{pre}I{n}" file="{ACH_ICON[n]}" x="46" y="{y + 2}" scaleX="0.875" scaleY="0.875"{io_} />',
                  f'\t<text name="{pre}N{n}" string="ach_{n}" font="resources/HUD/textFont" xAlign="left" yAlign="top" x="{ACH_TEXT_X}" y="{y}"{ot_} />',
                  f'\t<text name="{pre}D{n}" string="ff1_achD{n}" font="resources/menus/infoText14" xAlign="left" yAlign="top" x="{ACH_TEXT_X}" y="{y + 27}"{ot_} />']
    # The credits' button names: the hook gives the page the credits' navigation (it finds its buttons by name).
    for g, x, act, s in (("continueBtnGroup", 118, "ff1AchNext", "credits_continue"),
                         ("quitBtnGroup", 318, "ff1AchDone", "config_credits_continueBtnText")):
        L += [f'\t<group name="{g}" x="{x}" y="381">',
              f'\t\t<imageButton name="{g[:-5]}" upImg="resources\\menus\\genericButtonNormal.png" overImg="resources\\menus\\genericButtonHigh.png" x="25" y="5" action="{act}" overSound="resources/sounds/mouseOver.wav" activeSound="resources/sounds/mouseDown.wav" />',
              f'\t\t<text name="{g[:-5]}Text" string="{s}" font="resources/HUD/buttonFont" xAlign="center" yAlign="top" size="18" x="90" y="20" />',
              '\t</group>']
    return ("\r\n".join(L + ["</screen>", ""])).encode("utf-8")


def font_widths(get, lang):
    s = get(f"resources\\menus\\infotext14_{ACH_FONT_SFX.get(lang, 'figs')}.xml").decode("utf-8", "replace")
    return {int(m[0]): int(m[1]) + int(m[2]) + int(m[3])
            for m in re.findall(r'char="(\d+)" a="(-?\d+)" b="(\d+)" c="(-?\d+)"', s)}


def wrap(text, widths, limit, cjk):
    w = lambda t: sum(widths.get(ord(c), 8) for c in t)
    toks = re.findall(r"[\x21-\x7e]+|\s+|.", text) if cjk else re.findall(r"\S+|\s+", text)
    lines, cur = [], ""
    for t in toks:
        if cur and not cur.isspace() and w((cur + t).rstrip()) > limit:
            lines.append(cur.rstrip())
            cur = t.lstrip()
        else:
            cur += t
    lines.append(cur.rstrip())
    return [l for l in lines if l]


def add_ach_strings(raw, lang, get):
    s = raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    S = dict(re.findall(r'_locID="([^"]+)" string="([^"]*)"', s))
    widths, cjk = font_widths(get, lang), lang in ("ch", "jp")
    add = [f'<string _locID="ff1_achTitle" string="{ACH_TITLE.get(lang, ACH_TITLE["en"])}" font="resources/menus/menuFont.xml"/>']
    add += [f'<string _locID="ff1_achPage{p}" string="{p} / 3" font="resources/menus/infoText14.xml"/>' for p in (1, 2, 3)]
    worst = 0
    for n in range(1, 13):
        t = S[f"ach_d{n}"].replace("\\n", "" if cjk else " ")
        if lang == "en":
            for a, b in EN_FIXES:
                t = re.sub(a, b, t)
        lines = wrap(re.sub(r"\s+", " ", t).strip(), widths, ACH_TEXT_W, cjk)
        assert len(lines) <= 2, (lang, n, lines)
        worst = max(worst, len(lines))
        add.append(f'<string _locID="ff1_achD{n}" string="{"\\n".join(lines)}" font="resources/menus/infoText14.xml"/>')
    m = re.search(r'<string _locID="ach_d12"[^>]*>', s)
    assert m and "ff1_achTitle" not in s, lang
    return (s[:m.end()] + "".join(nl + a for a in add) + s[m.end():]).encode("utf-8"), worst


def main():
    src, dst = sys.argv[1], sys.argv[2]
    preview = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--preview" else None
    os.makedirs(dst, exist_ok=True)
    f1, f2 = files_of(os.path.join(src, "resources.xpr")), files_of(os.path.join(src, "resources2.xpr"))
    where = lambda n: 1 if n in f1 else 2 if n in f2 else None
    get = lambda n: f1.get(n, f2.get(n))
    made = {f"resources\\menus\\{xb}_32.png": glyph32(ps) for xb, ps in XBOX_TO_PS.items()}
    names = sorted(set(f1) | set(f2))
    for n in names:
        for pat, (cx, cy, r) in SHELL_DISKS:
            if pat.match(n):
                made[n] = shell_disk(get(n), XBOX_TO_PS[shell_letter(n)], cx, cy, r)
    made["resources\\menus\\gamepad.png"] = help_picture()
    made.update(exit_buttons(get))
    blobs = {1: {}, 2: {}}
    for n, im in made.items():
        assert where(n), "not in the archives: " + n
        blobs[where(n)][n] = png_bytes(im)
    for n in names:
        if re.match(r"config\\controllerconfig(_[a-z]+)?\.xml$", n):
            blobs[where(n)][n] = patch_controller_xml(get(n))
    for n in names:
        if re.match(r"config\\optionscreen(_[a-z]+)?\.xml$", n):
            blobs[where(n)][n] = patch_options_xml(get(n))
        m = re.match(r"localisation\\strings_([a-z]+)\.xml$", n)
        if m:
            raw = patch_strings_en(get(n)) if m.group(1) == "en" else get(n)
            raw, lines = add_ach_strings(add_option_strings(raw, m.group(1)), m.group(1), get)
            blobs[where(n)][n] = raw
            print(f"strings_{m.group(1)}: achievement texts in at most {lines} lines")
    for p, n in enumerate(ACH_FILES):
        assert where(n) == 2, n
        blobs[2][n] = ach_page(p)
    for i, p in ((1, "resources.xpr"), (2, "resources2.xpr")):
        done = xpr_replace(os.path.join(src, p), os.path.join(dst, p), blobs[i])
        assert done == set(blobs[i]), set(blobs[i]) - done
        print(f"{p}: {len(done)} entries replaced: " + ", ".join(sorted(x.rsplit(chr(92), 1)[1] for x in done)))
    if preview:
        os.makedirs(preview, exist_ok=True)
        for n, im in made.items():
            im.save(os.path.join(preview, n.rsplit("\\", 1)[1]))
        help_preview(get, preview, made["resources\\menus\\gamepad.png"])


def help_preview(get, out, pic):
    """The Controls screen as the game lays it out (640 x 480; DejaVu Sans Bold stands in for the game's font)."""
    bg = Image.open(io.BytesIO(get("resources\\menus\\popupbg.png"))).convert("RGBA")
    scr = Image.new("RGBA", (640, 480), (20, 70, 120, 255))
    scr.alpha_composite(bg, (25, 70))
    ox, oy = 92, 50
    p = pic.resize((int(IMG_W * IMG_SCALE), int(IMG_H * IMG_SCALE)), Image.LANCZOS)
    scr.alpha_composite(p, (ox + GROUP[0], oy + GROUP[1]))
    d = ImageDraw.Draw(scr)
    font = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 15)
    text = {"Text1": "Move Fish", "Text2": "Move Fish", "Text3": "Fish Special Ability", "Text4": "Fish Dash", "Text5": "Pause"}
    for sid, x, y, align in LABELS:
        w = d.textlength(text[sid], font=font)
        d.text((ox + x - {"center": w / 2, "left": 0, "right": w}[align], oy + y), text[sid], font=font, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(40, 40, 60, 255))
    t = "Game Controls"
    d.text((ox + 227 - d.textlength(t, font=font) / 2, oy + 70), t, font=font, fill=(255, 240, 160, 255))
    scr.resize((1280, 960), Image.LANCZOS).save(os.path.join(out, "help_preview.png"))


if __name__ == "__main__":
    main()
