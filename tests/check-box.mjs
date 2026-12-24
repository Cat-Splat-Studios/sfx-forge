// What this check proves: everything of SFX FORGE is within reach on a VIBE Box (firmware 1.8.0), which has no pads,
// no keys and no ENTER, LEFT, MENU or RIGHT. On a small host of its own (tests/host.mjs) the firmware is played with
// what a Box has - RETURN, HOME, SHIFT, F1-F6, REC STOP PLAY, K1-K6, DATA turned and pressed, the six encoders turned
// and pressed (X1-X4 the four over the display, X5 is A, X6 is B), taps on the display, notes over MIDI:
//   - the firmware says the encoders' pushes are its own (the SDK's vibe_extras_own).
//   - A pressed is LEFT and B pressed is RIGHT: the sound page before / after, the pattern on SEQ, SONG, AUTO and
//     PERFORM, with SHIFT the 16 steps shown.
//   - DATA pressed is the pad under the cursor. On a sound page, MASTER and LINK the selected sound plays, and its
//     note 36-51 goes out, on and off; on SEQ the step in the frame (REC lit: the sound, recorded); on AUTO a point;
//     on MIX a mute; on SONG a bar; on PERFORM what F1-F4 chose. It lets go by itself a fifth of a second later.
//     Held it is FOCUS and does no such job, with SHIFT it is the kit key, and with FOCUS' frame on a key it is that
//     key.
//   - encoder 1 and 2 pressed: on SONG a bar added and the last one taken away (SHIFT + 2: all of them, asked twice);
//     encoder 1 on MIX and PERFORM the mute, with SHIFT the solo. Every other push does nothing.
//   - SHIFT + PLAY is the tour and starts no song. SHIFT + STOP stops a song that runs, and with nothing running it
//     is the factory reset, which asks.
//   - a tap: a tile is its pad (SEQ, AUTO, SONG, MIX; with SHIFT as SHIFT + pad), a row of PERFORM by mode, the eight
//     small fields are the patterns, the pill in the top line is the other kit or LOOP / SONG. A tap on nothing, a
//     tap under HOME's page and a touch that is no tap do nothing; a tap ends the tour and does nothing else.
// The pads are played beside all this on a second device (with LEFT, RIGHT, MENU and ENTER where they are the old
// way): the song both devices send must be the same byte for byte. So the pads still do what they did.
// What it cannot see: the display's texts (HOME's tables, the hints), the zones a real host keeps for itself (the
// soft keys' strip, a drag in a column), a Box itself. Solo is read from the host's parameters: a song does not keep
// it.
// Each case below is a block { ... } with devices of its own, started from the factory state.
//
//   node tests/check-box.mjs build/sfx-forge.wasm
import { load, SECOND, BUTTON, EVENT, ENCODER, TOUCH, HEAD } from './host.mjs';
import { grid, stepList, pattern, empty, same, arr, arrLen, model } from './song-read.mjs';

const [, , wasmFile = 'build/sfx-forge.wasm'] = process.argv;

// one line for each thing that is checked: "ok" or "FAIL", and what was measured
let failed = 0;
const ok = (condition, text) => {
  console.log((condition ? '  ok    ' : '  FAIL  ') + text);
  if (!condition) {
    failed++;
  }
};

const device = load(wasmFile);
// patterns A, B, C, G and H (G and H are empty in the factory song)
const A = 0;
const B = 1;
const C = 2;
const G = 6;
const H = 7;
// the sound selected when the device starts: pad 1
const FIRST = 0;
// where the song's head keeps the mutes (core/sfx_song.h, "FORMAT 6")
const MUTE = 55;
// the note pad 1 sends to the game; pad n sends this + n - 1
const NOTE_PADS = 36;
const DATA = ENCODER.DATA;
// the sounds of the MUSIC kit used here that hold for as long as their pad is held (counted from 0)
const HELD = 5;
const HELD_TOO = 10;
// a wavetable sound of the MUSIC kit: only such a sound has the WAVE page
const WAVETABLE = 4;

// ---- small questions
// a list of steps counted from 0, as text counted from 1
const list = (a) => a.map((i) => i + 1).join(' ') || 'none';
// the mutes of a song as one number, a bit a sound
const mutes = (s) => s[MUTE] | (s[MUTE + 1] << 7) | (s[MUTE + 2] << 14);
// the steps of pattern p that have an automation point, in any lane
const points = (s, p) => [...new Set(model(s)[p].aut.flatMap((lane) => lane.flatMap((v, i) => (v ? [i] : []))))].sort();
// how loud a stretch of audio is, and whether two stretches are the same sample for sample
const rms = (x) => Math.sqrt(x.reduce((a, v) => a + v * v, 0) / Math.max(1, x.length));
const sameAudio = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
// are two stores the same: the same files with the same bytes
const sameFiles = (a, b) =>
  a.size === b.size && [...a].every(([name, bytes]) => b.has(name) && bytes.equals(b.get(name)));

// ---- devices
// a device as it starts: the first sound page (OSC), the SFX kit, pad 1 selected, nothing running
const start = () => {
  const d = device();
  d.run(SECOND);
  return d;
};
// a button so many times
const press = (d, id, times = 1) => {
  for (let i = 0; i < times; i++) {
    d.button(id);
  }
  return d;
};
// A song page on pattern H, which is empty, reached with what a Box always had: K5 twice is SONG, encoder 1 one click
// back is H, and K5 goes on from there. How often K5 is pressed after SONG:
const ON_SONG = 0;
const ON_AUTO = 1;
const ON_PERFORM = 2;
const ON_SEQ = 3;
const onH = (more) => {
  const d = press(start(), BUTTON.K5, 2);
  d.turn(0, -1);
  return press(d, BUTTON.K5, more);
};
// SHIFT held while something is done
const shifted = (d, act) => {
  d.event(EVENT.BUTTON, BUTTON.SHIFT, 1);
  d.run(2);
  act();
  d.event(EVENT.BUTTON, BUTTON.SHIFT, 0);
  d.run(2);
};
// a pad with SHIFT held
const shiftPad = (d, n) => shifted(d, () => d.pad(n));
// a button held for so many blocks
const hold = (d, id, blocks) => {
  d.event(EVENT.BUTTON, id, 1);
  d.run(blocks);
  d.event(EVENT.BUTTON, id, 0);
  d.run(4);
};

// ---- what the host's parameters say (a song does not keep the selected sound, a solo or the intensity)
const names = start()
  .params()
  .map((p) => p.id);
const SELECT = names.indexOf('mix_select');
const INTENSITY = names.indexOf('intensity');
// (a draw passes first: the firmware reports its mixer from there)
const selected = (d) => {
  d.run(12);
  return Math.round(d.param(SELECT)) - 1;
};
const solo = (d, n) => {
  d.run(12);
  return d.param(names.indexOf(`mix_${n + 1}_solo`));
};
// the patch of pad n + 1 as the device answers a request for it: its bytes as text. It tells the kits apart
const patch = (d, n = 0) => {
  d.take();
  d.sysex([...HEAD, 0x04, n, 0xf7]);
  d.run(40);
  const m = d.take().find((x) => x[4] === 0x01 && x[5] === n);
  return m ? m.slice(6, -1).join(' ') : 'no answer';
};

// ---- where things are on the display (480 x 320), as the pages draw them
// tile n of the 4 x 4 (0-15): its middle
const tile = (n) => [12 + (n % 4) * 59 + 27, 58 + Math.floor(n / 4) * 58 + 27];
// PERFORM: a step of a sound's row in a pattern of so many steps, and the row's name left of the steps
const cell = (row, step, steps = 16) => [84 + step * (384 / steps) + 384 / steps / 2, 58 + row * 12 + 6];
const name = (row) => [40, 58 + row * 12 + 6];
// field k of the eight patterns: the strip begins at x 262 on SEQ and AUTO, at x 12 on PERFORM
const STRIP = 262;
const STRIP_PERFORM = 12;
const field = (x0, k) => [x0 + k * 13 + 6, 275];
// the pill in the top line: the kit on a sound page and LINK, LOOP / SONG on the song's pages
const PILL = [343, 17];
// a tap there, and one with SHIFT held
const tap = (d, [x, y]) => d.tap(x, y);
const shiftTap = (d, at) => shifted(d, () => tap(d, at));

