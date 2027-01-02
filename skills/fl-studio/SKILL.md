---
name: fl-studio
description: 'Automate FL Studio from the command line: build .flp projects from a JSON song spec (factory samples, stock synths with presets, step patterns, piano-roll notes, playlist arrangement), inspect and edit existing .flp files (tempo, channel volume, pan, insert, sample swap, transpose, new patterns and clips), render songs, stems or whole folders to WAV/MP3/FLAC/OGG with the FL engine, convert MIDI to and from FL projects, and write and test piano roll scripts (.pyscript) and MIDI controller scripts (device_*.py). Use whenever the user mentions FL Studio, FruityLoops or an .flp file, or wants a beat or song as an editable FL project: "make a house beat in FL Studio", "render all my flp files to mp3", "what plugins does this flp use", "export stems", "turn this MIDI into an FL project", "write a piano roll script that strums chords". Not for live-coded or synthesised audio without a DAW project (sonic-pi, supercollider), SoundCraft sessions (soundcraft), notation (musescore), or converting finished audio (ffmpeg).'
summary: "build, edit and render FL Studio projects from the CLI — .flp songs from a JSON spec with factory samples, stock synth presets, patterns and playlist, edits on copies, WAV/MP3/FLAC renders, stems and folder batches with level checks, MIDI import and export, tested piano roll and MIDI controller scripts"
category: audio
compatibility: "Built for FL Studio 2026 Producer Edition 26.2.0 on macOS (arm64). Python 3.9+ standard library; ffmpeg 8 for the level checks."
risk: medium
tags:
    - fl-studio
    - flp
    - daw
    - music
    - midi
    - stems
    - piano-roll
license: GPL-3.0-only
metadata:
  version: "1.0.0"
  author: "Tamás Jablonkai"
---

# FL Studio from the command line

FL Studio has no automation API that can create channels, arrange or export. This skill
works around the app: it reads and writes the **.flp file** directly, and uses FL's own
**command-line render** for sound. Verified against **FL Studio 2026 (26.2.0)** on macOS.

- [scripts/fl.py](scripts/fl.py): `info`, `build`, `edit`, `diff`, `midi-export`,
  `midi-import`, `samples`, `presets`, `templates`. Needs FL installed, never opens it.
- [scripts/fl_render.py](scripts/fl_render.py): renders with the real engine and checks
  length, loudness and peak. FL's window appears while it works.
- [scripts/script_check.py](scripts/script_check.py): runs a piano roll or MIDI controller
  script against stand-in FL modules.
- [references/song-spec.md](references/song-spec.md): the JSON for `build` and
  `edit --patch`. **Read before writing a spec.**
- [references/scripting.md](references/scripting.md): piano roll and MIDI controller APIs.
  **Read before writing a script.**
- [references/gotchas.md](references/gotchas.md): limits, render problems, format notes.

## Make a song

```bash
S=scripts   # relative to this skill's directory
python3 $S/fl.py samples 909 kick             # factory one-shots; paths go into the spec
python3 $S/fl.py presets                      # generators that have presets
python3 $S/fl.py presets Sytrus bass          # its presets that match these words (30 shown)
python3 $S/fl.py presets FLEX                 # General MIDI: pianos, strings, brass, drum kits
python3 $S/fl.py build song.json -o song.flp  # prints the read-back
python3 $S/fl_render.py song.flp -o out --stems --mix --wait 120    # balance check
```

```json
{"title": "Night Bus", "bpm": 124,
 "channels": [
  {"id": "kick", "sample": "Legacy/Drums/Dance/Basic 808 Kick.wav"},
  {"id": "bass", "plugin": "3x Osc", "volume": 0.6},
  {"id": "keys", "plugin": "FLEX", "preset": "005 Electric Piano 1", "pan": -0.1}],
 "patterns": [
  {"name": "Beat", "bars": 1, "steps": {"kick": "x---x---x---x---"}},
  {"name": "Bass", "bars": 2, "notes": {"bass": [["A1", 0, 1.5], ["F1", 4, 3]]}},
  {"name": "Keys", "bars": 2, "notes": {"keys": [[["A3", "C4", "E4"], 0, 3.5, 90]]}}],
 "playlist": [
  {"pattern": "Beat", "bar": 1, "repeat": 16, "track": 1},
  {"pattern": "Bass", "bar": 5, "repeat": 6, "track": 2},
  {"pattern": "Keys", "bar": 1, "repeat": 8, "track": 3}]}
```

1. Pick sounds with `samples` and `presets`; do not guess file or preset names. Names do not
   tell how a preset sounds, so for bass, chords and lead put 2 or 3 candidates each in a
   short audition project, render it with `--stems` and compare level and pitch.
2. Write drums as steps and everything melodic as notes. One pattern per part (drums, bass,
   chords), each on its own playlist track, so the user can rearrange it in FL.
3. Give the song a shape: parts enter and drop out, drums vary. One loop repeated for the
   whole length is the usual weak result.
