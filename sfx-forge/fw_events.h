/* fw_events.h – the start, and every event: pads, keys, notes, MIDI, the mouse, a finger on the display. A part of
 * sfx-forge.c.
 *
 * Holds:  vibe_on_init (the host's first call); the HOME texts (HELP_...); factory_reset; pick; perform_pad;
 *         pad_job (a pad, on the page that is open);
 *         for a device without pads, keys, ENTER, LEFT, MENU and RIGHT (a VIBE Box): kit_other; hand_on, hand_holds,
 *         tap_hold, tap_pad and tap_pick (a pad's job with no finger to let it go); data_job (DATA pressed); push_job
 *         (encoders 1-4 pressed); the display's layout where a finger asks for it (the #defines CY, CH, PILL_, TILE_,
 *         STRIP_, PF_, with tile_at and tile_hit: the draw parts draw at the same numbers); touch_down (a finger on
 *         the display);
 *         on_event (vibe_on_event in sfx-forge.c calls it for every event).
 * Needs:  every part before it.
 * Read:   on_event is where to begin when the question is "what does this key do": it decides nothing itself, it
 *         sends each event to the function that does the work. Its top comment lists the order. Nothing here gives a
 *         pad, a key, ENTER, LEFT, MENU or RIGHT another job than it had: what a Box lacks got a second way, on
 *         controls that did nothing before.
 */

/* ---- the start ------------------------------------------------------------------------------------------------- */

/* The host calls this once, before anything else. The sounds and the song: the factory's, then what the store holds
   over them. Then the player gets them, and the host is told what the firmware has (notes, parameters, the stage,
   FOCUS, the names of K1-K6). */
void vibe_on_init(float sample_rate) {
  SR = sample_rate;
  sfx_player_init(&P, SR);
  factory();
  bank_load();
  view_sync();
  /* (nothing else runs yet: the song as it was loaded is the player's) */
  song_way_start(&WAY, &SONG, &P.song);
  for (int i = 0; i < SLOTS; i++) {
    P.patch[i] = kits[KIT_MUSIC][i];
  }
  vibe_notes(VIBE_NOTES);
  vibe_params(PARAMS, P_COUNT);
  vibe_param_groups(GROUPS);
  /* the mixer as the song that was loaded has it: all of it is told (vibe_params has just put the host's values to
     where a new song has them) */
  mix_known = 0;
  mix_report();
  vibe_stage(stage_fb, SW, SH, 0x180F0B, 0);
  /* the encoders pressed are our own buttons (VB_X1 ..: on_event). Without this a host makes pads 1-4 of the first
     four and drops A and B */
  vibe_extras_own(1);
  /* DATA chooses the sound; ENTER or DATA held = FOCUS */
  vf_mode(VF_ON_HOLD);
  vf_clicks(1);
  for (int i = 0; i < TAB_COUNT; i++) {
    vibe_label(VB_K1 + i, TAB_NAME[i]);
  }
  set_page(PG_OSC);
}

/* ---- HOME: the controls of the page that is open ---------------------------------------------------------------- */
/* Up to 11 rows, so each has the whole width. A row: the control, what it does (the SDK's vg_controls draws them;
   on_draw chooses the table). HELP_MIX is further down, after factory_reset: the tables are in the built .wasm in this
   order. Each row names the way without pads beside the pad's, where there are two: DATA pressed, an encoder
   pressed ("1 pressed", "A B pressed"), SHIFT + PLAY, SHIFT + STOP, a tap on the display. A text that is too wide
   for its row is cut without a word: measure a new one on a screenshot. */
// clang-format off
static const char *const HELP_SOUND[] = {
  "PADS  KEYS",        "play a sound and select it · the selected one as an instrument",
  "DATA",              "select a sound · pressed: it plays (SHIFT: the other kit)",
  "SHIFT + ENTER",     "the other kit: SFX (effects) / MUSIC · or tap its name",
  "ENCODER 1-4",       "the four values shown (SHIFT: fast)",
  "K1 SOUND",          "again: OSC, TONE, FILTER (WAVE)",
  "K2 - K6",           "ENV · LFO · FX · SEQ · LINK",
  "LEFT RIGHT",        "the page before / after · also A B pressed",
  "F1 PRESET",         "next named sound (SHIFT: the one before)",
  "F2 - F6",           "MUTATE UNDO RANDOM · EXPORT to a game (SysEx) · SAVE",
  "MENU",              "the tour (SHIFT + MENU twice: factory reset)",
  "SHIFT + PLAY",      "the tour too (SHIFT + STOP twice: factory reset)",
};

static const char *const HELP_SEQ[] = {
  "PADS  TAP",         "16 steps of the bar. REC lit: they play the kit",
  "SHIFT + PAD",       "hear and select that pad's sound (SHIFT + a tap too)",
  "PAD + KEY",         "hold a step: it plays the key's note",
  "DATA",              "select a sound (a row) · pressed: the framed step (REC: plays it)",
  "ENCODER 1 2",       "the step in the frame, and its NOTE",
  "ENCODER 3 4",       "its VELOCITY (1-8) · its LENGTH in steps",
  "A   B",             "TEMPO (SHIFT: SWING) · scale (SHIFT: the beat)",
  "LEFT RIGHT",        "or A B pressed: pattern before / after · SHIFT: the steps shown",
  "F1  F2",            "LOOP or SONG plays · UNDO (again: redo)",
  "F3 F4 F5",          "FILL · CLEAR · COPY · SHIFT+F5 F6: grid",
  "REC + PLAY",        "play it in. F4 held: ERASE. SHIFT+REC: click",
};

