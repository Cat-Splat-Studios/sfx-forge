#!/usr/bin/env python3
"""SFX FORGE in about a minute: one short video for the hub card, cut from the committed videos in videos/.

Nothing is recorded again. The pictures and the sound are pieces of videos/sfx-forge-tour.mp4 and
videos/sfx-forge-unity-link.mp4, between two caption cards drawn here in the same colours and fonts.

Run from anywhere:   python docs/video/make_hub_video.py
It writes            videos/sfx-forge-in-60s.mp4
and on the way       out/hub-video/cut.wav (the sound track before it is encoded)

Needs ffmpeg on the PATH, Pillow and numpy.
"""
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---- the cut, in one table -----------------------------------------------------------------------------------------
# kind    source                         in      out     gain dB  what it shows
# "card": a caption card drawn here; "in" is unused and "out" is its length in seconds. Times are seconds in the source.
SEGMENTS = [
    ("card", "title",                    0.00,   5.00,   0.0, "Title card: the idea in three short lines"),
    ("clip", "sfx-forge-tour.mp4",       3.50,  16.20,  -1.5, "SOUND EFFECTS, eight of the kit's sounds; then MUTATE "
                                                              "four times and UNDO"),
    ("clip", "sfx-forge-tour.mp4",      55.87,  63.07,  -3.5, "THE SEQUENCER: a pattern plays, a bass line is put on "
                                                              "its steps"),
    ("clip", "sfx-forge-tour.mp4",      89.47, 100.30,  -4.0, "LAYERS: the song plays, INTENSITY is turned up to "
                                                              "100 and the band comes in"),
    ("clip", "sfx-forge-unity-link.mp4", 0.00,  30.93,   0.0, "The link: the device beside the running game; SEND, "
                                                              "the song arrives; MUTATE and EXPORT, the patch arrives"),
    ("card", "end",                      0.00,   3.50,   0.0, "End card: synthesised, the licence, the repository"),
]

# A piece's sound can be let down slowly towards its end, where the source grows louder than the pieces around it.
# number of the piece in SEGMENTS (from 0): (seconds before its end where the slope starts, the slope's length in
# seconds, dB at the slope's end; the sound stays there to the end of the piece)
RAMPS = {
    3: (5.0, 5.0, -2.0),  # LAYERS: the whole band is in at its end, and the link starts quietly after it
    4: (7.5, 2.5, -5.0),  # the link's last seconds: the game's music is at full intensity there
}

# The tour's caption in the sound-effects piece is drawn again with the spelling of the end card. Nothing else in it
# is changed. (from, to, caption), seconds in the tour video.
TOUR_CAPTIONS = [
    (3.50, 10.10, "The SFX kit: sixteen synthesised sound effects, one on each pad."),
]

CORNER = "SFX FORGE  ·  in about a minute"  # top right, on the cards and over each source's own label

# The link video's own captions are drawn again here with other times, because in the source the SEND caption is
# on the screen for less than half a second. The words are the source's, but: "the player" stands for the name of
# the game's character, the SEND line is worded to hold before and after the press, the last is its first sentence.
# (from, to, chapter, caption), seconds in the link video. SEND is pressed there at 12.03.
LINK_CAPTIONS = [
    (0.00, 5.00, "THE LINK",
     "Left: SFX FORGE in the emulator. Right: the showcase in Unity. Two MIDI ports join them; both were recorded "
     "at once."),
    (5.00, 10.00, "THE GAME DRIVES THE DEVICE",
     "The game sends its music's intensity every frame, and the name of each section. The device's INTENSITY "
     "follows the player's speed."),
    (10.00, 13.00, "SEND",
     "Now SEND on the device's SONG page: 16 sounds and the song go to the game, piece by piece."),
    (13.00, 19.47, "THE SONG ARRIVES",
     "All of it is in Unity: 2,487 bytes in 27 messages. The game's music player has the device's song from here."),
    (19.47, 22.97, "A SOUND, CHANGED", "On the device a sound is mutated, then EXPORT is pressed."),
    (22.97, 25.97, "THE PATCH ARRIVES",
     "Pad 1's patch is in Unity, and the game plays it: three notes on top of the music."),
    (25.97, 99.0, "SFX FORGE", "What is made on the device plays in the game, while the game plays."),
]

DISSOLVE = 6  # frames of cross-fade at each cut: the picture before stands still and the next one comes over it
FADE_IN = 0.10  # seconds of sound, at the start of each piece
FADE_OUT = 0.12  # and at its end
LAST_FADE_OUT = 0.50  # the last piece's music is let down more slowly
CEILING = 0.85  # the whole track is turned down if a sample is above this