// ---- listening
// n blocks run one by one: the notes the firmware sent out, each with the block it came in
const watch = (d, n) => {
  const got = [];
  for (let i = 0; i < n; i++) {
    d.run(1);
    for (const m of d.take()) {
      if ((m[0] & 0xe0) === 0x80) {
        got.push({ at: i, on: m[0] === 0x90 && m[2] > 0, note: m[1] });
      }
    }
  }
  return got;
};
// DATA pressed, a short press, and the second after it: the note of `sound` on and off, how long between the two
// (seconds), how many notes went out in all, and how loud it was
const pushed = (d, sound) => {
  d.take();
  d.listen();
  d.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 1);
  d.run(4);
  d.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 0);
  const notes = watch(d, SECOND);
  const on = notes.find((m) => m.on && m.note === NOTE_PADS + sound);
  const off = notes.find((m) => !m.on && m.note === NOTE_PADS + sound);
  return {
    on: !!on,
    off: !!off,
    gap: on && off ? (off.at - on.at) / SECOND : NaN,
    count: notes.length,
    level: rms(d.heard()),
  };
};
// is the pad's whole life there: one note on, its note off a tenth to half a second later, and it was heard
const played = (r) => r.on && r.off && r.count === 2 && r.gap > 0.1 && r.gap < 0.5 && r.level > 0.005;
const said = (r) => `${r.count} notes, off after ${r.gap.toFixed(2)} s, rms ${r.level.toFixed(3)}`;
// how loud the next stretch is (seconds)
const level = (d, seconds) => {
  d.listen();
  d.run(Math.round(seconds * SECOND));
  return rms(d.heard());
};
// what PLAY plays for two seconds. On the empty pattern H that tells LOOP (silence) from SONG (the arrangement)
const plays = (d) => {
  d.button(BUTTON.PLAY);
  const v = level(d, 2);
  d.button(BUTTON.STOP);
  return v;
};

// the factory song, to compare with
const factory = start().song().bytes;

// ---- 1. the encoders' pushes are the firmware's own
{
  const d = start();
  ok(d.extras() === 1, `the firmware says the extra buttons are its own (vibe_wasm_extras: ${d.extras()})`);
}

// ---- 2. A pressed is LEFT, B pressed is RIGHT
{
  // a sound page: six pages round (the SFX kit's pad 1 has no WAVE page), each as RIGHT / LEFT shows it
  const box = start();
  const ref = start();
  let alike = true;
  let moved = true;
  let before = box.screen();
  for (let i = 0; i < 6; i++) {
    box.button(BUTTON.X6);
    ref.button(BUTTON.RIGHT);
    const now = box.screen();
    alike = alike && now === ref.screen();
    moved = moved && now !== before;
    before = now;
  }
  ok(alike && moved, 'B pressed on a sound page: the page after, six times round, each the page RIGHT shows');
  alike = true;
  moved = true;
  for (let i = 0; i < 6; i++) {
    box.button(BUTTON.X5);
    ref.button(BUTTON.LEFT);
    const now = box.screen();
    alike = alike && now === ref.screen();
    moved = moved && now !== before;
    before = now;
  }
  ok(alike && moved, 'A pressed on a sound page: the page before, six times round, each the page LEFT shows');
  box.shift(BUTTON.X6);
  ref.shift(BUTTON.RIGHT);
  ok(
    box.screen() === ref.screen() && box.screen() !== before,
    'SHIFT + B pressed on a sound page: the page after, as SHIFT + RIGHT',
  );
}
// the pattern, on each page that has LEFT / RIGHT for it. The step that DATA pressed sets on SEQ shows where it went
for (const [title, k5] of [
  ['SEQ', 1],
  ['SONG', 2],
  ['AUTO', 3],
  ['PERFORM', 4],
]) {
  const box = press(start(), BUTTON.K5, k5);
  const ref = press(start(), BUTTON.K5, k5);
  // A: from pattern A back to H
  box.button(BUTTON.X5);
  ref.button(BUTTON.LEFT);
  const shown = box.screen() === ref.screen();
  // (K5 until SEQ is there again)
  press(box, BUTTON.K5, (5 - k5) % 4);
  press(ref, BUTTON.K5, (5 - k5) % 4);
  box.button(BUTTON.DATA_PUSH);
  ref.pad(1);
  let s = box.song().bytes;
  ok(
    shown && same(stepList(s, H, FIRST), [0]) && same(pattern(s, A), pattern(factory, A)) && same(s, ref.song().bytes),
    `A pressed on ${title}: the pattern before (from A it is H: the step set next is in H: ` +
      `${list(stepList(s, H, FIRST))}), as LEFT`,
  );
  // B twice: H, A, B
  press(box, BUTTON.K5, k5 - 1);
  press(ref, BUTTON.K5, k5 - 1);
  press(box, BUTTON.X6, 2);
  press(ref, BUTTON.RIGHT, 2);
  press(box, BUTTON.K5, (5 - k5) % 4);
  press(ref, BUTTON.K5, (5 - k5) % 4);
  box.button(BUTTON.DATA_PUSH);
  ref.pad(1);
  s = box.song().bytes;
  ok(
    !same(pattern(s, B), pattern(factory, B)) && same(pattern(s, A), pattern(factory, A)) && same(s, ref.song().bytes),
    `B pressed twice on ${title}: the pattern after, and after (H, A, B: the step switched next is in B), as RIGHT`,
  );
}
// with SHIFT: the 16 steps shown. A pattern of 32 steps has two such windows
for (const [title, more] of [
  ['SEQ', ON_SEQ],
  ['AUTO', ON_AUTO],
  ['PERFORM', ON_PERFORM],
]) {
  // what is set in pattern H: steps, or on AUTO the points of the lane
  const set = (s) => (more === ON_AUTO ? points(s, H) : stepList(s, H, FIRST));
  const box = onH(more);
  const ref = onH(more);
  for (const d of [box, ref]) {
    // 1/32; on AUTO encoder 3 gives the lane a target, without which a point is not set
    d.shift(BUTTON.F6);
    if (more === ON_AUTO) {
      d.turn(2, 1);
    }
  }
  // (what shows the window: DATA pressed sets the step in the frame - but on PERFORM, where no step is framed and
  // DATA pressed sets none, pad 1 has to show it)
  const probe = (d) => (more === ON_PERFORM ? d.pad(1) : d.button(BUTTON.DATA_PUSH));
  box.shift(BUTTON.X6);
  ref.shift(BUTTON.RIGHT);
  probe(box);
  ref.pad(1);
  const far = box.song().bytes;
  const farRef = ref.song().bytes;
  box.shift(BUTTON.X5);
  ref.shift(BUTTON.LEFT);
  probe(box);
  ref.pad(1);
  const near = box.song().bytes;
  ok(
    grid(far, H) === 32 && same(set(far), [16]) && same(far, farRef),
    `SHIFT + B pressed on ${title}, at 32 steps: steps 17-32 are shown (the first of them is set: ${list(set(far))}), as ` +
      `SHIFT + RIGHT`,
  );
  ok(
    same(set(near), [0, 16]) && same(near, ref.song().bytes),
    `SHIFT + A pressed on ${title}: steps 1-16 again (step 1 is set: ${list(set(near))}), as SHIFT + LEFT`,
  );
}