static const char *const HELP_SONG[] = {
  "PADS 1-8",          "pattern A-H, from the next bar line · a tap: the tile's pad",
  "PADS 9-16",         "INTENSITY, low to high",
  "SHIFT+PAD 1-8",     "ARRANGEMENT: add that pattern as a bar",
  "SHIFT+PAD 9-16",    "9-15: take the last bar away · 16: all (press twice)",
  "ENCODER 1 2",       "PATTERN · CHAIN: A to here play in a row",
  "ENCODER 3 4",       "INTENSITY (CC 14) · LAYER of the sound",
  "1 2 PRESSED",       "add the pattern shown (DATA too) · last bar away (SHIFT: all)",
  "A   B",             "TEMPO (SHIFT: SWING) · bar (SHIFT: the beat)",
  "F1  F2 F3",         "LOOP / SONG plays · UNDO (again: redo) · CLEAR the pattern",
  "F4",                "NEW empty song (SHIFT: DEMO) - press twice",
  "F5 F6",             "SEND to a game · SAVE",
};

static const char *const HELP_AUTO[] = {
  "K5 AUTO",           "automation: a lane for every sound",
  "ENCODER 3",         "TARGET: any knob - sound, fader, master",
  "PADS  TAP",         "a point on that step, on / off",
  "ENCODER 1 2",       "the step in the frame · its VALUE",
  "A POINT",           "holds to the next one, or the bar's end",
  "DATA",              "select a sound: its own lane · pressed: the framed step's point",
  "SHIFT + PAD",       "hear and select that pad's sound (SHIFT + a tap too)",
  "LEFT RIGHT",        "or A B pressed: pattern before / after · SHIFT: the steps shown",
  "F1  F2",            "LOOP or SONG plays · UNDO (again: redo)",
  "F3 F4 F5",          "RAMP · CLEAR · COPY · SHIFT+F5 F6: grid",
  "A",                 "TEMPO (SHIFT: SWING)",
};

static const char *const HELP_PERFORM[] = {
  "K5 PERFORM",        "a row a sound (a tap: its pad). SAVE: F6 on SEQ (K5 again)",
  "F1 STEPS",          "pads: 16 steps. PAD + KEY: the step's note. A tap: any step",
  "F2 SOUNDS",         "pads: the kit. REC + PLAY: played in",
  "F3 MUTES",          "pads: mute a sound.  SHIFT + pad: solo",
  "F4 PATTERN",        "pads 1-8: pattern A-H · 9-16: INTENSITY",
  "F5  F6",            "FILL the selected sound · UNDO (again: redo)",
  "SHIFT+F1-F6",       "LOOP/SONG · CLEAR · ALL ON · COPY · grid - +",
  "DATA",              "select a sound (STEPS: SHIFT + its pad) · pressed: F2 F3 its pad",
  "ENCODER 1-4",       "VOLUME PAN INTENSITY LAYER · 1 pressed: mute, SHIFT: solo",
  "A   B",             "TEMPO (SHIFT: SWING) · bar (SHIFT: the beat)",
  "LEFT RIGHT",        "or A B pressed: pattern before / after · SHIFT: the steps shown",
};

static const char *const HELP_LINK[] = {
  "ENCODERS",          "1-4, A, B send CC 20-25 to the game",
  "PADS",              "play, and send notes 36-51",
  "DATA PRESSED",      "the selected sound's pad: it plays, its note is sent",
  "IN: CC 10-13",      "channel 2: pitch, cutoff, timbre, level",
  "IN: CC 14 15",      "channel 2: intensity · pattern",
  "IN: NOTES",         "36-51 play the pads",
  "F5 EXPORT",         "the selected sound as SysEx",
  "SONG: F5",          "SEND: all sounds and the song",
  "SHIFT + ENTER",     "the other kit: SFX (effects) / MUSIC",
  "SHIFT + DATA",      "pressed, or a tap on the kit's name: the same",
  "MENU",              "the tour · also SHIFT + PLAY",
};
// clang-format on

/* ---- factory reset --------------------------------------------------------------------------------------------- */

/* SHIFT + MENU, twice within three seconds - or, while nothing plays, SHIFT + STOP: both kits and the song as they
   came, and kept so (what was saved is gone). The first press asks; the second stops what runs, puts the factory's
   sounds and song back, forgets every undo, tells the player its sounds, and saves. */
