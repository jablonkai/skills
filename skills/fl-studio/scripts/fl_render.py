#!/usr/bin/env python3
"""Render .flp projects with FL Studio's own engine, unattended, and check the audio.

  fl_render.py SONG.flp [MORE.flp | FOLDER]... -o OUTDIR [--format wav,mp3,flac,ogg]
  fl_render.py SONG.flp -o OUTDIR --stems [--mix]   one file per channel that plays notes

FL renders copies in a temporary folder, in one launch, then quits. FL's window is visible
while it works. Refuses to start while FL Studio is already open. Exit 1 on any problem.
"""
import argparse
import fcntl
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time

import flp_lib as L
from flp_lib import FLPError, Project

FORMATS = ("wav", "mp3", "ogg", "flac")


def running():
    return subprocess.run(["pgrep", "-x", "OsxFL"], capture_output=True).returncode == 0


def wait_for_fl(seconds):
    """Returns once FL is closed and no other fl_render.py is using it. Keep the returned lock file."""
    lock = open(os.path.join(tempfile.gettempdir(), "fl-render.lock"), "w")
    t0, mine = time.time(), False
    while True:
        if not mine:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                mine = True
            except OSError:
                pass
        if mine and not running():
            return lock
        if time.time() - t0 >= seconds:
            raise FLPError("FL Studio is open. Ask the user to save and quit it, do not kill it" if mine else
                           "another fl_render.py is running; try again with --wait 300")
        time.sleep(1)


def prepare(src, dst, mode, only=None):
    prj = Project.load(src)
    base = os.path.dirname(prj.path)
    for cid, blk in prj.blocks():  # samples stored relative to the project must survive the copy
        for e in blk:
            if e[0] == 196:
                s = prj.dec(e[1])
                p = L.expand_sample(s, base)
                if s and not os.path.isfile(p):
                    e[1] = prj.enc("")  # FL would stop at a "problems loading" dialog; reported instead
                elif s and not s.startswith("%") and not os.path.isabs(s.replace("\\", "/")) and os.path.isfile(p):
                    e[1] = prj.enc(p)
    if mode:
        prj.song_mode = mode == "song"
    if prj.first(10):
        prj.first(10)[1] = b"\0"  # the info pop-up would wait for a click
    if only is not None:
        for c in prj.channels():
            if c["type"] in ("sampler", "plugin", "layer", "audio clip"):
                prj.set_channel(c["id"], enabled=c["id"] == only)
    prj.save(dst)
    return prj


LATE = {"FL Keys"}  # loads samples in the background while the offline render already runs
STOPPED = "FL stopped"
WARM, GAP = 480, 8  # seconds of throw-away notes, then silence, put before songs that use them