// ---- 3. DATA pressed: the pad under the cursor
// the sound pages, MASTER and LINK: the selected sound plays, and its note goes out to the game, on and off
{
  const PAGES = [
    ['OSC', BUTTON.RETURN, 1],
    ['TONE', BUTTON.K1, 1],
    ['FILTER', BUTTON.K1, 2],
    ['ENV', BUTTON.K2, 1],
    ['LFO', BUTTON.K3, 1],
    ['FX', BUTTON.K4, 1],
    ['MASTER', BUTTON.K4, 3],
    ['LINK', BUTTON.K6, 1],
  ];
  PAGES.forEach(([title, key, times], i) => {
    // (another sound on each page: DATA turned selects it)
    const sound = i + 1;
    const box = press(start(), key, times);
    box.turn(DATA, sound);
    const was = selected(box);
    const r = pushed(box, sound);
    ok(
      was === sound && played(r),
      `DATA pressed on ${title}: sound ${sound + 1} plays and note ${NOTE_PADS + sound} goes out, on and off ` +
        `(${said(r)})`,
    );
  });

  // WAVE: a wavetable sound of the MUSIC kit (K5 chooses that kit, RETURN is OSC), K1 three times. RIGHT three times
  // shows the same page, and it is not FILTER
  const wave = (key, times) => {
    const d = press(press(start(), BUTTON.K5), BUTTON.RETURN);
    d.turn(DATA, WAVETABLE);
    return press(d, key, times);
  };
  const box = wave(BUTTON.K1, 3);
  const isWave = box.screen() === wave(BUTTON.RIGHT, 3).screen() && box.screen() !== wave(BUTTON.K1, 2).screen();
  const r = pushed(box, WAVETABLE);
  ok(
    isWave && played(r),
    `DATA pressed on WAVE: sound ${WAVETABLE + 1} plays and note ${NOTE_PADS + WAVETABLE} goes out, on and off ` +
      `(${said(r)})`,
  );
}
{
  // the same as the pad: what goes out to the game is one note on and one note off of the same note
  const ref = start();
  ref.turn(DATA, 3);
  ref.take();
  ref.pad(3);
  ref.run(SECOND);
  const notes = ref.take().filter((m) => (m[0] & 0xe0) === 0x80);
  const box = start();
  box.turn(DATA, 2);
  const r = pushed(box, 2);
  ok(
    notes.length === 2 && notes[0][0] === 0x90 && notes[0][1] === NOTE_PADS + 2 && notes[1][0] === 0x80 && played(r),
    'pad 3 on a sound page still sends its note on and off, and DATA pressed with sound 3 selected sends the same note',
  );
}
{
  // it is recorded as a pad is: the MUSIC kit on a sound page (SEQ on H, then RETURN), REC and PLAY, one press
  const take = (hit) => {
    const d = press(onH(ON_SEQ), BUTTON.RETURN);
    d.button(BUTTON.REC);
    d.button(BUTTON.PLAY);
    d.run(95);
    hit(d);
    d.run(SECOND);
    d.button(BUTTON.STOP);
    d.button(BUTTON.REC);
    return stepList(d.song().bytes, H, FIRST);
  };
  const box = take((d) => d.button(BUTTON.DATA_PUSH));
  const ref = take((d) => d.pad(1));
  ok(
    box.length === 1 && same(box, ref),
    `DATA pressed on a sound page with REC lit, while the song runs: it is recorded, on the step the pad is ` +
      `(step ${list(box)}; the pad: ${list(ref)})`,
  );
}
{
  // it lets go by itself. A sound that holds for as long as its pad is held: two seconds on it still sounds under a
  // pad that stays down, and is silent after DATA pressed
  const held = press(press(start(), BUTTON.K5), BUTTON.RETURN);
  held.event(EVENT.PAD, HELD, 1, 0.9);
  held.run(2 * SECOND);
  const under = level(held, 0.5);
  const box = press(press(start(), BUTTON.K5), BUTTON.RETURN);
  box.turn(DATA, HELD);
  box.listen();
  box.button(BUTTON.DATA_PUSH);
  box.run(SECOND);
  const heard = rms(box.heard());
  box.run(SECOND - 4);
  const after = level(box, 0.5);
  ok(
    heard > 0.005 && under > 0.01 && after < 0.0005,
    `DATA pressed lets the sound go by itself: a holding sound is heard (rms ${heard.toFixed(3)}) and silent two ` +
      `seconds on (rms ${after.toFixed(4)}; under a pad that stays down: ${under.toFixed(4)})`,
  );
}
{
  // a pad that a hand holds is the hand's to let go: DATA pressed on its sound lets nothing go. The sound lasts, no
  // note off goes out, until the pad is let go - and then one note off, and silence. (On a VIBE FM, which has both)
  const box = press(press(start(), BUTTON.K5), BUTTON.RETURN);
  box.event(EVENT.PAD, HELD, 1, 0.9);
  box.run(40);
  box.take();
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 1);
  box.run(4);
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 0);
  const during = watch(box, 2 * SECOND);
  const under = level(box, 0.5);
  box.take();
  box.event(EVENT.PAD, HELD, 0, 0);
  const gone = watch(box, 2 * SECOND);
  const after = level(box, 0.5);
  ok(
    !during.some((m) => !m.on) && under > 0.01 && gone.length === 1 && !gone[0].on && after < 0.0005,
    `DATA pressed on a sound whose pad is held: the pad still holds it two seconds on (rms ${under.toFixed(4)}, ` +
      `${during.filter((m) => !m.on).length} notes off meanwhile); let go, the pad ends it (${gone.length} note off, ` +
      `rms ${after.toFixed(4)})`,
  );
}
{
  // the same for a note from outside that plays the pad and has not ended: its sound is the game's to end
  const box = press(press(start(), BUTTON.K5), BUTTON.RETURN);
  box.midi(0x90, NOTE_PADS + HELD, 100);
  box.run(40);
  box.button(BUTTON.DATA_PUSH);
  box.run(2 * SECOND);
  const under = level(box, 0.5);
  box.midi(0x80, NOTE_PADS + HELD, 0);
  box.run(2 * SECOND);
  const after = level(box, 0.5);
  ok(
    under > 0.01 && after < 0.0005,
    `DATA pressed on a sound that a note over MIDI holds: it lasts (rms ${under.toFixed(4)}) until that note ends ` +
      `(rms ${after.toFixed(4)})`,
  );
}
{
  // the note off comes when the page has changed in between (K5 right after the press)
  const box = start();
  box.take();
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 1);
  box.run(4);
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 0);
  box.run(8);
  const first = box.take().filter((m) => (m[0] & 0xe0) === 0x80);
  box.event(EVENT.BUTTON, BUTTON.K5, 1);
  const notes = watch(box, SECOND);
  ok(
    first.length === 1 &&
      first[0][0] === 0x90 &&
      notes.length === 1 &&
      !notes[0].on &&
      notes[0].note === NOTE_PADS &&
      notes[0].at < 0.5 * SECOND,
    `DATA pressed, then K5 at once: the note off still goes out, from the other page (${notes.length} more note, ` +
      `${notes.length ? ((notes[0].at + 8) / SECOND).toFixed(2) : '-'} s after the note on)`,
  );
}
{
  // only one waits: a second press, of another sound, lets the first go before it begins
  const box = start();
  box.take();
  box.button(BUTTON.DATA_PUSH);
  box.run(12);
  box.turn(DATA, 1);
  const first = box.take().filter((m) => (m[0] & 0xe0) === 0x80);
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 1);
  box.run(4);
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 0);
  const notes = watch(box, SECOND);
  ok(
    first.length === 1 &&
      first[0][1] === NOTE_PADS &&
      notes.length === 3 &&
      !notes[0].on &&
      notes[0].note === NOTE_PADS &&
      notes[0].at === 0 &&
      notes[1].on &&
      notes[1].note === NOTE_PADS + 1 &&
      !notes[2].on &&
      notes[2].note === NOTE_PADS + 1,
    `DATA pressed twice within a tenth of a second, sound 1 and then sound 2: note ${NOTE_PADS} goes off before note ` +
      `${NOTE_PADS + 1} goes on, and that one off in its turn (` +
      `${notes.map((m) => `${m.note} ${m.on ? 'on' : 'off'}`).join(', ')})`,
  );
}

// SEQ: the step in the frame, on and off
{
  const box = onH(ON_SEQ);
  const ref = onH(ON_SEQ);
  // encoder 1 is STEP: the frame on step 6
  box.turn(0, 5);
  ref.turn(0, 5);
  box.button(BUTTON.DATA_PUSH);
  ref.pad(6);
  let s = box.song().bytes;
  ok(
    same(stepList(s, H, FIRST), [5]) && same(s, ref.song().bytes),
    `DATA pressed on SEQ: the step in the frame is on (step ${list(stepList(s, H, FIRST))}), the same song as with ` +
      `pad 6`,
  );
  box.button(BUTTON.DATA_PUSH);
  ref.pad(6);
  s = box.song().bytes;
  ok(empty(s, H) && same(s, ref.song().bytes), 'DATA pressed again: the step is off, as with the pad again');
}
{
  // REC lit: the selected sound plays, as its pad does there, and no step is switched; while it runs it is recorded
  const box = onH(ON_SEQ);
  box.turn(0, 5);
  box.button(BUTTON.REC);
  box.listen();
  box.button(BUTTON.DATA_PUSH);
  box.run(SECOND);
  const heard = rms(box.heard());
  const none = empty(box.song().bytes, H);
  ok(
    heard > 0.005 && none,
    `DATA pressed on SEQ with REC lit: the selected sound plays (rms ${heard.toFixed(3)}) and no step is switched`,
  );
  const take = (hit) => {
    const d = onH(ON_SEQ);
    d.turn(0, 5);
    d.button(BUTTON.REC);
    d.button(BUTTON.PLAY);
    d.run(95);
    hit(d);
    d.run(SECOND);
    d.button(BUTTON.STOP);
    d.button(BUTTON.REC);
    return stepList(d.song().bytes, H, FIRST);
  };
  const took = take((d) => d.button(BUTTON.DATA_PUSH));
  const ref = take((d) => d.pad(1));
  ok(
    took.length === 1 && took[0] !== 5 && same(took, ref),
    `and while the song runs it is recorded where it was played, not on the frame's step 6 (step ${list(took)}; the ` +
      `pad: ${list(ref)})`,
  );
}

// AUTO: a point on the step in the frame, on and off
{
  const box = onH(ON_AUTO);
  const ref = onH(ON_AUTO);
  // without a target for the lane nothing is set
  box.button(BUTTON.DATA_PUSH);
  const bare = empty(box.song().bytes, H);
  // encoder 3 is TARGET, encoder 1 is STEP: the frame on step 4
  for (const d of [box, ref]) {
    d.turn(2, 1);
    d.turn(0, 3);
  }
  box.button(BUTTON.DATA_PUSH);
  ref.pad(4);
  let s = box.song().bytes;
  ok(
    bare && same(points(s, H), [3]) && same(s, ref.song().bytes),
    `DATA pressed on AUTO: a point on the step in the frame (step ${list(points(s, H))}), the same song as with ` +
      `pad 4; without a target it sets nothing`,
  );
  box.button(BUTTON.DATA_PUSH);
  ref.pad(4);
  s = box.song().bytes;
  ok(empty(s, H) && same(s, ref.song().bytes), 'DATA pressed again: the point is gone, as with the pad again');
}