# ---- the look of docs/video/make_videos.py and make_link_video.py ---------------------------------------------------
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
VIDEOS = os.path.join("videos")
OUT = os.path.join("videos", "sfx-forge-in-60s.mp4")
WORK = os.path.join("out", "hub-video")
FPS = 30
RATE = 48000
W, H = 1920, 1080
BG = "#0E0B09"
LINE = "#3A2E26"
TEXT = "#F4EBDD"
DIM = "#A08E7E"
EMBER = "#FF8A3C"


FONTS_USED = set()


def font(size, bold=True):
    """Segoe UI, as in the source videos. Another font is used only if it is missing, and it is said; with none of
    them the script stops, because the drawn captions would not match the ones in the pictures."""
    names = ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    for name in names:
        try:
            f = ImageFont.truetype(name, size)
        except OSError:
            continue
        if name not in FONTS_USED:
            FONTS_USED.add(name)
            print("font:", name, "" if name.startswith("segoe") else "(NOT Segoe UI: the drawn text will differ from the source's)")
        return f
    raise SystemExit("none of these fonts was found: " + ", ".join(names) + ". Nothing was written.")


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


def card(which):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((W - 60 - d.textlength(CORNER, font=font(24, False)), 62), CORNER, font=font(24, False), fill=DIM)
    if which == "title":
        d.text((60, 44), "SFX FORGE", font=font(54), fill=EMBER)
        d.text((160, 300), "Design a game's sound on the VIBE.", font=font(76), fill=TEXT)
        d.text((160, 420), "Press SEND.", font=font(76), fill=EMBER)
        d.text((160, 540), "The running game plays it.", font=font(76), fill=TEXT)
        d.rectangle([160, 690, 1760, 691], fill=LINE)
        d.text(
            (160, 724),
            "A firmware for VIBE FM, shown in the SDK's emulator, with its game layer in Unity.",
            font=font(40, False),
            fill=DIM,
        )
    else:
        d.text((60, 44), "SFX FORGE", font=font(54), fill=EMBER)
        d.text((160, 330), "Everything synthesised.", font=font(76), fill=TEXT)
        d.text((160, 450), "Open source, GPL-3.0-or-later.", font=font(76), fill=TEXT)
        d.rectangle([160, 600, 1760, 601], fill=LINE)
        d.text((160, 636), "github.com/Cat-Splat-Studios/sfx-forge", font=font(60), fill=EMBER)
        d.text((160, 740), "Cat Splat Studios", font=font(34, False), fill=DIM)
    return im