static void factory_reset(void) {
  /* the first press: when it was, and that it was */
  static uint64_t asked;
  static int armed;
  int was = kit;
  if (!armed || vibe_frames() - asked > (uint64_t)(3.0f * SR)) {
    armed = 1;
    asked = vibe_frames();
    say("AGAIN: FACTORY RESET");
    return;
  }
  armed = 0;
  if (tour_on) {
    tour_end();
  }
  if (running) {
    seq_play(0);
  }
  factory();
  view_sync();
  for (int k = 0; k < 2; k++) {
    for (int i = 0; i < SLOTS; i++) {
      has_undo_k[k][i] = 0;
    }
  }
  undo_has = 0;
  undo_run = 0;
  undo_redo = 0;
  undo_pat = -1;
  beat_len = 4;
  kit = KIT_MUSIC;
  /* the song's sounds, to the player */
  for (int i = 0; i < SLOTS; i++) {
    changed(i);
  }
  kit = was;
  cur_step = 0;
  pattern_home();
  /* (what was saved is gone: also the song an older firmware kept) */
  vibe_store_delete("song.bin");
  say(bank_save() ? "RESET - NOT SAVED" : "FACTORY RESET");
}

/* (HOME on MIX and MASTER: see the other tables above) */
// clang-format off
static const char *const HELP_MIX[] = {
  "K4 MIX",            "FX again: every sound a fader",
  "PADS  TAP",         "mute a sound.  SHIFT + pad: solo",
  "DATA",              "select a sound · DATA or 1 pressed: its mute (SHIFT + 1: solo)",
  "ENCODER 1 2",       "VOLUME and PAN of the selected sound",
  "ENCODER 3 4",       "DRIVE on the sum · the OUTPUT volume",
  "K4 MASTER",         "and again: the delay and the reverb",
  "MASTER 1 2",        "the echo's TIME and its FEEDBACK",
  "MASTER 3 4",        "the reverb's SIZE and DAMPING",
  "F1 F2",             "MUTE · SOLO the selected sound",
  "F3 F4",             "RESET this page · ALL ON: no mute, no solo",
  "F5 F6",             "PLAY · SAVE",
};
// clang-format on

/* SHIFT + a pad on SEQ, AUTO and PERFORM's STEPS: hear a pad's sound and select it – without recording it */
static void pick(int slot, int down) {
  if (!down) {
    send(M_RELEASE, slot, slot, 0, 0);
    return;
  }
  /* (a tap's sound still waits on this pad: let go first, as in pad) */
  if (slot == tap_slot) {
    tap_release();
  }
  sel = slot;
  send(M_TRIGGER, slot, slot, 0.8f, 0);
}

/* A pad on PERFORM: what it is there is perf_mode (F1-F4). Each mode is the pads of another page: STEPS those of SEQ,
   SOUNDS those of a sound page, MUTES those of MIX, PATTERNS those of SONG. */
static void perform_pad(int id, int down, float vel) {
  /* let go: whatever it began – the mode or SHIFT may have gone since */
  if (!down) {
    send(M_RELEASE, id, id, 0, 0);
    if (held_pad == id) {
      held_step = -1;
      held_pad = -1;
    }
    return;
  }
  switch (perf_mode) {
  case PERF_STEPS:
    /* SHIFT: the pad's sound - hear it, select it. Else the step this pad stands for, on / off; while it is held a
       key gives the step its note */
    if (shift) {
      pick(id, 1);
    } else {
      int step = cur_step / PADS * PADS + id;
      step_toggle(step, sel);
      held_pad = id;
      held_step = step;
    }
    break;
  case PERF_SOUNDS:
    /* it sounds, it is selected - and with REC, while the song runs, it is recorded */
    pad(id, 1, vel);
    break;
  case PERF_MUTES:
    sel = id;
    if (shift) {
      SONG.solo ^= (uint16_t)(1u << id);
    } else {
      SONG.mute ^= (uint16_t)(1u << id);
    }
    break;
  default:
    /* PATTERNS: pads 1-8 a pattern (on the bar line while it plays), 9-16 the intensity */
    if (id < 8) {
      pattern_pick(id);
    } else {
      intensity_set((float)(id - 7) / 8.0f);
    }
    break;
  }
}

/* A pad on the page that is open. id: the pad (0-15); down: pressed or let go; vel: how hard (0..1).
   By page: SEQ a step, SONG a pattern or the intensity, AUTO a point, PERFORM whatever F1-F4 chose (perform_pad),
   MIX mute / solo; else it plays its sound, and its note goes out to the game.
   on_event calls it for every pad. A tap calls it too, for a pad nobody holds (tap_pad): for that the answer says
   what a PRESS began that only a release ends - 0 nothing, 1 a sound, 2 a sound and its note to the game. */
