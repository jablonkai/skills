#!/usr/bin/env python3
"""Drive the Musio Studio app over its own local agent server (MCP on 127.0.0.1).

The server accepts wrong parameter names, notes outside an instrument's range and unknown
articulations without an error, and it starts multi-GB downloads by itself. This client
checks for those before it sends anything. Python 3.9+, standard library only.
"""
import argparse
import difflib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOST = "127.0.0.1"
PORT = int(os.environ.get("MUSIO_PORT", "47820"))
MAX_DB = 5.8  # the faders stop here; the server clamps without saying so
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SWITCHES = {"new_song", "open_song"}
ADDS = {"add_track", "replace_instrument"}
READS = {"get_song", "get_clip", "get_instrument", "search_sounds", "list_songs", "get_effect", "get_chords",
         "convert_time", "tempo_for_hits", "detect_chord"}
RENDERS = {"measure_mix", "measure_master", "export_song"}
SILENT = {"export_song": ("midi", "musicxml", "score_pdf", "parts_pdf")}  # formats that need no sound
TOP_KEYS = {"title", "tempo", "key", "time_signature", "mood", "reverb_room", "reverb_level_db",
            "master_db", "tempo_changes", "meter_changes", "tracks", "sections", "chords", "master"}
TRACK_KEYS = {"name", "sound", "collection", "instrument_id", "articulation", "volume_db", "pan",
              "space", "delay_ms", "dynamics", "expression", "clips", "effects", "mute", "legato",
              "legato_speed"}
CLIP_KEYS = {"bar", "bars", "name", "notes", "dynamics", "expression", "pedal", "curve", "repeat_to_bar"}


class MusioError(Exception):
    pass


def token_path():
    if sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA", ""))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "Musio Studio" / "agent-token"


def midi(pitch):
    """60, "60" or "C4" (middle C) as a MIDI number."""
    if isinstance(pitch, bool):
        raise MusioError(f"not a pitch: {pitch!r}")
    if isinstance(pitch, int):
        number = pitch
    else:
        text = str(pitch).strip()
        found = re.fullmatch(r"([A-Ga-g])(##|bb|#|b)?(-?\d)", text)
        if found:
            number = STEPS[found[1].upper()] + 12 * (int(found[3]) + 1)
            number += {"#": 1, "##": 2, "b": -1, "bb": -2, None: 0}[found[2]]
        elif text.isdigit():
            number = int(text)
        else:
            raise MusioError(f"not a pitch: {pitch!r} (write C4, F#3, Bb4 or a MIDI number)")
    if not 0 <= number <= 127:
        raise MusioError(f"pitch out of MIDI range: {pitch!r}")
    return number


def named(number):
    return ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")[number % 12] + str(number // 12 - 1)


def hint(word, options):
    near = difflib.get_close_matches(str(word), [str(o) for o in options], 3, 0.4)
    return f" (did you mean {', '.join(near)}?)" if near else ""