// MIX: the selected sound's mute
{
  const box = press(start(), BUTTON.K4, 2);
  const ref = press(start(), BUTTON.K4, 2);
  box.turn(DATA, 2);
  box.button(BUTTON.DATA_PUSH);
  ref.pad(3);
  let s = box.song().bytes;
  ok(
    mutes(s) === 1 << 2 && same(s, ref.song().bytes),
    `DATA pressed on MIX: the selected sound is muted (mutes: ${mutes(s).toString(2)}), the same song as with pad 3`,
  );
  box.button(BUTTON.DATA_PUSH);
  s = box.song().bytes;
  ok(mutes(s) === 0 && same(s, factory), 'DATA pressed again: it is heard again');
}

// SONG: the pattern shown is added as a bar
{
  const box = press(start(), BUTTON.K5, 2);
  const ref = press(start(), BUTTON.K5, 2);
  // encoder 1 is PATTERN: C
  box.turn(0, 2);
  ref.turn(0, 2);
  box.button(BUTTON.DATA_PUSH);
  shiftPad(ref, 3);
  const s = box.song().bytes;
  ok(
    arrLen(s) === arrLen(factory) + 1 && arr(s)[arrLen(s) - 1] === C && same(s, ref.song().bytes),
    `DATA pressed on SONG: the pattern shown is a bar more (${arrLen(factory)} bars, then ${arrLen(s)}; the last is ` +
      `${'ABCDEFGH'[arr(s)[arrLen(s) - 1]]}), the same song as with SHIFT + pad 3`,
  );
}

// PERFORM: by what F1-F4 chose
{
  // STEPS, as the page opens: the step in the frame (it is set on SEQ: encoder 1, then K5 three times)
  const at = () => {
    const d = onH(ON_SEQ);
    d.turn(0, 5);
    return press(d, BUTTON.K5, 3);
  };
  const box = at();
  const ref = at();
  box.button(BUTTON.DATA_PUSH);
  ok(
    same(box.song().bytes, ref.song().bytes),
    'DATA pressed on PERFORM, STEPS does nothing: the page frames no step (the steps are tapped there, or set on SEQ)',
  );
}
{
  // SOUNDS (F2): the selected sound plays and lets go, and no step is set
  const box = onH(ON_PERFORM);
  box.button(BUTTON.F2);
  box.turn(DATA, HELD_TOO);
  box.listen();
  box.button(BUTTON.DATA_PUSH);
  box.run(SECOND);
  const heard = rms(box.heard());
  box.run(SECOND);
  const after = level(box, 0.5);
  ok(
    heard > 0.005 && after < 0.0005 && empty(box.song().bytes, H),
    `DATA pressed on PERFORM, SOUNDS: the selected sound plays (rms ${heard.toFixed(3)}), lets go by itself (two ` +
      `seconds on: ${after.toFixed(4)}) and sets no step`,
  );
}
{
  // MUTES (F3)
  const box = onH(ON_PERFORM);
  const ref = onH(ON_PERFORM);
  box.button(BUTTON.F3);
  ref.button(BUTTON.F3);
  box.turn(DATA, 4);
  box.button(BUTTON.DATA_PUSH);
  ref.pad(5);
  let s = box.song().bytes;
  const muted = mutes(s) === 1 << 4 && same(s, ref.song().bytes);
  box.button(BUTTON.DATA_PUSH);
  s = box.song().bytes;
  ok(
    muted && mutes(s) === 0 && empty(s, H),
    'DATA pressed on PERFORM, MUTES: the selected sound is muted (as pad 5), and again: heard; no step is set',
  );
}
{
  // PATTERN (F4): nothing
  const box = onH(ON_PERFORM);
  box.button(BUTTON.F4);
  const was = box.song().bytes;
  box.take();
  box.listen();
  box.button(BUTTON.DATA_PUSH);
  box.run(SECOND);
  const quiet = rms(box.heard()) < 0.0005 && box.take().length === 0;
  const now = box.song().bytes;
  // (and the pattern is still H: back on STEPS a pad's step lands there)
  box.button(BUTTON.F1);
  box.pad(1);
  ok(
    quiet && same(now, was) && same(stepList(box.song().bytes, H, FIRST), [0]),
    'DATA pressed on PERFORM, PATTERN: nothing - no sound, no note, the song and the pattern shown are as they were',
  );
}

// what DATA pressed is not
{
  // held: FOCUS, and no pad's job. 0.7 s is too long, 0.4 s is a press
  const box = onH(ON_SEQ);
  hold(box, BUTTON.DATA_PUSH, Math.round(0.7 * SECOND));
  const long = empty(box.song().bytes, H);
  // (RETURN: FOCUS off again)
  box.button(BUTTON.RETURN);
  hold(box, BUTTON.DATA_PUSH, Math.round(0.4 * SECOND));
  ok(
    long && same(stepList(box.song().bytes, H, FIRST), [0]),
    'DATA held for 0.7 s on SEQ sets no step (it is FOCUS); let go after 0.4 s it sets it',
  );

  const sound = start();
  sound.take();
  sound.listen();
  sound.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 1);
  sound.run(SECOND);
  sound.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 0);
  const notes = watch(sound, SECOND);
  ok(
    notes.length === 0 && rms(sound.heard()) < 0.0005,
    `DATA held for a second on a sound page: no sound, no note (${notes.length} notes)`,
  );
}
{
  // SHIFT + DATA pressed: the kit key, as SHIFT + ENTER, and no pad's job
  const box = start();
  const ref = start();
  const sfx = patch(box);
  box.take();
  box.listen();
  box.shift(BUTTON.DATA_PUSH);
  const notes = watch(box, SECOND);
  const quiet = notes.length === 0 && rms(box.heard()) < 0.0005;
  ref.shift(BUTTON.ENTER);
  ref.run(SECOND);
  ok(
    quiet && patch(box) !== sfx && patch(box) === patch(ref) && box.screen() === ref.screen(),
    `SHIFT + DATA pressed on a sound page: the other kit, as SHIFT + ENTER - no sound, no note (${notes.length} notes)`,
  );

  // on SEQ it goes to the first sound page in the SFX kit, and sets no step
  const seq = onH(ON_SEQ);
  seq.shift(BUTTON.DATA_PUSH);
  const s = seq.song().bytes;
  ok(
    patch(seq) === sfx && same(s, factory),
    'SHIFT + DATA pressed on SEQ: the SFX kit on its first page, and no step is set',
  );
}
{
  // FOCUS on (DATA held), its frame on a key: DATA pressed presses that key and does no pad's job
  const box = onH(ON_SEQ);
  // (the cursor on step 2: the pad's job would be that step)
  box.turn(0, 1);
  hold(box, BUTTON.DATA_PUSH, SECOND);
  // the frame to the last control, F6, and three back: F3 FILL
  box.turn(DATA, 40);
  box.turn(DATA, -3);
  box.button(BUTTON.DATA_PUSH);
  let s = box.song().bytes;
  ok(
    same(stepList(s, H, FIRST), [0, 4, 8, 12]),
    `FOCUS on, the frame on F3: DATA pressed is F3 FILL and switches no step of its own (H: ` +
      `${list(stepList(s, H, FIRST))})`,
  );
  // the frame to the first control, K1: DATA pressed opens the first sound page, and K1 again the next one
  box.turn(DATA, -40);
  box.button(BUTTON.DATA_PUSH);
  s = box.song().bytes;
  box.take();
  box.listen();
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 1);
  box.run(4);
  box.event(EVENT.BUTTON, BUTTON.DATA_PUSH, 0);
  const notes = watch(box, SECOND);
  ok(
    same(stepList(s, H, FIRST), [0, 4, 8, 12]) && notes.length === 0 && rms(box.heard()) < 0.0005,
    `FOCUS on, the frame on K1: DATA pressed is K1 - no step on SEQ, and on the sound page no sound and no note ` +
      `(${notes.length} notes)`,
  );
  // FOCUS off (RETURN): the pad's job again
  box.button(BUTTON.RETURN);
  const r = pushed(box, FIRST);
  ok(played(r), `RETURN ends FOCUS: DATA pressed plays the selected sound again (${said(r)})`);
}

