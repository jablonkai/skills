# Gotchas and limits

## What the file route cannot do

- Add or change mixer effects, insert volumes or automation. Start from a template that has
  the effects, or tell the user what to add in FL. Existing ones survive edits.
- Change plugin knobs. Choose another preset instead.
- Add third-party VST/AU plugins, or reach FLEX packs beyond the General MIDI set and FL
  Cloud sounds.
- Place audio clips on the playlist. Put the audio in a sampler channel and trigger it with
  one note; it plays at its own tempo, without time-stretching.
- Drive an FL window that is already open. Hand over the .flp to open.

## Rendering

- The command behind `fl_render.py` is `OsxFL -R -Ewav,mp3 -F/folder/`. On macOS the
  switches take **dashes**; the Windows `/R /E` forms open an empty project instead.
- FL's Welcome window often keeps it running after the last file. The script detects that
  all files are written and closed, then ends the process it started.
- **FL Keys** loads its samples in the background, so a plain command-line render is partly or
  completely over before the piano sounds. `fl_render.py` handles this: its copy plays 8 minutes
  of throw-away notes first, then it checks that the piano sounded and cuts them off (needs
  ffmpeg). This adds some seconds per file. In new songs use the FLEX pianos instead.
- `-Emid` stops at a "no channel can output MIDI" dialog. Use `fl.py midi-export`.
- There are no switches for bit depth, MP3 bitrate or resampling; FL decides. For a final master the user may prefer File → Export with "HQ for all
  plugins".
- Audio can be longer than the playlist: FL adds the release and reverb tail.
- Projects that were last saved in **pattern** mode would render only the current pattern.
  The script switches its copy to song mode when the playlist has clips (`--mode` overrides).
- A missing plugin opens a dialog and FL waits forever. The script notices that FL went idle,
  saves pictures of FL's windows only, retries once unless FL reports a loading problem, sets that project aside and renders the rest.
- Trial versions of FL cannot reopen saved projects.

## Files

- A missing sample also opens a dialog in FL. `fl_render.py` empties the path in its copy, so
  the song renders without that channel, and reports it. `fl.py info` lists them as `MISSING SAMPLE`. Repair with `edit --channel NAME sample=/new/path.wav`.
- Factory samples are stored as `%FLStudioFactoryData%\...` and work on any computer. Other
  samples are stored with absolute paths, so the .flp needs them in the same place. To hand
  a project over: open it in FL → File → Export → Zipped loop package.
- Projects built here carry format version 24.2 (the factory Empty template), so FL 24.2
  and newer can open them.
- Reading was tested on all 167 projects that ship with FL 2026, saved by versions 10.9 to
  26.1. Each one survives a read and write byte for byte.

## .flp format in short

`FLhd` (format, channel count, PPQ) + `FLdt` with a flat event list. Payload size by event
id: 0–63 1 byte, 64–127 2, 128–191 4, 192–255 varint length + data. Exception: event 172
has 3 bytes from version 25. Text is UTF-16LE from version 11.5, Latin-1 before.

| Event | Meaning |
|---|---|
| 9 / 10 | song mode / show the info window on open |
| 64, 21, 0 | new channel, its type (0 sampler, 2 plugin, 3 layer, 4 audio, 5 automation), enabled |
| 201, 212, 213 | plugin name, wrapper, state (an .fst preset holds the same three) |
| 203, 196, 219 | channel name, sample path, pan/volume/pitch |
| 22 or 104 | mixer insert (104 in files from 24.2) |
| 65, 193, 224 | pattern, its name, notes (24 bytes each) |
| 156, 17, 18 | tempo × 1000, time signature |
| 99, 100, 233 | arrangement, current one, playlist items (32, 60, 80 or 88 bytes by version) |

The note and playlist layouts build on the MIT-licensed work in
[flpkit](https://github.com/clarkipeng/flpkit) and
[project5pi-midi-for-claude](https://github.com/ProjectFlowmar/project5pi-midi-for-claude).
