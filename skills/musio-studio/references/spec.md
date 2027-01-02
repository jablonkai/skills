# The `build` spec

```json
{"title": "Harbour at Dawn", "tempo": 72, "key": "D minor", "time_signature": "4/4",
 "reverb_room": "Hall", "master": "streaming",
 "tracks": [
  {"name": "Melody", "sound": "Violins I Keyswitch", "articulation": "Legato Vibrato",
   "clips": [{"bar": 1, "bars": 4,
     "notes": [["D4", 0, 2.1], ["F4", 2, 2.1], ["A4", 4, 4.1], ["G4", 8, 4.1], ["D4", 12, 4]],
     "dynamics": [[0, 40], [7, 105], [16, 30]], "curve": true}]},
  {"name": "Harp", "sound": "Playable Keyswitch", "collection": "CineHarps", "volume_db": -3,
   "clips": [{"bar": 1, "bars": 2, "notes": [["D3 A3 D4", 0, 2, 70], ["F3 A3", 4, 2, 60]],
              "repeat_to_bar": 5}]}],
 "sections": [{"name": "Theme", "start_bar": 1, "bars": 4}],
 "chords": [{"bar": 1, "symbol": "Dm"}, {"bar": 3, "symbol": "Gm"}]}
```

| Key | Meaning |
|---|---|
| `title`, `tracks` | required; the title must not exist yet |
| `tempo`, `key`, `time_signature`, `mood` | from bar 1. `key` is a label, it moves no notes |
| `reverb_room`, `reverb_level_db`, `master_db` | Room, Studio, Hall or Cathedral: one reverb for the song |
| `tempo_changes` | `[{"bar": 13, "bpm": 60, "gradual": true}]`; gradual glides there from the change before, so set a point where the glide starts too |
| `meter_changes` | `[{"bar": 5, "time_signature": "3/4"}]` |
| `sections` | `[{"name", "start_bar", "bars"}]` |
| `chords` | `[{"bar", "beat", "symbol"}]`: symbols only, they make no sound |
| `master` | `streaming` (−14 LUFS), `apple music` (−16), `tv` (−24) or `loud` (−10): adds Mastering and measures |

**Track:** `name`, `sound` (exact name from `sounds`), `collection` if several have that name, or
`instrument_id`; `articulation`, `volume_db` (up to 5.8), `pan`, `space` (reverb, 0 to 1, default
0.25), `delay_ms`, `mute`, `legato`, `legato_speed`, `dynamics` and `expression` (starting value
0 to 127), `effects` (`[{"type": "eq", "preset": "...", "settings": {}}]`), `clips`.

**Clip:** `bar`, `bars`, `notes`, `name`, `repeat_to_bar` (the bar where the repeats stop), and the
curves `dynamics` (CC1), `expression` (CC11) and `pedal` (CC64) as `[[beat, value], ...]`.
`"curve": true` rounds them.

**Note:** `[pitch, start, length, velocity, articulation]`, the last two optional. Several pitches
in one string make a chord. Start and length are in **quarter notes from the clip's start**: a 4/4
bar is 4, a 3/4 bar 3, a 6/8 bar 3. C4 = 60 is middle C.

For more than a few bars, write a small Python script that generates the JSON: patterns,
transposed repeats and voicings come out right, and a correction is one line.

## Writing for these instruments

- **Long notes get their loudness from CC1, not velocity.** Without a `dynamics` curve they sound
  flat. Give only turning points: a swell is start, peak, end. Shape every phrase, and let the
  parts peak together.
- **Short notes, plucks and percussion get it from velocity.** Vary it: accents 95 to 115, others
  55 to 85. `instrument` shows which of the two an articulation follows.
- **Legato** plays its recorded transitions only when notes overlap: make each about 0.1 beat
  longer than the gap to the next. Leave a real gap for a breath or a new bow. It plays one note
  at a time: of a chord only one note sounds. Use a Sustain articulation or a track for each line.
- Write on the beat. The app starts slow articulations early by itself (Delay Compensation).
- Never write keyswitch notes. Name the articulation on the track or the note.
- Balance: patches play at their real loudness, so brass covers strings. Good first faders under a violin
  melody at 0 dB: horns −8 to −10, low strings −4, harp +3 to +5 in quiet bars. Then measure the loudest
  bars and the quiet ones separately: one `levels` over everything hides both problems.
- Leave orchestral instruments at pan 0: they were recorded in their seats.
- A note outside the range of its articulation is silent. Ranges differ inside one patch: the harp's
  Harmonics begin at F3, its Pluck at C1.
- Harp and piano: write the notes as long as they should look in the score, and let them ring with a
  `pedal` curve (127 down, 0 up, again at each harmony). Long overlapping notes print as a tangle of ties.
- **Percussion patches have holes**: many notes inside the stated range are silent. `check` plays every
  percussion note of the song and reports these. For a patch that isn't in this table, add it to the
  song and run `probe TRACK_ID` before writing (a few seconds, it leaves no trace):

  | Patch (CinePerc - Orchestral unless noted) | Notes that sound |
  |---|---|
  | Piatti | C3 D3 E3, C4 D4 E4, C5 D5 E5 |
  | Timpani Hits  - Medium Mallet | C3 to C5 (sounds an octave lower than written) |
  | Timpani Rolls  - Medium Mallet | C1 to B2 |
  | Snare Drum Concert | A2 to F3, A3 to E4, A4 to E5, Bb5 to F6, each group another stroke |
  | Bass Drum 36" | Bb1 to F2, Bb2 to F3, Bb3 to F4, Bb4 to F5, each group another stroke; above that faint |
  | Xylophone Hits  - Hard Mallet (CinePerc - Tonal) | C4 to C8, complete |

  Names are written exactly as in the catalog, with two spaces before the hyphen.

- The app always shows some empty bars at the end. Exports stop after the last sound.
