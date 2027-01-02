#!/usr/bin/env python3
"""Inspect, build, edit and render Audacity projects (.aup4, .aup3) without opening Audacity.

  aup.py info      song.aup4 [--json] [--autosave]
  aup.py build     spec.json -o song.aup4
  aup.py edit      in.aup4 -o out.aup4 [--track NAME key=value ...] [--cut RANGES] [--labels FILE] ...
  aup.py labels    in.aup4 -o labels.srt [--track NAME]
  aup.py silences  in.aup4 -o cuts.txt [--below -40] [--longer 0.8] [--keep 0.3]
  aup.py render    in.aup4 -o mix.wav [--stems | --by-label [TRACK]] [--range A-B]

Python 3.9+ standard library; build, silences and render need ffmpeg.
"""
import argparse
import json
import math
import os
import re
import shutil
import sys
import tempfile

import aup_lib as lib
from aup_lib import AupError, Clip, Node, Project, Writer
from labels_io import parse_time, read_labels, spread, write_labels

LOW = 1e-7
MAX_GAIN = 4.0             # clip gain tops out at +12 dB
FADE = ((0.0, 0.001), (0.01, 0.01), (0.03, 0.03), (0.07, 0.07), (0.15, 0.15), (0.3, 0.3), (0.5, 0.5), (0.75, 0.75), (1.0, 1.0))


def db(gain):
    return 20 * math.log10(gain) if gain > 0 else -math.inf


def gain_of(decibels):
    return 10 ** (float(decibels) / 20)


# --- reading --------------------------------------------------------------------------

def describe(project):
    root, tempo = project.root, project.tempo
    tracks, length, notes = [], 0.0, []
    for index, (left, right) in enumerate(project.wave_tracks(), 1):
        rate = left.get("rate", project.rate)
        clips = [Clip(n, rate, tempo) for n in left.children("waveclip")]
        clips.sort(key=lambda c: c.start)
        length = max([length] + [c.end for c in clips])
        fx = [e.get("id", "?") for e in lib.walk(left.child("effects") or Node(""), "effect")]
        entry = {
            "index": index, "name": left.get("name", ""), "channels": 2 if right else 1, "rate": int(rate),
            "format": lib.FORMAT_NAMES.get(left.get("sampleformat"), "?"),
            "gain_db": round(db(left.get("gain", 1.0)), 2), "pan": round(left.get("pan", 0.0), 3),
            "mute": bool(left.get("mute", 0)), "solo": bool(left.get("solo", 0)), "effects": fx,
            "clips": [{"name": c.name, "start": round(c.start, 6), "end": round(c.end, 6),
                       "hidden_before": round(c.trim_left, 6), "hidden_after": round(c.trim_right, 6),
                       "envelope_points": len(c.points), "speed_or_pitch_changed": c.altered} for c in clips]}
        if fx:
            notes.append("track %d has realtime effects; only Audacity renders them" % index)
        if any(c.altered for c in clips):
            notes.append("track %d has clips with changed speed or pitch; only Audacity renders them" % index)
        tracks.append(entry)
    labels = [{"name": t.get("name", ""), "labels": [
        {"start": n.get("t"), "end": n.get("t1", n.get("t")), "text": n.get("title", "")}
        for n in t.children("label")]} for t in project.label_tracks()]
    for track in labels:
        length = max([length] + [x["end"] for x in track["labels"]])
    master = [e.get("id", "?") for node in root.children("effects") for e in lib.walk(node, "effect")]
    if master:
        notes.append("the project has master effects; only Audacity renders them")
    if project.has_autosave and not project.from_autosave:
        notes.append("unsaved changes exist (crash, or the project is open): add --autosave to read them")
    if project.open_elsewhere:
        notes.append("the project looks open in Audacity")
    return {
        "file": project.path, "audacity": root.get("audacityversion", ""),
        "schema": ".".join(str(project.version >> s & 255) for s in (24, 16, 8, 0)),
        "rate": int(project.rate), "tempo": project.tempo,
        "time_signature": [root.get("time_signature_upper", 4), root.get("time_signature_lower", 4)],
        "length": round(length, 6), "tracks": tracks, "label_tracks": labels, "master_effects": master,
        "tags": {t.get("name"): t.get("value") for tags in root.children("tags") for t in tags.children("tag")},
        "notes": notes}


def print_info(info):
    print("%s: %.3f s, %d Hz, %s BPM, saved by Audacity %s" % (
        info["file"], info["length"], info["rate"], info["tempo"] or "?", info["audacity"] or "?"))
    if info["tags"]:
        print("tags: " + ", ".join("%s=%s" % pair for pair in info["tags"].items()))
    for t in info["tracks"]:
        flags = "".join(" " + k.upper() for k in ("mute", "solo") if t[k])
        print("#%d %r %s %s %d Hz gain %+.1f dB pan %+.2f%s%s" % (
            t["index"], t["name"], "stereo" if t["channels"] == 2 else "mono", t["format"], t["rate"], t["gain_db"],
            t["pan"], flags, " effects: " + ", ".join(t["effects"]) if t["effects"] else ""))
        for c in t["clips"]:
            extra = []
            if c["hidden_before"] > 1e-6 or c["hidden_after"] > 1e-6:
                extra.append("trimmed %.3f/%.3f s" % (c["hidden_before"], c["hidden_after"]))
            if c["envelope_points"]:
                extra.append("%d envelope points" % c["envelope_points"])
            if c["speed_or_pitch_changed"]:
                extra.append("speed/pitch changed")
            print("    %10.3f - %10.3f  %r%s" % (c["start"], c["end"], c["name"], "  (%s)" % ", ".join(extra) if extra else ""))
    for t in info["label_tracks"]:
        print("labels %r: %d" % (t["name"], len(t["labels"])))
        for x in t["labels"]:
            print("    %10.3f - %10.3f  %s" % (x["start"], x["end"], x["text"]))
    for note in info["notes"]:
        print("note: " + note)


