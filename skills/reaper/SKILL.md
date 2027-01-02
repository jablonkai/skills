---
name: reaper
description: 'Automate REAPER, the Cockos DAW, from the command line with its real engine in a hidden instance: build .rpp projects from a JSON spec (tracks, folders, audio and MIDI items, FX with settings, sends, sidechain ducking, envelopes, markers, regions), inspect, diff and edit existing .rpp files on copies, tighten pauses across all tracks, render mixes, stems, regions or folders to WAV/MP3/FLAC/OGG with loudness targets, write and test ReaScripts (Lua) and JSFX plug-ins, and run Lua in the REAPER the user has open. Use whenever the user mentions REAPER, an .rpp file, ReaScript, ReaPack, JSFX or ReaEQ/ReaComp, e.g. "set up a REAPER session from these recordings", "render every region of my rpp", "which plugins does this project use", "a Lua script for REAPER that names items", "make a JSFX saturator", "cut the silences in my REAPER podcast". Not for Audacity, FL Studio or SoundCraft projects (audacity, fl-studio, soundcraft), notation (musescore), VST/AU plug-ins in C++, or converting plain audio files (ffmpeg).'
summary: "build, edit and render REAPER projects headless with the real engine — .rpp sessions from a JSON spec with FX, sends, sidechain ducking, envelopes and MIDI, edits on copies with a change report, pause tightening, mix, stem and region renders at a loudness target, tested ReaScripts and JSFX, Lua in the open project"
category: audio
compatibility: "Built for REAPER 7.86 on macOS (arm64). Python 3.9+ standard library; ffmpeg 8 for level checks."
risk: medium
tags:
    - reaper
    - rpp
    - daw
    - reascript
    - jsfx
    - podcast
    - stems
license: GPL-3.0-only
metadata:
  version: "1.0.0"
  author: "Tamás Jablonkai"
---

# REAPER from the command line

`scripts/rpr.py` starts the real REAPER hidden in the background, with its own temporary
settings folder, runs the job through the ReaScript API and closes it: 1 to 4 seconds per
command. The user's REAPER may stay open, and their settings and input files are not touched.
Verified against **REAPER 7.86** on macOS.

- [references/spec.md](references/spec.md): the JSON for `build` and `edit --spec`, and the
  `R` helpers for Lua. **Read before writing a spec or edit code.**
- [references/scripting.md](references/scripting.md): writing, testing and installing
  ReaScripts and JSFX. **Read before writing either.**
- [references/gotchas.md](references/gotchas.md): limits, API traps, what to do on errors.

```bash
R=scripts/rpr.py                      # relative to this skill's directory
python3 $R info show.rpp              # tracks, items, FX, sends, markers, missing files
                                      #   --fx settings, --notes MIDI, --track NAME, --json
python3 $R build spec.json -o show.rpp
python3 $R edit show.rpp -o show-v2.rpp --spec patch.json --lua fix.lua
python3 $R diff show.rpp show-v2.rpp
python3 $R tighten show.rpp -o tight.rpp --tracks Host,Guest --keep Music --over 1 --to 0.5
python3 $R render show.rpp -o out --format wav24,mp3-192 --lufs -16 --stems --mix
python3 $R fx comp                    # find plug-ins; fx ReaComp --params --presets
python3 $R test script.lua show.rpp --items all --input "0.5"
python3 $R live -c 'print(reaper.CountTracks(0))'
```

Outputs are never overwritten without `--force`, and the input file is never the output.

## Build a session

```json
{"title": "Episode 12",
 "tracks": [
  {"name": "Voices", "tracks": [
    {"name": "Host", "items": [{"file": "host.wav", "at": 4}],
     "fx": [{"name": "ReaEQ", "bands": [{"type": "highpass", "freq": 80}]},
            {"name": "ReaComp", "params": {"Threshold": -24, "Ratio": 3}}]},
    {"name": "Guest", "volume_db": 4, "items": [{"file": "guest.wav", "at": 4}]}]},
  {"name": "Music", "volume_db": -6, "duck": {"by": ["Voices"]},
   "items": [{"file": "theme.mp3", "loop": true, "length": 65, "fade_out": 4}]}],
 "markers": [{"at": 4, "name": "Welcome"}],
 "regions": [{"from": 4, "to": 61, "name": "Interview"}]}
```

