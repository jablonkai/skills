#!/usr/bin/env node
// Check, pack and install Audacity 4 extensions without opening Audacity.
//
//   node ext.mjs check DIR [--set gain=0.5] [--select 1-3] [--action CODE] [--effect ID] [--audio test.wav]
//   node ext.mjs pack DIR [-o name.mext]
//   node ext.mjs install DIR        copies into the user's extensions folder (restart Audacity)
//
// check validates the manifest, looks for JavaScript the app's Qt engine cannot parse, then runs
// every macro and effect against a stand-in project: a 3 s mono and a 3 s stereo track and a label
// track. --audio puts your own test signal (any file ffmpeg reads) in place of the audio tracks.
// It prints what the script changed, so wrong results show, not only crashes.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import vm from "node:vm";
import { spawnSync } from "node:child_process";

const CHUNK = 262144;
const problems = [];
const fail = (text) => problems.push(text);
const options = (args) => {
  const found = { _: [], set: {} };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--set") { const [k, ...v] = args[++i].split("="); found.set[k] = v.join("="); }
    else if (args[i] === "-o") found.output = args[++i];
    else if (args[i].startsWith("--")) found[args[i].slice(2)] = args[++i];
    else found._.push(args[i]);
  }
  return found;
};

// --- manifest ---------------------------------------------------------------------------

function readManifest(dir) {
  const file = path.join(dir, "manifest.json");
  if (!fs.existsSync(file)) throw new Error(`no manifest.json in ${dir}`);
  const m = JSON.parse(fs.readFileSync(file, "utf8"));
  for (const key of ["uri", "type", "title", "actions"]) if (!(key in m)) fail(`manifest: "${key}" is required`);
  if (!/^[a-z]+:\/\/extensions\/[\w.-]+$/.test(m.uri || "")) fail('manifest: uri must look like "musescore://extensions/my-name"');
  else if (m.actions?.length && !m.uri.startsWith("musescore:")) fail('manifest: uri must start with musescore://extensions/, menu entries with another scheme do not run');
  if (!["macros", "form", "composite"].includes(m.type)) fail('manifest: type is "macros", "form" or "composite"');
  if (!m.version) fail("manifest: give a version, otherwise updates are not recognised");
  if ((m.apiversion ?? 2) !== 2) fail("manifest: apiversion must be 2");
  for (const [i, a] of (m.actions || []).entries()) {
    if (!a.path || !fs.existsSync(path.join(dir, a.path))) fail(`manifest: action ${i}: file ${a.path} is missing`);
    if (!a.title && !m.title) fail(`manifest: action ${i} has no title`);
    if (a.ui_context && !["ProjectOpened", "Any"].includes(a.ui_context)) fail(`manifest: action ${i}: ui_context is ProjectOpened or Any`);
  }
  for (const e of m.contributes?.["audacity.effects"] || []) {
    for (const key of ["id", "title", "group", "script"]) if (!e[key]) fail(`effect ${e.id || "?"}: "${key}" is required`);
    if (!["generate", "effect", "analyze", "tools"].includes(e.group)) fail(`effect ${e.id}: group is generate, effect, analyze or tools`);
    if (e.script && !fs.existsSync(path.join(dir, e.script))) fail(`effect ${e.id}: file ${e.script} is missing`);
  }
  if (!m.actions?.length && !m.contributes?.["audacity.effects"]?.length) fail("manifest: nothing to run, neither actions nor audacity.effects");
  return m;
}

// --- syntax the Qt 6 engine in Audacity 4.0 rejects (probed in the app) --------------------

