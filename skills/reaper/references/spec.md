# Spec for `build` and `edit --spec`, and the Lua helpers

- [Project](#project) · [Tracks](#tracks) · [Audio items](#audio-items) · [MIDI items](#midi-items)
- [FX](#fx) · [Ducking](#ducking) · [Envelopes](#envelopes) · [Instruments](#instruments) · [Lua helpers](#lua-helpers)

File paths are relative to the spec. Unknown keys on the project or a track are errors.

**Times:** seconds (`12.5`), `"1:02.5"`, or bar and beat: `"b9"`, `"b9.3"` (beat 3), `"b9.3.5"`
(half a beat later). Bars count from 1.

## Project

| Key | Value |
|---|---|
| `title`, `author` | text |
| `bpm`, `time_signature` | `124`, `"3/4"` |
| `tempo` | changes: `[["b17", 90], ["b25", 120, true]]`; `true` = glide from here to the next one |
| `sample_rate` | default: that of the first audio file, else 48000 |
| `tracks` | see below |
| `master` | `{"volume_db": -1, "fx": [...]}` |
| `markers` | `[{"at": 4, "name": "Intro", "color": "#cc3333"}]` |
| `regions` | `[{"from": 0, "to": "b9", "name": "Verse"}]` |

With `edit`, markers and regions are added to the existing ones.

## Tracks

| Key | Value |
|---|---|
| `name` | required; `edit` matches it, `build` and `edit` create what does not exist |
| `tracks` | child tracks, which makes this a folder |
| `volume_db`, `pan` | fader in dB; −1 (left) to 1 |
| `mute`, `solo`, `phase`, `main_send` | true or false |
| `color`, `channels` | `"#rrggbb"`; track channels (2, 4, ...) |
| `items`, `clear_items` | items are added; `clear_items: true` removes the old ones first |
| `fx` | list, in chain order |
| `sends` | `[{"to": "Reverb", "db": -12, "pre": true, "channel": 2}]`; channel 2 = into 3/4. Audio only; `"midi": true` sends MIDI as well |
| `gm`, `duck`, `envelopes` | see below |
| `rename`, `remove` | for `edit` |

## Audio items

`{"file": "vox.wav", "at": 4, "offset": 1.5, "length": 20, "fade_in": 0.01, "fade_out": 2,
"gain_db": -3, "loop": true, "rate": 1.0, "pitch": 0, "name": "...", "mute": false}`

Without `length` the item runs to the end of the file. `loop` lets it run longer.

## MIDI items

```json
{"at": "b5", "bars": 2, "repeat": 4, "channel": 1,
 "notes": [["C4", 0, 1.5], [["E4", "G4"], 2, 2, 110]],
 "steps": {"36": "x---x---x---x---", "42": "--x---x---X---x-"}}
```

- `notes`: pitch or list of pitches, start and length in quarter notes from the item start,
  velocity (96). C4 = 60, as REAPER shows it.
- `steps`: one character per 16th: `x` 100, `X` 120, `o` 60, anything else a rest; spaces and
  `|` are ignored.
- Length: `bars`, `beats`, or up to the next full bar after the last note.
- `cc`: `{"7": 90}` and `program`: 1 to 128, set at the item start.

## FX

A name (`"ReaLimit"`) or
`{"name": "ReaComp", "preset": "stock - Modern Vocal", "params": {"Threshold": -20}, "enabled": true}`.

- Names as in `rpr.py fx WORDS`; `JS: ` for JSFX. In `edit`, an FX with that name is changed if it
  is on the track, else added at the end; `"before": "ReaComp"` puts it there, `"new": true` always
  adds, `"remove": true` deletes.
- `params` takes the value REAPER displays: `-20`, `"ON"`. `{"norm": 0.3}` sets the raw 0 to 1
  position. An unambiguous start of a name is enough; a number is the parameter index from 0.
- ReaEQ is easier with `bands` (at most 5; they replace all bands):
  `[{"type": "highpass", "freq": 80}, {"type": "bell", "freq": 3000, "gain": 2, "bw": 1}]`. Types:
  lowshelf, highshelf, lowpass, highpass, bell, notch, bandpass, allpass. `bw` is in octaves.
- ReaComp: `Wet` is the output gain. `Knee`, `RMS size`, `Attack` and `Release` are in dB and ms.
- ReaLimit: `Threshold`, `Ceiling`, `Release`.

## Ducking

`"duck": {"by": ["Host", "Guest"], "threshold": -40, "ratio": 4, "attack": 50, "release": 500,
"rms": 50, "knee": 6}` on the music track. `by` may name a folder. It creates sends into channels
3/4 and a ReaComp called *Ducker* that listens to them. The reduction is about
(voice level − threshold) × (1 − 1/ratio): a voice at −25 dB RMS gives about 11 dB.

For a pumping bass keyed by a drum track add `"lowpass": 130`, so that only the kick is heard.

The release sets how fast music returns in pauses: 300 to 500 ms comes up in short gaps, 1000
and more stays down.

## Envelopes

`"envelopes": {"volume": [[0, 0], [4, -12, "slow"]], "pan": [[0, -1], [8, 1]], "mute": [[10, 1]],
"ReaEQ/Freq-Band 2": [[0, 200], [8, 4000]]}`

Volume in dB, on top of the fader. FX parameters in displayed values. Shapes, for the way to the
next point: linear (default), square, slow, fast_start, fast_end, bezier. The given points replace
the old envelope.

## Instruments

| Use | How |
|---|---|
| real instruments | `"gm": 49` on the track: General MIDI 1 to 128 (1 piano, 25 guitar, 34 bass, 49 strings, 57 trumpet, 81 lead) or `"drums"` (36 kick, 38 snare, 42 closed hat, 46 open hat, 49 crash) |
| synth | `ReaSynth`: `Square mix`, `Saw mix`, `Triangle mix`, `Attack`, `Decay`, `Sustain`, `Release`, `Volume`; add ReaEQ and ReaVerbate |
| own samples | `{"name": "ReaSamplOmatic5000", "sample": "kick.wav", "note": "C2"}`, one per drum |

`gm` tracks hold only MIDI and share one *GM Synth* track (macOS's DLSMusicDevice). Their
`volume_db` and `pan` become MIDI controllers in the items, so tell the user: change those, or the
note velocities, not the track fader. Effects on a `gm` track do nothing; put them on *GM Synth*.
Never put `AUi: DLSMusicDevice (Apple)` on several tracks: REAPER crashes at random, also in the
user's hands. One in the whole project is fine, so without any `gm` track it can sit on one track
directly, typically drums (`"channel": 10`), and that track then has a working fader and effects.
For separate faders, render the stems and build a session from them.

ReaSynth starts as a sine, and a mix value below 1 blends with it: 0.6 saw still sounds dull. Use
`Saw mix` 1 or `Square mix` 1 and shape the rest in the chain:

- bass: saw or square, short `Decay`, low `Sustain`, a lowpass (`JS: Resonant Lowpass Filter` or ReaEQ)
- pad: saw, slow `Attack` and `Release`, lowpass, ReaVerbate
- lead: saw or square, ReaDelay, ReaVerbate

It is mono, and `render` says so behind the levels. For width put two of them on the track, detuned
against each other: `{"name": "ReaSynth", "side": "left", "params": {"Global detune": -7}}` and
`{"name": "ReaSynth", "new": true, "side": "right", "params": {"Global detune": 7}}` (cents).
`JS: Chorus (Stereo)` does not widen a mono sound.

Drum kits: `"program"` on an item on channel 10 picks the kit: 1 standard, 17 power, 25 electronic,
26 TR-808 style.

## Lua helpers

For `edit --lua`, `live`. The full ReaScript API is there as `reaper.*`; `print` is shown.

| Call | |
|---|---|
| `R.track(name)`, `R.tracks()`, `R.items(track?)`, `R.name(track)` | find things; `R.track` fails with the list of names |
| `R.new_track(name, parent?)` | keeps the folder structure right |
| `R.find_fx(track, name)`, `R.fx(track, {...})` | index or nil; same keys as `fx` in the spec |
| `R.set_param(track, fx, name, value)` | displayed value in, displayed value out |
| `R.send(from, to, {db=, pre=, channel=})`, `R.duck(track, {...})` | |
| `R.item(track, {...})` | audio or MIDI item, same keys as the spec |
| `R.automate(track, "volume", {{0, 0}, {4, -12}})` | replaces the envelope |
| `R.time("b9")`, `R.lin(db)`, `R.db(x)`, `R.pitch("C4")` | units |
| `R.silences({track, ...}, db, min_seconds)` | `{{from, to}, ...}` |
| `R.cut(from, to)` | ripple-delete on all tracks; cut from the end backwards |
| `R.apply(spec)` | a spec as a Lua table |
| `R.state()` | everything `info` knows, as a table |