def clip_frames(source, start, count):
    """The frames of a piece of a video, one RGB picture after the other."""
    p = subprocess.Popen(
        # fmt: off
        [
            "ffmpeg", "-v", "error", "-ss", "%.3f" % start, "-i", os.path.join(VIDEOS, source), "-frames:v", str(count),
            "-vf", "fps=%d,scale=%d:%d" % (FPS, W, H), "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        # fmt: on
        stdout=subprocess.PIPE,
    )
    size = W * H * 3
    last = None
    for _ in range(count):
        raw = p.stdout.read(size)
        if len(raw) == size:
            last = Image.frombuffer("RGB", (W, H), raw, "raw", "RGB", 0, 1).copy()
        if last is None:
            raise SystemExit("no picture from " + source)
        yield last.copy()
    p.stdout.close()
    p.wait()


def clip_sound(source, start, samples):
    p = subprocess.run(
        # fmt: off
        [
            "ffmpeg", "-v", "error", "-ss", "%.3f" % start, "-t", "%.3f" % (samples / RATE + 0.1),
            "-i", os.path.join(VIDEOS, source), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-",
        ],
        # fmt: on
        capture_output=True,
        check=True,
    )
    a = np.frombuffer(p.stdout, np.float32).reshape(-1, 2)
    out = np.zeros((samples, 2), np.float32)
    out[: min(samples, len(a))] = a[:samples]
    return out


def main():
    os.chdir(ROOT)
    os.makedirs(WORK, exist_ok=True)
    counts = [int(round((b - a) * FPS)) for _, _, a, b, _, _ in SEGMENTS]
    total = sum(counts)
    print("length: %.2f s, %d frames" % (total / FPS, total))

    # ---- the sound: each piece with its gain and a short fade at both ends, the cards silent
    parts = []
    clips = [n for n, s in enumerate(SEGMENTS) if s[0] == "clip"]
    for n, (kind, source, a, b, gain, _) in enumerate(SEGMENTS):
        samples = counts[n] * RATE // FPS
        if kind == "card":
            parts.append(np.zeros((samples, 2), np.float32))
            continue
        x = clip_sound(source, a, samples) * 10 ** (gain / 20)
        i = int(FADE_IN * RATE)
        o = int((LAST_FADE_OUT if n == clips[-1] else FADE_OUT) * RATE)
        x[:i] *= np.linspace(0, 1, i, dtype=np.float32)[:, None]
        if n in RAMPS:
            before_end, seconds, db = RAMPS[n]
            r0 = len(x) - int(before_end * RATE)
            r1 = r0 + int(seconds * RATE)
            x[r0:r1] *= (10 ** (np.linspace(0, db, r1 - r0, dtype=np.float32) / 20))[:, None]
            x[r1:] *= 10 ** (db / 20)
        x[-o:] *= np.linspace(1, 0, o, dtype=np.float32)[:, None]
        print("  %-26s %6.2f-%6.2f  peak %.3f  rms %.1f dB" % (source, a, b, np.abs(x).max(), 20 * np.log10(np.sqrt((x**2).mean()) + 1e-9)))
        parts.append(x)
    sound = np.concatenate(parts)
    peak = float(np.abs(sound).max())
    if peak > CEILING:
        sound *= CEILING / peak
    print("sound: peak %.3f before, %.3f after" % (peak, float(np.abs(sound).max())))
    wav = os.path.join(WORK, "cut.wav")
    o = wave.open(wav, "wb")
    o.setnchannels(2)
    o.setsampwidth(2)
    o.setframerate(RATE)
    o.writeframes((np.clip(sound, -1, 1) * 32767).astype(np.int16).tobytes())
    o.close()
    if "sound" in sys.argv[1:]:
        return 0  # only the sound track, to measure it

    # ---- the pictures
    ff = subprocess.Popen(
        # fmt: off
        [
            "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
            "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-crf", "19", "-preset", "slow", "-c:a", "aac", "-b:a", "160k", "-ar", str(RATE), "-shortest",
            "-movflags", "+faststart", "-map_metadata", "-1", OUT,
        ],
        # fmt: on
        stdin=subprocess.PIPE,
    )
    big = font(46)
    cap = font(34, False)
    tour_cap = font(40, False)
    corner = font(24, False)
    k = 0  # the frame of the whole video
    before = None  # the last picture of the piece before, for the cross-fade
    for n, (kind, source, a, b, _, _) in enumerate(SEGMENTS):
        if kind == "card":
            still = card(source)
            pictures = (still.copy() for _ in range(counts[n]))
        else:
            pictures = clip_frames(source, a, counts[n])
        for j, im in enumerate(pictures):
            d = ImageDraw.Draw(im)
            # a decoded video's background is a shade off BG: what is painted over takes the picture's own shade
            ground = im.getpixel((W - 20, 1050 if "link" not in source else 870)) if kind == "clip" else BG
            if kind == "clip" and "link" in source:
                # the link video's chapter and caption, drawn again where they were, with this cut's times
                t = a + j / FPS
                d.rectangle([0, 36, W, 112], fill=ground)
                d.rectangle([0, 884, W, H], fill=ground)
                for t0, t1, chapter, text in LINK_CAPTIONS:
                    if t0 <= t < t1:
                        d.text((60, 44), chapter, font=big, fill=EMBER)
                        for m, line in enumerate(wrap(d, text, cap, 1800)[:2]):
                            d.text((60, 900 + m * 50), line, font=cap, fill=TEXT)
            elif kind == "clip":
                t = a + j / FPS
                d.rectangle([1400, 46, W, 108], fill=ground)  # the source's own label, top right
                for t0, t1, text in TOUR_CAPTIONS:
                    if t0 <= t < t1:
                        d.rectangle([0, 830, W, 960], fill=ground)
                        for m, line in enumerate(wrap(d, text, tour_cap, 1800)[:2]):
                            d.text((60, 842 + m * 54), line, font=tour_cap, fill=TEXT)
            if kind == "clip":
                d.text((W - 60 - d.textlength(CORNER, font=corner), 62), CORNER, font=corner, fill=DIM)
            # the source's own progress bar is taken away; this video's is drawn
            d.rectangle([0, H - 14, W, H], fill=ground)
            d.rectangle([0, H - 6, int(W * k / max(1, total - 1)), H], fill=EMBER)
            if before is not None and j < DISSOLVE:
                im = Image.blend(before, im, (j + 1) / (DISSOLVE + 1))
            ff.stdin.write(im.tobytes())
            last = im
            k += 1
        before = last
    ff.stdin.close()
    ff.wait()
    print("wrote", OUT, "%.2f MB" % (os.path.getsize(OUT) / 1e6))


if __name__ == "__main__":
    sys.exit(main())
