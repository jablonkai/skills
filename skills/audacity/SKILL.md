---
name: audacity
description: 'Automate Audacity 4 from the command line: build multitrack .aup4 projects from a JSON spec (clips, fades, volume envelopes, pan, label tracks), inspect and edit .aup4 and .aup3 projects without opening the app (track volume, ripple cuts, silence removal, labels), render mixes, stems or one file per label, convert labels to and from SRT, VTT, CSV and chapter lists, run JavaScript in the open project, and write and test Audacity extensions, macros and Nyquist effects. Use whenever the user mentions Audacity or an .aup3, .aup4 or .ny file, or wants a podcast or recording left as an editable Audacity project: "put these tracks in an Audacity project with the music ducked", "cut the silences in my aup4", "export every label as its own mp3", "write an Audacity plugin that...", "my Audacity macro or mod-script-pipe stopped working in version 4". Not for converting or trimming finished audio files with no project (ffmpeg), beat and pitch analysis (aubio), FL Studio (fl-studio) or SoundCraft sessions (soundcraft).'
summary: "automate Audacity 4 without its missing CLI — .aup4 projects from a JSON spec with fades, envelopes and labels, ripple cuts and silence removal on .aup3/.aup4 copies, mix, stem and per-label renders, SRT/VTT/chapter label conversion, JavaScript in the open project, tested extensions and Nyquist effects"
category: audio
compatibility: "Built for Audacity 4.0.2 on macOS; also reads Audacity 3 .aup3 files. Python 3.9+ standard library, ffmpeg 8 and Node 20+ (extension checks)."
risk: medium
tags:
    - audacity
    - aup4
    - aup3
    - podcast
    - labels
    - nyquist
    - audio
license: GPL-3.0-only
metadata:
  version: "1.0.0"
  author: "Tamás Jablonkai"
---

# Audacity 4 from the command line

Audacity 4 is a rewrite. What you may remember from Audacity 3 is **gone in 4.0**:
mod-script-pipe, macros and batch processing, and it never had command-line export. So
this skill reads and writes the **project file** directly, and uses the new JavaScript
extensions for work inside the app. Verified against **Audacity 4.0.2** on macOS.

- [scripts/aup.py](scripts/aup.py): `info`, `build`, `edit`, `silences`, `labels`,
  `render`. Never opens Audacity. Needs ffmpeg.
- [scripts/au_live.py](scripts/au_live.py): runs JavaScript in the project that is open
  now (macOS).
- [scripts/ext.mjs](scripts/ext.mjs): checks an extension against a stand-in project,
  packs and installs it.
- [scripts/ny_check.py](scripts/ny_check.py): checks and installs a Nyquist plug-in.
- [references/project-spec.md](references/project-spec.md): the JSON for `build` and
  `edit --add`. **Read before writing a spec.**
- [references/extensions.md](references/extensions.md): manifest, JavaScript API and
  engine limits. **Read before writing an extension, an effect or a live job.**
- [references/nyquist.md](references/nyquist.md): header, controls and the language traps.
- [references/gotchas.md](references/gotchas.md): what 4.0 lacks, dangerous flags, file format.

## Which route

| The user wants | Use |
|---|---|
| a new project, or changes to a project that is closed | `aup.py build` / `edit` |
| audio out of a project | `aup.py render` |
| a change in the project they have open | `au_live.py run` |
| a tool they can click again and again | an extension, or a Nyquist effect |
| noise reduction, EQ or other built-in effects | no automation exists in 4.0: process the file with ffmpeg before `build`, and say so, or tell the user which menu to use |

## Build a project

```bash
python3 scripts/aup.py build episode.json -o episode.aup4
```

```json
{"rate": 48000, "tags": {"TITLE": "Episode 12"},
 "tracks": [
  {"name": "Host", "lufs": -18, "clips": [{"file": "host.wav", "start": 4}]},
  {"name": "Guest", "lufs": -18, "clips": [{"file": "guest.wav", "start": 4}]},
  {"name": "Music", "gain_db": -6, "duck": {"under": ["Host", "Guest"], "db": -15},
   "clips": [{"file": "theme.mp3", "start": 0, "out": 64, "fade_in": 1, "fade_out": 4}]}],
 "labels": [{"name": "Chapters", "items": [[0, "Intro"], [4, "Interview"]]}]}
```

Times are seconds. `lufs` levels a voice by loudness, so speakers match: about -18 each
gives a podcast mix near -16. `duck` finds the speech on the named tracks and lowers this
track under it, back up in longer pauses. Both become ordinary track volume and envelope
points that the user can change. For other volume moves write an `envelope`:
`[[seconds from the clip's start, dB], ...]`.

Chapter titles need to know what is said. With no transcript and no working `whisper` on the
machine, do not hunt for one: name the chapters neutrally and say so. Ask before you download a
model.

The command prints the result as read back from the written file. Compare it with the
request, then render a mix once: it reports loudness and peak, and exits 1 when the mix
clips or is silent. Fix the gains in the spec and build again with `--force`.

## Edit an existing project

`edit` writes a new file and leaves the original alone, so the user can go back.

