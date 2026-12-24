"""Makes SFX FORGE's two videos from the firmware itself – no screen recording.

    python docs/video/make_videos.py [tour] [song]        (after sh build.sh; needs Node, ffmpeg and Pillow)

A video is a script of key presses with captions (below). The script is played to the firmware by the SDK's wasmtest,
which renders the display 30 times a second and the sound; this file lays each frame out – the device with the
firmware's display on its screen and the control in use lit, the display again larger, the caption – and ffmpeg joins
pictures and sound. Results: videos/*.mp4, the folder of the finished videos, which is committed. What is made on the
way (the script of key presses, the firmware's pictures and sound) goes to out/video/<name>/, which git ignores.

device.png is the device as the VIBE FM SDK's emulator draws it (github.com/Vibe-FM-SDK/vibe-fm-sdk, Apache-2.0),
captured from the emulator at its own size, 1600 x 860. Without that file a plain drawing of the controls is used.

    python docs/video/make_videos.py boxtest

is a ten-second test of a take played with a VIBE Box's controls only (no pads, no keys): DATA and the encoders
pressed, taps on the display. Its picture is a plain drawing of those controls, made here, not a picture of the device.
It goes to out/video/boxtest.mp4 and not to videos/.

    python docs/video/make_videos.py box

is the take for a short video without pads: 38 seconds, played with those controls only - the sound effects, MUTATE,
the sequencer, the song and its INTENSITY, a mute on the mixer. It goes to out/video/sfx-forge-box.mp4, and not to
videos/ either.
"""