def find_track(nodes, wanted, what):
    """By exact name, or #N for the position."""
    match = re.match(r"#(\d+)$", wanted)
    if match and 1 <= int(match.group(1)) <= len(nodes):
        return nodes[int(match.group(1)) - 1]
    first = [n[0] if isinstance(n, tuple) else n for n in nodes]
    hits = [n for n, head in zip(nodes, first) if head.get("name", "") == wanted]
    if len(hits) == 1:
        return hits[0]
    names = ", ".join("#%d %r" % (i, n.get("name", "")) for i, n in enumerate(first, 1)) or "none"
    raise AupError("%s %s %r; available: %s" % ("several" if hits else "no", what, wanted, names))


# --- building -------------------------------------------------------------------------

class Builder:
    """Turns spec tracks into nodes, storing audio through a Writer."""

    def __init__(self, writer, base, rate, kind):
        self.writer, self.base, self.rate, self.kind, self.cache = writer, base, rate, kind, {}

    def source(self, name):
        path = os.path.expanduser(name)
        return path if os.path.isabs(path) else os.path.join(self.base, path)

    def audio(self, path, channels):
        """Import once; clips of the same source share the blocks."""
        key = (os.path.abspath(path), channels)
        if key not in self.cache:
            frames = lib.MAX_BLOCK_BYTES // (self.kind >> 16)
            blocks, total = [], 0
            for parts in lib.decode_audio(path, self.rate, channels, frames):
                blocks.append((total, len(parts[0]), [self.writer.add_block(p, self.kind) for p in parts]))
                total += len(parts[0])
            if not total:
                raise AupError("%s decodes to no audio" % path)
            self.cache[key] = (blocks, total)
        return self.cache[key]

    def envelope(self, clip, length, shift):
        """Combine gain_db, envelope and fades; times are relative to the visible clip start."""
        given = sorted((float(t), gain_of(v)) for t, v in clip.get("envelope", []))
        duck = [(t, gain_of(v)) for t, v in clip.get("_duck", [])]
        base = gain_of(clip.get("gain_db", 0))
        fade_in, fade_out = float(clip.get("fade_in", 0)), float(clip.get("fade_out", 0))
        if fade_in + fade_out > length + 1e-6:
            raise AupError("fades are longer than the clip (%.3f s)" % length)
        if not given and not duck and not fade_in and not fade_out and base == 1.0:
            return []
        times = {t for t, _ in given + duck if 0 <= t <= length}
        if fade_in:
            times.update(f * fade_in for f, _ in FADE)
        if fade_out:
            times.update(length - f * fade_out for f, _ in FADE)
        points = []
        for t in sorted(times or {0.0}):
            value = base * (lib.envelope_values(given, t, 0, 1)[0] if given else 1.0) * (
                lib.envelope_values(duck, t, 0, 1)[0] if duck else 1.0)
            if fade_in and t < fade_in:
                value *= max(t / fade_in, FADE[0][1])
            if fade_out and t > length - fade_out:
                value *= max((length - t) / fade_out, FADE[0][1])
            if value > MAX_GAIN * 1.0001:
                raise AupError("clip gain is limited to +12 dB; raise the track gain instead")
            points.append((t + shift, max(value, LOW)))
        return points

    def track(self, spec):
        clips = spec.get("clips") or [dict(spec, name=None, gain_db=0)]
        if not all(c.get("file") for c in clips):
            raise AupError("track %r: every clip needs a file" % spec.get("name", ""))
        paths = [self.source(c["file"]) for c in clips]
        channels = int(spec.get("channels") or min(2, max(lib.probe(p)[0] for p in paths)))
        name = spec.get("name") or os.path.splitext(os.path.basename(paths[0]))[0]
        nodes = []
        for side in range(channels):
            node = Node("wavetrack")
            node.set("name", lib.STR, name).set("isSelected", lib.BOOL, 0).set("isFocused", lib.BOOL, 0)
            if spec.get("color"):
                node.set("colorindex", lib.INT, int(spec["color"]))
            node.set("channel", lib.INT, side if channels == 2 else 2)
            node.set("linked", lib.INT, 3 if channels == 2 and side == 0 else 0)
            node.set("mute", lib.BOOL, int(bool(spec.get("mute")))).set("solo", lib.BOOL, int(bool(spec.get("solo"))))
            node.set("rate", lib.DBL, float(self.rate))
            node.set("gain", lib.DBL, gain_of(spec.get("gain_db", 0))).set("pan", lib.DBL, pan(spec.get("pan", 0)))
            node.set("sampleformat", lib.LONG, self.kind)
            nodes.append(node)
        spans, cursor = [], 0.0
        for clip, path in zip(clips, paths):
            blocks, total = self.audio(path, channels)
            whole = total / self.rate
            head = self.snap(parse_time(clip.get("in", 0)))
            tail = self.snap(min(parse_time(clip["out"]), whole)) if clip.get("out") is not None else whole
            if not 0 <= head < tail:
                raise AupError("%s: in/out select nothing (the file has %.3f s)" % (path, whole))
            start = self.snap(parse_time(clip["start"])) if clip.get("start") is not None else cursor
            cursor = start + tail - head
            spans.append((start, cursor, path))
            label = clip.get("name") or os.path.splitext(os.path.basename(path))[0]
            points = self.envelope(clip, tail - head, head)
            for side, node in enumerate(nodes):
                node.items.append(clip_node(label, start - head, head, whole - tail, self.kind, total, [
                    (first, count, ids[side]) for first, count, ids in blocks], points))
        spans.sort()
        for (_, end, path), (start, _, other) in zip(spans, spans[1:]):
            if start < end - 0.5 / self.rate:
                raise AupError("track %r: %s overlaps %s at %.3f s; use a second track for crossfades" % (
                    name, os.path.basename(other), os.path.basename(path), start))
        return nodes

    def snap(self, seconds):
        return round(seconds * self.rate) / self.rate

    def label_track(self, spec):
        items = read_labels(self.source(spec["file"])) if spec.get("file") else sorted(
            (parse_time(i[0]), parse_time(i[1]), str(i[2])) if len(i) > 2 else
            (parse_time(i[0]), parse_time(i[0]), str(i[1])) for i in spec.get("items", []))
        return label_node(spec.get("name", "Labels"), items)


