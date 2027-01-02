"""Label files: Audacity .txt, SubRip, WebVTT, CSV, JSON, ffmetadata chapters, chapter lists."""
import csv
import io
import json
import os
import re

from aup_lib import AupError

_STAMP = r"(?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3}"


def parse_time(text):
    """Seconds from '83.5', '1:23.5' or '0:01:23,500'."""
    try:
        parts = [float(p) for p in str(text).strip().replace(",", ".").split(":")]
    except ValueError:
        raise AupError("not a time: %r (use seconds, MM:SS or HH:MM:SS)" % text)
    total = 0.0
    for part in parts:
        total = total * 60 + part
    return total


def stamp(seconds, mark=".", hours=True):
    ms = int(round(seconds * 1000))
    h, rest = divmod(ms, 3600000)
    m, rest = divmod(rest, 60000)
    head = "%02d:%02d" % (h, m) if hours or h else "%02d" % m
    return "%s:%02d%s%03d" % (head, rest // 1000, mark, rest % 1000)


def read_labels(path):
    """[(start, end, text)] sorted by start."""
    if not os.path.isfile(path):
        raise AupError("no such label file: %s" % path)
    with open(path, encoding="utf-8-sig", newline="") as handle:
        content = handle.read().replace("\r\n", "\n").replace("\r", "\n")
    kind = os.path.splitext(path)[1].lower()
    if kind in (".srt", ".vtt"):
        labels = _read_cues(content)
    elif kind == ".csv":
        labels = _read_csv(content)
    elif kind == ".json":
        labels = _read_json(json.loads(content))
    else:
        labels = _read_txt(content)
    if not labels:
        raise AupError("no labels found in %s" % path)
    return sorted((min(a, b), max(a, b), t) for a, b, t in labels)


def _read_txt(content):
    labels = []
    for line in content.split("\n"):
        if not line.strip() or line.startswith("\\"):   # "\" lines carry spectral bounds
            continue
        cells = line.split("\t")
        if len(cells) >= 2:
            start = parse_time(cells[0])
            try:
                labels.append((start, parse_time(cells[1]), "\t".join(cells[2:])))
            except AupError:
                labels.append((start, start, "\t".join(cells[1:])))
        else:                                            # "1:23 Title" chapter lists
            match = re.match(r"\s*([\d:.,]+)\s*(.*)$", line)
            if not match:
                raise AupError("not a label line: %r" % line)
            start = parse_time(match.group(1))
            labels.append((start, start, match.group(2).strip()))
    return labels


def _read_cues(content):
    labels = []
    for cue in re.split(r"\n\s*\n", content):
        match = re.search(r"(%s)\s*-->\s*(%s)[^\n]*\n?(.*)" % (_STAMP, _STAMP), cue, re.S)
        if match:
            text = " ".join(re.sub(r"<[^>]+>", "", match.group(3)).split())
            labels.append((parse_time(match.group(1)), parse_time(match.group(2)), text))
    return labels


def _read_csv(content):
    labels = []
    for row in csv.reader(io.StringIO(content)):
        if not row or not re.match(r"\s*\d", row[0]):    # header or blank
            continue
        start = parse_time(row[0])
        if len(row) > 2:
            labels.append((start, parse_time(row[1] or row[0]), row[2]))
        else:
            labels.append((start, start, row[1] if len(row) > 1 else ""))
    return labels


def _read_json(data):
    if isinstance(data, dict):                           # Whisper-style {"segments": [...]}
        data = data.get("segments") or data.get("labels") or []
    labels = []
    for item in data:
        if isinstance(item, dict):
            start = parse_time(item["start"])
            labels.append((start, parse_time(item.get("end", item["start"])),
                           str(item.get("text", item.get("title", ""))).strip()))
        else:
            labels.append((parse_time(item[0]), parse_time(item[1]), str(item[2]) if len(item) > 2 else ""))
    return labels


def write_labels(path, labels, duration):
    """Write by extension. Point labels last until the next label where a range is needed."""
    kind = os.path.splitext(path)[1].lower()
    spans = spread(labels, duration)
    if kind == ".srt":
        text = "\n".join("%d\n%s --> %s\n%s\n" % (n, stamp(a, ","), stamp(b, ","), t)
                         for n, (a, b, t) in enumerate(spans, 1))
    elif kind == ".vtt":
        text = "WEBVTT\n\n" + "\n".join("%s --> %s\n%s\n" % (stamp(a), stamp(b), t) for a, b, t in spans)
    elif kind == ".csv":
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("start", "end", "text"))
        writer.writerows(("%.6f" % a, "%.6f" % b, t) for a, b, t in labels)
        text = out.getvalue()
    elif kind == ".json":
        text = json.dumps([{"start": a, "end": b, "text": t} for a, b, t in labels],
                          ensure_ascii=False, indent=1) + "\n"
    elif kind == ".ffmeta":
        escape = lambda t: re.sub(r"([=;#\\\n])", r"\\\1", t)
        text = ";FFMETADATA1\n" + "".join(
            "[CHAPTER]\nTIMEBASE=1/1000\nSTART=%d\nEND=%d\ntitle=%s\n" % (round(a * 1000), round(b * 1000), escape(t))
            for a, b, t in spans)
    elif kind == ".chapters":                            # YouTube / podcast show notes
        text = "".join("%s %s\n" % (_short(a), t) for a, _, t in labels)
    elif kind == ".txt":
        text = "".join("%.6f\t%.6f\t%s\n" % label for label in labels)
    else:
        raise AupError("unknown label format %r: use .txt .srt .vtt .csv .json .ffmeta or .chapters" % kind)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _short(seconds):
    s = int(seconds)
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60) if s >= 3600 else "%02d:%02d" % (s // 60, s % 60)


def spread(labels, duration):
    """Give point labels an end: the next label's start, or the end of the project."""
    result = []
    for index, (start, end, text) in enumerate(labels):
        if end <= start:
            later = [label[0] for label in labels[index + 1:] if label[0] > start]
            end = later[0] if later else max(duration, start + 0.001)
        result.append((start, end, text))
    return result