class Studio:
    """Studio().call("set_track", track_id=..., volume_db=-3) returns the tool's JSON."""

    def __init__(self, launch=False, download=False, save_open=False, song=None):
        self.download, self.save_open = download, save_open
        self.session, self.cards, self.song = None, {}, song
        if launch:
            self.launch()
        try:
            self.token = token_path().read_text().strip()
        except OSError:
            raise MusioError("No agent token. In Musio Studio: Settings > Agents, turn on "
                             "'Claude Code and other MCP apps'.") from None
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "musio-studio-skill", "version": "1.0"}})
        self.rpc("notifications/initialized", notify=True)
        self.tools = {t["name"]: t for t in self.rpc("tools/list")["tools"]}

    @staticmethod
    def launch():
        def up():
            try:
                link = http.client.HTTPConnection(HOST, PORT, timeout=1)
                link.connect()
                link.close()
                return True
            except OSError:
                return False
        if up():
            return
        if sys.platform != "darwin":
            raise MusioError("Musio Studio isn't running: start it first.")
        subprocess.run(["open", "-g", "-a", "Musio Studio"], check=True)
        for _ in range(60):
            if up():
                return
            time.sleep(0.5)
        raise MusioError("Musio Studio started, but its agent server didn't answer in 30 s. Check "
                         "Settings > Agents, and whether a dialog is waiting in the app.")

    def rpc(self, method, params=None, notify=False):
        body = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not notify:
            body["id"] = 1
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + self.token,
                   "Accept": "application/json, text/event-stream"}
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        link = http.client.HTTPConnection(HOST, PORT, timeout=300)
        try:
            link.request("POST", "/mcp", json.dumps(body).encode(), headers)
            reply = link.getresponse()
            text = reply.read().decode("utf-8", "replace")
        except TimeoutError:
            raise MusioError(f"Musio Studio is busy: no answer to {method} in 5 minutes. Don't send more. Ask the user "
                             "to look at the app; unsaved work is in its Autosave folder.") from None
        except OSError as error:
            raise MusioError(f"Musio Studio doesn't answer on {HOST}:{PORT} ({error}). Is it running, with "
                             "Settings > Agents on? 'musio.py status --launch' starts it.") from None
        finally:
            link.close()
        if reply.status == 401:
            raise MusioError("Musio Studio refused the agent token: switch Settings > Agents off and on.")
        if reply.status >= 400:
            raise MusioError(f"HTTP {reply.status}: {text[:300]}")
        self.session = reply.getheader("Mcp-Session-Id") or self.session
        if notify or not text.strip():
            return None
        data = json.loads(text)
        if "error" in data:
            raise MusioError(data["error"].get("message", str(data["error"])))
        return data["result"]

    def raw(self, tool, args):
        result = self.rpc("tools/call", {"name": tool, "arguments": args})
        text = "\n".join(c.get("text", "") for c in result.get("content", []))
        try:
            data = json.loads(text)
        except ValueError:
            data = {"text": text}
        if result.get("isError"):
            raise MusioError(f"{tool}: {data.get('error', text)}")
        if data.get("problems"):
            raise MusioError(f"{tool}: done only in part: {data['problems']}")
        if data.get("refused"):
            raise MusioError(f"{tool}: done only in part, refused {data['refused']}: {data.get('why', '')}")
        return data

    def call(self, tool, **args):
        self.validate(tool, args)
        if tool not in READS:
            self.same_song()
        if tool in SWITCHES or (tool == "import_midi" and args.get("as_new_song")):
            self.guard_open_song()
        if tool == "new_song" and args.get("template") and not self.download:
            raise MusioError("a template downloads every sound of it that isn't installed (often many GB). Start a blank "
                             "song with installed sounds, or ask the user and repeat with --download.")
        if tool in ADDS:
            self.guard_sound(args["instrument_id"])
        if tool in RENDERS and args.get("format") not in SILENT["export_song"]:
            self.guard_render()
        if tool == "write_notes":
            self.check_notes(self.track_of(args["clip_id"]), args["notes"])
        data = self.save(**args) if tool == "save_song" else self.raw(tool, args)
        if self.song and (tool in SWITCHES or args.get("as_name") or args.get("as_new_song")
                          or (tool == "set_song" and args.get("name"))):
            self.song = self.raw("get_song", {})["name"]
        if tool == "replace_instrument":
            self.cards.pop(args["track_id"], None)
        if tool in SWITCHES:
            self.cards.clear()
        if tool in ADDS or tool in SWITCHES or tool == "import_midi":
            waiting = self.wait(90)
            if waiting:
                data["not_ready"] = waiting
                if "downloading" in waiting.values():
                    data["tell_the_user"] = ("a sound here isn't on the disk and is being downloaded. Take another sound "
                                             "for that track, and say that Musio Connect may still be downloading it.")
        return data

    def validate(self, tool, args):
        if tool not in self.tools:
            raise MusioError(f"no tool {tool}{hint(tool, self.tools)}")
        schema = self.tools[tool]["inputSchema"]
        known = schema.get("properties", {})
        for key, value in args.items():
            if key not in known:
                raise MusioError(f"{tool} has no parameter {key}{hint(key, known)}. It has: {', '.join(known) or 'none'}")
            kind = known[key].get("type")
            fine = {"string": isinstance(value, str), "boolean": isinstance(value, bool),
                    "integer": isinstance(value, int) and not isinstance(value, bool),
                    "number": isinstance(value, (int, float)) and not isinstance(value, bool),
                    "array": isinstance(value, list), "object": isinstance(value, dict)}.get(kind, True)
            if not fine:
                raise MusioError(f"{tool}: {key} must be {kind}, not {value!r}")
            if known[key].get("enum") and value not in known[key]["enum"]:
                raise MusioError(f"{tool}: {key} must be one of {', '.join(known[key]['enum'])}")
        missing = [k for k in schema.get("required", []) if k not in args]
        if missing:
            raise MusioError(f"{tool} needs {', '.join(missing)}")
        if args.get("volume_db", 0) > MAX_DB:
            raise MusioError(f"{tool}: faders end at +{MAX_DB} dB")

    def save(self, **args):
        """The app can register the last change only after it has saved: look, and save once more."""
        data = self.raw("save_song", args)
        for _ in range(4):
            time.sleep(0.3)
            if not self.raw("get_song", {}).get("saved"):
                self.raw("save_song", {})
        if not self.raw("get_song", {}).get("saved"):
            raise MusioError("the song still shows unsaved changes after saving")
        return data

    def same_song(self):
        """The user may open another song at any moment, and the next change would land in that one."""
        if self.song:
            now = self.raw("get_song", {})["name"]
            if now != self.song:
                raise MusioError(f"'{now}' is open now, not '{self.song}': somebody switched songs in the app. Nothing "
                                 "was changed by this call. Ask the user before going on.")

    def guard_open_song(self):
        song = self.raw("get_song", {})
        if not song.get("saved") and song.get("tracks") and not self.save_open:
            raise MusioError(f"The open song '{song['name']}' has unsaved changes, and switching songs saves them "
                             "over its file. Ask the user, then repeat with --save-open.")

    def guard_render(self):
        """A render waits for every sound, in the app's main thread: one that never comes freezes the app."""
        pending = {n: s for n, s in self.wait().items() if s not in ("none", "not in library", "locked")}
        if pending:
            raise MusioError(f"not rendered, because the app would freeze waiting for these sounds: {pending}. Give the "
                             "tracks another installed sound, or wait until Musio Connect has installed them.")

    def guard_sound(self, instrument_id):
        if self.download:
            return
        status = self.sound_status(instrument_id)
        if status != "installed":
            raise MusioError(f"instrument {instrument_id} is {status or 'not among the installed sounds'}: using it would "
                             "start a download (often several GB). Pick an installed one ('sounds QUERY'), or ask the "
                             "user and repeat with --download.")

    def sound_status(self, instrument_id):
        """Installed or not: there is no lookup by id, but an empty query lists a category (60 at most)."""
        for category in ("Strings", "Brass", "Woodwinds", "Percussion", "Keys", "Choir", "Synths", "World",
                         "Sound Design", "Guitars"):
            for word in ("", "keyswitch", "legato", "sustain", "short", "ensemble", "solo", "pad", "hits", "core", "pro"):
                found = self.raw("search_sounds", {"query": word, "category": category,
                                                   "installed_only": True, "limit": 60})
                if any(i["instrument_id"] == instrument_id for i in found["instruments"]):
                    return "installed"
                if not word and found["matches"] <= 60:
                    break
        return None

    def track_of(self, clip_id):
        return self.raw("get_clip", {"clip_id": clip_id})["track_id"]

    def card(self, track_id):
        if track_id not in self.cards:
            card = self.raw("get_instrument", {"track_id": track_id})
            if card.get("status") != "ready":
                return card
            self.cards[track_id] = card
        return self.cards[track_id]

    def check_notes(self, track_id, notes, where="", default=None):
        problems, _ = self.review(self.card(track_id), notes, default)
        if problems:
            raise MusioError("\n".join([f"{where or 'notes'}: nothing written"] + problems[:20]))

    @staticmethod
    def review(card, notes, default=None):
        """(problems, remarks) of a list of note dicts on an instrument."""
        known = {same_art(a["name"]): a for a in card.get("articulations", [])}
        problems, remarks, lines = [], [], {}
        for note in notes:
            try:
                number = midi(note["pitch"])
            except MusioError as error:
                problems.append(str(error))
                continue
            at = f"{named(number)} at beat {note['start']:g}"
            if note["start"] < 0 or note["length"] <= 0:
                problems.append(f"{at}: start must be 0 or more and length above 0")
            if not 1 <= note.get("velocity", 90) <= 127:
                problems.append(f"{at}: velocity must be 1 to 127")
            art = note.get("articulation")
            if art and known and same_art(art) not in known:
                problems.append(f"{at}: no articulation '{art}'{hint(art, [a['name'] for a in known.values()])}")
            used = known.get(same_art(art or default or card.get("current_articulation") or ""), {})
            # the patch's own range is that of its current articulation, which can be narrower than this one's
            narrow = known.get(same_art(card.get("current_articulation") or ""), {})
            whole = None if narrow.get("playable") and narrow is not used else card.get("playable")
            span = used.get("playable") or whole
            if span and not span["lowest_midi"] <= number <= span["highest_midi"]:
                problems.append(f"{at}: outside the playable range {span['lowest']} to {span['highest']}"
                                + (f" of {used['name']}" if used.get("playable") else ""))
            else:
                span = card.get("recorded")
                if span and not span["lowest_midi"] <= number <= span["highest_midi"]:
                    remarks.append(f"{at}: outside the recorded range {span['lowest']} to {span['highest']}, less natural")
            if used.get("type") == "legato":
                lines.setdefault(round(note["start"], 2), []).append(at)
        for together in lines.values():
            if len(together) > 1:
                problems.append(f"{' and '.join(together)}: a legato articulation plays one note at a time, so only one "
                                "sounds. Use a sustain articulation for chords, or a track for each line")
        return problems, remarks

    def wait(self, seconds=180):
        """Waits until no instrument is loading; returns the tracks that can't play."""
        end, tell = time.time() + seconds, time.time() + 10
        while True:
            tracks = self.raw("get_song", {})["tracks"]
            states = {t["name"]: (t.get("instrument") or {}).get("status", "ready") for t in tracks}
            busy = [n for n, s in states.items() if s.lower().startswith(("loading", "starting"))]
            if not busy or time.time() > end:
                return {n: s for n, s in states.items() if s != "ready"}
            if time.time() > tell:
                print(f"... waiting for sounds to load: {', '.join(busy)}", file=sys.stderr, flush=True)
                tell += 30
            time.sleep(0.5)

    def find_sound(self, name, collection=None):
        found = self.raw("search_sounds", {"query": f"{name} {collection or ''}".strip(), "limit": 60})["instruments"]
        exact = [i for i in found if i["name"].lower() == name.lower()
                 and (not collection or collection.lower() in i["collection"].lower())]
        usable = [i for i in exact if i["status"] == "installed"] or (exact if self.download else [])
        usable = [i for i in usable if i["status"] != "locked"]
        if len(usable) == 1:
            return usable[0]
        rows = "\n".join("  " + sound_line(i) for i in (usable or exact or found)[:12])
        why = "is ambiguous: add its collection" if usable else "isn't an installed sound"
        raise MusioError(f"'{name}' {why}. Closest:\n{rows or '  nothing'}")