import json
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SDK = os.environ.get("VIBE_SDK", os.path.join(ROOT, ".tools", "vibe-fm-sdk"))
WASM = os.path.join(ROOT, "build", "sfx-forge.wasm")
# the finished videos, committed; everything made on the way stays in out/
VIDEOS = os.path.join(ROOT, "videos")
FPS = 30
W, H = 1920, 1080
BG = "#0E0B09"
PANEL = "#1B1613"
LINE = "#3A2E26"
TEXT = "#F4EBDD"
DIM = "#A08E7E"
EMBER = "#FF8A3C"
# fmt: off
BUTTON = {
    "F1": 0, "F2": 1, "F3": 2, "F4": 3, "F5": 4, "F6": 5, "SHIFT": 6, "ENTER": 9, "K1": 10, "K2": 11, "K3": 12,
    "K4": 13, "K5": 14, "K6": 15, "RETURN": 16, "HOME": 17, "LEFT": 18, "MENU": 19, "RIGHT": 20, "REC": 21,
    "STOP": 22, "PLAY": 23,
}
# fmt: on
ENCODER = {"1": 0, "2": 1, "3": 2, "4": 3, "A": 4, "B": 5, "DATA": 6}
# an encoder pressed is a button: DATA 24, the four over the display 64-67, A 68, B 69 (tests/host.mjs: DATA_PUSH,
# X1-X6)
PUSH = {"1": 64, "2": 65, "3": 66, "4": 67, "A": 68, "B": 69, "DATA": 24}
# a finger on the display: an event of type 16, id 0 as it comes down and 2 as it goes up, value y * 512 + x
TOUCH = 16
TOUCH_DOWN = 0
TOUCH_UP = 2
# how long a press and a tap last. (DATA held for a good half second would be FOCUS.)
PRESS = 0.08
# how long a pressed encoder stays lit; how long the finger is seen over the display before it touches, and after
LIT = 0.4
TAP_LEAD = 0.25
TAP_SHOWN = 0.4
NOTE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def font(size, bold=True):
    for name in (
        ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


# An event in a take is what the SDK's wasmtest hands the firmware: [type, id, down, value] - type 1 a pad, 3 a button,
# 4 an encoder, 5 a raw MIDI message, 9 a note of the keyboard (the SDK's VIBE_EV_... numbers; docs/shots.mjs writes
# its scenes the same way). A VIBE Box's own: an encoder pressed is a button too (PUSH), a tap is type 16 (TOUCH).
class Take:
    """A script: what is pressed when, and what the video says about it. box: the picture is the drawn panel of a
    VIBE Box's controls, without pads and keys, and not the VIBE FM. label: the whole line top right, where
    "SFX FORGE" and the title are not enough."""

    def __init__(self, name, title, box=False, label=None):
        self.name = name
        self.title = title
        self.box = box
        self.label = label
        self.t = 0.0
        self.events = []
        self.hits = []
        self.captions = []
        self.start = 0.0

    def wait(self, seconds):
        self.t += seconds

    def begin(self):
        """What came before is setting up and is not shown."""
        self.start = self.t

    def say(self, chapter, text):
        if self.captions:
            self.captions[-1][1] = self.t
        self.captions.append([self.t, 1e9, chapter, text])

    def hit(self, controls, label, seconds=0.7):
        self.hits.append((self.t, self.t + seconds, set(controls), label))

    def btn(self, name, label=None, gap=0.35, show=True):
        self.events.append((self.t, [3, BUTTON[name], 1]))
        self.events.append((self.t + 0.08, [3, BUTTON[name], 0]))
        if show:
            self.hit([name], label or name)
        self.t += gap

    def hold_btn(self, name, label, seconds):
        """A key held down: pressed now, let go after this long. Time does not move on."""
        self.events.append((self.t, [3, BUTTON[name], 1]))
        self.events.append((self.t + seconds, [3, BUTTON[name], 0]))
        self.hit([name], label, max(0.7, seconds))

    def pad(self, n, label=None, hold=0.22, gap=0.45, vel=0.9, show=True):
        """n: 1..16, as on the device."""
        self.events.append((self.t, [1, n - 1, 1, vel]))
        self.events.append((self.t + hold, [1, n - 1, 0, 0]))
        if show:
            self.hit(["P%d" % n], label or "PAD %d" % n)
        self.t += gap

    def shift_pad(self, n, label, gap=0.7):
        self.events.append((self.t, [3, BUTTON["SHIFT"], 1]))
        self.events.append((self.t + 0.06, [1, n - 1, 1, 0.9]))
        self.events.append((self.t + 0.2, [1, n - 1, 0, 0]))
        self.events.append((self.t + 0.26, [3, BUTTON["SHIFT"], 0]))
        self.hit(["SHIFT", "P%d" % n], label, 0.9)
        self.t += gap

    def shift_btn(self, name, label, gap=0.7):
        self.events.append((self.t, [3, BUTTON["SHIFT"], 1]))
        self.events.append((self.t + 0.06, [3, BUTTON[name], 1]))
        self.events.append((self.t + 0.14, [3, BUTTON[name], 0]))
        self.events.append((self.t + 0.2, [3, BUTTON["SHIFT"], 0]))
        self.hit(["SHIFT", name], label, 0.9)
        self.t += gap

    def turn(self, enc, detents, label, seconds=1.0, after=0.3):
        n = max(1, int(seconds * FPS))
        # whole detents only, spread over the time: they add up exactly
        for k in range(n):
            part = round(detents * (k + 1) / n) - round(detents * k / n)
            if part:
                self.events.append((self.t + k * seconds / n, [4, ENCODER[enc], 0, part]))
        self.hit(["E" + enc], label, seconds + 0.3)
        self.t += seconds + after

    def key(self, note, hold=0.3, gap=0.4, vel=0.9, show=True):
        self.events.append((self.t, [9, note, 1, vel]))
        self.events.append((self.t + hold, [9, note, 0, 0]))
        if show:
            self.hit(["N%d" % note], "KEY  " + NOTE[note % 12] + str(note // 12 - 1), hold + 0.2)
        self.t += gap

    def pad_key(self, n, note, gap=1.0):
        """Hold a step's pad and play a key: the step gets that note."""
        self.events.append((self.t, [1, n - 1, 1, 0.9]))
        self.events.append((self.t + 0.1, [9, note, 1, 0.9]))
        self.events.append((self.t + 0.3, [9, note, 0, 0]))
        self.events.append((self.t + 0.4, [1, n - 1, 0, 0]))
        self.hit(["P%d" % n, "N%d" % note], "PAD %d  +  KEY %s%d" % (n, NOTE[note % 12], note // 12 - 1), 0.8)
        self.t += gap

    def midi(self, status, data1, data2):
        self.events.append((self.t, [5, 0, 0, 0, status | data1 << 8 | data2 << 16]))

    # ---- what a VIBE Box has in place of pads and keys. A control that is pressed is lit as "X" + its name (turned:
    # "E" + its name), a tap as "T<x>,<y>,<r>": only the drawn Box panel knows these names.
    def push(self, enc, label, gap=0.6):
        """An encoder pressed, short: "1".."4", "A", "B" or "DATA"."""
        self.events.append((self.t, [3, PUSH[enc], 1]))
        self.events.append((self.t + PRESS, [3, PUSH[enc], 0]))
        self.hit([], label)
        self.hit(["X" + enc], label, min(LIT, gap - 0.1))  # (lit for a shorter time than the words: two stay two)
        self.t += gap

    def tap(self, x, y, label="TAP", gap=0.6, r=30):
        """A finger on the display at (x, y), in its own 480 x 320 pixels: seen over the place first, then down, and up
        again in the same place. gap counts from the touch. r: how large the finger mark is drawn (a larger one goes
        round a small field and leaves its word to be read)."""
        self.hit([], label, TAP_LEAD + 0.7)
        self.hit(["T%d,%d,%d" % (x, y, r)], label, TAP_LEAD + TAP_SHOWN)
        self.t += TAP_LEAD
        self.events.append((self.t, [TOUCH, TOUCH_DOWN, 1, y * 512 + x]))
        self.events.append((self.t + PRESS, [TOUCH, TOUCH_UP, 0, y * 512 + x]))
        self.t += gap

    def hold(self, seconds=1.2):
        """What is pressed NOW stays bright for at least this long, or until the next thing is pressed. Called once,
        when the take is written. No control is lit any longer for it."""
        starts = sorted({(t0, what) for t0, _, _, what in self.hits})
        for n, (t0, what) in enumerate(starts):
            until = min([t0 + seconds] + [t for t, _ in starts[n + 1 :] if t > t0][:1])
            if max(t1 for a, t1, _, w in self.hits if (a, w) == (t0, what)) < until:
                self.hits.append((t0, until, set(), what))


# ---- the drawing of the device: which control is in use ------------------------------------------------------------
def device(d, ox, oy, lit):
    # the device's panel, drawn at (ox, oy); `lit` holds the names of the controls that are lit in this frame:
    # F1-F6, K1-K6, SHIFT ..., E1-E4, EDATA, EA, EB (encoders), P1-P16 (pads), N<note> (keys of the keyboard)
    small = font(17)
    tiny = font(14, False)

    # a key and an encoder, lit or not
    def key(x, y, w, h, name, text=None):
        on = name in lit
        d.rounded_rectangle(
            [ox + x, oy + y, ox + x + w, oy + y + h], 6, fill=EMBER if on else "#2A221D", outline=EMBER if on else LINE
        )
        t = text or name
        d.text(
            (ox + x + (w - d.textlength(t, font=tiny)) / 2, oy + y + (h - 17) / 2),
            t,
            font=tiny,
            fill=BG if on else TEXT,
        )

    def knob(x, y, r, name, text):
        on = name in lit
        d.ellipse(
            [ox + x - r, oy + y - r, ox + x + r, oy + y + r],
            fill=EMBER if on else "#15110E",
            outline=EMBER if on else "#5A4A3E",
            width=3,
        )
        d.line([ox + x, oy + y - r + 5, ox + x, oy + y - r / 3], fill=BG if on else TEXT, width=3)
        d.text((ox + x - d.textlength(text, font=tiny) / 2, oy + y + r + 4), text, font=tiny, fill=EMBER if on else DIM)

    # the four encoders, the DATA wheel, the 16 pads
    for i in range(4):
        knob(36 + i * 72, 40, 26, "E%d" % (i + 1), str(i + 1))
    knob(340, 48, 36, "EDATA", "DATA")
    for i in range(16):
        on = "P%d" % (i + 1) in lit
        x, y = ox + 404 + (i % 4) * 44, oy + (i // 4) * 44
        d.rounded_rectangle([x, y, x + 40, y + 40], 6, fill=EMBER if on else "#2B2520", outline=EMBER if on else LINE)
        t = str(i + 1)
        d.text((x + (40 - d.textlength(t, font=tiny)) / 2, y + 11), t, font=tiny, fill=BG if on else DIM)

    # the soft keys, SHIFT and the page keys, encoders A and B, the keys around the transport
    for i in range(6):
        key(i * 64, 200, 58, 30, "F%d" % (i + 1))
    key(0, 250, 76, 30, "SHIFT")
    for i in range(6):
        key(92 + i * 82, 250, 76, 30, "K%d" % (i + 1))
    knob(30, 336, 22, "EA", "A")
    knob(96, 336, 22, "EB", "B")
    for i, n in enumerate(["LEFT", "MENU", "RIGHT"]):
        key(160 + i * 70, 310, 64, 28, n)
    for i, n in enumerate(["REC", "STOP", "PLAY"]):
        key(160 + i * 70, 346, 64, 28, n)
    key(400, 310, 64, 28, "HOME")
    key(400, 346, 64, 28, "ENTER")

    # the keyboard: two octaves, the keys that are played lit
    played = {int(c[1:]) % 24 for c in lit if c[0] == "N"}
    whites = [0, 2, 4, 5, 7, 9, 11]
    for i in range(15):
        note = (i // 7) * 12 + whites[i % 7]
        d.rounded_rectangle(
            [ox + i * 38, oy + 400, ox + i * 38 + 35, oy + 490],
            4,
            fill=EMBER if note % 24 in played and note < 24 else "#E9E2D6",
        )
    for i in range(14):
        if i % 7 not in (2, 6):
            note = (i // 7) * 12 + whites[i % 7] + 1
            d.rounded_rectangle(
                [ox + i * 38 + 26, oy + 400, ox + i * 38 + 47, oy + 455], 3, fill=EMBER if note in played else "#15110E"
            )
    d.text((ox, oy - 34), "THE DEVICE", font=small, fill=DIM)


# ---- the device as the emulator draws it: where its controls are, at its own size (1600 x 860) ---------------------
HW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "device.png")
HW_SCALE = 0.75
SCREEN = (112, 54, 352, 235)
WHITE = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17, 19, 21, 23, 24]
BLACK = {1: 548, 3: 619, 6: 759, 8: 829, 10: 900, 13: 1040, 15: 1110, 18: 1251, 20: 1321, 22: 1391}


def control_box(name):
    """The place of a control on the device: (x, y, w, h, kind)."""
    fixed = {
        "EDATA": (1002, 52, 136, 136, "knob"),
        "EA": (120, 442, 96, 96, "knob"),
        "EB": (290, 442, 96, 96, "knob"),
        "SHIFT": (40, 360, 84, 44, "key"),
        "ENTER": (340, 360, 84, 44, "key"),
        "RETURN": (40, 178, 50, 40, "key"),
        "HOME": (40, 230, 50, 40, "key"),
        "LEFT": (59, 598, 120, 52, "key"),
        "MENU": (193, 598, 120, 52, "key"),
        "RIGHT": (327, 598, 120, 52, "key"),
        "REC": (59, 668, 120, 70, "key"),
        "STOP": (193, 668, 120, 70, "key"),
        "PLAY": (327, 668, 120, 70, "key"),
    }
    if name in fixed:
        return fixed[name]
    if name[0] == "P":
        i = int(name[1:]) - 1
        return (1200 + (i % 4) * 92, 40 + (i // 4) * 92, 82, 82, "pad")
    if name[0] == "F":
        return (120 + (int(name[1:]) - 1) * 57, 314, 50, 28, "key")
    if name[0] == "K":
        return (480 + (int(name[1:]) - 1) * 120, 360, 84, 44, "key")
    if name in ("E1", "E2", "E3", "E4"):
        return (500 + (int(name[1:]) - 1) * 116, 52, 96, 96, "knob")
    # a key: the note, folded onto the two octaves the device has
    if name[0] == "N":
        k = (int(name[1:]) - 24) % 24
        if k in BLACK:
            return (BLACK[k], 452, 40, 255, "black")
        return (500 + WHITE.index(k) * 70.2, 712, 67, 142, "white")
    return None


def hardware_base():
    """The device with its screen dark and its pads unlit, at the size it has in the video."""
    im = Image.open(HW).convert("RGB")
    im.paste(im.crop((1282, 18, 1384, 132)), (1190, 18))  # (pad 1 was lit when the picture was taken: its glow goes)
    im.paste(im.crop((1160, 132, 1200, 224)), (1160, 40))
    # (… and so it is pad 2's face now: its number becomes a 1 again)
    im.paste(im.crop((1230, 46, 1252, 66)), (1206, 46))
    ImageDraw.Draw(im).text((1210, 47), "1", font=font(14), fill="#8E8A86")
    # (and the soft keys carried one page's captions: the display says what they are)
    for i in range(6):
        x = 120 + i * 57
        ImageDraw.Draw(im).rectangle([x + 3, 319, x + 47, 337], fill=im.getpixel((x + 25, 317)))
    for i in range(16):  # (the picture was taken with one kit's colours on the pads)
        x, y = 1200 + (i % 4) * 92, 40 + (i // 4) * 92
        pad = im.crop((x, y, x + 82, y + 82)).convert("L").point(lambda v: int(v * 0.8)).convert("RGB")
        im.paste(pad, (x, y))
    ImageDraw.Draw(im).rectangle([SCREEN[0], SCREEN[1], SCREEN[0] + SCREEN[2], SCREEN[1] + SCREEN[3]], fill="#0E0B09")
    return im.resize((int(1600 * HW_SCALE), int(860 * HW_SCALE)), Image.LANCZOS)


def hardware(im, ox, oy, lit, shot):
    """Draws the lit controls and the display onto the device at (ox, oy)."""
    k = HW_SCALE
    d = ImageDraw.Draw(im, "RGBA")
    im.paste(
        shot.resize((int(SCREEN[2] * k), int(SCREEN[3] * k)), Image.LANCZOS),
        (ox + int(SCREEN[0] * k), oy + int(SCREEN[1] * k)),
    )
    for name in lit:
        box = control_box(name)
        if not box:
            continue
        x, y, w, h, kind = box
        x0 = ox + x * k
        y0 = oy + y * k
        x1 = ox + (x + w) * k
        y1 = oy + (y + h) * k
        if kind == "pad":
            d.rounded_rectangle([x0 - 5, y0 - 5, x1 + 5, y1 + 5], 12, fill=(255, 138, 60, 70))
            d.rounded_rectangle([x0, y0, x1, y1], 8, fill=(255, 150, 70, 255))
            d.rounded_rectangle([x0 + 8, y0 + 8, x1 - 8, y1 - 8], 6, fill=(255, 196, 140, 255))
        elif kind == "knob":
            d.ellipse([x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=(255, 138, 60, 255), width=5)
            d.ellipse([x0 - 10, y0 - 10, x1 + 10, y1 + 10], outline=(255, 138, 60, 90), width=5)
        elif kind == "key":
            d.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], 8, fill=(255, 138, 60, 60))
            d.rounded_rectangle([x0, y0, x1, y1], 6, fill=(255, 138, 60, 150), outline=(255, 170, 110, 255), width=3)
        else:
            d.rounded_rectangle([x0, y0, x1, y1], 4, fill=(255, 138, 60, 235 if kind == "black" else 215))


# ---- a VIBE Box's controls, drawn here: a plain panel in this file's own colours, and no picture of the device ------
# (where the controls are in it is this file's own arrangement, for a clear picture, and not the device's)
BOX_AT = (40, 136)  # where the panel is in the video, and its size
BOX_SIZE = (1840, 664)
BOX_SCREEN = (40, 40, 1.5)  # the display in the panel, and how much larger than its own 480 x 320
BOX_KEYS = ("SHIFT", "RETURN", "HOME", "-", "+")
BOX_PLAY = ("REC", "STOP", "PLAY")


def box_place(name):
    """The place of a control in the drawn Box panel: (x, y, w, h, kind); a knob's x, y is its middle and w its
    radius. Encoders are "1".."4", "A", "B", "DATA"; the rest are the keys by their names."""
    if name in ("1", "2", "3", "4"):
        return (911 + (int(name) - 1) * 162, 112, 46, 0, "knob")
    if name == "DATA":
        return (1640, 128, 70, 0, "knob")
    if name in ("A", "B"):
        return (1559 + "AB".index(name) * 162, 462, 46, 0, "knob")
    if name in ("-", "+"):  # two small keys in the place of one
        return (1324 + "-+".index(name) * 78, 404, 68, 54, "key")
    if name in BOX_KEYS:
        return (838 + BOX_KEYS.index(name) * 162, 404, 146, 54, "key")
    if name in BOX_PLAY:
        return (838 + BOX_PLAY.index(name) * 162, 496, 146, 60, "key")
    if name[0] == "F":
        return (BOX_SCREEN[0] + (int(name[1:]) - 1) * 122, 546, 110, 46, "key")
    if name[0] == "K":
        return (838 + (int(name[1:]) - 1) * 162, 300, 146, 54, "key")
    raise KeyError(name)


# fmt: off
BOX_CONTROLS = (
    ["F%d" % n for n in range(1, 7)] + ["1", "2", "3", "4", "DATA"] + ["K%d" % n for n in range(1, 7)]
    + list(BOX_KEYS) + ["A", "B"] + list(BOX_PLAY)
)
# fmt: on


def box_knob(d, x, y, r, text, how, f):
    """An encoder. how: "" as it rests, "turn" a ring around it, "press" a filled disc."""
    if how == "turn":
        d.ellipse([x - r - 15, y - r - 15, x + r + 15, y + r + 15], outline="#7A4622", width=4)
        d.ellipse([x - r - 8, y - r - 8, x + r + 8, y + r + 8], outline=EMBER, width=5)
    d.ellipse(
        [x - r, y - r, x + r, y + r],
        fill=EMBER if how == "press" else "#15110E",
        outline=EMBER if how else "#6A584A",
        width=3,
    )
    d.line([x, y - r + 7, x, y - r / 3], fill=BG if how == "press" else EMBER if how else TEXT, width=5)
    # (the name stays where it is, clear of the ring, whether the knob is turned or not)
    d.text((x, y + r + 46), text, font=f, fill=EMBER if how else TEXT, anchor="ms")


def box_mark(d, x, y, r, alpha=255):
    """The finger mark: two rings and nothing inside them, so that what is under the finger stays seen."""
    d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], outline=(14, 11, 9, alpha), width=3)
    d.ellipse([x - r + 5, y - r + 5, x + r - 5, y + r - 5], outline=(14, 11, 9, alpha), width=3)
    d.ellipse([x - r, y - r, x + r, y + r], outline=(244, 235, 221, alpha), width=6)
    d.ellipse([x - r - 11, y - r - 11, x + r + 11, y + r + 11], outline=(244, 235, 221, alpha * 2 // 5), width=3)


def box_panel(im, ox, oy, lit, shot, taps=()):
    """Draws the Box panel at (ox, oy): the display with the firmware's picture, the controls, and those in `lit`
    lit - "E" + an encoder's name turned, "X" + its name pressed, a key by its name. taps: the finger marks on the
    display, each ("T<x>,<y>,<r>", the seconds it still has): it fades as it goes."""
    d = ImageDraw.Draw(im, "RGBA")
    f = font(22)
    k = BOX_SCREEN[2]
    d.rounded_rectangle([ox, oy, ox + BOX_SIZE[0], oy + BOX_SIZE[1]], 16, fill=PANEL, outline=LINE, width=2)
    sx, sy = ox + BOX_SCREEN[0], oy + BOX_SCREEN[1]
    d.rectangle([sx - 4, sy - 4, sx + int(480 * k) + 3, sy + int(320 * k) + 3], fill="#0A0807", outline=LINE, width=2)
    im.paste(shot.resize((int(480 * k), int(320 * k)), Image.LANCZOS), (sx, sy))
    for name in BOX_CONTROLS:
        x, y, w, h, kind = box_place(name)
        if kind == "knob":
            how = "press" if "X" + name in lit else "turn" if "E" + name in lit else ""
            box_knob(d, ox + x, oy + y, w, name, how, f)
        else:
            on = name in lit
            d.rounded_rectangle(
                [ox + x, oy + y, ox + x + w, oy + y + h],
                8,
                fill=EMBER if on else "#2A221D",
                outline=EMBER if on else "#4A3B31",
                width=2,
            )
            # (the minus sign, U+2212: the hyphen of the font is too short for a key)
            text = "\u2212" if name == "-" else name
            sign = font(30) if name in "-+" else f
            d.text((ox + x + w / 2, oy + y + h / 2), text, font=sign, fill=BG if on else TEXT, anchor="mm")
    # what it is, and how a turn, a press and a tap are told apart: one line along the bottom, the legend ending
    # where the keys end
    note = font(21, False)
    y = oy + 626
    what = "a drawing of the VIBE Box's controls, not a picture of the device"
    d.text((sx, y + 2), what, font=font(24, False), fill="#D9CBBB", anchor="ls")
    x = ox + 838 + 5 * 162 + 146
    for text, how in (("tapped", "tap"), ("pressed", "press"), ("turned", "turn")):
        x -= d.textlength(text, font=note)
        d.text((x, y), text, font=note, fill=DIM, anchor="ls")
        x -= 22
        if how == "tap":
            d.ellipse([x - 9, y - 16, x + 9, y + 2], outline=TEXT, width=3)
        elif how == "press":
            d.ellipse([x - 9, y - 16, x + 9, y + 2], fill=EMBER)
        else:
            d.ellipse([x - 9, y - 16, x + 9, y + 2], outline=EMBER, width=3)
        x -= 48
    for name, left in taps:
        x, y, r = (int(v) for v in name[1:].split(","))
        box_mark(d, sx + x * k, sy + y * k, r, int(255 * min(1.0, left / 0.2)))


def wrap(d, text, f, width):
    lines = []
    line = ""
    for word in text.split():
        if d.textlength((line + " " + word).strip(), font=f) > width and line:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    return lines + [line]


def render(take, tail=1.5, to=None, sound=None):
    """A take becomes a video. In this order: the take is played to the firmware (a picture of the display a frame,
    and the sound); the page that stays the same is drawn; ffmpeg is started; then every frame is drawn - the
    caption, the lit controls, the display - and handed to ffmpeg; the pictures are deleted.
    to: the folder of the finished video, if it is not videos/. sound: an ffmpeg filter for the sound, if it is not
    to go into the video as the firmware made it."""
    # ---- an empty folder for the pictures
    out = os.path.join(ROOT, "out", "video", take.name)
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith(".png"):
            os.remove(os.path.join(out, f))

    # ---- the take as a script for the SDK's wasmtest: its events, and a picture for every frame of the video
    end = take.t + tail
    take.captions[-1][1] = end
    first = int(take.start * FPS)
    frames = int(end * FPS) - first
    steps = [{"t": round(t, 4), "ev": ev} for t, ev in take.events]
    steps += [{"t": round((first + k) / FPS, 4), "shot": "f%05d" % k} for k in range(frames)]
    steps.sort(key=lambda s: s["t"])
    script = os.path.join(out, "script.json")
    json.dump({"seconds": round(end + 0.2, 2), "steps": steps}, open(script, "w"))
    print(take.name, "- playing %d s to the firmware, %d pictures" % (end, frames))
    subprocess.run(
        ["node", os.path.join(SDK, "tools", "wasmtest.mjs"), WASM, script, out], check=True, stdout=subprocess.DEVNULL
    )

    # ---- what every frame shares: the title, the device (a photograph of it, if there is one) or a panel
    real = os.path.exists(HW)
    base = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(base)
    corner = take.label or "SFX FORGE  ·  " + take.title
    d.text((W - 60 - d.textlength(corner, font=font(24, False)), 62), corner, font=font(24, False), fill=DIM)
    if take.box:  # the Box panel, with the display in it, is drawn frame by frame
        pass
    elif real:  # the device, and its display again, larger
        base.paste(hardware_base(), (40, 140))
        d.rounded_rectangle([1262, 140, 1880, 566], 12, fill=PANEL, outline=LINE, width=2)
        d.text((1274, 574), "THE DISPLAY", font=font(18), fill=DIM)
    else:
        d.rounded_rectangle([52, 142, 1268, 958], 14, fill=PANEL, outline=LINE, width=2)
    big = font(54)
    cap = font(40, False)
    now = font(40)
    hint = font(22, False)

    # ---- ffmpeg takes the frames as raw pictures on its input, and the sound from the file wasmtest wrote
    os.makedirs(to or VIDEOS, exist_ok=True)
    mp4 = os.path.join(to or VIDEOS, take.name + ".mp4")
    # fmt: off
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
            "-r", str(FPS), "-i", "-", "-ss", "%.3f" % (first / FPS), "-i", os.path.join(out, "audio.wav"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast",
        ]
        + (["-af", sound] if sound else [])
        + ["-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", mp4],
        stdin=subprocess.PIPE,
    )
    # fmt: on

    # ---- frame by frame: the caption and the controls that are lit at this moment, then the picture
    last = ""
    for k in range(frames):
        t = (first + k) / FPS
        im = base.copy()
        d = ImageDraw.Draw(im)
        shot = Image.open(os.path.join(out, "f%05d.png" % k)).convert("RGB")
        chapter = ""
        text = ""
        for t0, t1, c, x in take.captions:
            if t0 <= t < t1:
                chapter = c
                text = x
        lit = set()
        label = ""
        for t0, t1, controls, what in take.hits:
            if t0 <= t < t1:
                lit |= controls
                label = what
        if label:
            last = label

        # the chapter; the device with its lit controls and the display; what is pressed NOW; the caption
        d.text((60, 44), chapter, font=big, fill=EMBER)
        if take.box:  # the panel over the whole width; under it what is pressed NOW, on one line, and the caption
            taps = [(c, t1 - t) for t0, t1, cs, _ in take.hits if t0 <= t < t1 for c in cs if c[0] == "T"]
            box_panel(im, BOX_AT[0], BOX_AT[1], lit - {c for c, _ in taps}, shot, taps)
            d = ImageDraw.Draw(im)
            if label or last:
                d.text((80, 868), "NOW", font=hint, fill=DIM, anchor="ls")
            d.text((154, 868), label or last, font=now, fill=TEXT if label else "#5A4A3E", anchor="ls")
            for n, line in enumerate(wrap(d, text, cap, 1760)[:2]):
                d.text((80, 906 + n * 54), line, font=cap, fill=TEXT)
        elif real:
            hardware(im, 40, 140, lit, shot)
            im.paste(shot.resize((600, 400), Image.LANCZOS), (1271, 153))
            d = ImageDraw.Draw(im)
            d.text((1274, 640), "NOW", font=hint, fill=DIM)
            for n, line in enumerate(wrap(d, label or last, now, 600)[:2]):
                d.text((1274, 672 + n * 50), line, font=now, fill=TEXT if label else "#5A4A3E")
            for n, line in enumerate(wrap(d, text, cap, 1800)[:2]):
                d.text((60, 842 + n * 54), line, font=cap, fill=TEXT)
        else:
            im.paste(shot.resize((1200, 800), Image.NEAREST), (60, 150))
            device(d, 1310, 190, lit)
            d.text((1310, 720), "NOW", font=hint, fill=DIM)
            d.text((1310, 752), label or last, font=now, fill=TEXT if label else "#5A4A3E")
            for n, line in enumerate(wrap(d, text, cap, 1800)[:2]):
                d.text((60, 964 + n * 48), line, font=cap, fill=TEXT)
        d.rectangle([0, H - 6, int(W * k / max(1, frames - 1)), H], fill=EMBER)
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    ff.wait()

    # ---- the pictures are not kept
    for f in os.listdir(out):
        if f.endswith(".png"):
            os.remove(os.path.join(out, f))
    print("wrote", mp4)


# ---- video 1: what it can do ---------------------------------------------------------------------------------------
def tour():
    v = Take("sfx-forge-tour", "the feature tour")
    v.say("SFX FORGE", "Sound effects, instruments and adaptive music for games - all synthesized, on VIBE FM.")
    v.wait(3.5)

    v.say("SOUND EFFECTS", "The SFX kit: sixteen synthesized sound effects, one on each pad.")
    for n in (1, 5, 9, 10, 13, 15, 8, 4):
        v.pad(n, gap=0.75)
    v.wait(0.6)

    v.say("MUTATE", "F2 MUTATE: one key, and every value moves a little. A new variation each time. F3 takes one back.")
    v.pad(9, "PAD 9  LASER", gap=0.9)
    for _ in range(4):
        v.btn("F2", "F2  MUTATE", gap=1.0)
    v.btn("F3", "F3  UNDO", gap=1.2)

    v.say(
        "SHAPE IT",
        "A sound page is one picture with a knob's value in each corner. Turn a knob and it is written large.",
    )
    v.btn("K1", "K1  SOUND: the next page", gap=0.8)
    v.turn("2", 45, "KNOB 2  FM DEPTH", 1.4)
    v.pad(9, gap=0.9)
    v.btn("K1", "K1  again: FILTER", gap=0.8)
    v.turn("1", -45, "KNOB 1  CUTOFF", 1.6)
    v.pad(9, gap=0.9)
    v.btn("K2", "K2  ENV", gap=0.8)
    v.turn("2", 30, "KNOB 2  DECAY", 1.4)
    v.pad(9, gap=1.2)

    v.say("FIVE ENGINES", "Five engines make the sounds: IMPACT, UI BLIP, SCI-FI FM, FOLEY and WAVETABLE.")
    v.btn("K1", "K1  SOUND", gap=0.7)
    for _ in range(4):
        v.turn("1", 1, "KNOB 1  ENGINE", 0.25, after=0.15)
        v.pad(9, gap=0.9)
    v.turn("1", 1, "KNOB 1  ENGINE", 0.25, after=0.4)

    v.say("INSTRUMENTS", "SHIFT + ENTER changes kit. The MUSIC kit is a band: drums, FM bass, FM keys, brass, strings.")
    v.shift_btn("ENTER", "SHIFT + ENTER  the MUSIC kit", gap=1.2)
    for n in (3, 2, 13, 7):
        v.pad(n, gap=0.7)
    v.say("INSTRUMENTS", "The keys play the selected sound in tune - any sound is an instrument.")
    v.pad(8, "PAD 8  FM KEYS", gap=0.8)
    for note in (64, 67, 69, 71, 74, 71, 69, 67):
        v.key(note, hold=0.25, gap=0.3)
    v.pad(16, "PAD 16  STRINGS", gap=0.9)
    for note in (52, 55, 59):
        v.events.append((v.t, [9, note, 1, 0.8]))
        v.events.append((v.t + 1.8, [9, note, 0, 0]))
    v.hit(["N52", "N55", "N59"], "KEYS  a chord", 1.8)
    v.wait(2.8)

    v.say(
        "THE SEQUENCER",
        "K5: the sequencer. LOOP in the top line: PLAY repeats one pattern. LEFT and RIGHT choose it - G is empty.",
    )
    v.btn("K5", "K5  SEQ", gap=1.4)
    for k in range(6):
        v.btn("RIGHT", "RIGHT  pattern " + "BCDEFG"[k], gap=0.3)
    v.wait(0.9)
    v.say(
        "THE SEQUENCER",
        "The pads are the sixteen steps of the selected sound. A row is a beat. F3 FILL: every fourth step, then "
        "every second.",
    )
    v.shift_pad(3, "SHIFT + PAD 3  select KICK")
    v.btn("F3", "F3  FILL", gap=0.8)
    v.shift_pad(2, "SHIFT + PAD 2  select SNARE")
    v.pad(5, "PAD 5  step 5", gap=0.5)
    v.pad(13, "PAD 13  step 13", gap=0.5)
    v.shift_pad(13, "SHIFT + PAD 13  select HI-HAT")
    v.btn("F3", "F3  FILL", gap=0.5)
    v.btn("F3", "F3  FILL again", gap=0.6)
    v.btn("PLAY", "PLAY", gap=2.4)
    v.say("THE SEQUENCER", "Hold a step and play a key: the step plays that note. Height is velocity.")
    v.shift_pad(7, "SHIFT + PAD 7  select FM BASS")
    for n, note in ((1, 40), (4, 40), (7, 43), (11, 45), (14, 47)):
        v.pad_key(n, note, gap=0.9)
    v.wait(2.0)
    v.say("THE SEQUENCER", "F2 UNDO takes the last edits back - here the bass line. F2 again brings them back.")
    v.btn("F2", "F2  UNDO", gap=2.6)
    v.btn("F2", "F2  again: REDO", gap=3.0)
    v.say(
        "THE SEQUENCER",
        "SHIFT + F6: a finer grid for this pattern - 1/32; pressed again, 1/64. SHIFT + LEFT and RIGHT show its "
        "other steps, sixteen at a time. A hi-hat roll.",
    )
    v.shift_pad(13, "SHIFT + PAD 13  select HI-HAT")
    v.shift_btn("F6", "SHIFT + F6  grid 1/32", gap=1.8)
    # (the frame was on step 14 of 16, so it showed the second half)
    v.shift_btn("LEFT", "SHIFT + LEFT  steps 1-16", gap=1.2)
    v.shift_btn("RIGHT", "SHIFT + RIGHT  steps 17-32", gap=1.2)
    for n in (10, 11, 12, 14, 15, 16):
        v.pad(n, "PAD %d  step %d" % (n, 16 + n), gap=0.4)
    v.wait(3.4)
    v.btn("STOP", "STOP", gap=0.6)

    v.say(
        "THE SONG",
        "K5 again: the song. SONG in the top line: PLAY plays the arrangement, the patterns in order. F1 changes "
        "LOOP and SONG.",
    )
    v.btn("K5", "K5  again: SONG", gap=1.4)
    v.pad(1, "PAD 1  pattern A", gap=1.4)
    v.turn("3", -50, "KNOB 3  INTENSITY", 1.2)
    v.say("LAYERS", "INTENSITY is what the game sends. At zero, only the kick plays.")
    v.btn("PLAY", "PLAY", gap=4.2)
    v.say(
        "LAYERS", "As it rises the band comes in: hat, bass, snare, strings, keys, brass, bells. One song, many moods."
    )
    v.turn("3", 50, "KNOB 3  INTENSITY", 11.0, after=3.5)

    v.say("AUTOMATION", "K5 a third time: automation. Any knob can have a lane - here the bass's filter.")
    v.btn("K5", "K5  again: AUTO", gap=0.9)
    v.shift_pad(7, "SHIFT + PAD 7  select FM BASS")
    v.pad(1, "PAD 1  a point", gap=0.5)
    v.turn("2", -45, "KNOB 2  VALUE", 1.0)
    v.pad(16, "PAD 16  a point", gap=0.5)
    v.turn("2", 35, "KNOB 2  VALUE", 1.0)
    v.btn("F3", "F3  RAMP", gap=4.0)

    v.say("THE MIXER", "K4 twice: a fader and a pan for every sound. The pads mute; SHIFT + pad solos.")
    v.btn("K4", "K4  FX", gap=0.5)
    v.btn("K4", "K4  again: MIX", gap=1.2)
    v.pad(8, "PAD 8  mute FM KEYS", gap=2.0)
    v.pad(8, "PAD 8  unmute", gap=1.0)
    v.shift_pad(7, "SHIFT + PAD 7  solo FM BASS", gap=2.4)
    v.btn("F4", "F4  ALL ON", gap=1.4)
    v.say("MASTER EFFECTS", "K4 again: the delay drawn as its echoes, the reverb as its fading.")
    v.btn("K4", "K4  again: MASTER", gap=1.0)
    v.turn("2", 35, "KNOB 2  FEEDBACK", 1.6)
    v.turn("3", 28, "KNOB 3  ROOM SIZE", 1.6, after=2.0)

    v.say(
        "IN THE GAME",
        "The game runs the same engine. It sends intensity and cues; SFX FORGE sends sounds and the song.",
    )
    v.btn("K6", "K6  LINK", gap=1.0)
    for value in list(range(127, 20, -6)) + list(range(20, 128, 5)):
        v.midi(0xB1, 14, value)
        v.wait(0.16)
    v.wait(2.0)
    v.btn("STOP", "STOP", gap=1.0)
    v.say("SFX FORGE", "Open source, GPL-3.0-or-later. The manual and a one-page cheat sheet are in the repository.")
    v.wait(4.0)
    return v


# ---- video 2: a song, played in like on a groovebox - every key that is pressed is in the picture ------------------
STEP = 0.125  # a step at 120 BPM
# a hand is never on the grid: 26-45 ms behind, still its step
LATE = (0.030, 0.042, 0.026, 0.038, 0.034, 0.045, 0.028, 0.040)


def song():
    v = Take("sfx-forge-build-a-song", "building a song")
    v.say(
        "BUILD A SONG",
        "A song from nothing, played in like on a groovebox. Everything is on the four K5 pages: SEQ, SONG, AUTO and "
        "PERFORM.",
    )
    v.wait(4.0)

    v.say(
        "A NEW SONG", "K5 twice: the SONG page. F4 NEW asks first; pressed again, the song is empty. The sounds stay."
    )
    v.btn("K5", "K5  SEQ", gap=1.0)
    v.btn("K5", "K5  again: SONG", gap=1.8)
    v.btn("F4", "F4  NEW", gap=1.3)
    v.btn("F4", "F4  again: yes", gap=2.8)

    v.say(
        "LOOP",
        "K5 three times more, past AUTO and PERFORM: SEQ, pattern A. LOOP in the top line says what PLAY will do: "
        "repeat this one pattern.",
    )
    v.btn("K5", "K5  again: AUTO", gap=0.8)
    v.btn("K5", "K5  again: PERFORM", gap=0.8)
    v.btn("K5", "K5  again: SEQ", gap=4.0)

    v.say(
        "REC + PLAY",
        "REC, then PLAY: pattern A goes round to a click, and the pads are the drum kit. What you play is recorded.",
    )
    v.btn("REC", "REC", gap=1.8)
    t0 = v.t  # the bar line: PLAY is pressed here, a bar is 2 seconds
    v.btn("PLAY", "PLAY", gap=0.05)
    hits = [0]

    # the moment of a step of a bar, a little late as a hand is
    def live(bar, step):
        hits[0] += 1
        v.t = max(v.t, t0 + bar * 2.0 + step * STEP + LATE[hits[0] % len(LATE)])

    # The velocities below (drum and play, vel=...): a new song has every fader at 100 and the sum saturates softly,
    # so the take is played as softly as the factory song is mixed.
    def drum(bar, step, pad, name, vel=0.9):
        live(bar, step)
        v.events.append((v.t, [1, pad - 1, 1, vel]))
        v.events.append((v.t + 0.07, [1, pad - 1, 0, 0]))
        v.hit(["P%d" % pad], "PAD %d  %s" % (pad, name), 0.22)

    def play(bar, step, note, vel=0.9, hold=0.09):
        live(bar, step)
        v.events.append((v.t, [9, note, 1, vel]))
        v.events.append((v.t + hold, [9, note, 0, 0]))
        v.hit(["N%d" % note], "KEY  " + NOTE[note % 12] + str(note // 12 - 1), max(0.22, hold))

    def until(bar):
        v.t = max(v.t, t0 + bar * 2.0 - 0.02)

    # just after the next bar line: what is chosen now waits a whole bar
    def after_bar_line():
        n = int((v.t - t0) / 2.0) + 1
        v.t = t0 + n * 2.0 + 0.2
        return n

    v.say("1  THE KICK", "The kick, on every beat - pad 3. Each hit lands on the step it is nearest.")
    for step in (0, 4, 8, 12):
        drum(1, step, 3, "KICK", vel=0.6)
    until(2)
    v.say("1  THE KICK", "It loops. One more hit, softer, just before beat three: how hard you play is recorded too.")
    drum(2, 7, 3, "KICK", vel=0.3)
    until(3)

    v.say("2  THE SNARE", "The snare on two and four - pad 2. The tiles show the sound you played last.")
    for step in (4, 12):
        drum(3, step, 2, "SNARE")
    v.say("2  THE SNARE", "SHIFT + REC turns the click off, and on again - also while it records.")
    until(4.0)
    v.shift_btn("REC", "SHIFT + REC  click off", gap=0.3)
    until(4.5)

    v.say("3  THE HI-HAT", "The hi-hat - pad 13: every second step, leaning on the off-beat.")
    until(5)
    for k, step in enumerate(range(0, 16, 2)):
        drum(5, step, 13, "HI-HAT", vel=0.55 if k % 2 else 0.35)
    until(6.5)

    v.say("4  A WRONG NOTE", "A slip: one hat too many, on step 6. It is recorded like every other hit.")
    drum(7, 5, 13, "HI-HAT  (a slip)", vel=0.55)
    v.hits[-1] = (v.hits[-1][0], v.hits[-1][0] + 0.8) + v.hits[-1][2:]
    v.t = t0 + 7 * 2.0 + 1.3
    v.say(
        "4  ERASE",
        "While REC plays, F4 is ERASE. Tap it as the step passes and that step goes. Held, it erases for as long as "
        "it is held.",
    )
    v.t = t0 + 8 * 2.0 + 5 * STEP + 0.02  # step 6 of the next round, as it sounds
    v.hold_btn("F4", "F4  ERASE", 0.07)
    until(9.5)

    v.say(
        "5  UNDO",
        "F2 UNDO takes the whole take back: everything played since REC and PLAY. Pressed again, it brings it back.",
    )
    v.btn("F2", "F2  UNDO", gap=0.1)
    until(10.75)
    v.btn("F2", "F2  again: REDO", gap=0.1)
    until(12)

    v.say("6  THE BASS", "SHIFT + a pad selects a sound without playing it in. Now the keys record: the bass line.")
    v.shift_pad(7, "SHIFT + PAD 7  select FM BASS", gap=0.5)
    until(13)
    for step, note in ((0, 28), (3, 28), (5, 40), (7, 28), (8, 31), (10, 33), (13, 35), (14, 38)):
        play(13, step, note, vel=0.7 if note >= 40 else 0.45)
    until(15)

    v.say(
        "7  THE TUNE",
        "The melody, on FM KEYS, played lightly over the loop - one pass. A new song has every fader up: the hands "
        "do the balance.",
    )
    v.shift_pad(8, "SHIFT + PAD 8  select FM KEYS", gap=0.5)
    until(16)
    for step, note in ((2, 64), (3, 67), (6, 69), (9, 67), (11, 64), (14, 62)):
        play(16, step, note, vel=0.25)
    until(18)

    v.say(
        "8  THE STRINGS",
        "Two long notes on the strings, played softly. A held sound holds until its next note, or the bar's end.",
    )
    v.shift_pad(16, "SHIFT + PAD 16  select STRINGS", gap=0.5)
    until(19)
    play(19, 0, 52, vel=0.3, hold=0.8)
    play(19, 8, 50, vel=0.3, hold=0.8)
    until(21)

    v.say(
        "9  BY HAND",
        "REC off: the pads are the sixteen steps again. Add one - the hat at the end of the bar - or fix a note.",
    )
    v.btn("REC", "REC  off", gap=1.0)
    v.shift_pad(13, "SHIFT + PAD 13  select HI-HAT", gap=1.0)
    v.pad(16, "PAD 16  step 16", gap=1.6)
    v.say("9  BY HAND", "Knob 4 is a step's LENGTH: the strings let go after seven steps, before the next chord.")
    v.shift_pad(16, "SHIFT + PAD 16  select STRINGS", gap=1.0)
    v.turn("1", -15, "KNOB 1  STEP: to step 1", 0.8)  # (the frame was on step 16, from the hat)
    v.turn("4", 7, "KNOB 4  LENGTH", 1.0)
    v.turn("1", 8, "KNOB 1  STEP: to step 9", 0.8)
    v.turn("4", 7, "KNOB 4  LENGTH", 1.0, after=2.5)

    v.say(
        "10  A SECOND PATTERN",
        "F5 COPY puts pattern A into the next empty one, B, and goes there. B takes over on the bar line.",
    )
    after_bar_line()
    v.btn("F5", "F5  COPY: A into B", gap=2.6)
    v.say(
        "10  A SECOND PATTERN",
        "Hold a step and play a key to change its note: the bass answers in B. A stays as it was.",
    )
    v.shift_pad(7, "SHIFT + PAD 7  select FM BASS", gap=1.0)
    v.pad_key(9, 33, gap=1.1)
    v.pad_key(12, 45, gap=1.1)
    v.pad(15, "PAD 15  step off", gap=1.0)
    v.pad_key(14, 31, gap=2.5)

    v.say(
        "10  A FINER GRID",
        "Each pattern has its own grid. SHIFT + F6 makes B's finer: 1/32, thirty-two steps in the bar. Every step "
        "keeps its moment; it sounds as before.",
    )
    v.shift_pad(13, "SHIFT + PAD 13  select HI-HAT", gap=1.4)
    v.shift_btn("F6", "SHIFT + F6  grid 1/32", gap=4.0)
    v.say(
        "10  A FINER GRID",
        "The pads are sixteen steps at a time: SHIFT + LEFT and RIGHT show the bar's other half. In steps 17 to 32, "
        "five more make the last beat a hi-hat roll.",
    )
    # (the frame was on step 14 of 16, so it showed the second half)
    v.shift_btn("LEFT", "SHIFT + LEFT  steps 1-16", gap=2.0)
    v.shift_btn("RIGHT", "SHIFT + RIGHT  steps 17-32", gap=2.0)
    # (the hat was on steps 25, 29 and 31 of the 32: now on every one from 25)
    for n in (10, 11, 12, 14, 16):
        v.pad(n, "PAD %d  step %d" % (n, 16 + n), gap=0.7)
    v.wait(5.0)

    v.say(
        "11  LEFT AND RIGHT",
        "LEFT and RIGHT choose the pattern. While it plays the change waits for the bar line: B>A in the top line.",
    )
    after_bar_line()
    v.btn("LEFT", "LEFT  pattern A", gap=0.1)
    after_bar_line()
    v.wait(1.8)
    v.say("11  LEFT AND RIGHT", "The loop never stops: A plays its bar out, then B goes round.")
    after_bar_line()
    v.btn("RIGHT", "RIGHT  pattern B", gap=0.1)
    after_bar_line()
    v.wait(1.6)

    v.say(
        "12  THE ARRANGEMENT",
        "K5 again: SONG. SHIFT + a pattern's pad adds a bar - A, A, A, B. The row of letters is the song's order.",
    )
    v.btn("K5", "K5  again: SONG", gap=1.6)
    for n in (1, 1, 1, 2):
        v.shift_pad(n, "SHIFT + PAD %d  add pattern %s" % (n, "AB"[n - 1]), gap=1.0)
    v.wait(1.6)
    v.say(
        "12  TO SONG",
        "F1 TO SONG: the top line says SONG now. It plays the bars in their order instead of one pattern round and "
        "round.",
    )
    after_bar_line()
    v.btn("F1", "F1  TO SONG", gap=0.1)
    after_bar_line()
    v.wait(8.2)

    v.say(
        "13  THE FINISHED SONG",
        "Chorus, breakdown and turnaround are made the same way. SHIFT + F4 DEMO, pressed twice, brings the "
        "finished song.",
    )
    v.shift_btn("F4", "SHIFT + F4  DEMO", gap=1.4)
    v.shift_btn("F4", "SHIFT + F4  again: yes", gap=4.5)

    v.say("14  LAYERS", "Each instrument has a LAYER mark. Knob 4 sets it for the selected sound - here the brass.")
    # (the hi-hat was selected, sound 13, from the finer grid: brass is 6)
    v.turn("DATA", -7, "DATA  select BRASS", 0.6, after=0.6)
    v.turn("4", -20, "KNOB 4  LAYER", 1.2)
    v.turn("4", 20, "KNOB 4  LAYER", 1.2, after=0.8)
    v.say("14  LAYERS", "INTENSITY at zero: only the kick. A game raises it and the band comes in.")
    v.turn("3", -50, "KNOB 3  INTENSITY", 1.2, after=3.5)
    v.turn("3", 50, "KNOB 3  INTENSITY", 9.0, after=2.0)

    v.say("15  AUTOMATION", "K5 again: AUTO. Two points on the bass's filter and F3 RAMP - a sweep through the bar.")
    v.btn("K5", "K5  again: AUTO", gap=1.0)
    v.shift_pad(7, "SHIFT + PAD 7  select FM BASS", gap=1.0)
    v.pad(1, "PAD 1  a point", gap=0.6)
    v.turn("2", -45, "KNOB 2  VALUE", 1.0)
    v.pad(16, "PAD 16  a point", gap=0.6)
    v.turn("2", 35, "KNOB 2  VALUE", 1.0)
    v.btn("F3", "F3  RAMP", gap=4.0)

    # PERFORM. It comes in with the song playing in its order, pattern A shown, FM BASS selected, nothing muted, and
    # leaves the same way: LOOP is SONG again, the pattern A, the pads STEPS, and FM BASS is the pad muted last.
    v.say(
        "16  PERFORM",
        "K5 once more: PERFORM. The whole pattern as one grid: a row for each sound, a cell for each step, brighter "
        "the harder it plays.",
    )
    v.btn("K5", "K5  again: PERFORM", gap=3.0)
    v.say(
        "16  PERFORM",
        "SHIFT + F1 TO LOOP: one pattern goes round. F4 PATTERN: pads 1 to 8 are the patterns. D takes over on the "
        "bar line, and the playhead crosses the grid.",
    )
    # (the song is in a bar of pattern C as LOOP is chosen: C goes round until D takes over)
    v.shift_btn("F1", "SHIFT + F1  TO LOOP", gap=0.9)
    v.btn("F4", "F4  PATTERN", gap=0.5)
    v.pad(4, "PAD 4  pattern D", gap=0.1)
    after_bar_line()
    v.wait(2.0)
    v.say(
        "16  MUTES",
        "F3 MUTES: a pad drops its sound - the hi-hat, then the bass. Its row turns grey, with an M. The pad again "
        "brings it back.",
    )
    v.btn("F3", "F3  MUTES", gap=0.8)
    v.pad(13, "PAD 13  mute HI-HAT", gap=1.6)
    v.pad(7, "PAD 7  mute FM BASS", gap=2.2)
    v.pad(13, "PAD 13  HI-HAT again", gap=1.2)
    v.pad(7, "PAD 7  FM BASS again", gap=1.6)
    v.say(
        "16  STEPS",
        "Pattern A again, then F1 STEPS: the pads are the steps of the selected sound, framed in white. SHIFT + F1 "
        "TO SONG: the song goes on in its order.",
    )
    v.btn("F4", "F4  PATTERN", gap=0.6)
    v.pad(1, "PAD 1  pattern A", gap=0.1)
    after_bar_line()
    v.wait(0.6)
    v.btn("F1", "F1  STEPS", gap=1.4)
    v.shift_btn("F1", "SHIFT + F1  TO SONG", gap=2.4)

    v.say("17  THE MIX", "K4 twice: the mixer. DATA selects, knob 1 is the fader, knob 2 the pan.")
    v.btn("K4", "K4  FX", gap=0.5)
    v.btn("K4", "K4  again: MIX", gap=1.2)
    v.turn("DATA", 1, "DATA  select FM KEYS", 0.4, after=0.8)
    v.turn("1", -10, "KNOB 1  VOLUME", 1.2)
    v.turn("1", 10, "KNOB 1  VOLUME", 1.2)
    v.turn("2", 20, "KNOB 2  PAN", 1.2, after=2.0)

    v.say(
        "18  KEEP IT, SEND IT",
        "F6 SAVE keeps the song. On the SONG page, F5 SEND gives it and its instruments to the game.",
    )
    v.btn("K5", "K5  SEQ", gap=0.5)
    v.btn("K5", "K5  again: SONG", gap=1.0)
    v.btn("F6", "F6  SAVE", gap=2.6)
    v.btn("F5", "F5  SEND", gap=3.0)

    v.say(
        "THE SONG",
        "That is the whole of it: played in, erased, undone, copied, arranged, layered, automated, performed, mixed.",
    )
    v.wait(14.0)
    v.btn("STOP", "STOP", gap=1.0)
    v.say("SFX FORGE", "Open source, GPL-3.0-or-later. The manual and a one-page cheat sheet are in the repository.")
    v.wait(4.0)
    return v


# ---- a test: ten seconds with a VIBE Box's controls only -----------------------------------------------------------
def box_tile(n):
    """The middle of tile n (1..16) of the 4 x 4 on SEQ, AUTO, SONG and MIX, in the display's pixels: the layout of
    sfx-forge/fw_events.h (TILE_X 12, TILE_PX 59, TILE_W 55; CY 58, TILE_PY 58, TILE_H 54), as tests/check-box.mjs
    taps it."""
    return (12 + ((n - 1) % 4) * 59 + 27, 58 + ((n - 1) // 4) * 58 + 27)


def boxtest():
    # Each move is one that tests/check-box.mjs proves: SHIFT + DATA pressed is the kit key (the MUSIC kit, the one
    # the song's pages work on, so that the sound keeps its name from page to page); DATA turned selects a sound and
    # DATA pressed plays it on a sound page; K5 once is SEQ, where a tap on a tile switches that step of the selected
    # sound; K4 twice is MIX, where encoder 1 pressed is the selected sound's mute, as DATA pressed is.
    v = Take("boxtest", "with a VIBE Box's controls", box=True)
    v.say("NO PADS, NO KEYS", "A sound page. DATA turned selects a sound, DATA pressed plays it.")
    v.wait(0.3)  # (not shown: the kit key, and the time its name is on the display)
    v.events += [(v.t, [3, BUTTON["SHIFT"], 1]), (v.t + 0.06, [3, PUSH["DATA"], 1])]
    v.events += [(v.t + 0.06 + PRESS, [3, PUSH["DATA"], 0]), (v.t + 0.2, [3, BUTTON["SHIFT"], 0])]
    v.wait(2.7)
    v.begin()
    v.wait(1.0)
    for _ in range(2):
        v.turn("DATA", 1, "DATA  turned", 0.3, after=0.25)
        v.push("DATA", "DATA  pressed", gap=0.85)
    v.say("NO PADS, NO KEYS", "K5: the sequencer. A tap on a tile does what a pad did: it turns that step on or off.")
    v.btn("K5", "K5  SEQ", gap=0.8)
    v.tap(*box_tile(6), label="TAP  step 6", gap=1.15)
    v.say("NO PADS, NO KEYS", "K4: the effects. K4 again: the mixer.")
    v.btn("K4", "K4  FX", gap=0.5)
    v.btn("K4", "K4  again: MIX", gap=0.9)
    v.say("NO PADS, NO KEYS", "Encoder 1 pressed, or DATA pressed, mutes the selected sound.")
    v.push("1", "ENCODER 1  pressed: mute", gap=1.6)
    v.t = round(v.t, 3)  # (the sum of the waits is a hair off a whole frame, and that would cost the last one)
    return v


# ---- the take without pads: 38 seconds with a VIBE Box's controls only ---------------------------------------------
# where LOOP / SONG is in the top line of the song's pages (sfx-forge/fw_events.h: the pill; tests/check-box.mjs taps
# it there)
BOX_PILL = (343, 17)


def box():
    # Every move is proven by tests/check-box.mjs or was read in the firmware's source (fw_softkeys.h, fw_pages.h,
    # fw_sequencer.h, fw_events.h), and what the captions say was read from frames of this take.
    # The firmware starts on the first sound page, in the SFX kit, with sound 1 selected.
    # The line top right says where it ran: the SDK's wasmtest, which plays a firmware without a browser and without
    # a device.
    v = Take(
        "sfx-forge-box",
        "played with only the controls a VIBE Box has",
        box=True,
        label="SFX FORGE 1.8.0 in the SDK's offline player (wasmtest)  ·  with only a VIBE Box's controls",
    )

    def at(t):
        """The take goes on at this second: the moves on the music keep to its bars."""
        assert t >= v.t - 1e-6, (t, v.t)
        v.t = t

    # DATA pressed plays the selected sound (it sounds as DATA comes up); DATA turned one click is the next sound.
    # Five of them, one every 1.2 seconds. The first page stands for a second before anything is pressed.
    v.say("SOUND EFFECTS", "At the start: the sound effects. Turn DATA to a sound, press DATA, and it plays.")
    v.wait(0.9)
    v.push("DATA", "DATA  pressed", gap=0.75)
    for n in range(4):
        if n == 2:
            v.say(
                "SOUND EFFECTS",
                "Sixteen sound effects, all synthesized, with only the controls a VIBE Box has: no pads, no keys.",
            )
        v.turn("DATA", 1, "DATA  turned", 0.25, after=0.2)
        v.push("DATA", "DATA  pressed", gap=0.75)

    # One click back is sound 4 (it is the cowbell's number in the other kit: see below). F2 changes the sound and
    # plays it itself, and so does F3 (soft_sound in sfx-forge/fw_softkeys.h). F3 changes the sound with the one kept
    # before the last F2: after two F2 that is the first variation. The display writes UNDO where the name is for
    # 2.25 s (say, fw_edit.h): DATA pressed plays the sound once more in that time, and K5 comes after it.
    v.turn("DATA", -1, "DATA  turned back", 0.25, after=0.2)
    v.push("DATA", "DATA  pressed", gap=1.2)
    v.say("MUTATE", "F2 MUTATE: a new variation of the sound, and it plays. F3 UNDO: back to the one before.")
    v.btn("F2", "F2  MUTATE", gap=1.0)
    v.btn("F2", "F2  MUTATE", gap=1.0)
    v.btn("F3", "F3  UNDO", gap=1.0)
    v.push("DATA", "DATA  pressed: it plays again", gap=1.3)

    # K5 is SEQ, in the MUSIC kit: the selected sound keeps its number, and 4 there is COWBELL, which has no step in
    # the factory's pattern A: the caption names the kit, because the sound's name changes on the display. The page
    # stands for 1.3 s before PLAY. PLAY loops the pattern, two seconds a bar, an eighth of a second a step. The first
    # bar is the pattern as it comes. A tap on a tile is that step, and it only sounds when the bar gets there
    # (step_toggle, fw_sequencer.h): each one is made 0.3 s before its place in the second bar. Steps 3 and 7 are
    # tapped; encoder 1 moves the frame from 7 to 11 and DATA pressed sets it. The third bar has all three.
    v.say("THE SEQUENCER", "K5: the sequencer. PLAY loops the pattern. A tap adds a step.")
    v.btn("K5", "K5  SEQ", gap=0.7)
    bar = v.t
    v.btn("PLAY", "PLAY", gap=0.5)
    for n in (3, 7):
        at(bar + 2.0 + (n - 1) * STEP - 0.3 - TAP_LEAD)
        v.tap(*box_tile(n), label="TAP  step %d" % n, gap=0.2)
    v.say("THE SEQUENCER", "Encoder 1 moves the frame. DATA pressed sets the framed step.")
    v.turn("1", 4, "ENCODER 1  turned: the frame moves", 0.25, after=0.1)
    v.push("DATA", "DATA  pressed: step 11", gap=0.6)

    # B pressed is the next pattern (arrow, fw_events.h; pattern_step, fw_sequencer.h): the display shows it at once,
    # and it plays from the bar line, 0.3 s after this press. It plays two bars. Pattern B has no cowbell: DATA
    # turned two clicks back is SNARE, and the grid shows the snare's steps. (SNARE stays selected: it is the sound
    # that is muted at the end.)
    at(bar + 6.0 - 0.3)
    v.say("THE SEQUENCER", "B pressed: the next pattern plays from the next bar. DATA turned: the snare's steps.")
    v.push("B", "B  pressed: pattern B", gap=0.6)
    at(bar + 7.0)
    v.turn("DATA", -2, "DATA  turned: SNARE", 0.3, after=0.3)

    # A tap on LOOP in the top line makes it SONG while it plays (K5 would only choose SONG with nothing running):
    # the arrangement goes on from the bar line, a quarter of a second after the touch. K5 again is the SONG page.
    at(bar + 10.0 - 0.25 - TAP_LEAD)
    v.say("ADAPTIVE MUSIC", "A tap on LOOP: the song plays. K5 again: the SONG page.")
    v.tap(*BOX_PILL, label="TAP  on LOOP", gap=0.75, r=46)
    v.btn("K5", "K5  again: SONG", gap=0.8)

    # Encoder 3 on SONG is INTENSITY, 2 per cent a click (encoder, fw_pages.h): at 10 per cent only the sounds of the
    # lowest layer play. It stays there for 1.8 seconds. (The display writes the knob in the hand large for 1.3 s;
    # K4 comes after that.)
    at(bar + 12.6)
    v.say(
        "ADAPTIVE MUSIC",
        "Encoder 3 is INTENSITY, one knob for a game's tension: the band thins out and comes back.",
    )
    v.turn("3", -45, "ENCODER 3  INTENSITY, down", 1.2, after=1.8)
    v.turn("3", 45, "ENCODER 3  INTENSITY, up again", 1.2, after=1.35)

    # K4 is FX, which stands for 1.2 s, and K4 again MIX: one chapter and one caption for both. Encoder 1 pressed is the selected sound's mute, on and off, as DATA pressed is
    # (push_job and data_job, fw_events.h). The snare is most of what the song has between 2 and 8 kHz here, so
    # its mute is heard on small speakers too. The mute comes 0.05 s before a hit of the snare and takes three
    # hits away; the snare is back 0.05 s before its fourth.
    v.say(
        "THE EFFECTS AND THE MIXER",
        "K4: the effects. K4 again: the mixer. Encoder 1 pressed, or DATA pressed, mutes the selected sound.",
    )
    v.btn("K4", "K4  FX", gap=1.2)
    v.btn("K4", "K4  again: MIX", gap=0.6)
    at(bar + 20.45)
    v.push("1", "ENCODER 1  pressed: SNARE is muted", gap=1.35)
    v.push("1", "ENCODER 1  pressed: it is heard again", gap=2.05)
    v.t = round(v.t, 3)  # (as in boxtest: the sum of the waits is a hair off a whole frame)
    v.hold()  # what is pressed NOW can be read: bright for 1.2 s, where the next press leaves that long
    return v


if __name__ == "__main__":
    which = sys.argv[1:] or ["tour", "song"]
    if "tour" in which:
        render(tour())
    if "song" in which:
        render(song())
    if "boxtest" in which:  # (only when it is asked for by name; it is not one of the published videos)
        render(boxtest(), tail=1.0, to=os.path.join(ROOT, "out", "video"))
    if "box" in which:  # (by name only, as boxtest; out/ and not videos/ until it has been watched)
        # (the song's FM sounds rest a little off the middle: what is under 20 Hz is not heard, takes room under
        # full scale and would click at a cut, so it is left out of the video. audio.wav stays as the firmware
        # made it.)
        render(box(), tail=1.0, to=os.path.join(ROOT, "out", "video"), sound="highpass=f=20")