def pan(value):
    value = float(value)
    if not -1 <= value <= 1:
        raise AupError("pan goes from -1 (left) to 1 (right)")
    return value


def clip_node(name, offset, trim_left, trim_right, kind, total, blocks, points):
    sequence = Node("sequence")
    sequence.set("maxsamples", lib.SIZE, lib.MAX_BLOCK_BYTES // (kind >> 16)).set("sampleformat", lib.SIZE, kind)
    sequence.set("effectivesampleformat", lib.SIZE, kind).set("numsamples", lib.LONGLONG, total)
    for first, count, block_id in blocks:
        sequence.items.append(Node("waveblock").set("start", lib.LONGLONG, first).set("length", lib.LONGLONG, count)
                              .set("blockid", lib.LONGLONG, block_id))
    envelope = Node("envelope").set("numpoints", lib.SIZE, len(points))
    for t, value in points:
        envelope.items.append(Node("controlpoint").set("t", lib.DBL, t, 12).set("val", lib.DBL, value, 12))
    node = Node("waveclip", items=[sequence, envelope])
    node.set("offset", lib.DBL, offset, 8).set("trimLeft", lib.DBL, trim_left, 8)
    node.set("trimRight", lib.DBL, trim_right, 8).set("centShift", lib.INT, 0)
    node.set("pitchAndSpeedPreset", lib.LONG, 0).set("clipStretchRatio", lib.DBL, 1.0, 8)
    return node.set("clipStretchToMatchTempo", lib.BOOL, 0).set("name", lib.STR, name).set("groupId", lib.LONG, -1)


def label_node(name, items):
    node = Node("labeltrack").set("name", lib.STR, name).set("isSelected", lib.BOOL, 0)
    node.set("isFocused", lib.BOOL, 0).set("numlabels", lib.INT, len(items))
    for start, end, text in items:
        node.items.append(Node("label").set("t", lib.DBL, start, 10).set("t1", lib.DBL, end, 10)
                          .set("title", lib.STR, text).set("isSelected", lib.BOOL, 0))
    return node


def set_tags(root, tags):
    node = root.child("tags")
    if node is None:
        node = Node("tags")
        root.items.insert(0, node)
    for key, value in tags.items():
        for tag in node.children("tag"):
            if tag.get("name", "").upper() == key.upper():
                tag.set("value", lib.STR, str(value))
                break
        else:
            node.items.append(Node("tag").set("name", lib.STR, key).set("value", lib.STR, str(value)))


def sample_kind(name):
    kinds = {"float": lib.FLOAT, "int16": lib.INT16}
    if name not in kinds:
        raise AupError("sample_format is float or int16")
    return kinds[name]


def cmd_build(args):
    with open(args.spec, encoding="utf-8") as handle:
        spec = json.load(handle)
    rate = int(spec.get("rate", 44100))
    root = Node("project")
    root.set("xmlns", lib.STR, "http://audacity.sourceforge.net/xml/").set("version", lib.STR, "2.0.0")
    root.set("audacityversion", lib.STR, "4.0.2").set("rate", lib.DBL, float(rate))
    upper, lower = spec.get("time_signature", [4, 4])
    root.set("time_signature_tempo", lib.DBL, float(spec.get("tempo", 120)))
    root.set("time_signature_upper", lib.INT, int(upper)).set("time_signature_lower", lib.INT, int(lower))
    if spec.get("tags"):
        set_tags(root, spec["tags"])
    if not spec.get("tracks") and not spec.get("labels"):
        raise AupError("the spec has no tracks")
    writer = Writer(args.output, force=args.force)
    try:
        add_content(root, spec, Builder(writer, os.path.dirname(os.path.abspath(args.spec)), rate,
                                        sample_kind(spec.get("sample_format", "float"))))
        writer.commit(lib.xml_header(), root)
    except BaseException:
        writer.abort()
        raise
    print_info(describe(Project(args.output)))


def sections(track, builder):
    """(path, in, out, start) of every clip, for measuring the sources."""
    result, cursor = [], 0.0
    for clip in track.get("clips") or [track]:
        path = builder.source(clip["file"])
        whole = float(lib.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout)
        head = parse_time(clip.get("in", 0))
        tail = min(parse_time(clip["out"]), whole) if clip.get("out") is not None else whole
        start = parse_time(clip["start"]) if clip.get("start") is not None else cursor
        cursor = start + tail - head
        result.append((path, head, tail, start))
    return result


def measure(path, head, tail, audio_filter):
    return lib.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", "%.6f" % head, "-t", "%.6f" % (tail - head), "-i", path,
                    "-map", "0:a:0", "-af", audio_filter, "-f", "null", "-"]).stderr.decode("utf-8", "replace")


