# Firmware Add A Page Or Key

This page is the recipe for giving the device a new soft key (F1 to F6) on a page that exists, or a whole new page.
It tells you which files to touch, in which order, how to test it, and the traps. The worked example in the code is
PERFORM, the page added in firmware 1.7.0.

New to the firmware? Read [Firmware Internals](Firmware-Internals) first.

## What you will change

| File | For a soft key | For a page |
|---|---|---|
| `sfx-forge/fw_state.h` | its caption in `SOFT` (and `soft_caption` if it changes with the state) | `PG_...` in the enum, `TAB_OF`, a row in `SOFT`, `soft_set` |
| `sfx-forge/fw_pages.h` | | `tab_key`, `set_page`, `arrow`, `encoder` |
| `sfx-forge/fw_softkeys.h` | its `case` in the page's `soft_...` function | a new `soft_...` function |
| `sfx-forge/fw_events.h` | its line in the page's `HELP_...` table | the page's branch in `pad_job`, the F1 to F6 branch in `on_event`, a new `HELP_...` table, and the ways without pads: `data_job`, `push_job`, `touch_down` |
| `sfx-forge/fw_draw_pages.h` | | a `draw_...` function |
| `sfx-forge/fw_draw.h` | | `on_draw`, parts 2 to 6 |
| `fw_stage_input.h`, `fw_stage_draw.h` | only if the stage should have the button | only if the stage should show it |
| `tests/`, `build.sh` | a scene and a check | a check on `tests/host.mjs`, and the page's cases in `tests/check-box.mjs` |
| `docs/MANUAL.md`, `README.md`, `docs/figures.py` | section 20, "Playing it", the cheat sheet | the same |

## How the pieces call each other

```mermaid
flowchart TB
  key["a key is pressed"]
  onevent["on_event<br/>fw_events.h"]
  tabkey["tab_key, set_page<br/>fw_pages.h"]
  soft["soft_seq, soft_song ...<br/>fw_softkeys.h"]
  song["SONG, or a sound<br/>fw_state.h"]
  caption["SOFT, soft_caption<br/>fw_state.h"]
  ondraw["on_draw<br/>fw_draw.h"]
  drawpage["draw_...<br/>fw_draw_pages.h"]
  help["HELP_... tables<br/>fw_events.h"]
  key --> onevent
  onevent -->|"K1 to K6"| tabkey
  onevent -->|"F1 to F6, by page"| soft
  onevent -->|"a pad: pad_job. DATA pressed, a tap: the same job"| song
  soft --> song
  ondraw -->|"part 2: HOME"| help
  ondraw -->|"part 5"| drawpage
  ondraw -->|"part 6"| caption
  drawpage --> song
```

## A soft key on a page that exists

1. **The caption.** In `fw_state.h`, write it into the `SOFT` table. A caption has at most 7 characters. If it
   changes with the state, handle it in `soft_caption`.
2. **The case.** In `fw_softkeys.h`, add its `case` in `soft_sound`, `soft_seq`, `soft_song`, `soft_auto`,
   `soft_mix` or `soft_perform`. `f` is 0 for F1. SHIFT is the variable `shift`.
3. **What it does.** Use the helpers that exist:

   | The key ... | Do this |
   |---|---|
   | changes the song | change `SONG`. Call `undo_mark` (`fw_edit.h`) first if UNDO should take it back |
   | changes a sound | `keep_undo(slot)` before, `changed(slot)` after |
   | throws much away | ask twice with `confirm("...")` |
   | says something | `say("...")` |
   | does what a key of another page does | call that key's function, as `soft_perform` does |

4. **HOME.** In `fw_events.h`, add the line to the page's `HELP_...` table. A table has at most 11 rows, and all
   seven are full: a new line is put into a row that exists. A text that is too wide for its row is cut
   without a word, so look at a screenshot.
5. **The stage**, if it should have the button: the hit test in `stage_event` and the drawing in `on_stage`. The
   same numbers stand in both files.
6. **A test** (below), and the documents.

## A page

A page hangs on one of the six K keys. There is no seventh key, so a new page is one more press of a key that
exists.

1. **`fw_state.h`.** Add `PG_...` to the enum. **The order of the list is used**: a sound page goes before
   `PG_SEQ` and gets a row in `PAGE_PARAMS`; `PG_SEQ` to `PG_MASTER` are the song's pages; a page that is neither
   goes after `PG_LINK`. Add its entry in `TAB_OF` (a missing one stops the build). Look at `mix_page`,
   `sound_page`, `song_keys` and `pattern_keys`: is the new page one of them?
