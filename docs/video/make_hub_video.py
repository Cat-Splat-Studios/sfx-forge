#!/usr/bin/env python3
"""SFX FORGE in about a minute: the short video for the hub card.

The card's video (videos/sfx-forge-in-60s.mp4) is the cut "box":   python docs/video/make_hub_video.py box
Its first 38 seconds are the take "box" of make_videos.py (out/video/sfx-forge-box.mp4, which
`python docs/video/make_videos.py box` makes first: firmware 1.8.0 played with only the controls a VIBE Box has, beside
a drawing of those controls), then a piece of videos/sfx-forge-unity-link.mp4, then an end card. It writes
videos/sfx-forge-in-60s.mp4, and on the way out/hub-video/cut-box.wav. See BOX_SEGMENTS below.

The cut before it, with pads, was the card's video until 24 Dec 2026:   python docs/video/make_hub_video.py
Nothing is recorded again for it: it is pieces of videos/sfx-forge-tour.mp4 and videos/sfx-forge-unity-link.mp4
between two caption cards. It writes out/hub-video/sfx-forge-in-60s-with-pads.mp4 and out/hub-video/cut.wav, and
nothing in videos/.

Run from anywhere.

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

# ---- the second cut: `make_hub_video.py box` ---------------------------------------------------------------------
# A source with a folder in its name is taken from the repository's root, not from videos/. The Box take is one
# piece of film in two pieces of this table, cut where it is silent (K5 at 12.40), so that its sound effects can be
# brought up and its music down: the frames run on without a gap. The link piece begins where the game's title
# screen goes (3.0 s in the link video) and ends where the device leaves its SONG page. The card is 5 s after the
# 0.2 s in which it comes over the last picture.
BOX_SEGMENTS = [
    ("clip", "out/video/sfx-forge-box.mp4",  0.00,  12.40,  1.5, "No pads: five sound effects with DATA, MUTATE and "
                                                                 "UNDO with F2 and F3"),
    ("clip", "out/video/sfx-forge-box.mp4", 12.40,  37.93, -2.0, "No pads: the sequencer, steps by tap and by encoder, "
                                                                 "pattern B, the song, INTENSITY, the effects, a mute"),
    ("clip", "sfx-forge-unity-link.mp4",     2.90,  19.40,  2.8, "The full VIBE FM in the emulator beside the running "
                                                                 "game; SEND, and the song has arrived in the game"),
    ("card", "box-end",                      0.00,   5.20,  0.0, "End card: what it is for, the version, the tour, the "
                                                                 "licence, the repository; the game's music runs out "
                                                                 "under it"),
]
BOX_RAMPS = {
    2: (16.5, 3.0, -1.8),  # the link: the game's music starts quietly and grows, so its first seconds are up more
}
# The sound of a piece can run on under the card after it, so that the card is not silent:
# number of the piece: seconds over which it is let down at the card's end.
BOX_TAILS = {2: 2.6}
# A piece's own fade at its end, where FADE_OUT is too short. The Box take stops in the middle of a bar.
BOX_FADES = {1: 0.40}
# An ffmpeg filter for a piece's sound. The link video's sound rests 0.04 off the middle: what is under 20 Hz is
# not heard and is left out, as make_videos.py leaves it out of the Box take.
BOX_FILTERS = {2: "highpass=f=20"}
# The link piece's chapter and caption in this cut. Each begins by saying that this is the full device, because the
# seconds before it show none of its pads. (from, to, chapter, caption), seconds in the link video. There SEND is
# pressed at 12.03, the device's display says SONG SENT from 12.5 to 14, and the list on the screen has the song's
# arrival from 12.5 to the end of the piece: the last caption says what that line of the list says, and no more.
BOX_LINK_CAPTIONS = [
    (0.00, 11.00, "THE FULL VIBE FM, AND A GAME",
     "The full VIBE FM, the one with pads, in the SDK's emulator, recorded with firmware 1.7.0. Beside it runs a "
     "Unity game; two MIDI ports join them."),
    (11.00, 15.00, "THE FULL VIBE FM: SEND",
     "The full VIBE FM, firmware 1.7.0: SEND on its SONG page sends 16 sounds and the song to the running game."),
    (15.00, 99.0, "THE FULL VIBE FM: THE GAME HAS THE SONG",
     "The full VIBE FM, firmware 1.7.0: the song has arrived, 2,487 bytes and 16 sounds in 27 messages. The game's "
     "music player has it."),
]
BOX_OUT = os.path.join("videos", "sfx-forge-in-60s.mp4")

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
OUT = os.path.join("out", "hub-video", "sfx-forge-in-60s-with-pads.mp4")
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
    elif which == "box-end":
        d.text((60, 44), "SFX FORGE", font=font(54), fill=EMBER)
        # (what the firmware is for, not what was done in this video)
        d.text((160, 180), "Design a game's sound effects", font=font(76), fill=TEXT)
        d.text((160, 284), "and adaptive music on the VIBE.", font=font(76), fill=TEXT)
        d.text((160, 414), "Firmware 1.8.0. SHIFT + PLAY: the tour.", font=font(76), fill=EMBER)
        d.text((160, 534), "Open source, GPL-3.0-or-later.", font=font(76), fill=TEXT)
        d.rectangle([160, 684, 1760, 685], fill=LINE)
        d.text((160, 720), "github.com/Cat-Splat-Studios/sfx-forge", font=font(60), fill=EMBER)
        d.text((160, 824), "Cat Splat Studios", font=font(34, False), fill=DIM)
    else:
        d.text((60, 44), "SFX FORGE", font=font(54), fill=EMBER)
        d.text((160, 330), "Everything synthesised.", font=font(76), fill=TEXT)
        d.text((160, 450), "Open source, GPL-3.0-or-later.", font=font(76), fill=TEXT)
        d.rectangle([160, 600, 1760, 601], fill=LINE)
        d.text((160, 636), "github.com/Cat-Splat-Studios/sfx-forge", font=font(60), fill=EMBER)
        d.text((160, 740), "Cat Splat Studios", font=font(34, False), fill=DIM)
    return im


def where(source):
    """A source's file: in videos/, or, with a folder in its name, from the repository's root."""
    return os.path.join(*source.split("/")) if "/" in source else os.path.join(VIDEOS, source)


def clip_frames(source, start, count):
    """The frames of a piece of a video, one RGB picture after the other."""
    p = subprocess.Popen(
        # fmt: off
        [
            "ffmpeg", "-v", "error", "-ss", "%.3f" % start, "-i", where(source), "-frames:v", str(count),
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


def clip_sound(source, start, samples, sound=None):
    """The sound of a piece of a video. sound: an ffmpeg filter for it, if it is not taken as it is."""
    p = subprocess.run(
        # fmt: off
        [
            "ffmpeg", "-v", "error", "-ss", "%.3f" % start, "-t", "%.3f" % (samples / RATE + 0.1),
            "-i", where(source), "-vn",
        ]
        + (["-af", sound] if sound else [])
        + ["-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"],
        # fmt: on
        capture_output=True,
        check=True,
    )
    a = np.frombuffer(p.stdout, np.float32).reshape(-1, 2)
    out = np.zeros((samples, 2), np.float32)
    out[: min(samples, len(a))] = a[:samples]
    return out


def the_cut(box):
    """The tables of one cut: its pieces, their slopes, the link's captions, the file, the tails, the fades and
    the filters."""
    if box:
        return BOX_SEGMENTS, BOX_RAMPS, BOX_LINK_CAPTIONS, BOX_OUT, BOX_TAILS, BOX_FADES, BOX_FILTERS
    return SEGMENTS, RAMPS, LINK_CAPTIONS, OUT, {}, {}, {}


def main():
    os.chdir(ROOT)
    os.makedirs(WORK, exist_ok=True)
    # which cut: with "box" the card's video, written to videos/; without it the earlier cut with pads, to out/
    box = "box" in sys.argv[1:]
    SEGMENTS, RAMPS, LINK_CAPTIONS, OUT, tails, fades, filters = the_cut(box)  # in here these names are the chosen cut's
    for source in sorted({s[1] for s in SEGMENTS if s[0] == "clip"}):
        if not os.path.exists(where(source)):
            raise SystemExit(where(source) + " is not there. Nothing was written.")
    counts = [int(round((b - a) * FPS)) for _, _, a, b, _, _ in SEGMENTS]
    total = sum(counts)
    print("length: %.2f s, %d frames" % (total / FPS, total))

    # ---- the sound: each piece with its gain and a short fade at both ends, the cards silent
    parts = []
    clips = [n for n, s in enumerate(SEGMENTS) if s[0] == "clip"]
    for n, (kind, source, a, b, gain, _) in enumerate(SEGMENTS):
        samples = counts[n] * RATE // FPS
        if kind == "card":
            if n - 1 not in tails:  # with a tail the piece before has brought this card's sound
                parts.append(np.zeros((samples, 2), np.float32))
            continue
        under = counts[n + 1] * RATE // FPS if n in tails else 0  # the sound that runs on under the card after it
        x = clip_sound(source, a, samples + under, filters.get(n)) * 10 ** (gain / 20)
        i = int(FADE_IN * RATE)
        o = int((tails[n] if n in tails else fades[n] if n in fades else LAST_FADE_OUT if n == clips[-1] else FADE_OUT) * RATE)
        x[:i] *= np.linspace(0, 1, i, dtype=np.float32)[:, None]
        if n in RAMPS:
            before_end, seconds, db = RAMPS[n]
            r0 = samples - int(before_end * RATE)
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
    wav = os.path.join(WORK, "cut-box.wav" if box else "cut.wav")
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
        # a piece that begins where the piece before ended, in the same source, is the same film: no cross-fade
        runs_on = n > 0 and SEGMENTS[n - 1][:2] == (kind, source) and SEGMENTS[n - 1][3] == a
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
            elif kind == "clip" and "box" in source:
                pass  # the Box take keeps its own label, top right: it says what the picture is
            elif kind == "clip":
                t = a + j / FPS
                d.rectangle([1400, 46, W, 108], fill=ground)  # the source's own label, top right
                for t0, t1, text in TOUR_CAPTIONS:
                    if t0 <= t < t1:
                        d.rectangle([0, 830, W, 960], fill=ground)
                        for m, line in enumerate(wrap(d, text, tour_cap, 1800)[:2]):
                            d.text((60, 842 + m * 54), line, font=tour_cap, fill=TEXT)
            if kind == "clip" and "box" not in source:
                d.text((W - 60 - d.textlength(CORNER, font=corner), 62), CORNER, font=corner, fill=DIM)
            # the source's own progress bar is taken away; this video's is drawn
            d.rectangle([0, H - 14, W, H], fill=ground)
            d.rectangle([0, H - 6, int(W * k / max(1, total - 1)), H], fill=EMBER)
            if before is not None and j < DISSOLVE and not runs_on:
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
