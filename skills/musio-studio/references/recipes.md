# Recipes and traps

Everything here is `python3 $M call TOOL key=value ...`. Lists and objects go in as JSON:
`--json '{"clip_id": "ab12", "notes": [...]}'` or `--json @file.json`. See `tools NAME` first when a
tool is new to you.

## Many calls: the Python class

```python
import sys; sys.path.insert(0, "<skill>/scripts")
from musio import Studio, midi
s = Studio(song="Harbour v2")                 # every change stops if another song is open
                                              # download=True, save_open=True: only after a yes
song = s.call("get_song")
for t in song["tracks"]:
    if t["category"] == "Strings":
        s.call("set_track", track_id=t["track_id"], space=0.35)
s.call("save_song")
```

It checks the same things as the command line and raises `MusioError`. `s.wait()` waits for the
sounds to load. `s.raw(tool, args)` skips the checks: avoid it. Lists and settings are Python values
here, not the JSON strings of the command line: `settings={"target": "apple music"}`.

## Editing

- Transpose, shift, quantize, humanize or rescale velocity: `edit_notes` with a beat and pitch
  window. There is no song-wide transpose: run it on every clip, leave unpitched percussion out,
  set the new `key` with `set_song`, move the chord symbols, then `check` the ranges.
- Replace a passage: `write_notes` with `replace=true`, `replace_from` and `replace_to`. With
  `replace=true` alone all notes of the clip go. Without it notes are added on top.
- `set_track articulation=...` changes only notes written later: those already there keep the old one
  as their own. To change them too, run `edit_notes articulation=""` on each clip afterwards, and look
  at `song --notes`.
- Form: `arrange` (duplicate, copy, move, delete, insert_bars) moves music, tempo, chords and
  sections together. `copy_bars` copies notes only. `edit_section` changes just the label.
- A repeated clip is one clip. Before changing only one of the repeats: `edit_clip
  repeats_to_clips=true`.
- Write down what you will change, and afterwards compare `song --notes` with the one from before.

## Mix and master

- `measure_mix` (and `levels`) gives track levels after the fader, before the shared reverb and
  the master. The mix line is after the master.
- `add_effect` takes `track_id`, `folder_id`, `bus_id` or `master=true`. `get_effect` lists its
  settings, units and presets. Settings go in `settings='{"threshold": -20}'`.
- New tracks join a folder for their family (Strings, Brass...), which has a fader and effects too.
- Loudness target: `add_effect type=mastering master=true`, `set_effect` with
  `settings='{"target": "apple music"}'`, `measure_master`. `stopped_short` in the answer means it
  can't get there without flattening peaks: say so. A second limiter isn't possible.
- The master always ends in a ceiling at −0.3 dBTP. A peak of exactly −0.3 means loud passages are being
  squashed, and lowering the master by a few dB may not change it: lower the loud tracks until the peak
  is below −1.

## Picture

```bash
python3 $M call import_video path=/abs/scene.mov      # takes over frame rate and start timecode
python3 $M call add_hit timecode=01:00:12:05 name="Door"
python3 $M call tempo_for_hits                        # tempos that land the hits on beats
python3 $M call bars_to_hit hit_id=... bars=4 preview=true
python3 $M call convert_time timecode=01:00:12:05     # its bar
```

- Set the tempo before writing notes. `bars_to_hit` puts one hit exactly on a downbeat and gives each
  stretch its own tempo; `tempo_for_hits` keeps one tempo and accepts small misses. Afterwards read
  `hits` in `song`: a hit on a downbeat shows a whole bar number. More than about 40 ms off is noticeable.
- A hit reads by contrast. Thin out or soften what plays in the half bar before it, and put short, low,
  loud notes (velocity 110 or more, several instruments) on it. Every hit, the first one too, should be
  at least 6 dB louder in the 0.4 s after the cut than in the 0.4 s before it:
  `ffmpeg -ss 5.0 -t 0.4 -i out.mov -vn -af volumedetect -f null -`.
- Write hits exactly on the beat. Delay Compensation brings the attacks close, but brass, bass drum and
  cymbals can still peak 25 to 60 ms late. For frame-exact hits export `stems`, find each attack after
  the cut, and correct it with `set_track delay_ms=` (-5 to -35).
- Without a video, `set_timecode frame_rate=25 bar1_timecode=01:00:00:00` is enough.
- `export video` copies the picture and replaces its sound with the song.

## Import

- `import_midi path=... as_new_song=true` keeps tempo and meter. The app picks the
  sounds itself, and may pick one that isn't on the disk and start downloading it: look for `not_ready`
  and `need_sounds` in the answer. Give those tracks an installed sound with `replace_instrument`, which
  also renames the track (rename it back with `set_track name=`), then `check` the ranges.
- If the user wants the notes unchanged, leave their lengths alone too, even where `check` suggests
  overlapping legato notes: use a Sustain articulation, or mention it. To prove it, export `midi` and
  compare it with the original.
- MIDI has velocity but seldom CC1. Long articulations need `draw_controller` to come alive.
- `import_audio` copies the file into `Music/Musio Studio/Audio`.
- Without `as_new_song` the parts go into the open song at `at_bar`.

## Export

Files land in `Music/Musio Studio/Exports`; nothing there is overwritten (`name_2.wav`). `--to`
moves them where the user wants them. WAV is 24-bit, MP3 320 kbps, and there are no other options:
convert the WAV with ffmpeg if needed. Muted tracks are left out, and a solo leaves out the rest.
Stems have no master gain in them, so their sum is quieter or louder than the mix.

`score_pdf` is in C, `parts_pdf` transposed. Parts are titled after the instrument ("Violins",
"Horns in F"), even for a solo player and whatever the track is called. Version 2.2.2 prints no key signature even when the key
is set (the MusicXML says 0 sharps too), and can write B♭ as A♯ near a change of key. A section
marker at the change helps with the spelling. Look at the pages, and tell the user what is off; for
a clean printed score the MusicXML can go through a notation app.

## Traps

| What you see | Why |
|---|---|
| `ok`, but nothing changed | the server ignores parameter names it doesn't know; the script refuses them |
| volume is 5.8 after asking for more | the fader's end |
| a different articulation than asked | the server takes the first one that contains the word; give the exact name |
| track is silent | status not `ready`, muted, another track soloed, or a note the patch has no sample for |
| song names with `(2)` | importing or saving under a name that exists makes a new file |
| `loading` for minutes | the samples are there but the disk is busy, often because Musio Connect is downloading to it. Wait, run the build again, and prefer single-articulation patches, which are smaller |
| `downloading` on a sound listed as installed | its installation is queued in Musio Connect: use another sound |
| no answer for minutes | a render waits for a sound that never comes. The app must be restarted by the user; unsaved work is in `~/Library/Application Support/Musio Studio/Autosave` |
| `Waiting for Musio Connect` | the companion app that handles sounds isn't running or signed in: the user opens it |
| the open song isn't the one you left | the user works in the same app. Stop, and ask |
| two jobs at once | there is one open song, so never run two agents on Musio Studio in parallel |

There is no tool to delete or rename a song file: the user does that in the app (Projects,
right-click). Don't delete files in the Songs folder yourself.