2. **`fw_pages.h`.** `tab_key` (which press of which K key opens it), `set_page` (the K key's label, at most 7
   characters), `arrow` (LEFT / RIGHT) and `encoder` (what the four encoders turn).
3. **Soft keys.** A row in `SOFT` (raise the table's first size), its case in `soft_set`, a function `soft_...`,
   and the branch in `on_event` under "F1-F6: by page". Call `relabel()` when the captions change.
4. **Pads.** The page's branch in `pad_job` (`fw_events.h`), which `on_event`'s pad case calls. A pad let go must
   end what it began, whatever the mode is by then. `pad_job` answers what a press began that only a release ends
   (0 nothing, 1 a sound, 2 a sound and its note to the game): a tap has no release of its own and needs the answer.
5. **The way without pads.** Whatever the page's pads, a key of the keyboard, ENTER, LEFT, MENU or RIGHT do must
   also be within reach without them ([the rule](#every-job-has-a-way-without-pads), below): the page's `case` in
   `data_job` (DATA pressed), in `push_job` if an encoder pressed should do something, and in `touch_down` if a
   finger can hit what the page draws.
6. **Display.** A `draw_...` function in `fw_draw_pages.h`. What a finger can hit is drawn at the numbers of the
   layout in `fw_events.h` (`TILE_...`, `STRIP_...`, `PF_...`, `PILL_...`), which `touch_down` asks too. Then, in
   `on_draw`:
   - part 2: HOME, with a new `HELP_...` table. Each row names the way without pads beside the pad's;
   - part 3: `TITLE` and `FIRST` (a missing entry stops the build), and the `pages` line that counts the pages of
     each key;
   - part 4: the pads' lights, and the page's number in the lights' cache word `led`. Everything that decides a
     light must be in that word, and it must still fit;
   - part 5: `vibe_link_page` (the page's name for the host) and the page's branch;
   - part 6: which key is dimmed or lit.
7. **The stage**, if the page should have a tab there: `ST_PAGE` and `ST_N` in `fw_stage_input.h`, the names in
   `on_stage`.
8. **Update the comments** that list pages: the header of `sfx-forge.c` and of each part you touched.

## Every job has a way without pads

From firmware 1.8.0 this is a rule of the firmware: **every job has a way without pads, keys, ENTER, LEFT, MENU and
RIGHT.** A VIBE Box has none of them. What a pad or a key does stays as it is; the second way is added beside it.
The ways that exist, all in `fw_events.h`:

| A Box has | It does | Where |
|---|---|---|
| DATA pressed, a short press without SHIFT | the pad under the cursor, by page | `data_job` |
| encoder 1 to 4 pressed | SONG: 1 adds the pattern shown as a bar, 2 takes the last bar away, SHIFT + 2 clears all (it asks twice). MIX and PERFORM: 1 is the selected sound's mute, with SHIFT its solo. Every other one does nothing | `push_job` |
| A pressed, B pressed | LEFT, RIGHT, with SHIFT too | `on_event` calls `arrow` |
| SHIFT + PLAY | the tour, as MENU | `on_event` |
| SHIFT + STOP while nothing plays | the factory reset, as SHIFT + MENU: it asks, and a second press within three seconds does it | `on_event` calls `factory_reset` |
| a finger on the display | a tile or a row as its pad, the eight patterns, the pill in the top line | `touch_down`, with `tile_hit` |
| SHIFT + DATA pressed, a finger on the kit's name | the other kit, as SHIFT + ENTER | `kit_other` |

Four things to know before you add to them:

- **A tap has no release.** DATA pressed and a finger call `tap_pad` (or `tap_pick`, for SHIFT + a pad), which calls
  `pad_job` as a press. The sound it began is let go by `tap_poll` about 0.2 seconds later (`tap_release` in
  `fw_sequencer.h`), and its note to the game ends with it. A sound that a hand on a pad, a note from outside or
  the stage's mouse holds is left to them (`hand_on`, `hand_holds`, `pad_hands`).
- **The firmware owns the encoders' pushes.** `vibe_on_init` calls `vibe_extras_own(1)`. Without it a host makes
  pads 1 to 4 of the first four pushes.
- **A finger does nothing under HOME's text**, and any finger that comes down ends the tour and does nothing else.
- **SHIFT + STOP pressed less than a third of a second after the one before** is not counted: STOP is a key that
  is hit twice by habit, and the reset must not come from that.

`tests/check-box.mjs` plays the firmware with only what a Box has, and plays the pads beside it on a second device:
the song both send must be the same. Add your page's cases there. No VIBE Box was tried:
[What Is Tested](What-Is-Tested#without-pads-the-vibe-box).

## How to test it

A check drives the built firmware and reads the song it sends back. For a key with SHIFT, pads or SysEx, use the
small host `tests/host.mjs`. It also presses the encoders (`BUTTON.X1` to `X6`, `BUTTON.DATA_PUSH`) and taps the
display (`d.tap(x, y)`). This complete check presses K5 (the SEQ page) and F3 (FILL) and looks at the song:

```js
// tests/check-mykey.mjs
import { load, SECOND, BUTTON } from './host.mjs';
import { stepList, same } from './song-read.mjs';

const device = load(process.argv[2] || 'build/sfx-forge.wasm');
const d = device(); // the factory state, nothing stored
d.run(SECOND);
d.button(BUTTON.K5); // the SEQ page
d.button(BUTTON.F3); // FILL: the selected sound on every beat
const song = d.song().bytes; // the packed song the device sends back
const good = same(stepList(song, 0, 0), [0, 4, 8, 12]); // pattern A, sound 1
console.log(good ? '  ok    F3 fills every beat' : '  FAIL  F3 fills every beat');
console.log(good ? 'mykey PASSED' : 'mykey FAILED');
process.exit(good ? 0 : 1);
```

1. Run `sh build.sh quick` to build the firmware.
2. Run `node tests/check-mykey.mjs build/sfx-forge.wasm`. You see one `ok` line and `mykey PASSED`.
3. Add its line to `build.sh`, beside `check-perform.mjs`. `tests/check-perform.mjs` is the model for a whole page.

A key that needs neither SHIFT nor SysEx can be a scene instead: `tests/<name>.json` played by the SDK's
`wasmtest`, and `tests/check-<name>.mjs`. Copy `edit.json` with `check-edit.mjs`. A scene needs three lines in
`build.sh`: `mkdir -p out/<name>`, the `wasmtest` line, and the check.

`vibe-check` (run by `build.sh`) also presses the buttons and looks whether the display changes, and whether HOME
shows something.

## The traps

- **Scripts that count K presses.** This is the lesson of PERFORM. A script that pressed K5 three times to come
  back from AUTO to SEQ landed on PERFORM, where F3 makes the pads mutes. Nothing stops the build for it: a check fails later with
  a wrong song, or a picture shows another page. Run `grep -n K5` over these and read every hit: `tests/*.json`,
  `tests/make-grid-scenes.mjs` (it writes `grid.json`, `regrid.json` and `take64.json`: change the script, not the
  files), `tests/check-atomic.mjs`, `tests/check-grid-keys.mjs`, `docs/shots.mjs`, `docs/video/make_videos.py`.
  In the scene files a button is a number: K5 is 14. The same holds for K1 and K4.
- **The binary's order.** The order of the parts, and of the definitions in `fw_state.h`, is the order of code and
  data in the built `.wasm`. Add at the end of a group; do not move things for tidiness.
- **Reserved keys.** Put no job on SHIFT + K1 to K6 or SHIFT + RETURN (on the VIBE those never reach a firmware),
  nor on SHIFT + DATA turned, ENTER held or DATA held (the SDK's FOCUS uses them). Leave - and + alone: they are the
  SDK's octave.
- **A job only pads can do.** A VIBE Box has none: [the rule](#every-job-has-a-way-without-pads).
- **No format changes.** A page or a key changes no byte of a patch or a song. If yours needs a new field, that is
  another recipe: [Song Format](Song-Format).

## Next

- [Firmware Add A Setting](Firmware-Add-A-Setting): when the key sets something that must be remembered.
- [Running The Tests](Running-The-Tests): every suite and what a pass looks like.
- [Release Checklist](Release-Checklist): what to do before the change ships.
- [Device Controls And Pages](Device-Controls-And-Pages): the pages as a player sees them.

## Reference

- [The maintainer's guide, Add a page or a soft key](../docs/MAINTAINING.md#add-a-page-or-a-soft-key): every step
  in full, with what each meant for PERFORM
- [The maintainer's guide, 6. Invariants](../docs/MAINTAINING.md#6-invariants)
- [fw_state.h](../sfx-forge/fw_state.h), [fw_pages.h](../sfx-forge/fw_pages.h),
  [fw_softkeys.h](../sfx-forge/fw_softkeys.h), [fw_events.h](../sfx-forge/fw_events.h),
  [fw_draw.h](../sfx-forge/fw_draw.h), [fw_draw_pages.h](../sfx-forge/fw_draw_pages.h)
- [tests/host.mjs](../tests/host.mjs), [tests/check-perform.mjs](../tests/check-perform.mjs),
  [tests/check-box.mjs](../tests/check-box.mjs),
  [tests/check-edit.mjs](../tests/check-edit.mjs), [build.sh](../build.sh)
