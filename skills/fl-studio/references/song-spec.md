# Song spec

JSON for `fl.py build`. `edit --patch` takes the same `channels`, `patterns` and `playlist`.
Unknown keys are errors.

| Key | Meaning |
|---|---|
| `bpm` | required, 10–522 |
| `channels`, `patterns`, `playlist` | required |
| `title`, `artist`, `genre`, `comment` | song info, also tagged into rendered files |
| `signature` | `[4, 4]` by default |
| `octaves` | `"scientific"` (C4 = 60, default) or `"fl"` (C5 = 60, as FL's piano roll shows) |
| `template` | factory template name or .flp path, default `Minimal/Empty` |
| `tracks` | playlist track names: `{"1": "Drums"}` |

## Channels

Each needs an `id` (used by patterns) and exactly one source:

| Source | Example |
|---|---|
| `sample` | path relative to the spec, absolute, or as printed by `fl.py samples` |
| `plugin` | `"Sytrus"`, optional `preset`: name from `fl.py presets Sytrus`, or an .fst path |
| `use` | a channel that already exists in the template, by name or id |

Optional: `name`, `pan` −1…1, `pitch_cents`, `insert` (mixer insert, 0 = Master), and the level
as **one** of:

- `volume_db`: relative to FL's default level, −26 to +5. Use this for balancing; it follows
  the curve measured on FL renders. In `edit`, `--channel bass db=-3` changes the current level.
- `volume`: FL's own knob, 0–1, default 0.78. FL shows it as a percentage, so "60%" is 0.6.

- With any `use` channel, all of the template's channels stay. Otherwise they are removed.
- A template brings its mixer effects along. `fl.py templates` lists them. Use
  `"template": "Basic with limiter"` for a limiter on the Master (it catches most peaks, but
  true peaks can still pass 0 dBTP), or a genre template
  (`EDM-House`, `Trap`) with `use` for instruments already routed through effects.
- Samplers play the sample at its original pitch on MIDI 60. Other keys repitch it.
- FLEX presets are FL's General MIDI set: `fl.py presets FLEX strings`. They cover realistic
  acoustic instruments; drum kits are `Drum 001 Standard Kit` and so on, with GM keys
  (36 kick, 38 snare, 42 closed hat, 46 open hat). Other FLEX packs cannot be loaded.
- FPC is a drum machine: each pad is a key. Common pads are 36/37 kick, 38 and 40 snare,
  42/44 closed hat, 46 open hat, 49 crash, but kits differ. Verify with `--stems`.
- Third-party VST/AU
  plugins cannot be added, only kept when a template or edited project already has them.

## Patterns

```json
{"name": "Beat", "bars": 2, "swing": 0.15,
 "steps": {"kick": "x---x---x---x---",
           "hat":  {"grid": "x.o.", "step": 0.25, "note": 60}},
 "notes": {"bass": [["A1", 0, 1.5, 110], [["A3", "C4", "E4"], 4, 2]]}}
```

- Length: `bars` (default 1) or `beats`.
- `steps`: `x` hit (100), `X` accent (124), `o` ghost (55), any other velocity needs `notes`; `-` or `.` rest; spaces and `|`
  are ignored. One character is a sixteenth (`step` in beats changes that). A short grid
  repeats and must divide the pattern evenly. Steps have length 0 like FL's own step
  sequencer, which plays one-shots in full. For a sustained synth set `length` in beats, or
  use notes.
- `notes`: `[pitch or [pitches], start beat, length in beats, velocity 0–127]`. Beats count
  from **0** inside the pattern; velocity defaults to 100.
- `swing` delays every second step by that fraction of a step (0.1–0.3 is usual).

## Playlist

```json
{"pattern": "Beat", "bar": 5, "repeat": 4, "track": 1}
```

`bar` counts from **1**; `beat` adds an offset in beats. `repeat` places clips back to back,
since one clip does not loop its pattern. `length` (beats) cuts a clip short. Tracks are
1–500. Overlapping clips on one track are reported.

Bars × beats per bar × 60 / BPM = seconds. 32 bars at 128 BPM is 60 s.

## Patching an existing project

```json
{"patterns": [{"name": "Bass", "bars": 2, "notes": {"bass": [["E1", 0, 4]]}}],
 "playlist": [{"pattern": "Bass", "bar": 17, "track": 2}]}
```

- Patterns and channels may be called by the names `fl.py info` prints.
- A pattern whose name exists gets the notes of the **named channels replaced**; other
  channels in it stay. A new name adds a pattern.
- Playlist clips are added. `"replace_playlist": true` clears the arrangement first,
  including audio and automation clips.
