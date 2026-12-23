#!/usr/bin/env python3
r"""ff1_trophy_pack.py <decrypted image (out/default_image.bin)> <game_root> <out dir (.../trophy_pack/NPWR93331_00)>
   [--preview DIR]

Feeding Frenzy's 12 Xbox 360 achievements as a PS Vita trophy set (ff1-vita 2026-12-23, the user: "trophy pack with
xbox achievements"), the Bejeweled 3 recipe (bejeweled3-vita port/PORTING_PLAYBOOK.md section 10; same TRP / SFM form
as sdk/src/core/trophies_vita.cpp, which a real Vita accepted):
  - names, details, gamerscore and the 64x64 icons from the game's own XDBF (the SPA in the executable: namespace 1
    XACH, 2 images, 3 string tables by locale; English);
  - grade by gamerscore as BJ3 (>= 50 gold, >= 20 silver, else bronze): 4 bronze (10 G), 8 silver (20 G);
  - 000 the platinum ("Top of the Food Chain"): the splash's angelfish (hd_gameSplash.jpg) in a platinum bubble ring
    drawn here; ICON0 320x176: the splash's logo;
  - TROPHY.TRP + PACK.VER ("7", trophies_vita.cpp kPackVersion) for sdk/cmake/rexglue_vita.cmake
    REXGLUE_VITA_TROPHY_PACK (the VPK's sce_sys/trophy/NPWR93331_00).
Trophy ids: 000 platinum, 001-012 the achievements in id order. Once a Vita has registered NPWR93331 these must not
change (a changed set needs a new communication id). Made from the player's game files: the pack goes in the VPK only,
never in a repo."""
import hashlib, io, os, struct, sys
from PIL import Image, ImageDraw, ImageFilter

COMM_ID = "NPWR93331"
PACK_VERSION = b"7"
PLATINUM = ("Top of the Food Chain", "Earn every other Feeding Frenzy trophy.")
SPLASH_FISH = (826, 340, 1036, 550)   # hd_gameSplash.jpg: the angelfish (the LiveArea icon's crop)
SPLASH_LOGO = (385, 40, 915, 339)     # the logo (the LiveArea startup picture's crop)


def xdbf(image):
    o = image.find(b"XDBF")
    assert o >= 0, "no XDBF in the image"
    _, _, etl, ec, ftl, _ = struct.unpack_from(">4sIIIII", image, o)
    base = o + 24 + etl * 18 + ftl * 8
    ents = {}
    for i in range(ec):
        ns, eid, off, size = struct.unpack_from(">HQII", image, o + 24 + i * 18)
        ents[(ns, eid)] = image[base + off: base + off + size]
    return ents


def strings(ents, locale=1):
    s = ents[(3, locale)]
    _, _, _, n = struct.unpack_from(">4sIIH", s, 0)
    p, out = 14, {}
    for _ in range(n):
        sid, ln = struct.unpack_from(">HH", s, p)
        out[sid] = s[p + 4:p + 4 + ln].decode("utf-8")
        p += 4 + ln
    return out


def achievements(ents):
    en = strings(ents)
    x = next(v for k, v in ents.items() if k[0] == 1 and v[:4] == b"XACH")
    _, _, _, n = struct.unpack_from(">4sIIH", x, 0)
    out = []
    for i in range(n):
        aid, lab, desc, unach, img, gs, _, flags = struct.unpack_from(">HHHHIHHI", x, 14 + i * 36)
        out.append(dict(id=aid, name=en[lab], detail=en.get(desc) or en.get(unach), gamerscore=gs, image=img))
    return sorted(out, key=lambda a: a["id"]), en.get(0x8000, "Feeding Frenzy")


def grade(gs):
    return "G" if gs >= 50 else "S" if gs >= 20 else "B"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def upscale(im, size):
    """64 -> 240: two Lanczos steps and a light unsharp mask (the art is small; keep its edges)."""
    im = im.convert("RGBA").resize((im.width * 2, im.height * 2), Image.LANCZOS)
    im = im.resize((size, size), Image.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2))


def platinum_icon(splash, size=240):
    """The splash's angelfish in a platinum bubble (the achievement icons' bubble look, drawn here)."""
    ss = 4
    S = size * ss
    out = Image.new("RGBA", (S, S))
    c, r = S / 2, S / 2 - 6 * ss
    disk = Image.new("L", (S, S))
    ImageDraw.Draw(disk).ellipse((c - r, c - r, c + r, c + r), fill=255)
    # inside: the sea from the splash behind the fish, a little darker
    fish = splash.crop(SPLASH_FISH).resize((int(2 * r * 0.98),) * 2, Image.LANCZOS).convert("RGBA")
    inner = Image.new("RGBA", (S, S), (20, 40, 70, 255))
    inner.alpha_composite(fish, (int(c - fish.width / 2), int(c - fish.height / 2)))
    out.paste(inner, (0, 0), disk)
    d = ImageDraw.Draw(out)
    # platinum ring: light grey to white, with a darker edge
    for w, col in ((9, (90, 98, 110, 255)), (7, (196, 204, 214, 255)), (4, (238, 242, 246, 255))):
        d.ellipse((c - r, c - r, c + r, c + r), outline=col, width=w * ss)
    # the bubble's shine (as the achievement icons': a soft highlight top left)
    shine = Image.new("RGBA", (S, S))
    ImageDraw.Draw(shine).ellipse((c - r * 0.72, c - r * 0.86, c - r * 0.12, c - r * 0.42), fill=(255, 255, 255, 120))
    out.alpha_composite(shine.filter(ImageFilter.GaussianBlur(6 * ss)))
    return out.resize((size, size), Image.LANCZOS)


