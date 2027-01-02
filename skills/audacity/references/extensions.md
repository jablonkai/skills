# Audacity 4 extensions: manifest, API, engine limits

Checked in 4.0.2. The scripts run in Qt's JavaScript engine, not in Node or a browser.

- [Files and manifest](#files-and-manifest)
- [A macro](#a-macro)
- [An effect with a dialog](#an-effect-with-a-dialog)
- [Project API](#project-api)
- [Other modules](#other-modules)
- [What the engine cannot parse](#what-the-engine-cannot-parse)
- [Behaviour to know](#behaviour-to-know)

## Files and manifest

One folder per extension in `~/Library/Application Support/Audacity/Audacity4/extensions/`
(Windows: `%LOCALAPPDATA%\Audacity\Audacity4\extensions`), holding `manifest.json` and the
scripts. A `.mext` is that folder zipped; dropping it on Audacity's window installs it.
Opening it through the command line imports it as audio instead.

```json
{"uri": "musescore://extensions/mark-minutes", "type": "macros", "title": "Mark minutes",
 "description": "A label every minute", "vendor": "Anna", "version": "1.0.0", "apiversion": 2,
 "actions": [{"code": "run", "title": "Mark minutes", "path": "main.js", "func": "main",
              "ui_context": "ProjectOpened"}]}
```

- The `uri` really starts with `musescore://extensions/`: with another scheme entries from
  `actions` do nothing.
- `type`: `macros` (scripts), `form` (QML dialog) or `composite` (effects, or a mix).
- Actions appear in the **Tools** menu. `ui_context` `ProjectOpened` greys them out without a
  project, `Any` does not.
- A new extension or changed manifest needs a restart. Changed scripts are read at each run.
- **Effects are remembered by folder.** After a change to an effect's `title`, `id`, `group` or
  description in `manifest.json`, a restart is not enough, not even with a higher `version`.
  Remove the folder, start Audacity once, quit, put the folder back, start again. Or install the
  new version under another folder name and delete the old one.

## A macro

```js
const Project = require("Audacity.Project");
function main() {
    const edit = Project.beginEdit("Mark minutes");
    const track = edit.createLabelTrack("Minutes");
    for (let t = 0; t < Project.totalTime(); t += 60) track.addLabel(t, t, (t / 60) + ":00");
    edit.commit();
}
```

## An effect with a dialog

Effects are declared under `contributes`; Audacity draws the dialog from `parameters()`, with
presets and preview. `group` picks the menu: **Generate**, **Effect**, **Analyze**, **Tools**.
In the Effect menu it sits under **Extension > vendor**.

```json
{"uri": "musescore://extensions/soft-clip", "type": "composite", "title": "Soft clip",
 "version": "1.0.0", "apiversion": 2, "actions": [],
 "contributes": {"audacity.effects": [{"id": "soft-clip", "title": "Soft clip", "vendor": "Anna",
   "description": "Tanh saturation", "group": "effect", "script": "effect.js", "factory": "createEffect"}]}}
```

```js
const Project = require("Audacity.Project");
exports.createEffect = function () {
    return {
        parameters: () => [
            { id: "drive", name: "Drive", type: "double", defaultValue: 2, min: 1, max: 10, step: 0.1 },
            { id: "mode", name: "Mode", type: "enum", defaultValue: "tanh",
              choices: [{ token: "tanh", name: "Smooth" }, { token: "hard", name: "Hard" }] }
        ],
        validate: (s) => s.drive < 1 ? "Drive must be at least 1" : "",   // optional; text = refusal
        process: function (settings, session, task) {
            const edit = Project.beginEdit("Soft clip", session);         // pass the session
            const { start, end, audioTracks } = edit.selection;
            for (const track of audioTracks) {
                const format = { channelCount: track.channelCount, sampleRate: track.sampleRate };
                const reader = track.openReader(Object.assign({ start: start, end: end }, format));
                const writer = edit.createAudioWriter(format);
                let chunk, done = 0;
                while ((chunk = reader.read())) {
                    for (const channel of chunk.channels) {
                        const x = new Float32Array(channel.copyToArrayBuffer());
                        for (let i = 0; i < x.length; i++) {
                            const y = x[i] * settings.drive;
                            x[i] = settings.mode === "hard" ? Math.max(-1, Math.min(1, y)) : Math.tanh(y);
                        }
                        channel.copyFromArrayBuffer(x.buffer);            // write the copy back
                    }
                    writer.write(chunk);
                    done += chunk.sampleCount;
                    chunk.release();                                      // before the next read
                    if (!task.report(Math.min(1, done / ((end - start) * track.sampleRate)))) { edit.abort(); return false; }
                }
                writer.replace(track, start, end);
            }
            edit.commit();
            return true;
        }
    };
};
```

- Parameter types: `bool`, `int64`, `double`, `string`, `enum`, `file`, `directory`. `id`,
  `name`, `defaultValue` are required. An `int64` reaches `process` **as text**: use `Number()`.
- State that must survive from chunk to chunk (filters, envelopes) belongs outside the read
  loop, one per channel. Chunk sizes vary.
- An analyzer usually reads the audio and writes `edit.createLabelTrack(...)`.
- An effect that needs to look at everything first (normalize) opens a second reader.

## Project API

| Call | Gives |
|---|---|
| `Project.totalTime()`, `trackCount()`, `clipCount(i)`, `clipsOnTrack(i)` | reads; clips as `{start, end}` |
| `Project.defaultSampleRate`, `Project.selection` | rate; `{start, end, duration, audioTracks, labelTracks}` |
| `Project.beginEdit(name[, session])` | the edit; `name` is the undo entry |
| `edit.audioTracks`, `edit.labelTracks`, `edit.selection` | editable tracks, top to bottom |
| `edit.setSelection({start, end, tracks})` | |
| `edit.createLabelTrack(name)` | track with `addLabel(start, end, text)` |
| `edit.createAudioWriter({channelCount, sampleRate})` | writer |
| `edit.commit()`, `edit.abort()` | finish; always reach one of them |
| `track.name`, `channelCount`, `sampleRate`, `start`, `end`, `clips` | audio track, read-only |
| `clip.start`, `end`, `title`, `updateTitle(text)` | |
| `track.openReader({channelCount, sampleRate, start, end})` | resamples and mixes channels if they differ |
| `reader.read([samples])` | chunk, or `null` at the end; at most 262144 samples |
| `chunk.channels[i].copyToArrayBuffer()`, `.copyFromArrayBuffer(buffer)`, `chunk.release()` | 32-bit float samples |
| `writer.createChunk(samples)`, `write(chunk)` | |
| `writer.addTrack(name, start)` or `writer.replace(track, start, end)` | exactly one per writer, before `commit()` |
| `labelTrack.labels`, `addLabel`; `label.update(start, end, text)`, `label.remove()` | |

Not possible from a script in 4.0: opening, saving or exporting projects, files, network,
running programs, track volume or pan, moving or deleting clips and tracks, built-in effects.

## Other modules

`MuseApi.Log` (`info`, `warn`, `error`), `MuseApi.Interactive` (`info(title, text)`,
`warning`, `error`, `question`), `Audacity.Preferences` (`value(name, default)`, read-only).
`require("./other.js")` loads a file of the extension. Modules starting with `MuseInternal.`
or `api.` are refused.

Do not open `Interactive` dialogs from `au_live.py run`: the job waits until someone clicks.

## What the engine cannot parse

`ext.mjs check` reports these. Missing: class fields, object spread (`{...a}`), `async`/`await`,
`??=`, BigInt, named regex groups and lookbehind, `Array.flat`, `.at()`, `replaceAll`,
`trimEnd`, `Object.fromEntries`, `setTimeout`, ES module `import`/`export`.

Fine: arrow functions, classes with methods, `?.`, `??`, array spread, destructuring, template
strings, generators, `for...of`, `padStart`, `includes`, `Object.entries`, typed arrays.

## Behaviour to know

- `process` must `commit()` even when it found nothing to change; otherwise Audacity shows "The
  extension did not commit its project edit". To stop, `abort()` and return `false`.
- One edit at a time. An exception between `beginEdit` and `commit` leaves it open, so put
  risky work first or use `try { ... } catch (e) { edit.abort(); throw e; }`.
- Errors show up only in the log: `~/Library/Application Support/Audacity/Audacity4/logs/`.
- Times are absolute project seconds. In a macro `selection` is `0, 0` when nothing is selected.
- A reader with the track's own `channelCount` and `sampleRate` gives the **raw** samples: no
  clip gain, envelope or track volume. That is right for an effect that writes back with
  `replace`. With any other format Audacity's mixer runs and volume may be included, so never
  write such samples back over the track.
- For `effect` and `analyze` an empty selection never reaches `process`: Audacity refuses it first. Macros do
  reach their code, so check there.
- `toFixed` can give `-0.0`: handle it in label texts.
- When the user has selected several clips by their headers, Audacity runs the effect once per
  clip. Tell them to drag a time selection when the effect must see it all at once.
- Each run of an analyzer that calls `createLabelTrack` adds another track.
- Samples that are NaN or infinite make `write` fail.
