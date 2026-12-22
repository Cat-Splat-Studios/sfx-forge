"""make_card.py - draws the hub card picture of SFX FORGE, in two layouts.

    python docs/video/make_card.py

Reads (from the repository, relative to this file):
    docs/img/t-sfx-1.png   the device's 480 x 320 display at twice its size: the SOUND page with LASER
    docs/img/showcase.png  four pictures of the showcase game in Unity; one quarter of it is used
Writes:
    docs/card.png          the device above left, the game below right, an EXPORT arrow between them (fmhub.json names it)
    out/card/card-alt.png  the device above, the game below, in one column: a second layout, not used
    out/card/*-240.png     the two at 240 px, only to judge how they read small

Both pictures are 960 x 960 PNG in full colour (no palette: a 256-colour palette changed the game's colours),
and the script stops if one is over 300 KB (the hub's limit).
Needs Pillow. The fonts are looked up by name (Segoe UI, Arial, DejaVu), as docs/video/make_link_video.py does.
"""

import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))

# the entry's colours (docs/video/make_link_video.py), and the card's colour line (fmhub.json)
BG = "#0E0B09"
PANEL = "#1B1613"
LINE = "#3A2E26"
TEXT = "#F4EBDD"
DIM = "#A08E7E"
EMBER = "#FF8A3C"
CARD = "#36C5FF"

SIZE = 960
LIMIT = 300 * 1000  # bytes; the hub says 300 KB, this is the stricter reading
# which quarter of showcase.png (each 700 x 504): the lower left, the player, a spring and a line of gems
GAME_BOX = (0, 504, 700, 1008)
# the word on the arrow. The page shown is the SOUND page, whose key for sending this one sound is EXPORT (it is in
# the capture). SEND is the SONG page's key (the song and the MUSIC kit's 16 sounds) and would not send this sound.
MARK = "EXPORT"


def font(size, bold=True):
    names = ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sources():
    screen = Image.open(os.path.join(ROOT, "docs", "img", "t-sfx-1.png")).convert("RGB")
    game = Image.open(os.path.join(ROOT, "docs", "img", "showcase.png")).convert("RGB").crop(GAME_BOX)
    return screen, game


def framed(im, width, edge, pad=8, radius=18):
    """the picture at this width, on a rounded plate with a coloured edge"""
    height = round(im.height * width / im.width)
    small = im.resize((width, height), Image.LANCZOS)
    plate = Image.new("RGBA", (width + 2 * pad, height + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(plate)
    d.rounded_rectangle([0, 0, plate.width - 1, plate.height - 1], radius, fill=PANEL, outline=edge, width=4)
    mask = Image.new("L", small.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, width - 1, height - 1], radius - pad + 2, fill=255)
    plate.paste(small, (pad, pad), mask)
    return plate


def title(d, x, y, size, anchor="la"):
    """SFX in the ember colour, FORGE in the text colour; returns the right end"""
    f = font(size)
    if anchor == "ma":
        x -= d.textlength("SFX FORGE", font=f) / 2
    d.text((x, y), "SFX", font=f, fill=EMBER)
    x2 = x + d.textlength("SFX ", font=f)
    d.text((x2, y), "FORGE", font=f, fill=TEXT)
    return x2 + d.textlength("FORGE", font=f)


def pill(d, cx, cy, word, size):
    f = font(size)
    w = d.textlength(word, font=f)
    h = size
    d.rounded_rectangle([cx - w / 2 - 22, cy - h / 2 - 12, cx + w / 2 + 22, cy + h / 2 + 12], (h + 24) // 2, fill=EMBER)
    d.text((cx, cy), word, font=f, fill=BG, anchor="mm")


def arrow_down(d, x, y0, y1, thick=22, head=34):
    d.rectangle([x - thick / 2, y0, x + thick / 2, y1 - head], fill=EMBER)
    d.polygon([(x - head, y1 - head - 2), (x + head, y1 - head - 2), (x, y1)], fill=EMBER)


def save(im, name):
    work = os.path.join(ROOT, "out", "card")
    os.makedirs(work, exist_ok=True)
    path = os.path.join(ROOT, "docs", name) if name == "card.png" else os.path.join(work, name)
    # full colour: a palette of 256 moved the game's yellow, purple and green
    im.convert("RGB").save(path, optimize=True)
    if os.path.getsize(path) > LIMIT:
        raise SystemExit(name + " is over the limit")
    small = im.convert("RGB").resize((240, 240), Image.LANCZOS)
    small.save(os.path.join(work, name.replace(".png", "-240.png")), optimize=True)
    print(name, im.size, os.path.getsize(path), "bytes, full colour")


def card():
    """the device above left, the game below right; the words fill the two free corners"""
    screen, game = sources()
    im = Image.new("RGBA", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(im)
    title(d, 40, 14, 104)
    d.rectangle([40, 142, SIZE - 40, 147], fill=CARD)

    left = framed(screen, 520, CARD)  # 536 x 363 with its plate
    right = framed(game, 520, EMBER)  # 536 x 390
    sx, sy = 40, 168
    gx, gy = SIZE - 40 - right.width, SIZE - 36 - right.height
    # the arrow: out of the display's right edge, round the corner, down into the game
    ax = 790
    ay = sy + 262
    d.rectangle([sx + left.width - 4, ay - 11, ax + 11, ay + 11], fill=EMBER)
    arrow_down(d, ax, ay, gy - 6)
    im.alpha_composite(left, (sx, sy))
    im.alpha_composite(right, (gx, gy))
    d = ImageDraw.Draw(im)
    pill(d, ax, ay, MARK, 50)

    words = font(60)
    d.text((sx + left.width + 30, sy + 8), "Made on", font=words, fill=TEXT)
    d.text((sx + left.width + 30, sy + 78), "VIBE FM.", font=words, fill=TEXT)
    d.text((40, gy + 120), "Played in", font=words, fill=TEXT)
    d.text((40, gy + 190), "the game.", font=words, fill=TEXT)
    save(im, "card.png")


def card_alt():
    """one column: the name, the device, the mark, the game, the line of words"""
    screen, game = sources()
    im = Image.new("RGBA", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(im)
    title(d, SIZE / 2, 2, 84, "ma")

    top = framed(screen, 470, CARD)  # 486 x 329
    low = framed(game, 470, EMBER)  # 486 x 354
    x = (SIZE - top.width) // 2
    ty = 112
    ly = ty + top.height + 74
    arrow_down(d, SIZE // 2, ty + top.height - 4, ly - 4, thick=26, head=40)
    im.alpha_composite(top, (x, ty))
    im.alpha_composite(low, (x, ly))
    d = ImageDraw.Draw(im)
    pill(d, SIZE // 2 + 140, ty + top.height + 36, MARK, 38)
    d.text((SIZE / 2, ly + low.height + 8), "Made on VIBE FM. Played in the game.", font=font(46), fill=TEXT, anchor="ma")
    save(im, "card-alt.png")


if __name__ == "__main__":
    card()
    card_alt()