static int pad_job(int id, int down, float vel) {
  if (id >= SLOTS) {
    return 0;
  }
  /* SEQ: the pads are the steps; held, a key gives the step its note */
  if (page == PG_SEQ) {
    /* (let go: whatever it began – REC or SHIFT may have gone since) */
    if (!down) {
      send(M_RELEASE, id, id, 0, 0);
      if (held_pad == id) {
        held_step = -1;
        held_pad = -1;
      }
      return 0;
    }
    /* SHIFT: the pad's sound – hear it, select it */
    if (shift) {
      pick(id, down);
      return 1;
    }
    /* REC lit: the pads are the kit – while it plays they are played in, as hard as they are hit */
    if (rec) {
      pad(id, down, vel);
      return 1;
    }
    /* else: the step this pad stands for, on / off (the 16 steps round the cursor) */
    {
      int step = cur_step / PADS * PADS + id;
      step_toggle(step, sel);
      held_pad = id;
      held_step = step;
    }
    return 0;
  }
  /* SONG: pads 1-8 a pattern, 9-16 the intensity; with SHIFT the arrangement */
  if (page == PG_SONG) {
    if (down) {
      if (shift) {
        arr_edit(id);
      } else if (id < 8) {
        pattern_pick(id);
      } else {
        intensity_set((float)(id - 7) / 8.0f);
      }
    }
    return 0;
  }
  /* AUTO: the pads: a point on / off */
  if (page == PG_AUTO) {
    if (!down) {
      send(M_RELEASE, id, id, 0, 0);
    } else if (shift) {
      pick(id, 1);
      return 1;
    } else {
      auto_toggle(cur_step / PADS * PADS + id);
    }
    return 0;
  }
  /* PERFORM: the pads are what F1-F4 chose. (A press began a sound where the pad plays one: SOUNDS, and STEPS with
     SHIFT) */
  if (page == PG_PERFORM) {
    perform_pad(id, down, vel);
    return down && (perf_mode == PERF_SOUNDS || (perf_mode == PERF_STEPS && shift));
  }
  /* MIX: the pads: mute, SHIFT: solo */
  if (page == PG_MIX) {
    if (down) {
      sel = id;
      if (shift) {
        SONG.solo ^= (uint16_t)(1u << sel);
      } else {
        SONG.mute ^= (uint16_t)(1u << sel);
      }
    }
    return 0;
  }
  /* every other page: the pad plays its sound, and its note goes out to the game (36-51) */
  pad(id, down, vel);
  if (down && page == PG_WAVE && patches[sel].engine != SFX_ENGINE_WAVETABLE) {
    set_page(PG_OSC);
  }
  vibe_midi_send(down ? 0x90 : 0x80, (uint8_t)(NOTE_PADS + id),
                 down ? (uint8_t)vd_clamp(vel * 127.0f, 1.0f, 127.0f) : 0);
  return down ? 2 : 0;
}

/* ---- without pads, keys, ENTER, LEFT, MENU and RIGHT (a VIBE Box) ------------------------------------------------ */
/* A Box has RETURN, HOME, SHIFT, F1-F6, - and + (the SDK's: the octave), REC STOP PLAY, encoders 1-4, A and B, DATA,
   K1-K6, a display that feels a finger, and notes over MIDI. What the missing controls do is reached there by
     DATA pressed            the pad under the cursor (data_job); with SHIFT it was the kit key before
     encoder 1 or 2 pressed  the arrangement on SONG, a mute on MIX and PERFORM (push_job)
     A / B pressed           LEFT / RIGHT (on_event)
     SHIFT + PLAY            the tour; SHIFT + STOP, while nothing plays: the factory reset (on_event)
     a finger                the tiles and rows as pads, the eight patterns, the pill in the top line (touch_down)
   Where a VIBE FM has these controls they do the same there. While HOME's text is shown the buttons among them
   still do their job behind it, as the pads always did; only a finger does nothing then. */

/* the other kit, on a sound page: SHIFT + ENTER, SHIFT + DATA pressed, a finger on the kit's name */
static void kit_other(void) {
  kit_set(!kit);
  if (!sound_page()) {
    set_page(PG_OSC);
  }
  say(kit == KIT_SFX ? "SFX KIT" : "MUSIC KIT");
}

/* A tap began a sound: it waits to be let go (tap_poll, a fifth of a second from now). note: its note went out to
   the game too. Only one waits: who begins the next calls tap_release first. */
static void tap_hold(int slot, int note) {
  tap_slot = slot;
  tap_note = note;
  tap_t = vibe_frames();
}

/* A pad is held by a hand, or a note from outside that plays it has not ended (down: 1) - or was let go. on_event
   says so for every pad and every such note. */
static void hand_on(int slot, int down) {
  if (slot >= 0 && slot < SLOTS) {
    if (down) {
      pad_hands |= (uint16_t)(1u << slot);
    } else {
      pad_hands &= (uint16_t)~(1u << slot);
    }
  }
}

/* is a sound held from elsewhere: by a hand on its pad, a note from outside, the mouse on the stage? Then a tap on it
   lets nothing go - whoever holds it will, and its sound and its note to the game last until then, as they did
   before there were taps. */
static int hand_holds(int slot) {
  return ((pad_hands >> slot) & 1) || stage_pad == slot;
}

/* A pad pressed with no finger that will let it go - DATA pressed, a finger on the display (which says "down" and
   "up" in one breath): the page's pad job, as hard as the stage's mouse hits (0.9). What the press began is let go
   by tap_release, whatever the page is by then. A tap is not a pad that is HELD: it leaves held_pad and held_step as
   they were, so no key that follows writes a step's note. */