def sound_line(item):
    card = item.get("card") or {}
    size = f", {item['size']}" if item.get("size") and item["status"] != "installed" else ""
    return (f"{item['instrument_id']}  {item['name']} | {item['collection']} | {item['category']} | "
            f"{item['status']}{size} | {', '.join(card.get('articulations', [])[:8])}")


def same_art(name):
    return re.sub(r"\s*[/|]\s*", " | ", name.strip()).lower()


def spec_notes(rows, where):
    notes = []
    for row in rows:
        if isinstance(row, dict):
            row = [row.get("pitch"), row.get("start"), row.get("length"), row.get("velocity"), row.get("articulation")]
        if not 3 <= len(row) <= 5 or not all(isinstance(x, (int, float)) for x in row[1:3]):
            raise MusioError(f"{where}: a note is [pitch, start, length, velocity, articulation], not {row!r}")
        pitches = row[0].split() if isinstance(row[0], str) else [row[0]]
        for pitch in pitches:
            note = {"pitch": midi(pitch), "start": row[1], "length": row[2]}
            if len(row) > 3 and row[3] is not None:
                note["velocity"] = int(row[3])
            if len(row) > 4 and row[4]:
                note["articulation"] = row[4]
            notes.append(note)
    return notes


def only(keys, item, where):
    for key in item:
        if key not in keys:
            raise MusioError(f"{where}: unknown key {key}{hint(key, keys)}")


