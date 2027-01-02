# Limits, traps and format notes (Audacity 4.0.2)

## Gone since Audacity 3, or not there yet

| Missing in 4.0 | Instead |
|---|---|
| mod-script-pipe and the scripting commands | `aup.py`, `au_live.py` |
| macros and batch processing (announced for 4.1) | a shell loop over `aup.py`, or an extension |
| command-line export, headless mode | `aup.py render` |
| running built-in effects from a script | ffmpeg on the file before `build`: `afftdn`, `loudnorm`, `acompressor`, `equalizer`; or the user's own click |
| Auto Duck | `duck` in the spec |
| LADSPA plug-ins | VST3, Audio Units, Nyquist |

### Replacing a mod-script-pipe script

| Old command | Now |
|---|---|
| `OpenProject2` + `Export2` | `aup.py render in.aup3 -o out.mp3`. Centred mono tracks give a mono file; `--stereo` is `NumChannels=2` |
| `SelectAll` + `Normalize: PeakLevel=-1` + `Export2` | `render --peak -1`. This normalizes the finished mix; the old command did each track before its volume, which changed the balance. Tell the user. `RemoveDcOffset` has no counterpart |
| `ImportAudio`, `SetClip`, `SetEnvelope` | a spec for `build` |
| `SetTrackAudio`, `SetLabel`, `ImportLabels` | `edit` |
| `GetInfo: Type=Clips` | `info --json` |

A script the user runs later needs `aup.py`, `aup_lib.py` and `labels_io.py` next to it: copy
them, or point to the skill's folder. `render` exits 1 when the file was written but clips or
is silent, 2 when nothing was written.

Advice on the web is nearly always about Audacity 3: menu paths and
`pipe_test.py` do not apply.

## Do not do this

- `audacity --remove-media-after-import FILE` **deletes the source file** after importing.
- `audacity -F` or `--factory-settings` resets the user's settings.
- Do not write to a project that is open: Audacity holds it in memory and overwrites your
  change, and the file may be damaged. `aup.py` therefore always writes a new file.
- Do not copy an `.aup4` while `.aup4-wal` stands next to it: the newest edits are in there.
- Do not start a second Audacity to test something: it shares the user's settings.

## Opening

- `open -b org.audacityteam.Audacity4 show.aup4` opens the window in front of the user. Ask,
  or just give them the path.
- An `.aup3` shows a dialog, then Audacity saves a converted `.aup4` copy.
- A project that crashed is offered for recovery at the next start. `info --autosave` shows
  what would come back.

## The project file

SQLite, one file, audio included. `aup_lib.py` reads and writes it.

- `project` holds a binary XML document (`dict` + `doc`), `sampleblocks` the audio in blocks
  of at most 1 MiB. `autosave` replaces `project` if it has a row.
- A stereo track is two `wavetrack` elements in a row; the first has `linked="3"`.
- Track volume is `gain` in the file, linear. The element can carry two `gain` attributes
  (the spectrogram's comes first): keep both, in order.
- Envelope points are linear values, interpolated evenly in dB.
- Look inside without the library: `sqlite3 -readonly show.aup4 "select count(*), sum(length(samples)) from sampleblocks"`.

## Live bridge

- `greyed out`: a dialog is open in Audacity, or it is recording. Ask the user.
- The bridge works in the background, but not while the screen is locked.
- No answer although the job ran: see `Audacity4/logs`. A long job needs `--timeout`.
- `save` works only for a project that already has a file.
- Jobs cannot reach built-in effects, export or track volume. Close the project and use
  `aup.py` for volume.
- To test on a separate instance, set `AUDACITY_HOME` and `AUDACITY_PID`.