// ---- 4. encoders 1-4 pressed
{
  // SONG: 1 adds the pattern shown, 2 takes the last bar away, SHIFT + 2 clears and asks twice
  const box = press(start(), BUTTON.K5, 2);
  const ref = press(start(), BUTTON.K5, 2);
  box.turn(0, 1);
  ref.turn(0, 1);
  box.button(BUTTON.X1);
  shiftPad(ref, 2);
  let s = box.song().bytes;
  ok(
    arrLen(s) === arrLen(factory) + 1 && arr(s)[arrLen(s) - 1] === B && same(s, ref.song().bytes),
    `encoder 1 pressed on SONG: the pattern shown is a bar more (${arrLen(s)} bars, the last is ` +
      `${'ABCDEFGH'[arr(s)[arrLen(s) - 1]]}), the same song as with SHIFT + pad 2`,
  );
  box.button(BUTTON.X2);
  shiftPad(ref, 9);
  s = box.song().bytes;
  // (the bars are the factory's again. The song's bytes are not: the place of the bar that went keeps its pattern)
  const one = same(arr(s), arr(factory)) && same(s, ref.song().bytes);
  box.button(BUTTON.X2);
  shiftPad(ref, 9);
  s = box.song().bytes;
  ok(
    one && arrLen(s) === arrLen(factory) - 1 && same(s, ref.song().bytes),
    `encoder 2 pressed on SONG: the last bar is gone, and pressed again the one before (${arrLen(s)} bars), as SHIFT ` +
      `+ pad 9`,
  );
  // encoders 3 and 4, and SHIFT + 3 and 4: nothing
  const was = s;
  for (const x of [BUTTON.X3, BUTTON.X4]) {
    box.button(x);
    box.shift(x);
  }
  ok(same(box.song().bytes, was), 'encoders 3 and 4 pressed on SONG, with SHIFT and without: the song is as it was');
  box.shift(BUTTON.X2);
  s = box.song().bytes;
  const asked = same(s, was);
  box.shift(BUTTON.X2);
  box.shift(BUTTON.X2);
  shiftPad(ref, 16);
  shiftPad(ref, 16);
  s = box.song().bytes;
  ok(
    asked && arrLen(s) === 0 && same(s, ref.song().bytes),
    `SHIFT + encoder 2 pressed on SONG asks (nothing is gone), and pressed twice it clears the arrangement ` +
      `(${arrLen(s)} bars), as SHIFT + pad 16 twice`,
  );
}
// MIX and PERFORM: 1 is the selected sound's mute, with SHIFT its solo
for (const [title, open] of [
  ['MIX', () => press(start(), BUTTON.K4, 2)],
  ['PERFORM', () => onH(ON_PERFORM)],
]) {
  const box = open();
  box.turn(DATA, 3);
  const was = box.song().bytes;
  box.button(BUTTON.X1);
  let s = box.song().bytes;
  const muted = mutes(s) === 1 << 3;
  box.button(BUTTON.X1);
  s = box.song().bytes;
  ok(
    muted && same(s, was),
    `encoder 1 pressed on ${title}: the selected sound is muted, and again: heard - nothing else of the song changes`,
  );
  box.shift(BUTTON.X1);
  const alone = solo(box, 3);
  s = box.song().bytes;
  box.shift(BUTTON.X1);
  ok(
    alone === 1 && solo(box, 3) === 0 && same(s, was),
    `SHIFT + encoder 1 pressed on ${title}: its solo, on and off (mix_4_solo ${alone}, then ${solo(box, 3)}); no mute`,
  );
  for (const x of [BUTTON.X2, BUTTON.X3, BUTTON.X4]) {
    box.button(x);
    box.shift(x);
  }
  ok(
    same(box.song().bytes, was) && solo(box, 3) === 0 && selected(box) === 3,
    `encoders 2, 3 and 4 pressed on ${title}, with SHIFT and without: nothing`,
  );
}
// every other page: nothing
{
  const PAGES = [
    ['OSC', (d) => d],
    ['FX', (d) => press(d, BUTTON.K4)],
    ['SEQ', (d) => press(d, BUTTON.K5)],
    ['AUTO', (d) => press(d, BUTTON.K5, 3)],
    ['MASTER', (d) => press(d, BUTTON.K4, 3)],
    ['LINK', (d) => press(d, BUTTON.K6)],
  ];
  for (const [title, open] of PAGES) {
    const box = open(start());
    // (the same device with nothing pressed, for as many blocks)
    const still = open(start());
    const sound = patch(box);
    patch(still);
    box.take();
    box.listen();
    for (const x of [BUTTON.X1, BUTTON.X2, BUTTON.X3, BUTTON.X4]) {
      box.button(x);
      box.shift(x);
      still.run(20);
    }
    box.run(SECOND);
    still.run(SECOND);
    const quiet = box.take().length === 0 && rms(box.heard()) < 0.0005;
    const shows = box.screen() === still.screen();
    ok(
      quiet && shows && patch(box) === sound && selected(box) === FIRST && same(box.song().bytes, factory),
      `encoders 1-4 pressed on ${title}, with SHIFT and without: nothing - no sound, no MIDI, the display, the ` +
        `sound and the song as they were`,
    );
  }
}

// ---- 5. the tour and the factory reset without MENU
{
  // SHIFT + PLAY is what MENU is: the same three seconds of sound, the same display. PLAY alone is the song
  const box = start();
  const ref = start();
  const song = start();
  box.listen();
  ref.listen();
  song.listen();
  box.shift(BUTTON.PLAY);
  // (MENU, with as many blocks before and after it as SHIFT takes)
  ref.run(2);
  ref.button(BUTTON.MENU);
  ref.run(2);
  song.run(2);
  song.button(BUTTON.PLAY);
  song.run(2);
  for (const d of [box, ref, song]) {
    d.run(3 * SECOND);
  }
  const tour = box.heard();
  ok(
    rms(tour) > 0.01 && sameAudio(tour, ref.heard()) && box.screen() === ref.screen(),
    `SHIFT + PLAY starts the tour: three seconds of it are MENU's tour sample for sample (rms ` +
      `${rms(tour).toFixed(3)}), and the display is the same`,
  );
  ok(
    !sameAudio(tour, song.heard()) && box.screen() !== song.screen(),
    `and it starts no song: PLAY alone sounds and looks different (rms ${rms(song.heard()).toFixed(3)})`,
  );
  // any button ends the tour, and then nothing runs: the song was not started behind it
  box.button(BUTTON.RETURN);
  box.run(SECOND);
  const after = level(box, 2);
  ref.run(8 + SECOND);
  const going = level(ref, 2);
  ok(
    after < 0.0005 && going > 0.01,
    `the tour ended (RETURN): silence (rms ${after.toFixed(4)}; the tour left running: ${going.toFixed(3)}) - no ` +
      `song runs`,
  );
}
{
  // while a song runs: SHIFT + PLAY is the tour all the same, as MENU then (the song stops for it)
  const box = start();
  const ref = start();
  for (const d of [box, ref]) {
    d.button(BUTTON.PLAY);
    d.run(SECOND);
    d.listen();
  }
  box.shift(BUTTON.PLAY);
  ref.run(2);
  ref.button(BUTTON.MENU);
  ref.run(2);
  box.run(3 * SECOND);
  ref.run(3 * SECOND);
  ok(
    sameAudio(box.heard(), ref.heard()) && box.screen() === ref.screen(),
    'SHIFT + PLAY while the song runs: the tour, as MENU then - the same sound and display',
  );
}
{
  // an encoder pressed ends the tour, as every button does, and does nothing else (on SONG encoder 1 adds a bar)
  const box = press(start(), BUTTON.K5, 2);
  box.shift(BUTTON.PLAY);
  box.run(Math.round(0.5 * SECOND));
  box.button(BUTTON.X1);
  box.run(SECOND);
  const after = level(box, 2);
  ok(
    after < 0.0005 && same(box.song().bytes, factory),
    `encoder 1 pressed while the tour runs (begun on SONG): the tour ends (rms ${after.toFixed(4)}) and no bar is ` +
      `added`,
  );
}
{
  // SHIFT + STOP while the song runs: it stops, as with STOP - and that was no first press of a reset
  const box = start();
  const ref = start();
  // (a sound that is not the factory's: F4 RANDOM. Both devices are asked for it, to run as many blocks)
  const made = patch(box);
  patch(ref);
  box.button(BUTTON.F4);
  ref.button(BUTTON.F4);
  box.run(SECOND);
  ref.run(SECOND);
  const changed = patch(box);
  patch(ref);
  for (const d of [box, ref]) {
    d.button(BUTTON.PLAY);
    d.run(SECOND);
    d.listen();
  }
  box.shift(BUTTON.STOP);
  ref.run(2);
  ref.button(BUTTON.STOP);
  ref.run(2);
  // (two seconds for the echo and the reverb to end)
  box.run(2 * SECOND);
  ref.run(2 * SECOND);
  const stopped = sameAudio(box.heard(), ref.heard());
  const after = level(box, 1);
  ok(
    changed !== made && stopped && after < 0.0005,
    `SHIFT + STOP while the song runs stops it, sample for sample as STOP does (two seconds later: rms ` +
      `${after.toFixed(4)})`,
  );

  // a second SHIFT + STOP, now with nothing running, is the first press of the reset: it only asks
  const fresh = start();
  fresh.button(BUTTON.F4);
  fresh.run(SECOND);
  fresh.button(BUTTON.PLAY);
  fresh.run(SECOND);
  fresh.shift(BUTTON.STOP);
  fresh.run(Math.round(0.5 * SECOND));
  fresh.shift(BUTTON.STOP);
  const kept = patch(fresh);
  fresh.run(Math.round(0.5 * SECOND));
  fresh.shift(BUTTON.STOP);
  ok(
    kept === changed && patch(fresh) === made,
    'that press armed no reset: SHIFT + STOP once more only asks (the sound is still the changed one), and the one ' +
      'after it resets',
  );
}
{
  // SHIFT + STOP twice with nothing running: the factory state, as SHIFT + MENU twice
  const change = () => {
    const files = new Map();
    const d = device(files);
    d.run(SECOND);
    // a step in A (SEQ), a mute (MIX), a bar (SONG); then the first sound page, RANDOM, SAVE
    d.button(BUTTON.K5);
    d.button(BUTTON.DATA_PUSH);
    press(d, BUTTON.K4, 2);
    d.button(BUTTON.DATA_PUSH);
    press(d, BUTTON.K5, 2);
    d.button(BUTTON.DATA_PUSH);
    d.button(BUTTON.RETURN);
    d.button(BUTTON.F4);
    d.button(BUTTON.F6);
    d.run(SECOND);
    return d;
  };
  // (the MUSIC kit's pad 1 as it comes: the song pages chose that kit)
  const made = patch(press(press(start(), BUTTON.K5), BUTTON.RETURN));
  const box = change();
  const ref = change();
  const sound = patch(box);
  const song = box.song().bytes;
  const stored = box.files.size;
  // (a press at once after the first is none: a key hit twice by habit, or one that bounces)
  const quick = change();
  quick.shift(BUTTON.STOP);
  quick.shift(BUTTON.STOP);
  quick.run(SECOND);
  ok(patch(quick) === sound, 'SHIFT + STOP twice within a third of a second: the second press is none, nothing is reset');
  box.shift(BUTTON.STOP);
  box.run(Math.round(0.5 * SECOND));
  box.shift(BUTTON.STOP);
  ref.shift(BUTTON.MENU);
  ref.shift(BUTTON.MENU);
  box.run(SECOND);
  ref.run(SECOND);
  const s = box.song().bytes;
  ok(
    sound !== made && !same(song, factory) && stored > 0 && patch(box) === made && same(s, factory),
    'SHIFT + STOP twice with nothing running: the factory reset - the changed, saved sound and the changed song ' +
      '(a step, a mute, a bar) are as they came',
  );
  ok(
    same(s, ref.song().bytes) && patch(box) === patch(ref) && sameFiles(box.files, ref.files),
    `and it is what SHIFT + MENU twice does: the same song, sound and stored files (${box.files.size} files)`,
  );

  // the second press counts for three seconds only
  const slow = change();
  slow.shift(BUTTON.STOP);
  slow.run(Math.round(3.3 * SECOND));
  slow.shift(BUTTON.STOP);
  const kept = patch(slow) === sound;
  slow.run(Math.round(0.5 * SECOND));
  slow.shift(BUTTON.STOP);
  ok(
    kept && patch(slow) === made,
    'SHIFT + STOP, more than three seconds, SHIFT + STOP: no reset, it asks again - and the press after that resets',
  );
}