static void tap_pad(int id) {
  int was_pad = held_pad;
  int was_step = held_step;
  tap_release();
  int began = pad_job(id, 1, 0.9f);
  held_pad = was_pad;
  held_step = was_step;
  if (began && !hand_holds(id)) {
    tap_hold(id, began == 2);
  }
}

/* the same for pick: a sound heard and selected, not recorded */
static void tap_pick(int slot) {
  tap_release();
  pick(slot, 1);
  if (!hand_holds(slot)) {
    tap_hold(slot, 0);
  }
}

/* DATA pressed, a short press without SHIFT that FOCUS did not take: the pad under the cursor. On a sound page (and
   MASTER, LINK) the selected sound's pad. On SEQ the step in the frame - with REC lit the selected sound, played in.
   On AUTO a point on the step in the frame. On MIX the selected sound's mute. On SONG the pattern shown becomes a bar
   of the arrangement. On PERFORM by what the pads are: the selected sound, its mute; nothing while they are steps or
   patterns. */
static void data_job(void) {
  switch (page) {
  case PG_SEQ:
    if (rec) {
      tap_pad(sel);
    } else {
      step_toggle(cur_step, sel);
    }
    break;
  case PG_AUTO:
    auto_toggle(cur_step);
    break;
  case PG_SONG:
    arr_edit(edit_pat);
    break;
  case PG_PERFORM:
    /* (STEPS: PERFORM shows no frame on a step and no encoder moves one there - the steps are tapped, or set on
       SEQ) */
    if (perf_mode == PERF_SOUNDS || perf_mode == PERF_MUTES) {
      tap_pad(sel);
    }
    break;
  default:
    /* MIX: the mute. Every other page: the sound, and its note to the game */
    tap_pad(sel);
    break;
  }
}

/* Encoder 1-4 pressed (k: 0-3). SONG: 1 adds the pattern shown as a bar, 2 takes the last bar away, SHIFT + 2 clears
   the arrangement (it asks twice) - what SHIFT + pads 1-8, 9-15 and 16 do. MIX and PERFORM: 1 is the selected sound's
   mute, with SHIFT its solo. Every other one does nothing. */
static void push_job(int k) {
  if (page == PG_SONG) {
    if (k == 0) {
      arr_edit(edit_pat);
    } else if (k == 1) {
      arr_edit(shift ? 15 : 8);
    }
  } else if ((page == PG_MIX || page == PG_PERFORM) && k == 0) {
    if (shift) {
      SONG.solo ^= (uint16_t)(1u << sel);
    } else {
      SONG.mute ^= (uint16_t)(1u << sel);
    }
  }
}

/* ---- the display's layout, where a finger asks for it -----------------------------------------------------------
   In display pixels (480 x 320). The draw parts that follow draw at these numbers (fw_draw_parts.h, fw_draw_pages.h),
   and touch_down below asks them where a finger is - as the stage's layout stands with its mouse (fw_stage_input.h).
   The names: _X _Y where a thing's top left is, _W _H its size, _PX _PY the pitch from one to the next. */
#define CY 58  /* a page's own room: from here … */
#define CH 228 /* … this high, down to the soft keys */

/* the pill in the top line: the kit's name - on the song's pages LOOP / SONG (header) */
#define PILL_X 318
#define PILL_Y 8
#define PILL_W 50
#define PILL_H 18

/* the 16 tiles of SEQ, SONG, AUTO and MIX, laid out as the pads are */
#define TILE_X  12
#define TILE_W  55
#define TILE_H  54
#define TILE_PX 59
#define TILE_PY 58

/* the eight patterns in a row (strip_at): under the column of SEQ and AUTO, and under PERFORM's grid from the left */
#define STRIP_X         262
#define STRIP_X_PERFORM 12
#define STRIP_Y         (CY + 209)
#define STRIP_W         12
#define STRIP_H         17
#define STRIP_PX        13

/* PERFORM's grid (draw_perform): a row a sound; the names from PF_ROW_X, the steps from PF_X */
#define PF_ROW_X 8   /* a row: its left edge … */
#define PF_ROW_W 464 /* … and its width, name and steps */
#define PF_X     84  /* the steps: their left edge … */
#define PF_W     384 /* … and their width: 16 cells of 24 pixels, 32 of 12 or 64 of 6 */
#define PF_RH    12  /* a row's height */

/* the tile of pad s: 55 x 54 */
static void tile_at(int s, int *x, int *y) {
  *x = TILE_X + (s % 4) * TILE_PX;
  *y = CY + (s / 4) * TILE_PY;
}

/* the pad whose tile is at x, y (0-15); -1: none, also between two tiles */
static int tile_hit(int x, int y) {
  int tx = x - TILE_X;
  int ty = y - CY;
  if (tx < 0 || ty < 0 || tx >= 4 * TILE_PX || ty >= 4 * TILE_PY || tx % TILE_PX >= TILE_W || ty % TILE_PY >= TILE_H) {
    return -1;
  }
  return ty / TILE_PY * 4 + tx / TILE_PX;
}

