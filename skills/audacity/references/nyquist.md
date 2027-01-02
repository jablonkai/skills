# Nyquist plug-ins in Audacity 4

A `.ny` file in `~/Library/Application Support/Audacity/Audacity4/Plug-Ins/`. Loaded at start.
Effects appear under **Effect**, **Generate**, **Analyze** or **Tools** after their `$type`.
The Nyquist prompt is in the Tools menu and runs code without a file.

```lisp
$nyquist plug-in
$version 4
$type process
$name (_ "Gentle tremolo")
$author (_ "Anna")
$release 1.0.0
$copyright (_ "GPL v3")
$preview linear
$debugbutton false

$control rate (_ "Speed") float (_ "Hz") 4 0.1 20
$control depth (_ "Depth") int (_ "%") 40 0 100
$control shape (_ "Shape") choice (("Sine" (_ "Sine")) ("Triangle" (_ "Triangle"))) 0

;; 1.0 at the loudest point, 1.0 - depth at the quietest
(defun tremolo (hz amount table)
  (sum (- 1.0 (/ amount 2)) (mult (/ amount 2) (lfo hz 1 table))))

(mult *track* (tremolo rate (/ depth 100.0) (if (= shape 1) *tri-table* *sine-table*)))
```

## Header

- First line exactly `$nyquist plug-in`. `$version 4` (or 5), `$type` and `$name` are required.
- `$type`: `process`, `generate`, `analyze`, `tool`. `analyze` is for results, not audio.
- `$preview linear` only when the sound at a moment does not depend on the selection's length.
- `$debugbutton false` hides the Debug button; leave it out while developing.

## Controls

`$control variable label type ...`:

| Type | Fields after the type |
|---|---|
| `float`, `int`, `real` (slider), `float-text`, `int-text` | unit text, default, minimum, maximum (`nil` = none for the text types) |
| `choice` | `(("Id" (_ "Shown")) ...)`, default index from 0 |
| `string` | hint text, default |
| `time` | hint text, default, minimum, maximum |
| `file` | hint text, default path, file types, flags |
| `text` | `$control text (_ "Just a note")` |

Do not name a variable after something Nyquist defines, such as `s`, `t`, `length`, `max` or
`lowpass`.

## Language traps

- `(/ 1 2)` is `0`: integers divide as integers. Write `2.0` or `(float n)`.
- Time is relative: inside `process`, 1.0 means the **selection's length**, not a second. Use
  `(get-duration 1)` for its length in seconds, and `(abs-env ...)` around envelopes in seconds:
  `(mult *track* (abs-env (pwlv 0 0.5 1 (get-duration 1) 1)))`.
- A stereo track is an **array** of two sounds. `mult`, `sum`, `lowpass8`, `hp` accept it;
  `snd-*` functions do not. Use `(multichan-expand #'my-function *track*)`.
- Levels: `(db-to-linear -6)`, `(linear-to-db x)`. `*track*` is the audio; `s` is the old name.
- `(peak *track* ny:all)` loads the whole
  selection into memory: fine for minutes, heavy for hours. `(get '*selection* 'peak-level)`
  costs nothing.
- `len` is the number of samples, `*sound-srate*` the track's rate, `*control-srate*` is 1/20 of it.
  Useful: `(get '*selection* 'start)`, `(get '*selection* 'end)`, `(get '*track* 'name)`,
  `(get '*track* 'channels)`.

## What the last expression returns

| Value | Result |
|---|---|
| a sound, or array for stereo | replaces the selection (or the new audio, for `generate`) |
| text or a number | shown in a message |
| `((0.5 "A") (2.0 3.5 "B"))` | a label track; times from the selection's start |
| `""` | nothing, without an error message |

An effect that returns something by accident, such as a number, leaves the audio unchanged and
shows a message. Make the sound the last form.

## Testing

`ny_check.py` finds unbalanced parentheses, wrong headers, bad or unused controls, and asks
Audacity whether it accepts the file. It does **not** run the code: Audacity has no command-line
Nyquist. So say that the effect still has to be tried: select audio, run it, and use the Debug
button, which shows the Lisp error when the effect "returned nil".