// ---- 7. taps on the display
// SEQ: a tile is its pad - a step of the selected sound
{
  const box = onH(ON_SEQ);
  const ref = onH(ON_SEQ);
  tap(box, tile(5));
  ref.pad(6);
  let s = box.song().bytes;
  ok(
    same(stepList(s, H, FIRST), [5]) && same(s, ref.song().bytes),
    `a tap on tile 6 on SEQ: its step is on (step ${list(stepList(s, H, FIRST))}), the same song as with pad 6`,
  );
  tap(box, tile(5));
  tap(box, tile(15));
  tap(box, tile(0));
  s = box.song().bytes;
  ok(
    same(stepList(s, H, FIRST), [0, 15]),
    `the tile again: off; tiles 16 and 1: the corners are steps 16 and 1 (H: ${list(stepList(s, H, FIRST))})`,
  );
}
{
  // at 32 steps, with steps 17-32 shown: the tile is the step of that window
  const box = onH(ON_SEQ);
  const ref = onH(ON_SEQ);
  box.shift(BUTTON.F6);
  ref.shift(BUTTON.F6);
  box.shift(BUTTON.X6);
  ref.shift(BUTTON.RIGHT);
  tap(box, tile(2));
  ref.pad(3);
  const s = box.song().bytes;
  ok(
    same(stepList(s, H, FIRST), [18]) && same(s, ref.song().bytes),
    `a tap on tile 3 with steps 17-32 shown: step ${list(stepList(s, H, FIRST))}, the same song as with pad 3`,
  );
}
{
  // SHIFT + a tile: that sound is heard and selected, and no step is set; it lets go by itself
  const box = onH(ON_SEQ);
  const ref = onH(ON_SEQ);
  box.listen();
  shiftTap(box, tile(HELD));
  box.run(SECOND);
  const heard = rms(box.heard());
  box.run(SECOND);
  const after = level(box, 0.5);
  const now = selected(box);
  const none = empty(box.song().bytes, H);
  tap(box, tile(0));
  shiftPad(ref, HELD + 1);
  ref.pad(1);
  const s = box.song().bytes;
  ok(
    heard > 0.005 && after < 0.0005 && now === HELD && none,
    `SHIFT + a tap on tile ${HELD + 1} on SEQ: that sound is heard (rms ${heard.toFixed(3)}) and selected, it lets ` +
      `go by itself (two seconds on: ${after.toFixed(4)}), no step is set`,
  );
  ok(
    same(stepList(s, H, HELD), [0]) && same(s, ref.song().bytes),
    `tile 1 is then a step of that sound, the same song as with SHIFT + pad ${HELD + 1} and pad 1`,
  );
}
{
  // REC lit: the tiles are the kit, as the pads are then
  const box = onH(ON_SEQ);
  box.button(BUTTON.REC);
  box.listen();
  tap(box, tile(9));
  box.run(SECOND);
  const heard = rms(box.heard());
  ok(
    heard > 0.005 && selected(box) === 9 && empty(box.song().bytes, H),
    `a tap on tile 10 on SEQ with REC lit: sound 10 plays (rms ${heard.toFixed(3)}) and is selected, no step is set`,
  );
}

// AUTO: a tile is a point of the lane
{
  const box = onH(ON_AUTO);
  const ref = onH(ON_AUTO);
  box.turn(2, 1);
  ref.turn(2, 1);
  tap(box, tile(9));
  ref.pad(10);
  let s = box.song().bytes;
  ok(
    same(points(s, H), [9]) && same(s, ref.song().bytes),
    `a tap on tile 10 on AUTO: a point on its step (step ${list(points(s, H))}), the same song as with pad 10`,
  );
  tap(box, tile(9));
  s = box.song().bytes;
  const off = empty(s, H);
  box.listen();
  shiftTap(box, tile(7));
  box.run(SECOND);
  const heard = rms(box.heard());
  ok(
    off && heard > 0.005 && selected(box) === 7 && empty(box.song().bytes, H),
    `the tile again: the point is gone. SHIFT + a tap on tile 8: that sound is heard (rms ${heard.toFixed(3)}) and ` +
      `selected, and no point is set`,
  );
}

// SONG: tiles 1-8 a pattern, 9-16 the intensity; with SHIFT the arrangement
{
  const box = onH(ON_SONG);
  tap(box, tile(G));
  // (the step set on SEQ shows which pattern it is)
  press(box, BUTTON.K5, 3);
  box.button(BUTTON.DATA_PUSH);
  let s = box.song().bytes;
  ok(
    same(stepList(s, G, FIRST), [0]) && empty(s, H),
    'a tap on tile 7 on SONG: pattern G - the step set after it on SEQ is in G',
  );
  press(box, BUTTON.K5);
  const full = box.param(INTENSITY);
  tap(box, tile(11));
  box.run(12);
  const half = box.param(INTENSITY);
  tap(box, tile(8));
  box.run(12);
  ok(
    full === 1 && half === 0.5 && box.param(INTENSITY) === 0.125,
    `a tap on tile 12, then on tile 9: the intensity is ${half}, then ${box.param(INTENSITY)} (it was ${full})`,
  );
}
{
  const box = press(start(), BUTTON.K5, 2);
  const ref = press(start(), BUTTON.K5, 2);
  shiftTap(box, tile(C));
  shiftPad(ref, 3);
  let s = box.song().bytes;
  ok(
    arrLen(s) === arrLen(factory) + 1 && arr(s)[arrLen(s) - 1] === C && same(s, ref.song().bytes),
    `SHIFT + a tap on tile 3 on SONG: pattern C is a bar more (${arrLen(s)} bars), the same song as with SHIFT + pad 3`,
  );
  shiftTap(box, tile(9));
  shiftPad(ref, 10);
  s = box.song().bytes;
  const less = same(arr(s), arr(factory)) && same(s, ref.song().bytes);
  shiftTap(box, tile(15));
  const asked = same(box.song().bytes, s);
  shiftTap(box, tile(15));
  shiftTap(box, tile(15));
  s = box.song().bytes;
  ok(
    less && asked && arrLen(s) === 0,
    `SHIFT + a tap on tile 10: the last bar is gone, as SHIFT + pad 10. SHIFT + tile 16 asks, and tapped twice the ` +
      `arrangement is cleared (${arrLen(s)} bars)`,
  );
}

// MIX: a tile selects and mutes its sound, with SHIFT it is the solo
{
  const box = press(start(), BUTTON.K4, 2);
  const ref = press(start(), BUTTON.K4, 2);
  tap(box, tile(5));
  ref.pad(6);
  let s = box.song().bytes;
  const muted = mutes(s) === 1 << 5 && selected(box) === 5 && same(s, ref.song().bytes);
  tap(box, tile(5));
  s = box.song().bytes;
  ok(
    muted && mutes(s) === 0,
    'a tap on tile 6 on MIX: that sound is selected and muted, the same song as with pad 6; again: it is heard',
  );
  shiftTap(box, tile(7));
  const alone = solo(box, 7);
  s = box.song().bytes;
  shiftTap(box, tile(7));
  ok(
    alone === 1 && solo(box, 7) === 0 && selected(box) === 7 && mutes(s) === 0,
    `SHIFT + a tap on tile 8 on MIX: its solo, on and off (mix_8_solo ${alone}, then ${solo(box, 7)}), and no mute`,
  );
}