def build(studio, spec, force_name=None):
    only(TOP_KEYS, spec, "spec")
    title = force_name or spec.get("title")
    if not title or not spec.get("tracks"):
        raise MusioError("the spec needs a title and tracks")
    opened = studio.raw("get_song", {})
    retry = opened["name"] == title and opened["tracks"] and not any(t.get("clips") for t in opened["tracks"])
    if not retry and any(s["name"].lower() == title.lower() for s in studio.raw("list_songs", {})["songs"]):
        raise MusioError(f"a song named '{title}' exists already: choose another title")
    plan = []
    for track in spec["tracks"]:
        where = track.get("name") or track.get("sound") or "track"
        only(TRACK_KEYS, track, where)
        if track.get("volume_db", 0) > MAX_DB:
            raise MusioError(f"{where}: faders end at +{MAX_DB} dB")
        if track.get("instrument_id"):
            studio.guard_sound(track["instrument_id"])
            sound, arts = track["instrument_id"], []
        else:
            item = studio.find_sound(track.get("sound", ""), track.get("collection"))
            sound, arts = item["instrument_id"], (item.get("card") or {}).get("articulations", [])
        clips = []
        for clip in track.get("clips", []):
            only(CLIP_KEYS, clip, where)
            clips.append((clip, spec_notes(clip.get("notes", []), f"{where}, bar {clip.get('bar')}")))
        used = {track.get("articulation")} | {n.get("articulation") for _, notes in clips for n in notes}
        for art in used - {None}:
            if arts and same_art(art) not in [same_art(a) for a in arts]:
                raise MusioError(f"{where}: no articulation '{art}'. It has: {', '.join(arts)}")
        plan.append((where, track, sound, clips))
    if retry:
        there = {t["name"]: t for t in opened["tracks"]}
        for where, _, sound, _ in plan:
            if there.get(where, {}).get("instrument", {}).get("instrument_id") != sound:
                raise MusioError(f"the open song '{title}' has no notes, but its tracks differ from the spec ({where}). "
                                 "Use --title for a new song.")
        ids = [there[where]["track_id"] for where, *_ in plan]
    else:
        ids = []
        studio.call("new_song")
        studio.raw("save_song", {"as_name": title})
    studio.song = title
    settings = {k: spec[k] for k in ("tempo", "key", "time_signature", "mood", "reverb_room", "reverb_level_db",
                                     "master_db") if k in spec}
    if settings:
        studio.call("set_song", **settings)
    for change in spec.get("meter_changes", []):
        studio.call("set_time_signature", **change)
    for change in spec.get("tempo_changes", []):
        studio.call("set_tempo_change", **change)
    for where, track, sound, _ in [] if retry else plan:
        studio.same_song()
        ids.append(studio.raw("add_track", {"instrument_id": sound, "name": where})["track_id"])
    missing = studio.wait(480)
    slow = [n for n, state in missing.items() if state.lower().startswith(("loading", "starting"))]
    if slow:
        studio.raw("save_song", {})
        raise MusioError(f"still loading after 8 minutes: {', '.join(slow)}. The sounds are there, but the disk is busy "
                         "(often Musio Connect downloading to it). No notes are written yet: leave the song open and run "
                         "the same build again.")
    problems = [f"{name}: its sound is '{state}', although the catalog may call it installed. Musio Connect hasn't "
                "finished installing it: use another sound" for name, state in missing.items()]
    for track_id, (where, track, _, clips) in zip(ids, plan):
        names = [a["name"] for a in studio.card(track_id).get("articulations", [])]
        art = track.get("articulation")
        exact = [n for n in names if art and same_art(n) == same_art(art)]
        if exact:
            track["articulation"] = exact[0]
        elif art and names:
            problems.append(f"{where}: no articulation '{art}'. It has: {', '.join(names)}")
        for clip, notes in clips:
            bad, _ = studio.review(studio.card(track_id), notes, art)
            problems += [f"{where}, bar {clip.get('bar')}: {b}" for b in bad]
    if problems:
        studio.raw("save_song", {})
        raise MusioError(f"'{title}' has its tracks but no notes yet. Leave it open, fix the spec and run the same build again:\n"
                         + "\n".join(problems[:40]))
    for track_id, (where, track, _, clips) in zip(ids, plan):
        keep = {k: v for k, v in track.items() if k not in ("name", "sound", "collection", "instrument_id", "clips", "effects")}
        if keep:
            studio.call("set_track", track_id=track_id, **keep)
        for effect in track.get("effects", []):
            studio.call("add_effect", track_id=track_id, **effect)
        for clip, notes in clips:
            made = studio.call("add_clip", track_id=track_id, start_bar=clip["bar"], bars=clip["bars"],
                               name=clip.get("name", where))["clip_id"]
            if notes:
                studio.raw("write_notes", {"clip_id": made, "notes": notes})
            for lane in ("dynamics", "expression", "pedal"):
                if clip.get(lane):
                    studio.call("draw_controller", clip_id=made, controller=lane, curve=bool(clip.get("curve")),
                                points=[{"beat": b, "value": int(v)} for b, v in clip[lane]])
            if clip.get("repeat_to_bar"):
                studio.call("edit_clip", clip_id=made, repeat_to_bar=clip["repeat_to_bar"])
    if spec.get("sections"):
        studio.call("set_sections", sections=spec["sections"])
    if spec.get("chords"):
        studio.call("set_chords", chords=spec["chords"])
    print("Saved", studio.save()["file"], flush=True)
    if spec.get("master"):
        effect = studio.call("add_effect", type="mastering", master=True)["effect_id"]
        studio.call("set_effect", effect_id=effect, settings={"target": spec["master"]})
        done = studio.call("measure_master")
        print(f"Master: {done['lufs']:.1f} LUFS, {done['true_peak_dbtp']:.1f} dBTP, gain {done['gain_db']:.1f} dB"
              + (" (stopped short of the target)" if done.get("stopped_short") else ""))
        studio.save()


