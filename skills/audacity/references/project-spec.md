# Project spec for `build` and `edit --add`

JSON. Times are seconds, or `"1:23.5"`. File paths are relative to the spec. Audio can be
anything ffmpeg reads; it is resampled to the project rate and stored in the project, so the
source files are not needed afterwards.

## Top level

| Key | Meaning | Default |
|---|---|---|
| `rate` | sample rate | 44100 |
| `tempo`, `time_signature` | for the bars-and-beats ruler, e.g. `93`, `[3, 4]` | 120, `[4, 4]` |
| `tags` | `{"TITLE": "", "ARTIST": "", "ALBUM": "", "YEAR": "", "GENRE": "", "TRACKNUMBER": ""}` | none |
| `sample_format` | `"float"` or `"int16"` (half the file size) | `"float"` |
| `tracks` | audio tracks, top to bottom | |
| `labels` | label tracks, below the audio | |

`edit --add` reads only `tracks`, `labels` and `sample_format`; rate and tempo stay.

## Track

| Key | Meaning |
|---|---|
| `name` | shown in the track header |
| `file` **or** `clips` | one file from 0 s, or a list of clips |
| `gain_db`, `pan` | track volume in dB (up to +12), pan −1 to 1 |
| `lufs` | instead of `gain_db`: the volume that brings the track to this loudness |
| `duck` | lower this track while others have sound, see below |
| `mute`, `solo` | `true` |
| `color` | 0 to 8, the track colour |
| `channels` | 1 or 2. Default: 2 if any clip is stereo |

With `file`, the clip keys below may stand on the track itself. `gain_db` is then the track
volume.

`lufs` measures the clips' files, without their own `gain_db` and `envelope`. It raises noise
along with a quiet voice, and it can push peaks close to 0 dB: check the render, and use `render --peak -1` for the file
you deliver.

```json
"duck": {"under": ["Host", "Guest"], "db": -18, "pause_db": -8, "ramp": 0.5, "pause": 1.5, "below": -40}
```

`under` names tracks in the same spec. `db` is the change while they have sound, `pause_db` the
change in the long pauses and after the last word (the intro stays at full level), `ramp` the
seconds to go down (before the first word) and up. Gaps shorter than `pause` stay ducked.
`below` is the dBFS level that counts as silence in the source files: raise it for noisy
recordings, and look at the ranges `build` prints. Defaults: `db` -15, `pause_db` 0, the other three as shown. It adds to the clips' own `envelope` and fades.

## Clip

| Key | Meaning |
|---|---|
| `file` | audio file |
| `start` | position on the timeline. Default: right after the previous clip |
| `in`, `out` | part of the file to show. The rest stays hidden and can be dragged out |
| `name` | clip title. Default: the file name |
| `gain_db` | offset for the whole clip |
| `fade_in`, `fade_out` | length in seconds |
| `envelope` | `[[seconds from the clip's visible start, dB], ...]` |

- Clips on one track cannot overlap: Audacity has no crossfade in one track. For a
  crossfade use two tracks, with `fade_out` on one and `fade_in` on the other.
- Fades, `gain_db` and `envelope` become one Audacity clip envelope, which the user can edit
  with the Clip gain tool. Above +12 dB in total it stops.
- Between envelope points the level moves evenly in dB. Two points with the same value hold
  it. A dip is four points: level, down, hold, up. 0.3 to 1 s per ramp sounds natural.
- Before the first point and after the last one the level stays as it is there.
- A silent gap needs no clip: set `start`.

## Labels

```json
{"name": "Chapters", "items": [[0, "Intro"], [62.5, 118, "Interview"]]}
{"name": "Transcript", "file": "talk.srt"}
```

`[time, text]` is a point, `[start, end, text]` a region. `file` takes `.txt` (Audacity's own
tab-separated format, or `1:23 Title` lines), `.srt`, `.vtt`, `.csv`, `.json` (also Whisper).