// PERFORM, STEPS: any step of any sound, and the name left of the steps
{
  const box = onH(ON_PERFORM);
  const ref = onH(ON_PERFORM);
  tap(box, cell(3, 9));
  // (the pads' way to the same: SHIFT + pad 4 selects the sound, pad 10 is its step)
  shiftPad(ref, 4);
  ref.pad(10);
  let s = box.song().bytes;
  ok(
    same(stepList(s, H, 3), [9]) && selected(box) === 3 && same(s, ref.song().bytes),
    `a tap on step 10 of row 4 on PERFORM, STEPS: sound 4 is selected and its step is on (` +
      `${list(stepList(s, H, 3))}), the same song as with SHIFT + pad 4 and pad 10`,
  );
  tap(box, cell(3, 9));
  tap(box, cell(0, 0));
  tap(box, cell(15, 15));
  s = box.song().bytes;
  ok(
    same(stepList(s, H, 3), []) &&
      same(stepList(s, H, 0), [0]) &&
      same(stepList(s, H, 15), [15]) &&
      selected(box) === 15,
    'the step again: off. The corners of the grid: step 1 of sound 1 and step 16 of sound 16',
  );
}
{
  // at 32 steps every step of the pattern is there, half as wide
  const box = onH(ON_PERFORM);
  box.shift(BUTTON.F6);
  tap(box, cell(2, 21, 32));
  tap(box, cell(2, 31, 32));
  const s = box.song().bytes;
  ok(
    grid(s, H) === 32 && same(stepList(s, H, 2), [21, 31]),
    `at 32 steps: a tap on steps 22 and 32 of row 3 sets them (${list(stepList(s, H, 2))})`,
  );
}
{
  // the name: the sound is selected and heard, and lets go by itself
  const box = onH(ON_PERFORM);
  box.listen();
  tap(box, name(HELD_TOO));
  box.run(SECOND);
  const heard = rms(box.heard());
  box.run(SECOND);
  const after = level(box, 0.5);
  ok(
    heard > 0.005 && after < 0.0005 && selected(box) === HELD_TOO && empty(box.song().bytes, H),
    `a tap on the name of row ${HELD_TOO + 1}: that sound is selected and heard (rms ${heard.toFixed(3)}), lets go ` +
      `by itself (two seconds on: ${after.toFixed(4)}), and no step is set`,
  );
}
{
  // SOUNDS (F2): a row is its sound's pad, anywhere
  const box = onH(ON_PERFORM);
  box.button(BUTTON.F2);
  box.listen();
  tap(box, cell(HELD, 3));
  box.run(SECOND);
  const steps = rms(box.heard());
  const first = selected(box);
  box.run(SECOND);
  const after = level(box, 0.5);
  box.listen();
  tap(box, name(9));
  box.run(SECOND);
  const named = rms(box.heard());
  ok(
    steps > 0.005 &&
      first === HELD &&
      after < 0.0005 &&
      named > 0.005 &&
      selected(box) === 9 &&
      empty(box.song().bytes, H),
    `PERFORM, SOUNDS: a tap in row ${HELD + 1} plays and selects that sound (rms ${steps.toFixed(3)}; two seconds ` +
      `on: ${after.toFixed(4)}), one on the name of row 10 that one (rms ${named.toFixed(3)}); no step is set`,
  );
}
{
  // MUTES (F3): a row is its sound's mute, with SHIFT its solo
  const box = onH(ON_PERFORM);
  const ref = onH(ON_PERFORM);
  box.button(BUTTON.F3);
  ref.button(BUTTON.F3);
  tap(box, cell(6, 10));
  tap(box, name(2));
  ref.pad(7);
  ref.pad(3);
  let s = box.song().bytes;
  const muted = mutes(s) === ((1 << 6) | (1 << 2)) && selected(box) === 2 && same(s, ref.song().bytes);
  tap(box, cell(6, 1));
  s = box.song().bytes;
  ok(
    muted && mutes(s) === 1 << 2 && empty(s, H),
    `PERFORM, MUTES: a tap in row 7 and one on the name of row 3 mute those sounds, the same song as with pads 7 ` +
      `and 3; row 7 again: heard (mutes: ${mutes(s).toString(2)}); no step is set`,
  );
  shiftTap(box, cell(4, 5));
  const alone = solo(box, 4);
  ok(
    alone === 1 && mutes(box.song().bytes) === 1 << 2,
    `SHIFT + a tap in row 5: its solo (mix_5_solo ${alone}), and no mute`,
  );
}
{
  // PATTERN (F4): a row is nothing
  const box = onH(ON_PERFORM);
  box.button(BUTTON.F4);
  const was = box.song().bytes;
  box.take();
  box.listen();
  tap(box, cell(1, 4));
  tap(box, name(6));
  shiftTap(box, cell(9, 12));
  box.run(SECOND);
  const quiet = rms(box.heard()) < 0.0005 && box.take().length === 0;
  const now = selected(box);
  const s = box.song().bytes;
  // (the pattern is still H: back on STEPS a step lands there)
  box.button(BUTTON.F1);
  tap(box, cell(0, 0));
  ok(
    quiet && now === FIRST && same(s, was) && same(stepList(box.song().bytes, H, FIRST), [0]),
    'PERFORM, PATTERN: a tap in a row, on a name, with SHIFT - nothing: no sound, the selected sound, the song and ' +
      'the pattern shown are as they were',
  );
}

// the eight small fields: the patterns
{
  // SEQ: each of the eight. The step switched after the tap shows which pattern it is
  let right = true;
  const wrong = [];
  for (let k = 0; k < 8; k++) {
    const box = onH(ON_SEQ);
    tap(box, field(STRIP, k));
    box.button(BUTTON.DATA_PUSH);
    const s = box.song().bytes;
    for (let p = 0; p < 8; p++) {
      if (same(pattern(s, p), pattern(factory, p)) === (p === k)) {
        right = false;
        wrong.push('ABCDEFGH'[k]);
        break;
      }
    }
  }
  ok(
    right,
    `a tap on each of the eight small fields on SEQ: its pattern, A to H - the step switched next is in that pattern ` +
      `and in no other (wrong: ${wrong.join(' ') || 'none'})`,
  );
}
{
  // AUTO and PERFORM: from H to G, as LEFT goes
  const box = onH(ON_AUTO);
  const ref = onH(ON_AUTO);
  tap(box, field(STRIP, G));
  ref.button(BUTTON.LEFT);
  box.turn(2, 1);
  ref.turn(2, 1);
  tap(box, tile(0));
  ref.pad(1);
  let s = box.song().bytes;
  ok(
    same(points(s, G), [0]) && empty(s, H) && same(s, ref.song().bytes),
    'a tap on the seventh small field on AUTO: pattern G - the point set next is in G, the same song as with LEFT',
  );
  const perform = onH(ON_PERFORM);
  const other = onH(ON_PERFORM);
  tap(perform, field(STRIP_PERFORM, G));
  other.button(BUTTON.LEFT);
  tap(perform, cell(0, 0));
  other.pad(1);
  s = perform.song().bytes;
  ok(
    same(stepList(s, G, FIRST), [0]) && empty(s, H) && same(s, other.song().bytes),
    'a tap on the seventh small field on PERFORM (it is at the left there): pattern G, the same song as with LEFT',
  );
}