def level_track(track, builder):
    """Turn "lufs" into the track gain that brings its clips to that loudness."""
    if "gain_db" in track:
        raise AupError("track %r: give lufs or gain_db, not both" % track.get("name", ""))
    power = weight = 0.0
    for path, head, tail, _ in sections(track, builder):
        found = re.findall(r"I:\s+(\S+) LUFS", measure(path, head, tail, "ebur128"))
        if found and float(found[-1]) > -70:
            power, weight = power + (tail - head) * 10 ** (float(found[-1]) / 10), weight + tail - head
    if not weight:
        raise AupError("track %r is too quiet to measure" % track.get("name", ""))
    gain = float(track["lufs"]) - 10 * math.log10(power / weight)
    if gain > 12:
        raise AupError("track %r needs %+.1f dB, Audacity's volume ends at +12: amplify the file first" % (track.get("name", ""), gain))
    print("%s: %+.1f dB to reach %g LUFS" % (track.get("name", ""), gain, float(track["lufs"])))
    return dict(track, gain_db=gain)


def duck_track(track, tracks, builder):
    """Turn "duck" into envelope points: down before the other tracks speak, up again in long pauses."""
    rule = track["duck"]
    ramp, pause, depth = float(rule.get("ramp", 0.5)), float(rule.get("pause", 1.5)), float(rule.get("db", -15))
    rest = float(rule.get("pause_db", 0))
    if depth >= 0 or not depth <= rest <= 0 or ramp <= 0 or pause < 2 * ramp:
        raise AupError("duck: db must be below 0, pause_db between db and 0, ramp above 0, and pause at least two ramps long")
    talk = []
    for name in rule["under"]:
        others = [t for t in tracks if t.get("name") == name]
        if not others:
            raise AupError("duck: no track %r in this spec" % name)
        for path, head, tail, start in sections(others[0], builder):
            text = measure(path, head, tail, "silencedetect=noise=%gdB:d=%g" % (float(rule.get("below", -40)), min(pause, 0.5)))
            quiet = [float(x) for x in re.findall(r"silence_(?:start|end): (\S+)", text)]
            edges = [0.0] + quiet + [tail - head]                 # talk start, silence start, silence end, ..., end
            talk += [(start + max(0.0, a), start + b) for a, b in zip(edges[::2], edges[1::2]) if b - a > 0.05]
    merged = []
    for a, b in sorted(talk):
        if merged and a - merged[-1][1] < pause:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    if not merged:
        raise AupError("duck: nothing louder than %g dB in %s" % (float(rule.get("below", -40)), ", ".join(rule["under"])))
    print("%s: ducked by %g dB at %s" % (track.get("name", ""), depth, ", ".join("%.1f-%.1f" % (a, b) for a, b in merged)))
    points = [p for a, b in merged for p in ((a - ramp, rest), (a, depth), (b, depth), (b + ramp, rest))]
    points[0] = (points[0][0], 0.0)                 # full level before the first word, pause_db ever after
    clips = [dict(c) for c in track.get("clips") or [dict(track, name=None, gain_db=0)]]
    for clip, (_, head, tail, start) in zip(clips, sections(track, builder)):
        clip["_duck"] = [(t - start, v) for t, v in points]
        edge = [(t, db(lib.envelope_values([(x, gain_of(y)) for x, y in clip["_duck"]], t, 0, 1)[0])) for t in (0.0, tail - head)]
        clip["_duck"] = sorted(clip["_duck"] + edge)
    return dict(track, clips=clips)


def add_content(root, spec, builder):
    tracks = [level_track(t, builder) if "lufs" in t else t for t in spec.get("tracks", [])]
    spec = dict(spec, tracks=[duck_track(t, tracks, builder) if "duck" in t else t for t in tracks])
    for track in spec.get("tracks", []):
        root.items.extend(builder.track(track))
    for track in spec.get("labels", []):
        root.items.append(builder.label_track(track))


# --- editing --------------------------------------------------------------------------

