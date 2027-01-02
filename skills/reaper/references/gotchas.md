# Limits, traps and errors (REAPER 7.86, macOS)

## How the hidden instance works

- `REAPER -cfgfile TEMP/reaper.ini -newinst -nosplash -ignoreerrors -new job.lua`. The temporary
  settings folder gets copies of the user's JSFX, FX chains, presets and plug-in lists. It does **not**
  get their preferences, default project template, `UserPlugins` extensions (SWS, ReaImGui, js_) or
  `__startup.lua`. New projects therefore have factory defaults.
- It is started directly, not with `open`, and so may read what the terminal may read. With `open`,
  macOS asks the user for access to Documents or an external disk and the job hangs.
- It never saves over an input and ends the instance itself. Several commands can run at the same
  time.
- REAPER is commercial software with a 60-day evaluation. The hidden instance does not change or work
  around the licence; the user needs their own for continued use.
- Another install location: `REAPER_APP=/path/REAPER.app`.

## Errors

| Message | Meaning |
|---|---|
| `did not finish in N s; open window says: ...` | a dialog blocks. A third-party plug-in asking for a licence is typical. Long job: `--timeout` |
| `REAPER quit in the middle of the job` | a plug-in crashed. Find it with `info --fx`; render a copy without it and tell the user. Several DLSMusicDevice instances do this at random |
| `missing file` | the item is silent. Search for the file name near the project, then relink: below |
| `plug-in not loaded` | not installed here; its settings are kept in the file, its sound is missing |
| `no parameter` | the message lists the names |

Relinking, on a copy. Paths are stored as `FILE "name.wav"`, relative to the project or absolute:

```lua
for _, it in ipairs(R.items()) do
  local tk = reaper.GetActiveTake(it)
  local f = tk and reaper.GetMediaSourceFileName(reaper.GetMediaItemTake_Source(tk), "")
  if f and f ~= "" and not reaper.file_exists(f) then
    reaper.SetMediaItemTake_Source(tk, reaper.PCM_Source_CreateFromFile("/new/folder/" .. f:match("[^/]+$")))
  end
end
```

## API traps

- `RENDER_PATTERN` and region names: `/` makes a folder and `$` is a wildcard. `render` cleans names.
- Rendering in your own Lua: set `RENDER_*` with `GetSetProjectInfo[_String]`, then action 42230. An
  invalid `RENDER_FORMAT` string crashes REAPER, so leave rendering to `render`.
- `TrackFX_SetNamedConfigParm(BANDTYPEn)` on ReaEQ returns false although it worked.
- `TrackFX_SetPreset` fails until `TrackFX_GetPresetIndex` was called once for that FX.
- Switching on a track's volume envelope (action 40406) moves the fader value into the envelope and
  sets the fader to 0 dB.
- Volume envelopes use fader scaling: convert with `ScaleToEnvelopeMode`. Pan envelopes are inverted:
  +1 is left.
- ReaComp `SignIn`: 2/1084 is the auxiliary input (channels 3/4).
- `I_FOLDERDEPTH` is relative: +1 opens a folder, −1 on the last child closes it. Deleting or inserting
  tracks by hand breaks it easily; `R.new_track` does not.
- ReaSynDr makes no sound until the user sets it up in its window.
- REAPER adds 10 ms fades when it splits audio items.

## Editing .rpp text by hand

It is plain text, but avoid it: plug-in states are base64 blocks with lengths, item times are seconds,
and track order with folder closings is easy to break. `edit --lua` can do the same through the API.
Reading with `grep` is fine, for example `grep -a 'FILE "' show.rpp`.

## Live

- It sends the script with `REAPER -nonewinst job.lua`; the window does not come to the front.
- No answer: a dialog is open in REAPER, or the screen shows its evaluation notice. Ask the user.
- Changes are in the open project but not on disk until the user saves.