def icon0(splash):
    logo = splash.crop(SPLASH_LOGO)
    W, H = 320, 176
    k = max(W / logo.width, H / logo.height)
    logo = logo.resize((round(logo.width * k), round(logo.height * k)), Image.LANCZOS)
    x, y = (logo.width - W) // 2, (logo.height - H) // 2
    return logo.crop((x, y, x + W, y + H)).convert("RGB")


def sfm(title, ach, with_names):
    out = ""
    if not with_names:  # the place of Sony's signature: exactly 320 characters (trophies_vita.cpp, NP-6185-0)
        out += "<!--Sce-Np-Trophy-Signature: " + "x" * 320 + "-->\n"
    else:
        out += "<!--Sce-Np-Trophy-Signature: " + "x" * 320 + "-->\n"
    out += '<trophyconf version="1.1" platform="psp2" policy="large">\r\n'
    out += f"<npcommid>{COMM_ID}_00</npcommid>\r\n<trophyset-version>01.00</trophyset-version>\r\n"
    out += '<parental-level license-area="default">0</parental-level>\r\n'
    out += f"<title-name>{esc(title)}</title-name>\r\n<title-detail>{esc(title)}</title-detail>\r\n"
    rows = [("000", "P", "-1", PLATINUM[0], PLATINUM[1])]
    rows += [(f"{i + 1:03d}", grade(a["gamerscore"]), "000", a["name"], a["detail"]) for i, a in enumerate(ach)]
    for tid, g, pid, name, detail in rows:
        attrs = f'id="{tid}" hidden="no" ttype="{g}" pid="{pid}"'
        body = f"<name>{esc(name)}</name><detail>{esc(detail)}</detail>" if with_names else ""
        out += f"<trophy {attrs}>{body}</trophy>\r\n"
    return (out + "</trophyconf>\r\n").encode("utf-8")


def trp(files):
    count = len(files)
    off = (0x40 + count * 0x40 + 15) & ~15
    offs = []
    for _, data in files:
        offs.append(off)
        off = (off + len(data) + 15) & ~15
    out = bytearray(off)
    out[0:4] = b"\xDC\xA2\x4D\x00"
    struct.pack_into(">IQIII", out, 4, 2, len(out), count, 0x40, 0)
    for i, (name, data) in enumerate(files):
        e = 0x40 + i * 0x40
        out[e:e + len(name)] = name.encode()
        struct.pack_into(">QQ", out, e + 0x20, offs[i], len(data))
        out[offs[i]:offs[i] + len(data)] = data
    out[0x1C:0x30] = hashlib.sha1(bytes(out)).digest()  # over the whole file with this field zero
    return bytes(out)


def main():
    image_path, game_root, out_dir = sys.argv[1:4]
    preview = sys.argv[5] if len(sys.argv) > 5 and sys.argv[4] == "--preview" else None
    ents = xdbf(open(image_path, "rb").read())
    ach, title = achievements(ents)
    assert len(ach) == 12, len(ach)
    splash = Image.open(os.path.join(game_root, "splash", "hd_gameSplash.jpg")).convert("RGB")
    icons = {"ICON0.PNG": icon0(splash), "TROP000.PNG": platinum_icon(splash)}
    for i, a in enumerate(ach):
        icons[f"TROP{i + 1:03d}.PNG"] = upscale(Image.open(io.BytesIO(ents[(2, a["image"])])), 240)
    files = [("TROPCONF.SFM", sfm(title, ach, False)), ("TROP.SFM", sfm(title, ach, True))]
    files += [(n, png(im)) for n, im in icons.items()]
    data = trp(files)
    os.makedirs(out_dir, exist_ok=True)
    for name, blob in (("TROPHY.TRP", data), ("PACK.VER", PACK_VERSION)):
        open(os.path.join(out_dir, name + ".tmp"), "wb").write(blob)
        os.replace(os.path.join(out_dir, name + ".tmp"), os.path.join(out_dir, name))
    print(f"{out_dir}/TROPHY.TRP: {len(data)} bytes, {len(files)} files; trophies:")
    print(f"  000 P {PLATINUM[0]}")
    for i, a in enumerate(ach):
        print(f"  {i + 1:03d} {grade(a['gamerscore'])} {a['name']} ({a['gamerscore']} G): {a['detail']}")
    if preview:
        os.makedirs(preview, exist_ok=True)
        sheet = Image.new("RGBA", (5 * 248, 3 * 248 + 184), (30, 30, 36, 255))
        for k, (n, im) in enumerate([(n, im) for n, im in icons.items() if n.startswith("TROP")]):
            sheet.alpha_composite(im.convert("RGBA"), ((k % 5) * 248, (k // 5) * 248))
        sheet.alpha_composite(icons["ICON0.PNG"].convert("RGBA"), (0, 3 * 248))
        sheet.save(os.path.join(preview, "trophies.png"))
        open(os.path.join(preview, "TROP.SFM.txt"), "wb").write(files[1][1])


if __name__ == "__main__":
    main()