def parse_ranges(values):
    """'12.5-14' and '1:02-1:05.5' items, or label files whose labels are the ranges."""
    ranges = []
    for value in values:
        if os.path.isfile(value):
            ranges.extend((a, b) for a, b, _ in read_labels(value))
            continue
        for item in value.split(","):
            ends = item.split("-")
            if len(ends) != 2:
                raise AupError("not a range or a label file: %r" % item)
            ranges.append((parse_time(ends[0]), parse_time(ends[1])))
    merged = []
    for start, end in sorted(r for r in ranges if r[1] > r[0]):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    if not merged:
        raise AupError("the ranges are empty: each needs an end after its start")
    return merged


def cut(project, ranges):
    """Ripple-delete on every track. Clips are split and trimmed, so the audio stays recoverable."""
    rate = project.rate
    ranges = [(round(a * rate) / rate, round(b * rate) / rate) for a, b in ranges]

    def moved(t):
        return t - sum(min(t, b) - a for a, b in ranges if a < t)

    for left, right in project.wave_tracks():
        for node in (left, right) if right else (left,):
            items = []
            for item in node.items:
                if not isinstance(item, Node) or item.tag != "waveclip":
                    items.append(item)
                    continue
                clip = Clip(item, node.get("rate", rate), project.tempo)
                edge, pieces = clip.start, []
                for a, b in ranges:
                    if b <= edge or a >= clip.end:
                        continue
                    if a > edge:
                        pieces.append((edge, a))
                    edge = b
                if edge < clip.end:
                    pieces.append((edge, clip.end))
                for a, b in pieces:
                    if (b - a) * clip.rate < 2:
                        continue
                    piece = item.copy()
                    trim = clip.trim_left + a - clip.start
                    piece.set("trimLeft", lib.DBL, trim, 8).set("trimRight", lib.DBL, clip.trim_right + clip.end - b, 8)
                    items.append(piece.set("offset", lib.DBL, moved(a) - trim, 8))
            node.items = items
    dropped = []
    for track in project.label_tracks():
        kept = []
        for label in track.children("label"):
            start, end = label.get("t"), label.get("t1", label.get("t"))
            if end > start and any(a <= start and end <= b for a, b in ranges):     # a point moves to the cut
                dropped.append(label.get("title", ""))
                continue
            kept.append(label.set("t", lib.DBL, moved(start), 10).set("t1", lib.DBL, moved(end), 10))
        track.items = [i for i in track.items if not (isinstance(i, Node) and i.tag == "label")] + kept
        track.set("numlabels", lib.INT, len(kept))
    return ranges, dropped


def change_track(pair, settings):
    for setting in settings:
        key, _, value = setting.partition("=")
        for node in [n for n in pair if n]:
            if key == "name":
                node.set("name", lib.STR, value)
            elif key == "gain_db":
                node.set("gain", lib.DBL, gain_of(value))
            elif key == "pan":
                node.set("pan", lib.DBL, pan(value))
            elif key in ("mute", "solo"):
                node.set(key, lib.BOOL, int(value.lower() in ("1", "true", "yes", "on")))
            else:
                raise AupError("unknown setting %r: use name, gain_db, pan, mute, solo" % key)


def cmd_edit(args):
    project = Project(args.input, autosave=args.autosave)
    if project.open_elsewhere:
        raise AupError("the project looks open in Audacity: save and close it there first")
    root, before = project.root, describe(project)["length"]
    writer = Writer(args.output, source=args.input, force=args.force)
    try:
        prune = False
        for name, *settings in args.track or []:
            change_track(find_track(project.wave_tracks(), name, "audio track"), settings)
        for name in args.delete_track or []:
            pool = project.wave_tracks() + [(t, None) for t in project.label_tracks()]
            gone = [n for n in find_track(pool, name, "track") if n]
            root.items = [i for i in root.items if not any(i is n for n in gone)]
            prune = True
        if args.cut:
            ranges, dropped = cut(project, parse_ranges(args.cut))
            print("cut %d ranges" % len(ranges) + (", removed labels inside them: %s" % ", ".join(
                repr(d) for d in dropped) if dropped else ""))
        if args.labels:
            name = args.label_track or "Labels"
            fresh = label_node(name, read_labels(args.labels))
            old = [t for t in project.label_tracks() if t.get("name") == name]
            if old:
                root.items[[i is old[0] for i in root.items].index(True)] = fresh
            else:
                root.items.append(fresh)
        if args.add:
            with open(args.add, encoding="utf-8") as handle:
                spec = json.load(handle)
            add_content(root, spec, Builder(writer, os.path.dirname(os.path.abspath(args.add)), int(project.rate),
                                            sample_kind(spec.get("sample_format", "float"))))
        if args.tag:
            set_tags(root, dict(t.split("=", 1) for t in args.tag))
        if args.tempo:
            if any(Clip(n, 1, project.tempo).node.get("clipStretchToMatchTempo") for n in lib.walk(root, "waveclip")):
                print("note: some clips follow the tempo, so their length changes")
            root.set("time_signature_tempo", lib.DBL, float(args.tempo))
        if prune:
            writer.db.execute("DROP TABLE IF EXISTS project_history")
            writer.db.execute("CREATE TABLE project_history (generation INTEGER PRIMARY KEY AUTOINCREMENT,"
                              " saved_at INTEGER, dict BLOB, doc BLOB)")
        writer.commit(project.header, root, project.charsize, prune)
    except BaseException:
        writer.abort()
        raise
    info = describe(Project(args.output))
    print("length %.3f s -> %.3f s" % (before, info["length"]))
    print_info(info)


