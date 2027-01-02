# ReaScript and JSFX

## ReaScript (Lua)

REAPER runs Lua 5.4 without any setup; Python ReaScripts need the user to configure Python, so
write Lua. Skeleton:

```lua
-- @description Fade selected items
-- @version 1.0
-- @author NAME
local r = reaper

local function nothing() r.defer(function() end) end -- leave without an undo point

local n = r.CountSelectedMediaItems(0)
if n == 0 then r.ShowMessageBox("Select at least one item.", "Fade items", 0) return nothing() end
local ok, csv = r.GetUserInputs("Fade items", 2, "Fade in (ms),Fade out (ms)", "20,50")
if not ok then return nothing() end
local a, b = csv:match("^%s*([%d%.]+)%s*,%s*([%d%.]+)%s*$")
a, b = tonumber(a), tonumber(b)
if not a or not b then r.ShowMessageBox("Two numbers, please.", "Fade items", 0) return nothing() end

local function main()
  for i = 0, n - 1 do
    local it = r.GetSelectedMediaItem(0, i)
    r.SetMediaItemInfo_Value(it, "D_FADEINLEN", a / 1000)
    r.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", b / 1000)
  end
end

r.Undo_BeginBlock()
r.PreventUIRefresh(1)
local done, err = xpcall(main, debug.traceback)
r.PreventUIRefresh(-1)
r.Undo_EndBlock("Fade selected items", -1)
r.UpdateArrange()
if not done then r.ShowMessageBox(err, "Fade items", 0) end
```

- Collect the selected items or tracks in a table before changing anything: splitting,
  deleting or selecting while looping by index skips some.
- Times are in seconds; volumes are linear (`10^(dB/20)`), and a flipped take has a negative
  `D_VOL`. Take offsets and lengths scale with `D_PLAYRATE`.
- `GetUserInputs` separates with commas, so a decimal comma breaks it. For text fields append
  `,separator=|,extrawidth=150` to the captions. Keep settings between runs with
  `GetExtState` / `SetExtState(section, key, value, true)`.
- Read audio with `CreateTakeAudioAccessor` (source audio with rate
  and offset applied) or `CreateTrackAudioAccessor` (with items placed,
  before track FX). `GetAudioAccessorSamples` fills a `reaper.new_array(frames * channels)`; read
  it in blocks and use `buf.table()`. Destroy the accessor at the end.
- MIDI: `MIDI_GetPPQPosFromProjTime/ProjQN`, pass `noSort = true` while inserting, then
  `MIDI_Sort(take)`. Delete notes from the last index backwards.
- No dependency on SWS (`BR_`, `SNM_`), js_ReaScriptAPI (`JS_`) or ReaImGui unless the user has
  it; check with `reaper.APIExists("BR_EnvAlloc")`.
- Background scripts: `reaper.defer(loop)` runs about 30 times a second; `reaper.atexit(f)` cleans up.

### Test

```bash
python3 $R test fade.lua demo.rpp --items all --input "10,40"       # also --input CANCEL
python3 $R test fade.lua demo.rpp                                   # nothing selected
python3 $R test fade.lua after.rpp --items all                      # a second run on its own result (-o)
python3 $R test split.lua demo.rpp --items 1,3 --time 2-5 --cursor 3 -o after.rpp
```

`--input` and `--answer` can be repeated, one for each dialog. Without them, the first input returns
its defaults and boxes OK or Yes; further inputs are cancelled. `-o` saves the result, to check it with `info` or `render`. A `defer`
script runs for `--seconds`. Windows drawn with `gfx` or ReaImGui cannot be seen in the test.

### Install

Copy the file to `~/Library/Application Support/REAPER/Scripts/`, then in REAPER: Actions → Show
action list → New action... → Load ReaScript... The same window assigns a shortcut. With
REAPER open and the user's consent this registers it at once:
`live -c 'return reaper.AddRemoveReaScript(true, 0, "/full/path.lua", true)'` (0 = failed).

## JSFX

```
desc:Soft Saturator
slider1:drive_db=6<0,36,0.1>Drive (dB)
slider2:mix=100<0,100,1>Mix (%)
slider3:mode=0<0,1,1{Tanh,Hard}>Mode

in_pin:left input
in_pin:right input
out_pin:left output
out_pin:right output

@slider
drive = 10^(drive_db/20);
wet = mix * 0.01;

@sample
function shape(x) ( mode < 0.5 ? (exp(2*x)-1)/(exp(2*x)+1) : max(-1, min(1, x)) );
spl0 = spl0*(1-wet) + shape(spl0*drive)*wet;
spl1 = spl1*(1-wet) + shape(spl1*drive)*wet;
```

- EEL2, not C: `cond ? (a; b;) : (c;);`, `while(...) (...)`, `loop(n, ...)`; `^` is power and `~` is
  xor; no `1e-5` notation; no `tanh`. Variables are global and start at 0; arrays are plain memory:
  `buf = 0; buf[i]`.
- `@init` runs at load and on sample rate change, `@slider` on a slider move, `@block` for each
  block, `@sample` for each sample, `@serialize` for state that is not in sliders.
- Time constants depend on `srate`: `coef = exp(-1/(ms*0.001*srate))`. Smooth gains that a slider
  moves, or it crackles. Lookahead or FFT needs `pdc_delay`, `pdc_bot_ch = 0`, `pdc_top_ch = 2`.
- Protect filters and feedback against runaway values, and keep logs away from 0.
- Tempo sync: compute the phase from `beat_position` in `@block` and advance it per sample, so that it is
  right wherever playback starts. `beat_position` counts beats of the time signature (eighths in 6/8),
  `tempo` is quarter notes per minute; `ts_num` and `ts_denom` give the signature. The start of the current
  bar is not available: after a change of time signature, bar-long patterns can be off. While
  stopped (`play_state`), `beat_position` stands still.
- Synth or MIDI: in `@block`, `while (midirecv(offset, msg1, msg2, msg3)) (...)`, and `midisend` what
  you do not use.
- Keep slider numbers and meaning in later versions: saved projects store them by number.

### Test

```bash
python3 $R test sat.jsfx --signal sine --set "Drive (dB)=24" --set "Mode=Hard" -o wet.wav
python3 $R test synth.jsfx --note A3 --tail 1
```

Signals: noise, sine (1 kHz, −12 dB peak), sweep, impulse, silence, dc (constant 0.5, so
that `-o wet.wav` draws the gain curve of a tremolo or compressor), or an audio file. Check what
the effect promises: level, spectrum or timing of `wet.wav` with ffmpeg or Python, mix at 0 equal to
the input (a note says so), and another `--rate`. For tempo sync use `--bpm 90 --sig 6/8 --start 1.3`. `@gfx` needs a window and is not tested.

### Install

Copy to `~/Library/Application Support/REAPER/Effects/`, then press F5 in the FX browser or restart
REAPER. It is listed as `JS: ` plus the `desc:` text.