4. Build, then compare the read-back with the request: tempo, bars, seconds, channels.
   `build` and `edit` refuse to overwrite a file without `--force`.
5. Render stems and mix together. You cannot hear them, so judge by numbers. Nothing should
   be silent, and the mix peak should stay below 0 dBTP.
6. Balance in **one** pass. Presets differ by up to 30 dB at the same volume, so measure,
   then correct: add the missing dB to each channel's `volume_db` (0 = FL's default, range
   −26 to +5). A workable start, relative to the kick's LUFS: bass 0 to −3, clap/snare −3 to
   −6, lead −4 to −7, chords −6 to −9, hats and percussion −10 to −14, pads −10. Without a
   kick, put the melody on top and the other parts 2 to 5 dB below it. When a part
   needs more than +5, lower all the others or choose a louder preset. Start the kick
   at −3 when the sum would clip, and check that the drop is louder than the build:
   `ffmpeg -ss START -t LEN -i mix.wav -af ebur128 -f null -` per section.
7. Rebuild with `--force`, then render the final mix once with `--format wav,mp3`.

**Octaves:** specs use C4 = 60, but FL's piano roll labels that same key **C5**. When the
user names a note they read in FL, set `"octaves": "fl"` or use MIDI numbers. `info` prints
C4 = 60 too, so add one octave when you tell the user a note name.

## Inspect and edit an existing project

```bash
python3 $S/fl.py info song.flp                 # add --notes [PATTERN] or --json
python3 $S/fl.py edit song.flp -o song-v2.flp --bpm 128 --title "Night Bus v2" \
  --channel bass volume=0.5 insert=3 --channel kick "sample=/path/Kick.wav" \
  --transpose keys=-12 --velocity hat=0.8 [--pattern Keys]
python3 $S/fl.py edit song.flp -o song-v2.flp --patch patch.json   # new or replaced content
```

`edit` always writes a new file, so the original is the backup. Everything the tool does not
understand, such as plugin state, mixer effects and automation, is carried over unchanged.
Run `info` first and use the channel names it prints; it also lists the mixer effects.
`volume=0.6` is what FL shows as 60%. A replaced sample is stored as an absolute path, so tell
the user not to move that file. Afterwards
`fl.py diff song.flp song-v2.flp` lists every change, which proves nothing else was touched. If a name is ambiguous, use the id.
Edit a project only after the user has saved and closed it in FL: an open FL does not
notice the new file and would save over changes to the old one.

## Render

```bash
python3 $S/fl_render.py song.flp -o out                       # WAV
python3 $S/fl_render.py ~/Projects/beats -o out --format mp3   # every .flp in a folder
python3 $S/fl_render.py song.flp -o out --stems                # one file per channel with notes
```

- FL must be closed. If the script says it is open, ask the user to save and quit. Never
  kill it, because unsaved work would be lost. `--wait 120` waits for it to close.
- It renders temporary copies, so the projects stay untouched. Startup takes about 10 s,
  and one launch does the whole batch, so pass all files in one call.
- Every line has a status, and exit 1 means at least one file is not clean. Pass the reasons
  on to the user:
  - `WARN`: the file is there but not right: `missing sample, channel is silent`, `clips above
    0 dBTP`, or sound that starts later than the first note. Deliver it and say what is
    missing.
  - `FAIL`: silent or not rendered. `FL stopped` names FL's open windows and has pictures of them; the rest
    of the batch is still rendered.
  - `note:` is information, for example that a project was saved in pattern mode.
- Stems are solo passes through the full mixer. Master compression or limiting reacts
  differently to one part, so they may not sum exactly to the mix.

## MIDI

`midi-export` writes the playlist, or one `--pattern`, as one track per channel. Drum channels
go to MIDI channel 10; instrument program numbers are not written.
`midi-import` turns a .mid into a song spec and gives every part the FLEX General MIDI
instrument that matches its program number, including drum kits for channel 10. Check the
choices against the track names (a track may carry the wrong program), then `build`, balance
and render as above.

## Scripts that run inside FL

Write the script from [references/scripting.md](references/scripting.md), check it, then
install it:

```bash
python3 $S/script_check.py Strum.pyscript --set "Amount=0.5"
python3 $S/script_check.py Strum.pyscript --flp song.flp --pattern Keys   # on real notes
python3 $S/script_check.py "device_My Knobs.py" --event cc:1:20:64 --event note:1:36:100
```

Read the before and after notes: a script can run without errors and still do the wrong
thing. Also try zero, extreme and `--select` cases. Install only when the user wants it:

- Piano roll: `~/Documents/Image-Line/FL Studio/Settings/Piano roll scripts/NAME.pyscript`,
  then piano roll menu → Tools → Scripting.
- MIDI controller: `.../Settings/Hardware/NAME/device_NAME.py`, then Options → MIDI
  Settings → select the input → Controller type. Only the user can do this last step.

## Report

Tell the user where the .flp and audio files are, the tempo, length and instruments, and
any render warning. Say that the mix was checked by measurement, not by ear.