# --- labels ---------------------------------------------------------------------------

def labels_of(project, name):
    tracks = project.label_tracks()
    if not tracks:
        raise AupError("the project has no label track")
    chosen = [find_track(tracks, name, "label track")] if name else tracks
    return sorted((n.get("t"), n.get("t1", n.get("t")), n.get("title", "")) for t in chosen for n in t.children("label"))


def cmd_labels(args):
    project = Project(args.input, autosave=args.autosave)
    labels = labels_of(project, args.track)
    write_labels(args.output, labels, describe(project)["length"])
    print("%s: %d labels" % (args.output, len(labels)))
    if args.output.endswith(".chapters"):
        starts = [a for a, _, _ in sorted(labels)] + [describe(project)["length"]]
        if len(labels) < 3 or starts[0] >= 1 or min(b - a for a, b in zip(starts, starts[1:])) < 10:
            print("note: YouTube shows chapters only with a first one at 00:00, three or more, and each at least 10 s long")


# --- rendering ------------------------------------------------------------------------

def track_files(project, pair, folder, tag, window):
    """One raw float file per channel, `window` seconds of the track."""
    rate = pair[0].get("rate", project.rate)
    first, last = round(window[0] * rate), round(window[1] * rate)
    files = []
    for side, node in enumerate(n for n in pair if n):
        path = os.path.join(folder, "%s-%d.f32" % (tag, side))
        with open(path, "wb") as out:
            for item in node.children("waveclip"):
                clip = Clip(item, rate, project.tempo)
                if clip.altered:
                    raise AupError("track %r: clip %r has changed speed or pitch. Export from Audacity, or mute the"
                                   " track" % (node.get("name", ""), clip.name))
                begin, end = max(round(clip.start * rate), first), min(round(clip.end * rate), last)
                if end <= begin:
                    continue
                source = begin - round(clip.offset * rate)
                out.seek((begin - first) * 4)
                for part in project.samples(clip.sequence, source, end - begin):
                    if clip.points:
                        curve = lib.envelope_values(clip.points, source / rate, 1 / rate, len(part))
                        part = lib.array("f", [a * b for a, b in zip(part, curve)])
                    out.write(part.tobytes())
                    source += len(part)
            out.truncate(max(last - first, 1) * 4)
        files.append(path)
    return files, int(rate)


def mix(project, pairs, output, window, folder, options):
    """Mix like Audacity does: track gain, linear balance, plain sum."""
    inputs, chains, sides, count = [], [], ([], []), 0
    for number, pair in enumerate(pairs):
        files, rate = track_files(project, pair, folder, "t%d" % number, window)
        level, balance = pair[0].get("gain", 1.0), pair[0].get("pan", 0.0)
        gains = (level * min(1.0, 1.0 - balance), level * min(1.0, 1.0 + balance))
        for path in files:
            inputs += ["-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", path]
        for side in (0, 1):
            source = count + (side if len(files) == 2 else 0)
            pad = "s%d_%d" % (number, side)
            chains.append("[%d:a]aresample=%d,volume=%.9f:precision=float[%s]" % (source, int(project.rate), gains[side], pad))
            sides[side].append("[%s]" % pad)
        count += len(files)
    for side, name in ((0, "L"), (1, "R")):
        chains.append("%samix=inputs=%d:normalize=0:duration=longest[%s]" % ("".join(sides[side]), len(pairs), name))
    mono = options.mono or not getattr(options, "stereo", False) and all(not p[1] and abs(p[0].get("pan", 0.0)) < 1e-9 for p in pairs)
    chains.append("[L][R]amix=inputs=2:normalize=0:weights=0.5 0.5[out]" if mono else
                  "[L][R]join=inputs=2:channel_layout=stereo[out]")
    encode(inputs + ["-filter_complex", ";".join(chains), "-map", "[out]"], output, options, {
        t.get("name", ""): t.get("value", "") for n in project.root.children("tags") for t in n.children("tag")})


def encode(source, output, options, tags):
    kind = os.path.splitext(output)[1].lower()
    bits = {"16": "pcm_s16le", "24": "pcm_s24le", "32f": "pcm_f32le"}
    codecs = {".wav": ["-c:a", bits[options.bits]], ".flac": ["-c:a", "flac"],
              ".mp3": ["-c:a", "libmp3lame", "-b:a", options.bitrate], ".m4a": ["-c:a", "aac", "-b:a", options.bitrate],
              ".ogg": ["-c:a", "libvorbis", "-b:a", options.bitrate], ".opus": ["-c:a", "libopus", "-b:a", options.bitrate]}
    if kind not in codecs:
        raise AupError("unknown output type %r: use %s" % (kind, " ".join(codecs)))
    extra = [a for k, v in tags.items() if k for a in ("-metadata", "%s=%s" % (
        {"TRACKNUMBER": "track", "YEAR": "date", "COMMENTS": "comment"}.get(k.upper(), k.lower()), v))]
    lib.run(["ffmpeg", "-v", "error", "-nostdin", "-y"] + source + codecs[kind] + extra + [output])


