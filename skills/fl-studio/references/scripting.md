# Scripts inside FL Studio

FL embeds Python 3.12. The installed app holds the newest piano roll reference and examples:
`FL Studio 2026.app/Contents/Resources/FL/System/Config/Piano roll scripts/`
(`Piano roll script reference.txt`, `*.pyscript`). Audio scripts for Edison are in the
`Audio scripts` folder next to it; `script_check.py` does not cover those.

## Piano roll scripts (.pyscript)

```python
import flpianoroll as flp

def createDialog():
    form = flp.ScriptDialog("Strum", "Delays chord notes one after the other.")
    form.AddInputKnob("Strum time (beats)", 0.125, 0, 0.5)   # AddInputKnobInt for integers
    form.AddInputCombo("Direction", "Down (low to high),Up (high to low)", 0)   # value = index
    return form

def apply(form):                                       # re-run on every control change
    notes = [flp.score.getNote(i) for i in range(flp.score.noteCount)]
    notes = [n for n in notes if n.selected] or notes  # FL's convention: selection, else all
    chords = {}
    for n in notes:
        chords.setdefault(n.time, []).append(n)
    for chord in chords.values():
        if len(chord) < 2:
            continue
        chord.sort(key=lambda n: n.number, reverse=form.GetInputValue("Direction") == 1)
        room = min(n.length for n in chord) / 2        # squeeze the whole strum on short chords
        total = min(form.GetInputValue("Strum time (beats)") * flp.score.PPQ, room)
        for k, n in enumerate(chord):
            d = int(total * k / (len(chord) - 1))
            n.time += d
            n.length -= d                              # the chord's end stays in place
```

`apply` runs on the original score each time a knob moves, so compute from the notes as they
are and keep no state between calls. The API has no tempo, so time controls are in beats, not
milliseconds. On a guitar a *down* strum runs from low to high strings; label directions so
that this is clear. A random effect needs a seed control, or the preview
jumps on every change.

**Note**: `number` (60 = FL's C5), `time` and `length` in ticks (**int**), `velocity` (0–1,
default 0.8), `pan` (0–1, centre 0.5), `release`, `fcut`, `fres` (0–1), `pitchofs` (−120…120,
tenths of a semitone), `color` (0–15, also the MIDI channel), `group` (0 = none), `repeats`
(0–14), `slide`, `porta`, `muted`, `selected`; `clone()`.

**score**: `PPQ`, `tsnum`, `tsden`, `noteCount`, `getNote(i)`, `addNote(n)`, `deleteNote(i)`
(loop backwards), `clearNotes([all])`, `clear([all])`, `markerCount`, `getMarker(i)`,
`addMarker(m)`, `deleteMarker(i)`, `getTimelineSelection()` → `(start, end)`, end −1 when
there is none, `getDefaultNoteProperties()`, `getNextFreeGroupIndex()`, `snap_root_note`
(C = 0), `snap_scale_helper` (12 comma-separated values from C; `0` = **in** the scale).

`clear()` without `True` only affects selected notes when there is a selection.

**Marker**: `time`, `name`, `mode`, `tsnum`, `tsden`, `scale_root`, `scale_helper`.

**ScriptDialog(title, text)**: `AddInput`, `AddInputKnob(name, value, min, max)`,
`AddInputKnobInt`, `AddInputCombo(name, list, index)`, `AddInputText`, `AddInputCheckbox`,
`AddInputSurface(preset)`, `AddGroup(name)`/`EndGroup()` (controls are then read as
`"Group: Name"`), `GetInputValue(name)`, `restoreFormValues`. All take an optional `hint=`.

**Utils**: `log(msg)`, `ProgressMsg(msg, pos, total)`, `ShowMessage(msg)`. Never call
`ShowMessage` from `apply`: it would pop up on every knob move.

## MIDI controller scripts (device_*.py)

Folder `~/Documents/Image-Line/FL Studio/Settings/Hardware/NAME/`, file `device_NAME.py`.
The `# name=` line is required.

```python
# name=My Knobs
# supportedDevices=Launch Control XL
import device, midi, mixer, transport

FIRST_CC = 21                                   # knobs CC 21-28 -> inserts 1-8

def OnControlChange(event):
    track = event.data1 - FIRST_CC + 1
    if 1 <= track <= 8:
        mixer.setTrackVolume(track, event.data2 / 127)
        event.handled = True                    # otherwise FL also processes the event

def OnNoteOn(event):
    if event.data1 == 36:
        transport.stop() if transport.isPlaying() else transport.start()
        event.handled = True
```

Dispatch order: `OnMidiIn` → `OnMidiMsg` → `OnNoteOn`, `OnNoteOff`, `OnControlChange`,
`OnPitchBend`, … until `event.handled` is set. Others: `OnInit`, `OnDeInit`, `OnRefresh(flags)`,
`OnIdle`, `OnUpdateBeatIndicator(value)`, `OnProjectLoad(status)`, `OnUpdateMeters` (after
`device.setHasMeters()`).

| Module | Common calls |
|---|---|
| `transport` | `start()`, `stop()`, `record()`, `isPlaying()`, `isRecording()`, `getSongPos()`, `setSongPos(0..1)`, `setLoopMode()` |
| `mixer` | `setTrackVolume(track, 0..1)`, `setTrackPan(track, -1..1)`, `muteTrack`, `soloTrack`, `armTrack`, `getTrackPeaks(track, mode)`, `trackNumber()`, `setTrackNumber(n)` |
| `channels` | `channelCount()`, `selectedChannel()`, `setChannelVolume(i, 0..1)`, `setChannelPan(i, -1..1)`, `muteChannel(i)`, `midiNoteOn(i, note, velocity)`, `getGridBit(i, step)`, `setGridBit(i, step, value)` |
| `patterns` | `patternNumber()`, `jumpToPattern(i)`, `getPatternName(i)` |
| `plugins` | `isValid(i, slot)`, `getParamCount(i, slot)`, `getParamName(param, i, slot)`, `setParamValue(value, param, i, slot)` (**value comes first**, 0–1) |
| `ui` | `showWindow(i)` (0 mixer, 1 channel rack, 2 playlist, 3 piano roll, 4 browser), `setHintMsg(text)` |
| `device` | `midiOutMsg(midiId, channel, data1, data2)` for LEDs, `isAssigned()` |
| `general` | `undo()`, `getVersion()` |

- Mixer track 0 is the Master. Channel indexes follow the visible group unless
  `useGlobalIndex=True` is passed. Patterns count from 1.
- FL's default mixer volume is 0.8, not 1.0: CC 127 mapped to 1.0 is +5.6 dB. Scale by 0.8
  when the user wants the top of the knob to be 0 dB.
- After editing: View → Script output → Reload. Errors also appear there.
- The full list is in FL's manual:
  <https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/midi_scripting.htm>

For controller scripts `script_check.py` confirms that every FL function name exists in the
installed engine and shows the calls each event causes. (For piano roll scripts, its stand-in
classes reject unknown names.) It cannot check argument order or what FL does with a
call, and it does not replace a test with the real controller. Say so in the report.