def check(studio):
    """Reads every clip back and lists what the server let through."""
    silent, failures, struck = studio.wait(), 0, {}
    studio.same_song()
    song = studio.raw("get_song", {})
    for track in song["tracks"]:
        name = track["name"]
        if name in silent:
            failures += 1
            print(f"FAIL {name}: sound is {silent[name]}, it will be silent or on a stand-in")
        if track.get("mute"):
            print(f"NOTE {name}: muted, so left out of exports")
        if track.get("solo"):
            print(f"NOTE {name}: soloed, exports contain only soloed tracks")
        if not track.get("clips"):
            print(f"NOTE {name}: no clips")
        if not (track.get("instrument") or {}).get("instrument_id"):
            continue
        card = studio.card(track["track_id"])
        kinds = {a["name"]: a.get("type") for a in card.get("articulations", [])}
        for clip in track.get("clips", []):
            data = studio.raw("get_clip", {"clip_id": clip["clip_id"]})
            where = f"{name}, clip at bar {clip['start_bar']:g}"
            notes = data.get("notes", [])
            if not notes:
                print(f"NOTE {where}: no notes")
            bad, remarks = studio.review(card, notes, track.get("articulation"))
            failures += len(bad)
            for kind, rows in (("FAIL", bad), ("NOTE", remarks)):
                for row in rows[:6]:
                    print(f"{kind} {where}: {row}")
                if len(rows) > 6:
                    print(f"{kind} {where}: and {len(rows) - 6} more")
            drum = card.get("card", {}).get("family") == "percussion" or track.get("category") == "Percussion"
            if drum and not track.get("mute") and not any(t.get("solo") for t in song["tracks"]):
                struck.setdefault(track["track_id"], (name, set()))[1].update(midi(n["pitch"]) for n in notes)
            late = [n for n in notes if n["start"] >= data["length_beats"]]
            if late:
                print(f"NOTE {where}: {len(late)} notes lie after the clip's end and don't sound")
            arts = {a["name"]: a for a in card.get("articulations", [])}
            slow = [n for n in notes if n["length"] >= 2
                    and arts.get(n.get("articulation") or track.get("articulation"), {}).get("dynamics")]
            if len(slow) > 1 and not any("CC1)" in lane or "ynamics" in lane for lane in data.get("controllers") or {}):
                print(f"NOTE {where}: {len(slow)} long notes without a dynamics curve, they will sound flat")
            plain = [n for n in notes if not n.get("articulation")]
            if kinds.get(track.get("articulation")) == "legato" and len(plain) > 1:
                gaps = sum(1 for a, b in zip(plain, plain[1:]) if 0 <= b["start"] - a["start"] - a["length"] < 0.05)
                if gaps:
                    print(f"NOTE {where}: {gaps} legato notes only touch the next one; overlap them by about 0.1 beat")
    if not silent:
        was_saved = song.get("saved")
        for track_id, (name, pitches) in struck.items():  # their ranges have holes: only playing them tells
            mute = [named(p) for p, level in probe(studio, track_id, only_these=sorted(pitches)) if level is None]
            if mute:
                failures += len(mute)
                print(f"FAIL {name}: silent on this patch: {', '.join(mute)}. 'probe {track_id}' shows which notes sound")
        if struck and was_saved:
            studio.save()
    print("OK, no problems" if not failures else f"{failures} problem(s)")
    return 1 if failures else 0