def sample_peak(path):
    text = measure(path, 0, 1e6, "astats=measure_perchannel=none")
    found = re.search(r"Peak level dB: (\S+)", text)
    return float(found.group(1)) if found else -math.inf


def normalized(path, options):
    """Filter that brings this temporary mix to --peak."""
    peak = sample_peak(path)
    if peak < -90:
        return "anull"
    print("gain %+.2f dB for a %g dB peak" % (options.peak - peak, options.peak))
    return "volume=%.6fdB:precision=float" % (options.peak - peak)


def report(path, floating=False):
    """Measure the written file; returns True when it is clean. Float files survive peaks over 0 dB."""
    text = lib.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"]
                   ).stderr.decode("utf-8", "replace")
    tail = text[text.rfind("Summary:"):]
    loud, peak = re.search(r"I:\s+(\S+) LUFS", tail), re.search(r"Peak:\s+(\S+) dBFS", tail)
    seconds = lib.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout
    peak_db = float(peak.group(1)) if peak else -math.inf
    state = "SILENT" if peak_db < -90 else "CLIPS" if peak_db > 0 and not floating else "ok"
    print("%-6s %s  %.3f s  %s LUFS  peak %s dBTP" % (
        state, path, float(seconds), loud.group(1) if loud else "?", peak.group(1) if peak else "-inf"))
    return state == "ok"


def audible(project):
    pairs = [p for p in project.wave_tracks() if p[0].children("waveclip")]
    solo = [p for p in pairs if p[0].get("solo", 0)]
    return solo or [p for p in pairs if not p[0].get("mute", 0)]


def file_name(text, number):
    clean = re.sub(r"[^\w\-. ]+", "_", text, flags=re.UNICODE).strip(" .")[:80]
    return "%02d %s" % (number, clean) if clean else "%02d" % number


def cmd_render(args):
    project = Project(args.input, autosave=args.autosave)
    info = describe(project)
    effects = [n for n in info["notes"] if "effects" in n]
    for note in info["notes"]:
        if note not in effects:
            print("note: " + note)
    if effects and not args.without_effects:
        raise AupError("; ".join(effects) + ". Export from Audacity, or pass --without-effects for a dry render")
    pairs = audible(project)
    if args.track:
        pairs = [find_track(project.wave_tracks(), name, "audio track") for name in args.track]
    if not pairs:
        raise AupError("no audible tracks")
    audio_end = max(c["end"] for t in info["tracks"] for c in t["clips"])
    window = tuple(parse_ranges([args.range])[0]) if args.range else (0.0, audio_end)
    many = args.stems or args.by_label is not None
    if many:
        os.makedirs(args.output, exist_ok=True)
    jobs, clean = [], True
    floating = args.bits == "32f" and (args.format if many else args.output.rsplit(".", 1)[-1]).lower() == "wav"
    with tempfile.TemporaryDirectory(prefix="aup-", dir=args.temp) as folder:
        need = sum((2 if p[1] else 1) * 4 * p[0].get("rate", project.rate) * (window[1] - window[0]) for p in pairs)
        if shutil.disk_usage(folder).free < need * 1.5:
            raise AupError("rendering needs about %.1f GB of temporary space; use --temp DIR" % (need * 1.5 / 1e9))
        if args.stems:
            for number, pair in enumerate(pairs, 1):
                jobs.append(([pair], os.path.join(args.output, file_name(pair[0].get("name", ""), number) + "." + args.format)))
        elif many:
            labels = spread(labels_of(project, args.by_label or None), audio_end)
            whole = os.path.join(folder, "mix.wav")
            mix(project, pairs, whole, (0.0, audio_end), folder,
                argparse.Namespace(mono=args.mono, stereo=args.stereo, bits="32f", bitrate=args.bitrate))
            tags, used = info["tags"], set()
            level = normalized(whole, args) if args.peak is not None else "anull"
            for number, (start, end, text) in enumerate(labels, 1):
                if start >= audio_end:
                    print("note: label %r starts after the audio, skipped" % text)
                    continue
                name = file_name(text, number)
                if args.no_numbers and name[3:] and name[3:].lower() not in used:
                    name = name[3:]
                used.add(name.lower())
                path = os.path.join(args.output, name + "." + args.format)
                guard(path, args)
                encode(["-i", whole, "-af", level + ",atrim=%.9f:%.9f,asetpts=PTS-STARTPTS" % (start, end)], path, args,
                       dict(tags, TITLE=text, TRACKNUMBER=str(number)))
                clean &= report(path, floating)
        else:
            jobs.append((pairs, args.output))
        for chosen, path in jobs:
            guard(path, args)
            if args.peak is None:
                mix(project, chosen, path, window, folder, args)
            else:
                whole = os.path.join(folder, "mix.wav")
                mix(project, chosen, whole, window, folder, argparse.Namespace(mono=args.mono, stereo=args.stereo, bits="32f", bitrate=args.bitrate))
                encode(["-i", whole, "-af", normalized(whole, args)], path, args, info["tags"])
            clean &= report(path, floating)
    return 0 if clean else 1