const SYNTAX = [
  [/\basync\b|\bawait\b/, "async/await is not supported; use plain calls"],
  [/\{\s*\.\.\.|,\s*\.\.\.\w+\s*[},](?![^(]*\))/, "object spread is not supported; use Object.assign"],
  [/\?\?=|\|\|=|&&=/, "logical assignment is not supported"],
  [/\b\d+n\b/, "BigInt is not supported"],
  [/^\s*(import|export)\s/m, 'ES modules are not supported; use require() and exports'],
  [/^\s+(static\s+)?#?\w+\s*=\s*[^=>].*;?\s*$(?=[\s\S]*constructor\()/m, null],
  [/\.(flat|flatMap|at|replaceAll|trimEnd|trimStart|matchAll)\(/, "this method does not exist in the app's engine"],
  [/Object\.fromEntries/, "Object.fromEntries does not exist in the app's engine"],
  [/\bset(Timeout|Interval)\b/, "there are no timers"],
  [/\(\?<[=!\w]/, "named groups and lookbehind do not work in regular expressions"],
];

function checkSyntax(file, source) {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, (t) => t.replace(/[^\n]/g, " ")).replace(/(^|[^:"'])\/\/.*$/gm, "$1")
    .replace(/"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'/g, '""');
  for (const [pattern, advice] of SYNTAX) {
    const hit = advice && code.match(pattern);
    if (hit) fail(`${file}:${code.slice(0, hit.index).split("\n").length}: ${advice}`);
  }
}

// --- stand-in project ---------------------------------------------------------------------

function readAudio(file, rate) {
  const channels = Number(spawnSync("ffprobe", ["-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "csv=p=0", file], { encoding: "utf8" }).stdout) > 1 ? 2 : 1;
  const raw = spawnSync("ffmpeg", ["-v", "error", "-i", file, "-ac", String(channels), "-ar", String(rate), "-f", "f32le", "-"], { maxBuffer: 2 ** 31 - 1 }).stdout;
  if (!raw?.length) throw new Error(`cannot read audio from ${file}`);
  const all = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length - (raw.length % (4 * channels))));
  return Array.from({ length: channels }, (_, c) => Float32Array.from({ length: all.length / channels }, (_, i) => all[i * channels + c]));
}

function makeProject(opt) {
  const rate = 44100;
  const wave = (f, a) => Float32Array.from({ length: 3 * rate }, (_, i) => a * Math.sin((2 * Math.PI * f * i) / rate));
  const clip = (title, start, end) => ({ title, start, end });
  const p = {
    rate, history: [], changes: [],
    audio: [
      { name: "Voice", data: [wave(220, 0.5)], clips: [clip("take 1", 0, 1.5), clip("take 2", 1.5, 3)] },
      { name: "Music", data: [wave(440, 0.25), wave(330, 0.25)], clips: [clip("loop", 0, 3)] },
    ],
    labels: [{ name: "Labels", items: [{ start: 0.5, end: 0.5, text: "A" }, { start: 1, end: 2, text: "B" }] }],
  };
  if (opt.audio) {
    const data = readAudio(opt.audio, rate), name = path.basename(opt.audio, path.extname(opt.audio));
    p.audio = [{ name, data, clips: [clip(name, 0, data[0].length / rate)] }];
  }
  p.length = Math.max(...p.audio.map((t) => t.data[0].length / rate));
  const [start, end] = (opt.select || `0-${p.length}`).split("-").map(Number);
  p.selection = { start, end, audio: p.audio.map((_, i) => i), labels: [0] };
  return p;
}

const times = (a, b) => Number.isFinite(a) && Number.isFinite(b) && a >= 0 && b >= a;

class Buffer32 {
  constructor(samples) { this.samples = samples; this.byteLength = samples.length * 4; }
  copyToArrayBuffer() { return this.samples.slice().buffer; }
  copyFromArrayBuffer(buffer) {
    if (!(buffer instanceof ArrayBuffer) && Object.prototype.toString.call(buffer) !== "[object ArrayBuffer]") throw new Error("copyFromArrayBuffer needs an ArrayBuffer: pass array.buffer");
    if (buffer.byteLength !== this.byteLength) throw new Error(`buffer has ${buffer.byteLength} bytes, the chunk ${this.byteLength}`);
    this.samples.set(new Float32Array(buffer));
  }
}
const chunkOf = (parts, rate) => ({
  channelCount: parts.length, sampleCount: parts[0].length, sampleRate: rate, channels: parts.map((s) => new Buffer32(s)),
  released: false, release() { this.released = true; },
});

function beginEdit(p, name) {
  if (p.open) throw new Error("the previous edit was neither committed nor aborted");
  if (!name) throw new Error("An undo description is required");
  let active = true;
  const staged = [], replaced = new Set();
  let writers = 0, routed = 0;
  const live = () => { if (!active) throw new Error("The project edit is no longer active"); };
  const format = (o) => {
    if (![1, 2].includes(o?.channelCount) || !(o.sampleRate >= 1) || o.sampleRate % 1) throw new Error("channelCount (1 or 2) and a whole sampleRate are required");
  };
  const audio = p.audio.map((t, index) => ({
    index, name: t.name, channelCount: t.data.length, sampleRate: p.rate, start: 0, end: t.data[0].length / p.rate,
    clips: t.clips.map((c) => ({ ...c, updateTitle(text) { live(); staged.push(() => { c.title = text; p.changes.push(`clip "${text}" renamed on ${t.name}`); }); return true; } })),
    openReader(o) {
      live(); format(o);
      if (!times(o.start, o.end)) throw new Error("Invalid audio reader options");
      let at = o.start, last = null;
      const source = (c) => t.data[Math.min(c, t.data.length - 1)];
      return {
        channelCount: o.channelCount, sampleRate: o.sampleRate,
        read(n = CHUNK) {
          live();
          if (last && !last.released) throw new Error("Release the previous audio chunk before reading again");
          const count = Math.min(n, CHUNK, Math.round((o.end - at) * o.sampleRate));
          if (count <= 0) return null;
          const parts = Array.from({ length: o.channelCount }, (_, c) => Float32Array.from({ length: count }, (_, i) => source(c)[Math.round((at + i / o.sampleRate) * p.rate)] ?? 0));
          at += count / o.sampleRate;
          return (last = chunkOf(parts, o.sampleRate));
        },
      };
    },
  }));
  const labels = p.labels.map((t, index) => ({
    index, name: t.name,
    labels: t.items.map((l) => ({
      ...l,
      update(a, b, text) { live(); if (!times(a, b)) throw new Error("invalid label times"); staged.push(() => { p.changes.push(`label "${l.text}" -> ${a}-${b} "${text}"`); Object.assign(l, { start: a, end: b, text }); }); return true; },
      remove() { live(); staged.push(() => { t.items.splice(t.items.indexOf(l), 1); p.changes.push(`label "${l.text}" removed`); }); return true; },
    })),
    addLabel(a, b, text) { live(); if (!times(a, b)) throw new Error("invalid label times"); staged.push(() => { t.items.push({ start: a, end: b, text }); p.changes.push(`label ${a}-${b} "${text}" added to ${t.name}`); }); return true; },
  }));
  const level = (d) => d.map((c) => c.reduce((m, x) => Math.max(m, Math.abs(x)), 0).toFixed(3)).join("/");
  const s = p.selection;
  const edit = {
    audioTracks: audio, labelTracks: labels,
    selection: {
      start: s.start, end: s.end, duration: s.end - s.start, labelTracks: s.labels.map((i) => labels[i]),
      audioTracks: s.audio.map((i) => audio[i]),
    },
    setSelection(o) {
      live();
      if (!times(o?.start, o?.end) || !Array.isArray(o.tracks)) throw new Error("setSelection needs {start, end, tracks: [...]}");
      staged.push(() => p.changes.push(`selection ${o.start}-${o.end}, ${o.tracks.length} tracks`));
      return true;
    },
    createLabelTrack(title) {
      live();
      const items = [];
      staged.push(() => { p.labels.push({ name: title, items }); p.changes.push(`label track "${title}": ${items.length} labels${items.slice(0, 20).map((l) => `\n      ${l.start.toFixed(3)}-${l.end.toFixed(3)} ${l.text}`).join("")}`); });
      return { addLabel(a, b, text) { live(); if (!times(a, b)) throw new Error("invalid label times"); items.push({ start: a, end: b, text: String(text) }); return true; } };
    },
    createAudioWriter(o) {
      live(); format(o); writers++;
      const parts = Array.from({ length: o.channelCount }, () => []);
      let done = false;
      const data = () => parts.map((list) => { const all = new Float32Array(list.reduce((n, x) => n + x.length, 0)); let at = 0; for (const x of list) { all.set(x, at); at += x.length; } return all; });
      const route = () => { if (done) throw new Error("the writer was already used"); done = true; routed++; };
      return {
        channelCount: o.channelCount, sampleRate: o.sampleRate,
        createChunk(n) { live(); if (!(n >= 0 && n <= CHUNK)) throw new Error(`a chunk holds at most ${CHUNK} samples`); return chunkOf(Array.from({ length: o.channelCount }, () => new Float32Array(n)), o.sampleRate); },
        write(c) {
          live();
          if (done || !c?.channels || c.released || c.channelCount !== o.channelCount || c.sampleRate !== o.sampleRate) throw new Error("Invalid audio write (released chunk, or other channel count or rate)");
          c.channels.forEach((b, i) => { if (b.samples.some((x) => !Number.isFinite(x))) throw new Error("Audio contains non-finite samples"); parts[i].push(b.samples.slice()); });
          return true;
        },
        addTrack(title, start) { live(); if (!(start >= 0)) throw new Error("Invalid audio track"); route(); const d = data(); staged.push(() => p.changes.push(`audio track "${title}" at ${start} s: ${(d[0].length / o.sampleRate).toFixed(3)} s, ${d.length} ch, peak ${level(d)}`)); return true; },
        replace(track, a, b) {
          live();
          if (!audio.includes(track) || !times(a, b)) throw new Error("Invalid audio replacement");
          if (track.channelCount !== o.channelCount || replaced.has(track)) throw new Error("The audio track cannot be replaced (channel count differs, or replaced twice)");
          replaced.add(track); route();
          const d = data(), old = p.audio[track.index].data.map((c) => c.slice(Math.round(a * p.rate), Math.round(b * p.rate)));
          staged.push(() => p.changes.push(`${track.name} ${a}-${b} s replaced: ${(b - a).toFixed(3)} s -> ${(d[0].length / o.sampleRate).toFixed(3)} s, peak ${level(old)} -> ${level(d)}`));
          return true;
        },
      };
    },
    transformAudio() { throw new Error("transformAudio needs a native library; the checker cannot run it"); },
    commit() {
      live();
      if (writers !== routed) throw new Error("An audio writer was not routed: call addTrack or replace");
      staged.forEach((f) => f()); active = false; p.open = null; p.history.push(name);
    },
    abort() { live(); active = false; p.open = null; p.aborted = true; },
  };
  p.open = edit;
  return edit;
}

// --- running ------------------------------------------------------------------------------

function load(dir, entry, project, session) {
  const log = (kind) => (...text) => console.log(`    log ${kind}: ${text.join(" ")}`);
  const logger = { info: log("info"), warn: log("warn"), error: log("error"), debug: log("debug") };
  const api = {
    get selection() { const s = project.selection; return { ...s, duration: s.end - s.start }; },
    defaultSampleRate: project.rate, trackCount: () => project.audio.length + project.labels.length,
    clipCount: (i) => project.audio[i]?.clips.length ?? 0, clipsOnTrack: (i) => (project.audio[i]?.clips ?? []).map(({ start, end }) => ({ start, end })),
    totalTime: () => project.length,
    beginEdit(name, given) {
      if (session && given !== session) throw new Error("Project edits are not available in this callback: pass the session, beginEdit(name, session)");
      return beginEdit(project, name);
    },
  };
  const modules = {
    "Audacity.Project": api, "MuseApi.Log": logger, "Audacity.Preferences": { value: (_, fallback) => fallback },
    "MuseApi.Interactive": { info: log("dialog"), warning: log("dialog"), error: log("dialog"), question: () => "Yes", openUrl: log("url") }, "MuseApi.Theme": {},
  };
  const run = (file) => {
    const source = fs.readFileSync(file, "utf8");
    checkSyntax(path.relative(dir, file), source);
    const box = { exports: {}, console: logger, api: { log: logger, interactive: modules["MuseApi.Interactive"] } };
    box.module = { get exports() { return box.exports; }, set exports(v) { box.exports = v; } };
    box.require = (name) => {
      if (name in modules) return modules[name];
      if (/^(MuseInternal|api)\./.test(name)) throw new Error(`${name} is internal: Audacity refuses it`);
      const local = path.join(path.dirname(file), name.endsWith(".js") ? name : `${name}.js`);
      if (!fs.existsSync(local)) throw new Error(`no module ${name}`);
      return run(local).exports;
    };
    vm.createContext(box);
    vm.runInContext(source, box, { filename: path.basename(file) });
    return box;
  };
  return run(path.join(dir, entry));
}

function summary(project) {
  if (project.open) fail("the edit was left open: call commit() or abort()");
  console.log(project.history.length ? `    undo entry: ${project.history.join(", ")}` : "    no edit was committed");
  project.changes.forEach((c) => console.log(`    ${c}`));
}

function attempt(title, work) {
  console.log(title);
  const before = problems.length;
  try { work(); } catch (error) { fail(`${title}: ${error.message}${error.stack?.match(/\n\s+at .*?([\w.-]+\.js:\d+)/)?.[1] ? ` (${error.stack.match(/([\w.-]+\.js:\d+)/)[1]})` : ""}`); }
  if (problems.length === before) console.log("    ok");
}

function convert(parameter, text) {
  if (parameter.type === "bool") return text === "true" || text === "1";
  return parameter.type === "double" ? Number(text) : text;      // int64 arrives as text in the app too
}

function checkEffect(dir, effect, opt) {
  const project = makeProject(opt), session = {};
  const factory = load(dir, effect.script, project, session).exports[effect.factory || "createEffect"];
  if (typeof factory !== "function") throw new Error(`exports.${effect.factory || "createEffect"} is not a function`);
  const object = factory();
  const parameters = object.parameters ? object.parameters() : null;
  if (!Array.isArray(parameters) && Object.prototype.toString.call(parameters) !== "[object Array]") throw new Error("parameters() must return an array ([] when there are none)");
  const settings = {};
  for (const p of parameters) {
    const kinds = { bool: "boolean", int64: "number", double: "number", string: "string", enum: "string", file: "string", directory: "string" };
    if (!kinds[p.type]) fail(`parameter ${p.id}: type is one of ${Object.keys(kinds).join(", ")}`);
    if (!p.id || !p.name || typeof p.defaultValue !== kinds[p.type]) fail(`parameter ${p.id}: id, name and a ${kinds[p.type]} defaultValue are required`);
    if (p.type === "enum" && !p.choices?.some((c) => c.token === p.defaultValue && c.name)) fail(`parameter ${p.id}: choices need {token, name} and must contain the default`);
    settings[p.id] = p.id in opt.set ? convert(p, opt.set[p.id]) : p.type === "int64" ? String(p.defaultValue) : p.defaultValue;
  }
  for (const key of Object.keys(opt.set)) if (!(key in settings)) fail(`--set ${key}: the effect has no such parameter`);
  console.log(`    settings ${JSON.stringify(settings)}`);
  const refused = object.validate?.(settings);
  if (typeof refused === "string" && refused) { console.log(`    validate(): ${refused}`); return; }
  if (typeof object.process !== "function") throw new Error("process() is required");
  const task = { cancelled: false, report: () => true };
  if (object.process(settings, session, task) === false) fail("process() returned false, which Audacity shows as a failure");
  else if (!project.history.length) fail("process() succeeded without commit(): Audacity reports that as an error, so commit even when there is nothing to change");
  object.destroy?.();
  summary(project);
}

function check(dir, opt) {
  const manifest = readManifest(dir);
  if (problems.length === 0) {
    for (const [i, action] of manifest.actions.entries()) {
      const code = action.code ?? String(i);
      if (opt.effect || (opt.action && opt.action !== code)) continue;
      if ((action.type || manifest.type) === "form") { console.log(`action ${code}: QML form, not checked`); continue; }
      attempt(`action ${code} (${action.title || manifest.title})`, () => {
        const project = makeProject(opt), box = load(dir, action.path, project, null);
        if (typeof box[action.func || "main"] !== "function") throw new Error(`no function ${action.func || "main"}() in ${action.path}`);
        box[action.func || "main"]();
        summary(project);
      });
    }
    for (const effect of manifest.contributes?.["audacity.effects"] || []) {
      if (opt.action || (opt.effect && opt.effect !== effect.id)) continue;
      attempt(`effect ${effect.id} (${effect.title})`, () => checkEffect(dir, effect, opt));
    }
  }
  [...new Set(problems)].forEach((p) => console.log(`PROBLEM ${p}`));
  return problems.length ? 1 : 0;
}

// --- delivery -----------------------------------------------------------------------------

function pack(dir, output) {
  const target = path.resolve(output || `${path.basename(path.resolve(dir))}.mext`);
  fs.rmSync(target, { force: true });
  const done = spawnSync("zip", ["-q", "-r", "-X", target, ".", "-x", ".*", "*/.*"], { cwd: dir, encoding: "utf8" });
  if (done.status) throw new Error(`zip failed: ${done.stderr}`);
  console.log(`${target} (drag it onto the Audacity window to install)`);
}

function install(dir, manifest) {
  const root = path.join(process.env.AUDACITY_HOME || os.homedir(), "Library/Application Support/Audacity/Audacity4/extensions");
  const name = manifest.uri.split("/").pop();
  for (const other of fs.existsSync(root) ? fs.readdirSync(root) : []) {
    const file = path.join(root, other, "manifest.json");
    if (other !== name && fs.existsSync(file) && JSON.parse(fs.readFileSync(file, "utf8")).uri === manifest.uri) throw new Error(`already installed in ${path.join(root, other)}: remove that one first`);
  }
  const old = path.join(root, name, "manifest.json");
  const effects = (m) => JSON.stringify([m.uri, m.contributes?.["audacity.effects"]]);
  const stale = fs.existsSync(old) && effects(JSON.parse(fs.readFileSync(old, "utf8"))) !== effects(manifest);
  fs.cpSync(dir, path.join(root, name), { recursive: true });
  console.log(`installed in ${path.join(root, name)}. Quit and reopen Audacity to load it.`);
  if (stale) console.log("note: the effect entry in the manifest changed, and Audacity remembers the old one. Remove the folder, start and quit Audacity once, then install again.");
}

const [command, ...rest] = process.argv.slice(2);
const opt = options(rest);
try {
  const dir = opt._[0];
  if (!["check", "pack", "install"].includes(command) || !dir) {
    console.error("usage: ext.mjs check|pack|install DIR [--set id=value] [--select A-B] [--action CODE] [--effect ID] [--audio FILE] [-o file.mext]");
    process.exit(2);
  }
  if (command === "check") process.exit(check(dir, opt));
  const manifest = readManifest(dir);
  if (problems.length) throw new Error(problems.join("; "));
  if (command === "pack") pack(dir, opt.output); else install(dir, manifest);
} catch (error) {
  console.error(`error: ${error.message}`);
  process.exit(1);
}