def probe(studio, track_id, low=None, high=None, only_these=None):
    """Level of every note of a patch, measured after the song's end; its two steps are undone afterwards."""
    studio.wait()
    studio.guard_render()
    card = studio.card(track_id)
    if card.get("status") != "ready":
        raise MusioError(f"the sound is {card.get('status')}")
    span = card.get("recorded") or card.get("playable") or {"lowest_midi": 24, "highest_midi": 96}
    low = span["lowest_midi"] if low is None else midi(low)
    high = span["highest_midi"] if high is None else midi(high)
    if not only_these and not 0 <= high - low < 61:
        raise MusioError("at most 60 notes at a time: give --low and --high")
    song = studio.raw("get_song", {})
    meter = (song.get("time_signature_changes") or [{"time_signature": song["time_signature"]}])[-1]["time_signature"]
    beats = int(meter.split("/")[0]) * 4 / int(meter.split("/")[1])
    ends = [c["start_bar"] + c["bars"] for t in song["tracks"] for c in t.get("clips", [])]
    first, pitches = int(max(ends + [1])) + 4, only_these or list(range(low, high + 1))
    steps, rows = 0, []
    try:
        clip = studio.raw("add_clip", {"track_id": track_id, "start_bar": first, "bars": 2 * len(pitches)})["clip_id"]
        steps += 1
        studio.raw("write_notes", {"clip_id": clip, "notes": [
            {"pitch": p, "start": 2 * beats * i, "length": 1, "velocity": 100} for i, p in enumerate(pitches)]})
        steps += 1
        for i, pitch in enumerate(pitches):
            heard = studio.raw("measure_mix", {"start_bar": first + 2 * i, "bars": 1})["tracks_playing"]
            rows.append((pitch, next((t["peak_db"] for t in heard if t["track_id"] == track_id), None)))
    finally:
        if steps:
            studio.raw("undo", {"steps": steps})
    return rows