def guard(path, args):
    if os.path.exists(path) and not args.force:
        raise AupError("%s exists; choose another name or pass --force" % path)


def cmd_silences(args):
    with tempfile.TemporaryDirectory(prefix="aup-", dir=args.temp) as folder:
        source = args.input
        if os.path.splitext(source)[1].lower() in (".aup3", ".aup4"):
            project = Project(source, autosave=args.autosave)
            source = os.path.join(folder, "mix.wav")
            length = describe(project)["length"]
            pairs = [find_track(project.wave_tracks(), name, "audio track") for name in args.track] if args.track else audible(project)
            mix(project, pairs, source, (0.0, length), folder,
                argparse.Namespace(mono=True, bits="32f", bitrate="192k"))
        text = lib.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", source, "-af", "silencedetect=noise=%gdB:d=%g" % (
            args.below, args.longer), "-f", "null", "-"]).stderr.decode("utf-8", "replace")
    found = re.findall(r"silence_start: (\S+)|silence_end: (\S+)", text)
    ranges, start = [], None
    for begin, end in found:
        if begin:
            start = max(0.0, float(begin))
        elif start is not None:
            ranges.append((start, float(end)))
            start = None
    cuts = [(a + args.keep / 2, b - args.keep / 2, "silence") for a, b in ranges if b - a > args.keep]
    write_labels(args.output, cuts, 0)
    print("%s: %d silences, %.1f s in total" % (args.output, len(cuts), sum(b - a for a, b, _ in cuts)))


# --- command line ---------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, handler, source="input"):
        sub = commands.add_parser(name)
        sub.set_defaults(handler=handler)
        sub.add_argument(source)
        sub.add_argument("--autosave", action="store_true", help="read unsaved changes")
        sub.add_argument("--force", action="store_true", help="replace existing output")
        return sub

    sub = command("info", lambda a: print(json.dumps(describe(Project(a.input, a.autosave)), ensure_ascii=False, indent=1))
                  if a.json else print_info(describe(Project(a.input, a.autosave))))
    sub.add_argument("--json", action="store_true")
    command("build", cmd_build, "spec").add_argument("-o", "--output", required=True)
    sub = command("edit", cmd_edit)
    sub.add_argument("-o", "--output", required=True)
    sub.add_argument("--track", action="append", nargs="+", metavar="NAME key=value", help="name gain_db pan mute solo")
    sub.add_argument("--delete-track", action="append", metavar="NAME")
    sub.add_argument("--cut", nargs="+", metavar="RANGE|FILE", help="ripple-delete 12.5-14 or the labels in a file")
    sub.add_argument("--labels", metavar="FILE", help="add a label track, or replace the one with that name")
    sub.add_argument("--label-track", metavar="NAME")
    sub.add_argument("--add", metavar="SPEC.json", help="append tracks and labels, same format as build")
    sub.add_argument("--tag", action="append", metavar="KEY=VALUE")
    sub.add_argument("--tempo", type=float)
    sub = command("labels", cmd_labels)
    sub.add_argument("-o", "--output", required=True)
    sub.add_argument("--track", metavar="NAME")
    sub = command("silences", cmd_silences)
    sub.add_argument("-o", "--output", required=True)
    sub.add_argument("--below", type=float, default=-40.0, help="dBFS")
    sub.add_argument("--longer", type=float, default=0.8, help="seconds")
    sub.add_argument("--track", action="append", metavar="NAME", help="judge by these tracks only")
    sub.add_argument("--keep", type=float, default=0.3, help="seconds of silence to leave")
    sub.add_argument("--temp")
    sub = command("render", cmd_render)
    sub.add_argument("-o", "--output", required=True, help="file, or folder with --stems and --by-label")
    sub.add_argument("--stems", action="store_true")
    sub.add_argument("--by-label", nargs="?", const="", metavar="TRACK")
    sub.add_argument("--track", action="append", metavar="NAME", help="only these tracks")
    sub.add_argument("--range", metavar="A-B")
    sub.add_argument("--format", default="wav", help="for --stems and --by-label")
    sub.add_argument("--bits", default="24", choices=("16", "24", "32f"))
    sub.add_argument("--bitrate", default="192k")
    sub.add_argument("--peak", type=float, metavar="DB", help="normalize each output to this peak (--by-label: the whole mix)")
    sub.add_argument("--no-numbers", action="store_true", help="--by-label: name files by the label text only")
    sub.add_argument("--mono", action="store_true")
    sub.add_argument("--stereo", action="store_true", help="two channels even when every track is mono and centred")
    sub.add_argument("--without-effects", action="store_true")
    sub.add_argument("--temp", help="folder for temporary audio")
    args = parser.parse_args()
    try:
        return args.handler(args) or 0
    except (OSError, ValueError, TypeError) as error:          # keep exit 1 for "written, but look at it"
        if not isinstance(error, json.JSONDecodeError):
            print("error: %s: %s" % (type(error).__name__, error), file=sys.stderr)
            return 2
        print("error: the spec is not valid JSON: %s" % error, file=sys.stderr)
        return 2
    except (AupError, json.JSONDecodeError, KeyError) as error:
        print("error: %s" % (("missing key %s" % error) if isinstance(error, KeyError) else error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