// the pill in the top line
{
  // a sound page and LINK: the other kit, what the kit key does
  for (const [title, key, times] of [
    ['OSC', BUTTON.RETURN, 1],
    ['FX', BUTTON.K4, 1],
    ['LINK', BUTTON.K6, 1],
  ]) {
    const box = press(start(), key, times);
    const ref = press(start(), key, times);
    const sfx = patch(box);
    patch(ref);
    tap(box, PILL);
    ref.shift(BUTTON.ENTER);
    box.run(4 + 4 * SECOND);
    ref.run(4 * SECOND);
    const shows = box.screen() === ref.screen();
    const music = patch(box);
    const alike = music === patch(ref);
    tap(box, PILL);
    ok(
      music !== sfx && alike && shows && patch(box) === sfx,
      `a tap on the pill on ${title}: the other kit, with the display SHIFT + ENTER leaves; a tap again: the first kit`,
    );
  }
}
{
  // the song's pages: LOOP / SONG. PLAY tells them apart on the empty pattern H: LOOP repeats H (silence), SONG plays
  // the arrangement. Each page opens from SEQ, which chose LOOP - but SONG, which chooses SONG
  const PAGES = [
    ['SEQ', (d) => d, BUTTON.F1],
    ['SONG', (d) => press(d, BUTTON.K5), BUTTON.F1],
    ['AUTO', (d) => press(d, BUTTON.K5, 2), BUTTON.F1],
    ['PERFORM', (d) => press(d, BUTTON.K5, 3), -1],
    ['MIX', (d) => press(d, BUTTON.K4, 2), -1],
    ['MASTER', (d) => press(d, BUTTON.K4, 3), -1],
  ];
  for (const [title, open, key] of PAGES) {
    const at = (taps) => {
      const d = open(onH(ON_SEQ));
      for (let i = 0; i < taps; i++) {
        tap(d, PILL);
      }
      return d;
    };
    // (F1 is LOOP / SONG on SEQ, SONG and AUTO: the display must be the one it leaves)
    let shows = true;
    if (key >= 0) {
      const ref = open(onH(ON_SEQ));
      ref.button(key);
      shows = at(1).screen() === ref.screen();
    }
    const none = plays(at(0));
    const once = plays(at(1));
    const twice = plays(at(2));
    const loop = (v) => v < 0.0005;
    ok(
      shows && loop(none) !== loop(once) && loop(twice) === loop(none) && Math.max(none, once) > 0.01,
      `a tap on the pill on ${title}: ${loop(none) ? 'LOOP becomes SONG' : 'SONG becomes LOOP'}, and a second tap ` +
        `makes it ${loop(none) ? 'LOOP' : 'SONG'} again (PLAY on the empty H: rms ${none.toFixed(3)}, ` +
        `${once.toFixed(3)}, ${twice.toFixed(3)})${key >= 0 ? ', the display as F1 leaves it' : ''}`,
    );
  }
}

// taps that are nothing
{
  // beside everything: between the tiles, between the tiles and the values, in the top line, under it; on a sound
  // page between its four values, where tiles are on SEQ. The device beside it runs as many blocks and is not touched
  const NOWHERE = [
    [68, 85],
    [98, 113],
    [249, 150],
    [100, 17],
    [150, 47],
    [475, 150],
  ];
  for (const [title, open] of [
    ['SEQ', () => onH(ON_SEQ)],
    ['a sound page', () => start()],
  ]) {
    const box = open();
    const still = open();
    const sound = patch(box);
    patch(still);
    box.take();
    box.listen();
    for (const at of title === 'SEQ' ? NOWHERE : [tile(5), tile(9), [240, 90], [240, 170], [100, 17]]) {
      tap(box, at);
      shiftTap(box, at);
      still.run(20);
    }
    box.run(SECOND);
    still.run(SECOND);
    const quiet = box.take().length === 0 && rms(box.heard()) < 0.0005;
    const shows = box.screen() === still.screen();
    ok(
      quiet && shows && patch(box) === sound && selected(box) === FIRST && same(box.song().bytes, factory),
      `taps beside everything on ${title}, with SHIFT and without: nothing - no sound, no MIDI, the display, the ` +
        `sound and the song as they were`,
    );
  }
}
{
  // a touch that is no tap coming down: the finger moving or going up over a tile; a place outside the display; a
  // value that is no number
  const box = onH(ON_SEQ);
  const [x, y] = tile(5);
  box.event(EVENT.TOUCH, TOUCH.MOVE, 1, y * 512 + x);
  box.run(4);
  box.event(EVENT.TOUCH, TOUCH.UP, 0, y * 512 + x);
  box.run(4);
  const moved = empty(box.song().bytes, H);
  const NO_PLACE = [y * 512 + 500, 400 * 512 + x, 330 * 512 + 490, -1, -(y * 512 + x), 1e9, NaN, Infinity, -Infinity];
  for (const value of NO_PLACE) {
    box.event(EVENT.TOUCH, TOUCH.DOWN, 1, value);
    box.run(4);
    box.event(EVENT.TOUCH, TOUCH.UP, 0, value);
    box.run(4);
  }
  // (an id that is none of the three)
  box.event(EVENT.TOUCH, 3, 1, y * 512 + x);
  box.event(EVENT.TOUCH, 200, 1, y * 512 + x);
  box.run(4);
  const s = box.song().bytes;
  tap(box, tile(5));
  ok(
    moved && same(s, factory) && same(stepList(box.song().bytes, H, FIRST), [5]),
    'a finger that moves or goes up over a tile, a touch outside the display, one whose value is no number, one of ' +
      'an unknown kind: nothing - and the tile still takes a tap after them',
  );
}
{
  // while HOME's page is shown: nothing, on a tile, a small field, the pill
  const box = onH(ON_SEQ);
  const still = onH(ON_SEQ);
  box.button(BUTTON.HOME);
  still.button(BUTTON.HOME);
  for (const at of [tile(5), field(STRIP, 2), PILL]) {
    tap(box, at);
    shiftTap(box, at);
    still.run(20);
  }
  const shows = box.screen() === still.screen();
  box.button(BUTTON.HOME);
  const s = box.song().bytes;
  // (still LOOP on the empty H: PLAY is silence. And still pattern H: the tile's step is there)
  const loop = plays(box);
  tap(box, tile(5));
  ok(
    shows && same(s, factory) && loop < 0.0005 && same(stepList(box.song().bytes, H, FIRST), [5]),
    'taps while HOME shows the controls: nothing - no step, no other pattern, still LOOP, the same display; with ' +
      'HOME closed the tile takes a tap again',
  );
}
{
  // while the tour runs: the tap ends it and does nothing else (the tour began on SEQ, and comes back to pattern A)
  const box = onH(ON_SEQ);
  const ref = onH(ON_SEQ);
  for (const d of [box, ref]) {
    d.shift(BUTTON.PLAY);
    d.run(Math.round(0.5 * SECOND));
  }
  tap(box, tile(5));
  // (the tour ended with a button, for as many blocks)
  ref.button(BUTTON.RETURN);
  box.run(SECOND);
  ref.run(SECOND);
  const after = level(box, 2);
  const shows = box.screen() === ref.screen();
  const s = box.song().bytes;
  tap(box, tile(5));
  ok(
    after < 0.0005 && shows && same(s, factory),
    `a tap on a tile while the tour runs: the tour ends (rms ${after.toFixed(4)}; the display is the one RETURN ` +
      `leaves) and no step is set`,
  );
  const then = box.song().bytes;
  ok(
    !same(pattern(then, A), pattern(factory, A)) && empty(then, H),
    'the tap after that is a tile again: it switches its step, in pattern A where the tour ends',
  );
}
{
  // a touch that says DOWN in its id but 0 in "down" (no host sends it; the fuzzers do) is a finger all the same:
  // it ends the tour and does nothing else. On a tile: no step
  const box = onH(ON_SEQ);
  const ref = onH(ON_SEQ);
  for (const d of [box, ref]) {
    d.shift(BUTTON.PLAY);
    d.run(Math.round(0.5 * SECOND));
  }
  const [x, y] = tile(5);
  box.event(EVENT.TOUCH, TOUCH.DOWN, 0, y * 512 + x);
  box.run(8);
  ref.button(BUTTON.RETURN);
  box.run(SECOND);
  ref.run(SECOND);
  const after = level(box, 2);
  ok(
    after < 0.0005 && box.screen() === ref.screen() && same(box.song().bytes, factory),
    `a touch on a tile that says "down: 0" while the tour runs: the tour ends (rms ${after.toFixed(4)}; the ` +
      `display is the one RETURN leaves) and no step is set`,
  );
}
{
  // ... and on the pill, five seconds into the tour (it is reshaping sound 9 of the SFX kit then): the kit stays, so
  // the tour writes into no sound of the other kit - both kits' sound 9 are what a tour ended with RETURN leaves
  const box = start();
  const ref = start();
  for (const d of [box, ref]) {
    d.shift(BUTTON.PLAY);
    d.run(5 * SECOND);
  }
  box.event(EVENT.TOUCH, TOUCH.DOWN, 0, PILL[1] * 512 + PILL[0]);
  box.run(8);
  ref.button(BUTTON.RETURN);
  for (const d of [box, ref]) {
    d.run(2 * SECOND);
  }
  const shows = box.screen() === ref.screen();
  const sfx = patch(box, 8) === patch(ref, 8);
  for (const d of [box, ref]) {
    shifted(d, () => d.button(BUTTON.DATA_PUSH));
  }
  const music = patch(box, 8) === patch(ref, 8);
  ok(
    shows && sfx && music,
    `the same touch on the pill, five seconds into the tour: the tour ends and the kit is not changed under it ` +
      `(display as after RETURN: ${shows}; sound 9 of this kit: ${sfx}, of the other kit: ${music})`,
  );
}

// ---- notes over MIDI: the kit from outside, as before
{
  const box = start();
  box.take();
  box.listen();
  box.midi(0x90, NOTE_PADS + 2, 100);
  box.run(40);
  box.midi(0x80, NOTE_PADS + 2, 0);
  box.run(SECOND);
  const heard = rms(box.heard());
  ok(
    heard > 0.005 && selected(box) === 2 && box.take().length === 0,
    `note ${NOTE_PADS + 2} over MIDI plays and selects sound 3, as before (rms ${heard.toFixed(3)}), and nothing is ` +
      `sent back`,
  );
}

console.log(failed ? `box FAILED (${failed})` : 'box PASSED');
process.exit(failed ? 1 : 0);