```bash
python3 scripts/aup.py info show.aup3                       # tracks, clips, labels, warnings
python3 scripts/aup.py edit show.aup4 -o show-v2.aup4 \
    --track Host gain_db=-3 --track '#2' name=Guest pan=0.2 \
    --labels chapters.txt --label-track Chapters --add outro.json
python3 scripts/aup.py silences show.aup4 -o cuts.txt --below -40 --longer 0.8 --keep 0.3
python3 scripts/aup.py edit show.aup4 -o tight.aup4 --cut cuts.txt
```

- Tracks go by name, or `#1`, `#2` as `info` numbers them.
- `--cut` takes ranges (`12.5-14`) or a label file. It removes that time from **all**
  tracks, moves later audio and labels earlier, and keeps the cut audio inside the clips:
  in Audacity the user can drag a clip edge to bring it back. A point label inside a cut
  moves to the cut; a region that lies wholly inside goes, and `edit` lists it.
- `--track`, `--add` and `--labels` apply after the cuts, so their times are new ones.
- All cut times refer to the original timeline, so pass all cuts in one call.
- Look at `cuts.txt` before cutting: with a quiet speaker, `--below -40` may take words.
  Silence means all unmuted tracks are quiet, so music under the speech hides the gaps;
  add `--track Host` to `silences` to judge by one track.
- An `.aup3` becomes an `.aup4`, without the conversion dialog Audacity shows.
- Close the project in Audacity first. `info` says when it is open, or when a crash left
  unsaved changes; `--autosave` reads those.

## Render

```bash
python3 scripts/aup.py render show.aup4 -o show.mp3 --bitrate 192k
python3 scripts/aup.py render show.aup4 -o stems/ --stems --format flac
python3 scripts/aup.py render show.aup4 -o parts/ --by-label Chapters --format mp3 --no-numbers
python3 scripts/aup.py render show.aup4 -o teaser.wav --range 1:10-1:40 --track Host
python3 scripts/aup.py render show.aup4 -o show.mp3 --peak -1           # normalize the mix
```

This is the skill's own mixer: clip gain, envelopes, track volume, pan, mute and solo
match Audacity's. It cannot run **realtime effects** or clips with changed **speed or
pitch**, and stops instead of giving a wrong mix. `--without-effects` renders dry; use it
only when the user agrees, and tell them. Otherwise they export from Audacity
(File > Export audio).

With `--by-label`, files are `01 Intro.mp3`, or `Intro.mp3` with `--no-numbers`. A point label runs to the next label, a region label covers its region.

## Labels

```bash
python3 scripts/aup.py labels show.aup4 -o chapters.srt        # or .vtt .csv .json, .txt for Audacity
python3 scripts/aup.py labels show.aup4 -o show.chapters       # "00:00 Intro" list for YouTube
python3 scripts/aup.py labels show.aup4 -o chapters.ffmeta     # chapters for an m4a/mp3 via ffmpeg
```

`edit --labels` reads the same formats, plus Whisper JSON, so a transcript can become a
label track.

## Work in the open project

```bash
python3 scripts/au_live.py status
python3 scripts/au_live.py install      # once; then the user restarts Audacity
python3 scripts/au_live.py run -c 'return Project.clipsOnTrack(0)'
python3 scripts/au_live.py run mark.js --arg every=30
```

```js
// mark.js: Project, Log and ARGS are given; the return value comes back as JSON
const edit = Project.beginEdit("Add markers");       // one undo step
const track = edit.createLabelTrack("Markers");
for (let t = 0; t < Project.totalTime(); t += Number(ARGS.every)) track.addLabel(t, t, "M" + (t / ARGS.every + 1));
edit.commit();
return Project.trackCount();
```

`install` changes the user's Audacity setup and needs a restart, so ask before it, and
never quit Audacity for them: a recording may be running. Each job is one undo step. Do
not `save` unless asked: leaving the project unsaved lets the user listen first. The
terminal needs the macOS Accessibility permission.

After a live edit, read the project back in a second job. In 4.0.2 the window may not show
new label tracks until the project is saved and reopened, although they are there; say so
instead of adding them twice.

## Extensions and effects

```bash
node scripts/ext.mjs check my-effect/ --set gain=0.3 --select 1-2
node scripts/ext.mjs check my-effect/ --audio test.wav         # your own signal
node scripts/ext.mjs pack my-effect/ -o my-effect.mext         # the user drags it onto Audacity's window
python3 scripts/ny_check.py tremolo.ny
```

Choose JavaScript for labels, clips, selections and sample maths with a generated dialog.
Choose Nyquist when the sound needs filters, oscillators or envelopes, which it has built in.
`check` runs the script and prints what it changed: read that, do not just look for "ok".
When the result depends on the sound (levels, gaps, pitch), make a `test.wav` with known
events with ffmpeg and compare.
It cannot judge sound, so tell the user what still needs a listen. Install only when asked
(`install`, `ny_check.py --install`): new ones appear after a restart.

## Finish

Say which files you wrote, the length and the loudness, what the check did not cover, and
any change the user did not ask for (a lowered gain, a skipped effect).