/* A finger on the display, where FOCUS has nothing (the six marks of K1-K6 and the four values are FOCUS': it
   presses that key, or begins to edit that value). v: the place as the event says it, y * 512 + x. In this order:
     the pill in the top line   the other kit - on the song's pages LOOP / SONG. (The place counts also while a
                                message or the tour's title stands over the kit's name.)
     one of the eight patterns  SEQ, AUTO, PERFORM: that pattern
     a tile                     SEQ, AUTO, SONG, MIX: its pad's job there, with SHIFT as SHIFT + that pad
     a row of PERFORM           as the pads are. STEPS: on the steps that sound is selected and that step switched -
                                any step of the pattern, not only the 16 the pads are; on the name the sound is heard
                                and selected. SOUNDS, MUTES: that sound's pad. PATTERN: nothing
   A place outside the display does nothing (a host sends none; the fuzzers do). */
static void touch_down(float v) {
  if (!(v >= 0.0f && v < (float)(VIBE_SCREEN_H * 512))) {
    return;
  }
  int x = (int)v % 512;
  int y = (int)v / 512;
  int perf = page == PG_PERFORM;
  if (x >= VIBE_SCREEN_W) {
    return;
  }
  if (inside(x, y, PILL_X, PILL_Y, PILL_W, PILL_H)) {
    if (page >= PG_SEQ && page <= PG_MASTER) {
      mode_toggle();
    } else {
      kit_other();
    }
    return;
  }
  if (page == PG_SEQ || page == PG_AUTO || perf) {
    /* sx: the finger from the first pattern's left edge */
    int sx = x - (perf ? STRIP_X_PERFORM : STRIP_X);
    if (inside(sx, y, 0, STRIP_Y, SFX_PATTERNS * STRIP_PX, STRIP_H) && sx % STRIP_PX < STRIP_W) {
      pattern_pick(sx / STRIP_PX);
      return;
    }
  }
  if (page == PG_SEQ || page == PG_AUTO || page == PG_SONG || page == PG_MIX) {
    int s = tile_hit(x, y);
    if (s >= 0) {
      tap_pad(s);
    }
    return;
  }
  if (perf && inside(x, y, PF_ROW_X, CY, PF_ROW_W, SLOTS * PF_RH)) {
    int slot = (y - CY) / PF_RH;
    if (perf_mode == PERF_STEPS) {
      if (x < PF_X) {
        tap_pick(slot);
      } else if (x < PF_X + PF_W) {
        sel = slot;
        step_toggle((x - PF_X) / (PF_W / gsteps()), slot);
      }
    } else if (perf_mode != PERF_PATTERNS) {
      tap_pad(slot);
    }
  }
}

/* ---- events ---------------------------------------------------------------------------------------------------- */

/* what vf_focus() says for a vf_key stand-in: this + the button (the SDK's own number, not in its headers:
   tests/check-grid-keys.mjs watches it) */
#define FOCUS_KEY 0x40001000

/* the encoders pressed (the SDK's extra buttons, in a Box's order): 1-4 are VB_X1 .. VB_X1 + 3, then A and B */
#define VB_PUSH_A (VB_X1 + 4)
#define VB_PUSH_B (VB_X1 + 5)

/* Every event of the control flow: a pad, a key, a note, a MIDI message, SysEx, an encoder, the mouse, a finger. In
   this order:
     1  FOCUS (the SDK's frame that DATA moves and ENTER or DATA pressed uses) gets the event first - but for SHIFT +
        ENTER, which is ours: the other kit. A finger on one of FOCUS' places is FOCUS' too
     2  what waits to go out is sent on, what the audio did since is taken in, and a tap's sound is let go when its
        time has come (out_pump, seq_poll, tap_poll)
     3  any touch ends the tour
     4  one case for each kind of event:
          a pad       pad_job, by page: SEQ a step, SONG a pattern or the intensity, AUTO a point, MIX mute / solo,
                      PERFORM whatever F1-F4 chose (perform_pad); else it plays its sound (and sends its note to the
                      game)
          a note      from outside, notes 36-51 are the pads; else a key plays the selected sound at that pitch - and
                      gives a held step its note, or is recorded
          MIDI        the game's telemetry: CC 10-15 on channel 2
          SysEx       sysex_in (fw_link.h)
          a parameter set by the host: one of the mixer's goes where MIX has it (mix_from_host, fw_pages.h)
          an encoder  encoder (fw_pages.h)
          the stage   stage_event (fw_stage_input.h)
          a finger    on the display: touch_down, when it comes down and HOME's text is not shown
          a button    SHIFT; F4 held (ERASE); then on the press: HOME, RETURN, PLAY (SHIFT: the tour), STOP (SHIFT,
                      while nothing plays: the factory reset), REC, MENU, the arrows and A / B pressed, F1-F6 by page
                      (fw_softkeys.h), the kit key, DATA pressed (data_job), encoders 1-4 pressed (push_job), K1-K6 */