1. Look at the material first: `ffprobe`, loudness (`ffmpeg -i host.wav -af
   ebur128=peak=true:framelog=quiet -f null -`), and where speech starts and pauses
   (`ffmpeg -i host.wav -af silencedetect=-40dB:d=0.7 -f null -`). A recording that begins with
   1 s of silence needs its item 1 s earlier (or an `offset`) for the first word to be on time.
   Markers for speakers' turns come from the same list. FX values are the numbers REAPER shows:
   `fx NAME --params` lists names and defaults.
2. Keep the media in the project's folder when the user should be able to move or send the
   session: paths inside it are stored relative, others absolute. The same goes for `edit -o` into
   another folder; the original's folder is the best place for a new version.
3. Build, and compare the printed read-back with the request.
4. Render and check numbers, since you cannot hear it: `render --stems all --mix` prints
   LUFS and true peak of every track. Balance voices within 1 to 2 dB of each other, then
   correct `volume_db` in the spec and rebuild once.
5. For ducking, measure the music with voices playing and in a gap:
   `render ep.rpp -o /tmp/x --stems Music --range 6-10`. `duck` puts a ReaComp
   keyed by the voices on the music, so it follows later edits. Lower `threshold` or raise
   `ratio` for more. About 8 to 12 dB is normal.

For music, REAPER brings no samples. Use `"gm": 49` (General MIDI number, or `"drums"`) on a
track for real instruments from macOS, `ReaSynth` for simple synth sounds, or
`ReaSamplOmatic5000` with the user's own samples. See spec.md.

## Edit an existing project

`edit` opens the project, applies `--spec` (tracks are matched by name) and then `--lua`, saves
a new file and prints every change. Read that list for anything you did not intend. It covers tracks,
items, notes, FX settings, sends, envelopes, markers and tempo, not everything a project can hold. Plug-in
states that you did not touch stay as they are.

```bash
python3 $R edit song.rpp -o song-v2.rpp --lua '
  local t = R.track("Vox")
  R.set_param(t, R.find_fx(t, "ReaComp"), "Threshold", -22)
  for _, it in ipairs(R.items(t)) do reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0.01) end'
```

Run `info` first. If a file is missing or a plug-in is offline, tell the user before going on.
If the user has the project open, they must save it first, and open the new file afterwards.

## Tighten pauses

`tighten` finds stretches where all `--tracks` are silent and ripple-cuts the whole project, so
tracks stay in sync and markers, regions and envelopes move along. Put a music bed in `--keep`:
it plays on uncut and only its end moves. If pauses are not found, the noise floor is above
`--threshold` (default −45 dB): measure a pause with ffmpeg and set it a few dB higher.

## Render

- One pass can deliver `--mix`, `--stems` and `--regions` in several formats. Folders are batches.
  `--stems` gives the top-level tracks, `--stems all` every track with items or FX, and
  `--stems A,B` the named ones. Muted tracks are left out. Files are called `PROJECT - TRACK.wav`
  and `REGION.wav`; `--name` replaces PROJECT.
- `--lufs -16` (podcast) or `-14` (streaming) normalizes each file with a true peak limit at
  `--ceiling -1`. It applies to the whole pass and destroys the balance between stems or regions, so render
  those in a separate command without it. An MP3 may end up 0.1 to 0.3 dB over the ceiling.
- Add `--tail 2` when reverb or synth notes ring past the last item.
- Each line says `OK`, `WARN` (silent, clipping, missing file) or `FAIL`; exit 1 means at least
  one is not clean. Pass the reasons on.

## ReaScripts and JSFX

Write the file, then run `test` on a project that has the relevant case; build a small one if
there is none. Dialogs are answered from `--input` and `--answer` and reported. You see console
output, errors with line numbers, what changed, and whether one undo step takes it back. Also
try an empty selection, CANCEL and odd values. For a JSFX, `test` plays a signal through it,
compares levels and names the section that does not compile; try the extreme slider values.

Give the user the file and the install steps. Install it yourself only if they ask.

## The REAPER the user has open

`live` runs Lua there as one undo step and prints what changed. Use it only when the user asks
for a change in the open project; read first, then write. Do not save, close or render for them
unless asked. It refuses while REAPER is recording.

## Report

Say where the files are, what is in the project, the measured levels and any warning. Say that
the mix was checked by measurement, not by ear.