def show_song(studio, notes=False):
    song = studio.raw("get_song", {})
    print(f"{song['name']}{'' if song.get('saved') else '  [UNSAVED CHANGES]'} | {song['tempo']:g} bpm | "
          f"{song['time_signature']} | {song['key']} | {song['length_bars']} bars | reverb {song['reverb']['room']} "
          f"{song['reverb']['level_db']:g} dB | master {song['master_db']:g} dB")
    for key in ("tempo_changes", "time_signature_changes", "sections", "chords", "master_effects", "buses",
                "effect_buses", "folders", "timecode", "video", "hits", "loop"):
        if song.get(key) and not (key == "loop" and not song["loop"]["on"]):
            print(f"{key}: {json.dumps(song[key], ensure_ascii=False)[:900]}")
    for t in song["tracks"]:
        sound = t.get("instrument") or {}
        flags = "".join(f" {f.upper()}" for f in ("mute", "solo", "armed") if t.get(f))
        print(f"\n[{t['track_id']}] {t['name']}: {sound.get('name', 'audio')} ({sound.get('collection', '')}) "
              f"{sound.get('status', '')}{flags}\n  {t['volume_db']:g} dB, pan {t['pan']:g}, space {t['space']:g}, "
              f"articulation {t.get('articulation') or '-'}"
              + "".join(f", {k} {json.dumps(t[k])}" for k in ("effects", "sends") if t.get(k)))
        for c in t.get("clips", []):
            extra = {k: v for k, v in c.items() if k not in ("clip_id", "name", "start_bar", "bars")}
            print(f"  <{c['clip_id']}> bar {c['start_bar']:g}, {c['bars']:g} bars, {c['name']} {json.dumps(extra)}")
            if notes and "file" not in c:
                data = studio.raw("get_clip", {"clip_id": c["clip_id"]})
                print("    " + "; ".join(f"{n['note']} {n['start']:g}+{n['length']:g} v{n['velocity']}"
                                         + (f" {n['articulation']}" if n.get("articulation") else "")
                                         for n in data.get("notes", [])))
                for lane, points in (data.get("controllers") or {}).items():
                    print(f"    {lane}: {json.dumps(points)[:400]}")


def export(studio, formats, name, folder, force, allow_missing):
    silent = {} if all(f in SILENT["export_song"] for f in formats) else studio.wait()
    if silent and not allow_missing:
        raise MusioError(f"these tracks can't play their sounds: {silent}. Fix them or pass --allow-missing.")
    for kind in formats:
        args = {"format": kind}
        if name:
            args["name"] = name
        done = studio.call("export_song", **args)
        path = Path(done["path"])
        if folder:
            target = Path(folder).expanduser().resolve() / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and not force:
                raise MusioError(f"{target} exists (--force replaces it); the export is at {path}")
            if target.is_dir():
                shutil.rmtree(target)
            path = Path(shutil.move(str(path), str(target)))
        files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
        if not files or not all(p.stat().st_size for p in files):
            raise MusioError(f"{kind}: {path} is empty")
        level = f"  {done['lufs']:.1f} LUFS, {done['true_peak_dbtp']:.1f} dBTP" if "lufs" in done else ""
        print(f"{kind}: {path}{level}")
        if path.is_dir():
            for item in files:
                print("   ", item.relative_to(path))
        if "lufs" in done and done["lufs"] < -60:
            print("WARN the export is silent")
        if done.get("true_peak_dbtp", -9) > -0.35:
            print("WARN the master's built-in ceiling (-0.3 dB) is squashing the peaks: lower the loud tracks")


