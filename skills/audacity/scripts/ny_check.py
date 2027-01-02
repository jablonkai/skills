#!/usr/bin/env python3
"""Check a Nyquist plug-in (.ny) without opening Audacity, and optionally install it.

  ny_check.py effect.ny [--install]

Finds the mistakes Audacity does not report when loading: unbalanced parentheses, wrong headers,
bad controls. Then asks the installed Audacity whether it accepts the file, in a throw-away
profile. It does not run the code on audio: for that use the effect once in Audacity.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

KINDS = {"int": 7, "float": 7, "real": 7, "int-text": 7, "float-text": 7, "string": 5, "choice": 4, "time": 7, "file": 6, "text": 0}
TYPES = {"process", "generate", "analyze", "tool"}


def code_only(text):
    """Blank out comments and strings, keeping line numbers."""
    keep = lambda m: re.sub(r"[^\n]", " ", m.group(0))
    return re.sub(r'"(?:\\.|[^"\\])*"|;[^\n]*|#\|.*?\|#|#\\.', keep, text, flags=re.S)


def unfinished(text):
    bare = re.sub(r'"(?:\\.|[^"\\])*"', "", text, flags=re.S)
    return '"' in bare or bare.count("(") > bare.count(")")


def tokens(text):
    """Arguments of a $control line: quoted strings, (...) groups and words."""
    parts, depth, current = [], 0, ""
    for piece in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+|\s+', text):
        depth += (piece == "(") - (piece == ")")
        if depth == 0 and piece.isspace():
            continue
        current += piece
        if depth == 0:
            parts.append(current)
            current = ""
    return parts


def check(text):
    problems, names = [], []
    lines = text.splitlines()
    if not lines or not re.match(r"[;$]nyquist plug-?in\s*$", lines[0].strip()):
        problems.append("line 1 must be: $nyquist plug-in")
    header, body, number = {}, list(lines), 0
    while number < len(lines):
        line = lines[number]
        number += 1
        found = re.match(r"[;$](\w[\w-]*)\s*(.*)$", line)
        if not found or (line[0] == ";" and found.group(1) not in ("version", "type", "name", "control", "codetype")):
            continue
        first, statement = number, found.group(2)
        body[number - 1] = ""
        if line[0] == "$":                  # $ statements run on until quotes and parentheses close
            while number < len(lines) and unfinished(statement):
                if not lines[number].startswith(";"):
                    statement += "\n" + lines[number]
                body[number] = ""
                number += 1
        key, rest = found.group(1), statement.strip()
        header.setdefault(key, rest)
        if key != "control":
            continue
        parts = tokens(rest)
        if "text" in parts[:2]:
            continue
        if len(parts) < 3:
            problems.append("line %d: a control needs at least a variable, a label and a type" % first)
            continue
        kind = parts[2]
        names.append(parts[0].lower())
        if kind not in KINDS:
            problems.append("line %d: unknown control type %r (use %s)" % (first, kind, ", ".join(sorted(KINDS))))
        elif len(parts) < KINDS[kind]:
            problems.append("line %d: a %s control needs %d fields, found %d" % (first, kind, KINDS[kind], len(parts)))
        elif kind in ("int", "float", "real"):
            try:
                default, low, high = (float(parts[i]) for i in (4, 5, 6))
                if not low <= default <= high:
                    problems.append("line %d: default %g is outside %g..%g" % (first, default, low, high))
            except ValueError:
                pass
    for key in ("version", "type", "name"):
        if key not in header:
            problems.append("header $%s is missing" % key)
    if header.get("version", "4") not in ("4", "5"):
        problems.append("use $version 4 or 5: older versions see the audio as `s`, not *track*")
    if header.get("type") and header["type"].split()[0] not in TYPES:
        problems.append("$type is one of %s" % ", ".join(sorted(TYPES)))

    code, depth = code_only("\n".join(body)), 0
    for number, line in enumerate(code.split("\n"), 1):
        for char in line:
            depth += (char == "(") - (char == ")")
            if depth < 0:
                return problems + ["line %d: one ')' too many" % number]
    if depth:
        starts = [i for i, line in enumerate(code.split("\n"), 1) if line.startswith("(")]
        problems.append("%d '(' never closed (top-level forms start at lines %s)" % (depth, ", ".join(map(str, starts[-5:]))))
    lowered = code.lower()
    for name in names:
        if not re.search(r"(?<![\w*-])%s(?![\w*-])" % re.escape(name), lowered):
            problems.append("control %r is never used" % name)
    if header.get("type", "").startswith("process") and "*track*" not in lowered:
        problems.append("a process effect should read *track*")
    return problems


def ask_audacity(path):
    apps = sorted(glob.glob("/Applications/Audacity*.app/Contents/MacOS/audacity"))
    if not apps:
        return None
    with tempfile.TemporaryDirectory(prefix="ny-") as profile:
        out = os.path.join(profile, "result.json")
        env = dict(os.environ, HOME=profile, CFFIXED_USER_HOME=profile)
        done = subprocess.run([apps[-1], "--register-audio-plugin", os.path.abspath(path), "--register-audio-plugin-out", out],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        if done.returncode or not os.path.exists(out):
            return "Audacity does not recognise the file as a plug-in (exit %d)" % done.returncode
        with open(out, encoding="utf-8") as handle:
            plugin = json.load(handle)["plugins"][0]
        return "" if plugin.get("state") == "Validated" else "Audacity reports state %s" % plugin.get("state")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plugin")
    parser.add_argument("--install", action="store_true", help="copy to Audacity's Plug-Ins folder when clean")
    args = parser.parse_args()
    try:
        with open(args.plugin, encoding="utf-8") as handle:
            problems = check(handle.read())
    except OSError as error:
        problems = [str(error)]
    verdict = ask_audacity(args.plugin) if not problems else ""
    if verdict:
        problems.append(verdict)
    for problem in problems:
        print("PROBLEM " + problem)
    if problems:
        return 1
    print("ok: header, controls and parentheses" + (", not checked with Audacity (not installed)" if verdict is None else
                                                    ", accepted by Audacity"))
    if args.install:
        folder = os.path.join(os.environ.get("AUDACITY_HOME") or os.path.expanduser("~"),
                              "Library/Application Support/Audacity/Audacity4/Plug-Ins")
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, os.path.basename(args.plugin))
        if os.path.exists(target) and not os.path.samefile(target, args.plugin):
            print("replacing %s" % target)
        shutil.copyfile(args.plugin, target)
        print("installed %s. Quit and reopen Audacity to load it." % target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