static void on_event(const vibe_event *e) {
  /* 1. SHIFT + ENTER (or DATA pressed), a short press: the other kit. It is ours before FOCUS looks at it, so it does
     the same whether a frame is on a value or a page or on nothing. One case stays FOCUS': the frame on F1-F6. There
     ENTER presses that key, and with SHIFT held it is SHIFT + that key (the preset before, DEMO, the grid) - the only
     way to them for a controller without F keys. (ENTER held is FOCUS' too: the SDK keeps that press and we never see
     it.) */
  int on_soft = vf_active() && vf_focus() >= FOCUS_KEY + VB_F1 && vf_focus() <= FOCUS_KEY + VB_F6;
  int kit_key = e->type == VIBE_EV_BUTTON && (e->id == VB_ENTER || e->id == VB_DATA_PUSH) && shift && !on_soft;
  /* r: what FOCUS made of the event (VF_NO: nothing, it is ours). id: vf_event wants a place for the control it
     means; it is not used here */
  int id;
  /* An event's value that is no number is 0, and none is beyond a million: a velocity, a place on the stage, a wheel.
     An encoder's turn is at most a hundred detents (FOCUS counts a turn down detent by detent, and would not come
     back from one without end). A parameter's value and a SysEx's length are looked at where they are taken. */
  vibe_event tamed;
  if (e->type != VIBE_EV_PARAM && e->type != VIBE_EV_SYSEX) {
    float most = e->type == VIBE_EV_ENCODER ? 100.0f : 1.0e6f;
    tamed = *e;
    tamed.value = number_in(e->value, -most, most, 0.0f);
    e = &tamed;
  }
  int r = kit_key ? VF_NO : vf_event(e, &id);

  /* 2. */
  out_pump();
  seq_poll();
  tap_poll();
  if (r != VF_NO) {
    return;
  }

  /* 3. any touch ends the tour: a pad, a note, a button but SHIFT, pressed - and a finger that comes down on the
     display. (The finger by what the event IS, as touch_down below takes it: no touch may get there while the tour
     runs, whatever it says in "down" - the tour's sounds are not the user's to edit) */
  if (tour_on && ((e->type == VIBE_EV_TOUCH && e->id == VIBE_TOUCH_DOWN) ||
                  (e->down && (e->type == VIBE_EV_PAD || e->type == VIBE_EV_NOTE ||
                               (e->type == VIBE_EV_BUTTON && e->id != VB_SHIFT))))) {
    tour_end();
    return;
  }

  /* 4. */
  switch (e->type) {
  case VIBE_EV_PAD:
    hand_on(e->id, e->down);
    pad_job(e->id, e->down, e->value);
    break;

  case VIBE_EV_NOTE: {
    int outside = e->midi[1] == VIBE_NOTE_MIDI || e->midi[1] == VIBE_NOTE_HOST;
    /* a game or a DAW plays the kit */
    if (outside && e->id >= NOTE_PADS && e->id < NOTE_PADS + SLOTS) {
      from_outside = 1;
      hand_on(e->id - NOTE_PADS, e->down);
      pad(e->id - NOTE_PADS, e->down, e->value);
      from_outside = 0;
      break;
    }
    /* a key: the selected sound at this pitch. (Its voice is named 100 + the note, so that it does not let a pad's
       voice go: those are named 0-15) */
    if (!e->down) {
      send(M_RELEASE, sel, 100 + (e->id % 96), 0, 0);
      break;
    }
    if ((page == PG_SEQ || page == PG_PERFORM) && held_step >= 0) {
      undo_open(1);
      step_set(pat(), held_step, sel, e->id);
    } else {
      record(sel, e->id, e->value);
    }
    /* the sound at this pitch */
    send(M_TRIGGER, sel, 100 + (e->id % 96), e->value > 0.0f ? e->value : 0.8f, e->id);
    break;
  }

  case VIBE_EV_MIDI:
    /* telemetry: channel 2, CC 10.. (k: which of them, v: its value 0..1) */
    if (e->midi[0] == 0xB1 && e->midi[1] >= CC_TELEMETRY && e->midi[1] < CC_TELEMETRY + 8) {
      int k = e->midi[1] - CC_TELEMETRY;
      float v = (float)e->midi[2] / 127.0f;
      telemetry[k] = e->midi[2];
      linked = 1;
      if (k == 0) {
        vibe_param_set(P_MOD_PITCH, v * 24.0f);
      }
      if (k == 1) {
        vibe_param_set(P_MOD_CUTOFF, vd_clamp(((float)e->midi[2] - 64.0f) / 16.0f, -4.0f, 4.0f));
      }
      if (k == 2) {
        vibe_param_set(P_MOD_FM, v);
      }
      if (k == 3) {
        vibe_param_set(P_MOD_LEVEL, v);
      }
      if (k == 4) {
        vibe_param_set(P_INTENSITY, v);
      }
      /* 0..127 = pattern A..H (a value that repeats is one cue) */
      if (k == 5 && (e->midi[2] >> 4) != (queued >= 0 ? queued : edit_pat)) {
        pattern_pick(e->midi[2] >> 4);
      }
    }
    break;

  case VIBE_EV_SYSEX:
    /* (its length is within the SDK's buffer, vibe.h: 4096) */
    if (is_number(e->value) && e->value >= 2.0f && e->value <= 4096.0f) {
      sysex_in(vibe_sysex_in(), (int)e->value);
    }
    break;

  case VIBE_EV_SAVE:
    bank_save();
    break;

  case VIBE_EV_PARAM:
    /* the host set a parameter: one of the mixer's is put where MIX has it */
    mix_from_host(e->id, e->value);
    break;

  case VIBE_EV_STAGE:
    stage_event(e);
    break;

  case VIBE_EV_TOUCH:
    /* a finger on the display counts when it comes down (a host may say down and up together, when it lifts). Under
       HOME's text there is nothing to hit */
    if (e->id == VIBE_TOUCH_DOWN && !help) {
      touch_down(e->value);
    }
    break;

  case VIBE_EV_ENCODER:
    if (e->id < VE_COUNT) {
      encoder(e->id, e->value);
    }
    break;

  case VIBE_EV_BUTTON:
    /* SHIFT, down and up (on SEQ, AUTO and PERFORM the keys' captions say what they do with it) */
    if (e->id == VB_SHIFT) {
      shift = e->down;
      /* (SHIFT held and DATA turned is the SDK's frame over F1-F6: it tells us SHIFT was let go, with the value -1,
         while it is still held. Until SHIFT says something again, DATA pressed is not "without SHIFT") */
      shift_kept = !e->down && e->value == -1.0f;
      relabel();
      break;
    }
    /* SEQ, REC while it plays: F4 is ERASE for as long as it is held */
    if (e->id == VB_F4) {
      if (!e->down) {
        f4_held = 0;
      } else if (page == PG_SEQ && rec && running) {
        f4_held = 1;
        erase_at = -1;
        erase_pat = -1;
        say("ERASE: HOLD F4");
        seq_poll();
        break;
      }
    }
    /* every other button counts when it is pressed */
    if (!e->down) {
      break;
    }
    if (e->id == VB_HOME) {
      help = !help;
    } else if (e->id == VB_RETURN) {
      if (help) {
        help = 0;
      } else {
        set_page(PG_OSC);
      }
    } else if (e->id == VB_PLAY) {
      /* SHIFT + PLAY: the tour, as MENU (it neither starts nor stops the song) */
      if (shift) {
        tour_start();
      } else {
        seq_play(!running);
      }
    } else if (e->id == VB_STOP) {
      /* SHIFT + STOP while nothing plays: the factory reset, as SHIFT + MENU (it asks; again within three seconds
         does it). While the song plays it is STOP, and that press asks nothing. STOP is a key that is hit twice by
         habit, and a key may bounce: a press less than a third of a second after the one before is none */
      if (shift && !running) {
        static uint64_t stop_t;
        static int stop_was;
        uint64_t now = vibe_frames();
        if (!stop_was || now - stop_t > (uint64_t)(SR / 3.0f)) {
          factory_reset();
        }
        stop_was = 1;
        stop_t = now;
      } else {
        seq_play(0);
      }
    } else if (e->id == VB_REC) {
      /* SHIFT + REC: the metronome */
      if (shift) {
        metro = !metro;
        say(metro ? "CLICK ON" : "CLICK OFF");
      } else {
        seq_rec(!rec);
        /* PERFORM: lighting REC makes the pads the kit, as it does on SEQ (F1 makes them steps again; REC off leaves
           them as they are) */
        if (rec && page == PG_PERFORM) {
          perform_mode(PERF_SOUNDS);
        }
      }
    } else if (e->id == VB_MENU) {
      if (shift) {
        factory_reset();
      } else {
        tour_start();
      }
    } else if (e->id == VB_LEFT || e->id == VB_RIGHT || e->id == VB_PUSH_A || e->id == VB_PUSH_B) {
      /* LEFT / RIGHT - and A / B pressed, which are the same with and without SHIFT */
      arrow(e->id == VB_LEFT || e->id == VB_PUSH_A ? -1 : 1);
    } else if (e->id >= VB_F1 && e->id <= VB_F6) {
      /* F1-F6: by page */
      int f = e->id - VB_F1;
      if (page == PG_SEQ) {
        soft_seq(f);
      } else if (page == PG_SONG) {
        soft_song(f);
      } else if (page == PG_AUTO) {
        soft_auto(f);
      } else if (page == PG_PERFORM) {
        soft_perform(f);
      } else if (mix_page()) {
        soft_mix(f);
      } else {
        soft_sound(f);
      }
    } else if (kit_key) {
      /* SHIFT + ENTER: the other kit, on a sound page */
      kit_other();
    } else if (e->id == VB_DATA_PUSH && !shift && !shift_kept) {
      /* DATA pressed, without SHIFT: the pad under the cursor. (ENTER alone stays without a job. The press comes when
         DATA is let go: the SDK keeps it back to see whether it is held, which is FOCUS) */
      data_job();
    } else if (e->id >= VB_X1 && e->id < VB_X1 + 4) {
      push_job(e->id - VB_X1);
    } else if (e->id >= VB_K1 && e->id < VB_K1 + TAB_COUNT) {
      /* (K1-K6 are the pages with SHIFT held too. On the VIBE itself SHIFT + K1-K6 never get here: there the VIBE plays
         notes with them, SDK 28, and SHIFT + RETURN locks that. Nothing of ours is on either.) */
      tab_key(e->id - VB_K1);
    }
    break;

  default:
    break;
  }
}