def parse_value(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


def options_first(argv):
    """argparse wants the options of `call` before its key=value list; people write them anywhere."""
    if not argv or argv[0] != "call":
        return argv
    options, rest, queue = [], [], argv[1:]
    while queue:
        word = queue.pop(0)
        if word.startswith("--"):
            options.append(word)
            if word in ("--song", "--json") and queue:
                options.append(queue.pop(0))
        else:
            rest.append(word)
    return ["call"] + options + rest


def main():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--launch", action="store_true", help="start Musio Studio if it isn't running")
    shared.add_argument("--download", action="store_true", help="allow sound downloads (ask the user first)")
    shared.add_argument("--song", help="stop if another song than this one is open")
    shared.add_argument("--save-open", action="store_true", help="allow saving the open song when switching")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subs = parser.add_subparsers(dest="command", required=True)

    def add(name, text):
        return subs.add_parser(name, help=text, parents=[shared])
    add("status", "is the app there, and which song is open")
    p = add("tools", "list the app's tools, or show some in full")
    p.add_argument("names", nargs="*")
    p = add("call", "call a tool: key=value (values are JSON or text) or --json")
    p.add_argument("tool")
    p.add_argument("args", nargs="*")
    p.add_argument("--json", help="arguments as a JSON object, or @file")
    p = add("song", "the open song, compact, with ids")
    p.add_argument("--notes", action="store_true")
    p = add("sounds", "search the installed sounds")
    p.add_argument("query")
    p.add_argument("--category")
    p.add_argument("--all", action="store_true", help="also those not downloaded or not owned")
    p = add("instrument", "a track's ranges, articulations and mics")
    p.add_argument("track_id")
    p = add("probe", "which notes of a track's patch sound, and how loud (for percussion)")
    p.add_argument("track_id")
    p.add_argument("--low")
    p.add_argument("--high")
    p = add("build", "make a new song from a JSON spec")
    p.add_argument("spec")
    p.add_argument("--title")
    add("check", "look for wrong notes, articulations and missing sounds in the open song")
    p = add("levels", "loudness of each track and of the mix")
    p.add_argument("--bar", type=float, default=1)
    p.add_argument("--bars", type=float, default=16)
    p = add("export", "export the open song in one or more formats")
    p.add_argument("formats", help="comma-separated: wav,mp3,stems,midi,musicxml,score_pdf,parts_pdf,video,copy_with_audio")
    p.add_argument("--name")
    p.add_argument("--to", help="folder to move the files into (default: the app's Exports folder)")
    p.add_argument("--force", action="store_true")
    p.add_argument("--allow-missing", action="store_true")
    o = parser.parse_args(options_first(sys.argv[1:]))
    studio = Studio(o.launch, o.download, o.save_open, o.song)
    if o.command == "status":
        song = studio.raw("get_song", {})
        print(f"Musio Studio answers, {len(studio.tools)} tools. Open: {song['name']} "
              f"({len(song['tracks'])} tracks, {'saved' if song.get('saved') else 'UNSAVED CHANGES'})")
    elif o.command == "tools":
        for name in o.names or studio.tools:
            if name not in studio.tools:
                raise MusioError(f"no tool {name}{hint(name, studio.tools)}")
            tool = studio.tools[name]
            if not o.names:
                print(f"{name}({', '.join(tool['inputSchema'].get('properties', {}))})")
            else:
                print(f"{name}: {tool['description']}\n{json.dumps(tool['inputSchema'])}\n")
    elif o.command == "call":
        args = {}
        if o.json:
            args = json.loads(Path(o.json[1:]).read_text() if o.json.startswith("@") else o.json)
        for pair in o.args:
            key, sep, value = pair.partition("=")
            if not sep:
                raise MusioError(f"write arguments as key=value, not {pair!r}")
            kind = studio.tools.get(o.tool, {}).get("inputSchema", {}).get("properties", {}).get(key, {}).get("type")
            args[key] = value if kind == "string" else parse_value(value)
        print(json.dumps(studio.call(o.tool, **args), ensure_ascii=False))
    elif o.command == "song":
        show_song(studio, o.notes)
    elif o.command == "sounds":
        args = {"query": o.query, "limit": 60}
        if o.category:
            args["category"] = o.category
        if not o.all:
            args["installed_only"] = True
        found = studio.call("search_sounds", **args)
        for item in found["instruments"]:
            print(sound_line(item))
        if found["matches"] > len(found["instruments"]):
            print(f"... {found['matches']} matches: narrow the query")
        if not found["instruments"]:
            print("nothing" + ("" if o.all else " installed; --all shows what could be downloaded"))
    elif o.command == "instrument":
        for _ in range(360):
            card = studio.card(o.track_id)
            if not str(card.get("status")).lower().startswith(("loading", "starting")):
                break
            time.sleep(0.5)
        print(f"{card['name']} ({card['collection']}) {card['status']}, now {card.get('current_articulation') or '-'}")
        for key in ("playable", "recorded"):
            if card.get(key):
                print(f"{key}: {card[key]['lowest']} to {card[key]['highest']}")
        for a in card.get("articulations", []):
            span = f" | only {a['playable']['lowest']} to {a['playable']['highest']}" if a.get("playable") else ""
            print(f"  {a['name']}: {a.get('type')} | {a.get('length', '')} | CC1: {a.get('dynamics', 'no layers')} | "
                  f"velocity: {a.get('velocity', '?')}{span}")
        if card.get("mics"):
            print("mics:", ", ".join(f"{m['name']}{' ON' if m['on'] else ''}"
                                     f"{'' if m.get('downloaded', True) else ' (not downloaded)'}" for m in card["mics"]))
    elif o.command == "probe":
        for pitch, level in probe(studio, o.track_id, o.low, o.high):
            print(f"{named(pitch):4} {pitch:3}  " + ("silent" if level is None else f"{level:6.1f} dB peak"))
    elif o.command == "build":
        build(studio, json.loads(Path(o.spec).read_text()), o.title)
        show_song(studio)
        print()
        return check(studio)
    elif o.command == "check":
        return check(studio)
    elif o.command == "levels":
        studio.wait()
        at, left = o.bar, o.bars
        while left > 0:
            part = studio.call("measure_mix", start_bar=at, bars=min(left, 16))
            if not part["tracks_playing"]:
                print(f"bars {at:g} on: silence")
                break
            print(f"bars {at:g} to {at + part['bars'] - 1:g}: mix {part['mix'].get('lufs', 0):.1f} LUFS, "
                  f"{part['mix'].get('true_peak_dbtp', 0):.1f} dBTP")
            for t in sorted(part["tracks_playing"], key=lambda t: -t["rms_db"]):
                print(f"  {t['rms_db']:6.1f} dB RMS {t['peak_db']:6.1f} peak  {t['name']}")
            at, left = at + 16, left - 16
    elif o.command == "export":
        export(studio, o.formats.split(","), o.name, o.to, o.force, o.allow_missing)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MusioError as problem:
        sys.exit(f"ERROR {problem}")