def warm_up(prj, cids):
    """Move the song back behind notes that keep slow instruments busy until loaded. Returns the cut point (s)."""
    bar = prj.signature[0] * 4 / prj.signature[1]
    sec = 60 / prj.tempo
    n = int(-(-WARM // (bar * sec)))
    lead = (n + int(-(-GAP // (bar * sec)))) * bar
    off = round(lead * prj.ppq)
    size, pl = prj.clip_size(), prj._playlist_event()
    pl[1] = b"".join(struct.pack("<I", struct.unpack_from("<I", pl[1], i)[0] + off) + pl[1][i + 4:i + size]
                     for i in range(0, len(pl[1]), size))
    for e in prj.events:
        if e[0] == 148:
            e[1] = struct.pack("<I", struct.unpack("<I", e[1])[0] + off)
    pid = prj.add_pattern("warm-up", [{"channel": c, "key": k, "start": b, "length": .5, "velocity": 100}
                                      for c in cids for b in range(int(bar)) for k in (48, 60)])
    prj.set_clips([{"pattern": pid, "start": i * bar, "length": bar, "track": 500} for i in range(n)], keep=True)
    return lead * sec


def cut(path, at, fmts):
    """Trim the warm-up off a rendered WAV and encode the other formats. Returns an error or None."""
    def ff(*a):
        return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y"] + list(a), capture_output=True, text=True)
    r = ff("-ss", str(at - GAP - 20), "-t", "18", "-i", path, "-af", "silencedetect=n=-60dB:d=3", "-f", "null", "-")
    if "silence_start" in r.stderr or r.returncode:
        return "%s was still not loaded after the warm-up; its first notes may be missing" % "/".join(sorted(LATE))
    full = path[:-4] + ".full.wav"
    os.rename(path, full)
    codec = (ffprobe(full).get("stream") or "pcm_s16le").split()[0].strip(",")
    for f in fmts:
        enc = {"wav": ["-c:a", codec], "mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
               "ogg": ["-c:a", "libvorbis", "-q:a", "7"], "flac": ["-c:a", "flac"]}[f]
        if ff("-ss", str(at), "-i", full, *enc, path[:-3] + f).returncode:
            return "ffmpeg could not write %s" % f
    os.remove(full)


def first_sound(prj, only):
    """Seconds until the first note or audio clip that should be heard, or None."""
    on = {c["id"] for c in prj.channels() if (c["enabled"] if only is None else c["id"] == only)}
    pats, t = prj.patterns(), []
    for c in prj.clips():
        if c.get("channel") in on:
            t.append(c["start"])
        t += [c["start"] + n["start"] for n in pats.get(c.get("pattern"), {"notes": []})["notes"]
              if n["channel"] in on and n["start"] < c["length"]]
    return min(t) * 60 / prj.tempo if t and prj.tempo else None


def ffprobe(path):
    """Duration and level; None values when ffmpeg is missing."""
    if not shutil.which("ffmpeg"):
        return {}
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                        "silencedetect=n=-80dB:d=0.5,ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    i = re.search(r"Integrated loudness:\s+I:\s+(-?[\d.]+|-?inf|nan)", r)
    p = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-?inf|nan)", r)
    f = re.search(r"Audio: (.*)", r)
    s = re.search(r"silence_start: 0(?:\.0*)?\s.*?silence_end: ([\d.]+)", r, re.S)
    num = lambda m: float(m[1]) if m and m[1] not in ("-inf", "inf", "nan") else None
    return {"seconds": round(int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), 2) if d else None,
            "lufs": num(i), "true_peak_dbtp": num(p), "stream": f[1].strip()[:70] if f else None,
            "starts_at": round(float(s[1]), 2) if s else 0.0}


def still_open(pid, files):
    r = subprocess.run(["lsof", "-a", "-p", str(pid), "-Fn", "--"] + files, capture_output=True, text=True)
    return "\nn" in r.stdout


def cpu_seconds(pid):
    t = subprocess.run(["ps", "-o", "time=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    try:
        return sum(float(x.replace(",", ".")) * 60 ** i for i, x in enumerate(reversed(t.split(":"))))
    except ValueError:
        return 0


def fl_windows(pid):
    """[(window id, title)] of our FL, front first. Titles need the screen recording permission."""
    js = """ObjC.import('CoreGraphics'); ObjC.import('Foundation');
    const l = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(1, 0)));
    JSON.stringify(l.filter(w => w.kCGWindowOwnerPID == %d && w.kCGWindowBounds.Height > 60)
      .map(w => [w.kCGWindowNumber, w.kCGWindowName || '']))""" % pid
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return []


def launch(folder, fmts, timeout, want):
    """One FL run over a folder, all formats. Returns an error string or None."""
    exe = os.path.join(L.app_path(), "Contents/MacOS/OsxFL")
    p = subprocess.Popen([exe, "-R", "-E" + ",".join(fmts), "-F" + folder + "/"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0, sizes, since, cpu0 = time.time(), None, time.time(), 0
    try:
        while p.poll() is None:
            time.sleep(.5)
            now = [os.path.getsize(w) if os.path.exists(w) else 0 for w in want]
            if now != sizes:
                sizes, since, cpu0 = now, time.time(), cpu_seconds(p.pid)
            # FL often stays open after the last file, so "done" is: all written and closed
            elif all(now) and time.time() - since > 2 and not still_open(p.pid, want):
                return None
            stalled = False
            if time.time() - since > 25:  # no output growth: busy rendering, or idle behind a dialog?
                cpu = cpu_seconds(p.pid)
                stalled = (cpu - cpu0) / (time.time() - since) < .5
                since, cpu0 = time.time(), cpu
            if stalled or time.time() - t0 > timeout:
                shots = []
                wins = [w for w in fl_windows(p.pid) if not w[1].startswith("Rendering to")]
                for wid, _ in wins[:2]:  # only FL's own windows, never the user's desktop
                    shot = os.path.join(tempfile.gettempdir(), "fl-render-%d-%d.png" % (p.pid, wid))
                    if subprocess.run(["screencapture", "-x", "-o", "-l%d" % wid, shot], capture_output=True).returncode == 0:
                        shots.append(shot)
                return "%s%s%s" % (STOPPED + ", probably at a dialog such as a missing plugin" if stalled
                                   else "timed out after %d s" % timeout,
                                   "; windows: " + ", ".join(repr(t) for _, t in wins if t) if any(t for _, t in wins) else "",
                                   "; pictures: " + ", ".join(shots) if shots else "")
        return None
    finally:
        if p.poll() is None:  # our own process only
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--outdir", required=True)
    ap.add_argument("--format", default="wav", help="comma-separated: wav mp3 ogg flac")
    ap.add_argument("--mode", choices=["song", "pattern"], help="default: song when the playlist has clips")
    ap.add_argument("--stems", action="store_true")
    ap.add_argument("--mix", action="store_true", help="with --stems: also render the full mix")
    ap.add_argument("--wait", type=int, default=0, metavar="S", help="wait up to S seconds for an open FL to be closed")
    ap.add_argument("--timeout", type=int, help="seconds for each FL launch (default 90 + 45 per file)")
    ap.add_argument("--force", action="store_true", help="overwrite outputs")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    fmts = a.format.lower().split(",")
    tmp = tempfile.mkdtemp(prefix="flrender-", dir="/tmp")
    rows, failed, lock = [], False, None
    try:
        if set(fmts) - set(FORMATS):
            raise FLPError("formats: %s (MIDI: fl.py midi-export)" % ", ".join(FORMATS))
        src = []
        for i in a.inputs:
            if os.path.isdir(i):
                src += sorted(os.path.join(i, f) for f in os.listdir(i) if f.lower().endswith(".flp"))
            else:
                src.append(i)
        if not src:
            raise FLPError("no .flp files found")
        jobs = []
        for s in src:
            prj = Project.load(s)
            stem = os.path.splitext(os.path.basename(s))[0]
            clips = prj.clips() if prj.first(233) else []
            mode = a.mode or ("song" if clips else "pattern")
            used = {n["channel"] for p in prj.patterns().values() for n in p["notes"]}
            used |= {c["channel"] for c in clips if "channel" in c}
            todo = [(stem, None)] if a.mix or not a.stems else []
            if a.stems:
                todo += [("%s - %s" % (stem, re.sub(r"[/:]", "_", c["name"])), c["id"]) for c in prj.channels()
                        if c["id"] in used and c["enabled"] and c["type"] != "automation"]
                skip = ["%s (%s)" % (c["name"], "muted" if c["id"] in used else "no notes") for c in prj.channels()
                        if c["type"] != "automation" and not (c["id"] in used and c["enabled"])]
                if skip:
                    print("no stem for: " + ", ".join(skip), file=sys.stderr)
            for name, only in todo:
                if any(j["name"].lower() == name.lower() for j in jobs):
                    name += " (%d)" % (only if only is not None else len(jobs))
                work = os.path.join(tmp, "%03d.flp" % len(jobs))
                work_prj = prepare(s, work, mode, only)
                late = sorted(c["id"] for c in prj.channels() if c["plugin"] in LATE and c["enabled"]
                              and c["id"] in (used if only is None else {only}))
                at = None
                if late and mode == "song" and clips and shutil.which("ffmpeg"):
                    at = warm_up(work_prj, late)
                    work_prj.save(work)
                sec = prj.length_beats() * 60 / prj.tempo if mode == "song" and prj.tempo else None
                jobs.append({"name": name, "work": work, "expected": sec, "missing": prj.missing_samples(),
                             "first": first_sound(prj, only) if mode == "song" else None,
                             "late": late, "cut": at, "was_pattern": not prj.song_mode and mode == "song"})
        for j in jobs:
            for f in fmts:
                out = os.path.join(a.outdir, j["name"] + "." + f)
                if os.path.exists(out) and not a.force:
                    raise FLPError("%s exists (pass --force)" % out)
        lock = wait_for_fl(a.wait)
        os.makedirs(a.outdir, exist_ok=True)
        ask = fmts if "wav" in fmts or not any(j["cut"] for j in jobs) else fmts + ["wav"]
        todo = list(jobs)
        while todo:  # a project that blocks FL is set aside and the rest go on
            want = [j["work"][:-3] + f for j in todo for f in ask]
            err = launch(tmp, ask, a.timeout or 60 + 45 * len(todo), want)
            left = [j for j in todo if not all(os.path.exists(j["work"][:-3] + f) for f in ask)]
            if not left:
                break
            # FL quit early (it met another instance) or hung without a dialog: both are one-off events
            if (not err or err.startswith(STOPPED) and "Problems loading" not in err) and not left[0].get("retried"):
                left[0]["retried"] = True
                time.sleep(2)
                todo = left
                continue
            left[0]["error"] = err or "FL quit without rendering it"
            for j in todo:
                if j not in left[1:]:
                    os.remove(j["work"])
            todo = left[1:]
        for j in jobs:
            if j["cut"] and not j.get("error"):
                j["cut_error"] = cut(j["work"][:-3] + "wav", j["cut"], fmts)
        for j in jobs:
            for f in fmts:
                w = j["work"][:-3] + f
                row = {"name": j["name"], "format": f, "problems": [], "notes": []}
                if j.get("error"):
                    row["problems"].append(j["error"])
                if os.path.exists(w):
                    row["file"] = os.path.join(a.outdir, j["name"] + "." + f)
                    shutil.move(w, row["file"])
                    row.update(ffprobe(row["file"]))
                    if "seconds" in row and row["lufs"] is None:
                        row["problems"].append("SILENT")
                    elif (row.get("lufs") or 0) <= -69:
                        row["problems"].append("SILENT")
                    elif j["first"] is not None and row.get("starts_at", 0) > j["first"] + 1:
                        row["problems"].append("first note is due at %.1f s but sound starts at %.1f s" % (
                            j["first"], row["starts_at"]))
                    if j.get("cut_error") or (j["late"] and not j["cut"]):
                        row["problems"].append(j.get("cut_error") or "%s loads too slowly for this render, its first "
                                               "notes may be missing" % "/".join(sorted(LATE)))
                    elif j["cut"]:
                        row["notes"].append("FL Keys was warmed up before the song")
                    if j["was_pattern"]:
                        row["notes"].append("project is saved in pattern mode; rendered the whole playlist")
                    if (row.get("true_peak_dbtp") or -1) > 0:
                        row["problems"].append("clips above 0 dBTP: lower channel volumes")
                    if j["expected"] and row.get("seconds") and row["seconds"] < j["expected"] - .5:
                        row["problems"].append("shorter than the playlist (%.1f s)" % j["expected"])
                else:
                    row["problems"].append("FL wrote no file")
                row["problems"] += ["missing sample, channel is silent: %s (%s)" % m for m in j["missing"]]
                row["expected_seconds"] = round(j["expected"], 2) if j["expected"] else None
                failed |= bool(row["problems"])
                rows.append(row)
    except (FLPError, OSError) as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if lock:
            lock.close()
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
    else:
        for r in rows:
            print("%s  %s  %ss (playlist %ss)  %s LUFS  peak %s dBTP  %s" % (
                "ok  " if not r["problems"] else "WARN" if r.get("file") and "SILENT" not in r["problems"] else "FAIL", r.get("file", r["name"] + "." + r["format"]), r.get("seconds"),
                r["expected_seconds"], r.get("lufs"), r.get("true_peak_dbtp"), "; ".join(r["problems"] + ["note: " + n for n in r["notes"]])))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
