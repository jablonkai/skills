#!/usr/bin/env python3
"""Run JavaScript inside a running Audacity 4 on macOS and get the result back.

  au_live.py install                 put the bridge macro into Audacity (then restart Audacity)
  au_live.py status                  is it running, is the bridge there, which project is open
  au_live.py run job.js [--arg k=v]  run a job; its return value is printed as JSON
  au_live.py run -c 'return Project.totalTime()'
  au_live.py save                    File > Save, for a project that already has a file
  au_live.py uninstall

Audacity 4.0 has no remote control, so the bridge is an ordinary macro extension: the job is
written next to it, its entry in the Tools menu is pressed through macOS accessibility, and
the answer comes back through Audacity's log. The window does not need to be in front.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from urllib.parse import unquote

TITLE = "Agent bridge"
MANIFEST = {
    "uri": "musescore://extensions/agent-bridge", "type": "macros", "title": TITLE, "version": "1.0.0", "apiversion": 2,
    "description": "Runs the job file a coding agent places next to this macro.",
    "actions": [{"code": "run", "title": TITLE, "path": "main.js", "func": "main", "ui_context": "Any"}]}
MAIN = """const Project = require("Audacity.Project");
const Log = require("MuseApi.Log");
function send(id, body) {
    const text = encodeURIComponent(JSON.stringify(body));
    const size = 4000, parts = Math.max(1, Math.ceil(text.length / size));
    for (let i = 0; i < parts; i++) {
        Log.info("AGENT-BRIDGE " + id + " " + i + " " + parts + " " + text.substr(i * size, size) + " END");
    }
}
function main() {
    const job = require("./job.js");
    if (!job || !job.id) { send("none", {error: "job.js is missing or has a syntax error"}); return; }
    try {
        const value = job.run(Project, Log, job.args);
        send(job.id, {value: value === undefined ? null : value});
    } catch (error) {
        send(job.id, {error: String(error), line: error.lineNumber});
    }
}
"""


class LiveError(Exception):
    pass


def home():
    return os.environ.get("AUDACITY_HOME") or os.path.expanduser("~")


def data_dir():
    return os.path.join(home(), "Library/Application Support/Audacity/Audacity4")


def bridge_dir():
    return os.path.join(data_dir(), "extensions", "agent-bridge")


def script(source):
    done = subprocess.run(["osascript", "-e", source], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if done.returncode:
        error = done.stderr.decode().strip()
        if "assistive" in error or "-25211" in error or "-1719" in error and "UI elements" in error:
            raise LiveError("macOS blocks UI scripting. The user must allow the terminal app in System Settings >"
                            " Privacy & Security > Accessibility")
        raise LiveError(error)
    return done.stdout.decode().strip()


def pid():
    if os.environ.get("AUDACITY_PID"):
        return int(os.environ["AUDACITY_PID"])
    found = subprocess.run(["pgrep", "-f", r"/Audacity[^/]*\.app/Contents/MacOS/audacity"], stdout=subprocess.PIPE)
    ids = found.stdout.decode().split()
    if not ids:
        raise LiveError("Audacity is not running (start it with: open -b org.audacityteam.Audacity4)")
    return int(ids[0])


def tell(body):
    return script('tell application "System Events" to tell (first process whose unix id is %d)\n%s\nend tell' % (pid(), body))


def has_menu():
    """The bridge's entry is found by title in any menu: menu names follow the UI language."""
    return tell('repeat with b in menu bar items of menu bar 1\nif exists menu item "%s" of menu 1 of b then return "yes"\n'
                'end repeat\nreturn "no"' % TITLE) == "yes"


def locked():
    state = subprocess.run(["ioreg", "-n", "Root", "-d1"], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
    return re.search(r'"CGSSessionScreenIsLocked"\s*=\s*Yes', state) is not None


def press(tries=10):
    answer = tell('repeat with b in menu bar items of menu bar 1\nif exists menu item "%s" of menu 1 of b then\n'
                  'set m to menu item "%s" of menu 1 of b\nif not (enabled of m) then return "disabled"\nclick m\n'
                  'return "ok"\nend if\nend repeat\nreturn "missing"' % (TITLE, TITLE))
    if answer == "missing" and locked():
        raise LiveError("the screen is locked: macOS hides the menus then. Ask the user to unlock it")
    if answer == "missing" and tries > 1:      # right after the start the menus are not complete yet
        time.sleep(0.5)
        return press(tries - 1)
    if answer == "missing":
        raise LiveError("the bridge is not in the Tools menu: run install, then quit and reopen Audacity")
    if answer == "disabled":
        raise LiveError("the bridge is greyed out: a dialog is open in Audacity, or it is recording")


def windows():
    return tell('set o to ""\nrepeat with w in windows\nset o to o & (name of w as text) & linefeed\nend repeat\nreturn o').splitlines()


def current_log():
    """The log this very process writes: other Audacity processes leave newer files next to it."""
    held = subprocess.run(["lsof", "-a", "-p", str(pid()), "-Fn"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    logs = [x[1:] for x in held.stdout.decode().splitlines() if x.startswith("n") and x.endswith(".log") and "/logs/" in x]
    logs = logs or glob.glob(os.path.join(data_dir(), "logs", "*.log"))
    if not logs:
        raise LiveError("no Audacity log in %s" % data_dir())
    return max(logs, key=os.path.getmtime)


def run_job(body, arguments, timeout):
    if not os.path.isdir(bridge_dir()):
        raise LiveError("the bridge is not installed: run install, then quit and reopen Audacity")
    job = uuid.uuid4().hex[:12]
    with open(os.path.join(bridge_dir(), "job.js"), "w", encoding="utf-8") as handle:
        handle.write("exports.id = %s; exports.args = %s; exports.run = function(Project, Log, ARGS) {\n%s\n};\n" % (
            json.dumps(job), json.dumps(arguments), body))
    log = current_log()
    mark = os.path.getsize(log)
    press()
    deadline, parts = time.time() + timeout, {}
    while time.time() < deadline:
        with open(log, "rb") as handle:
            handle.seek(mark)
            text = handle.read().decode("utf-8", "replace")
        for line in text.splitlines():
            if "AGENT-BRIDGE none " in line:
                cause = [x.split("|")[-1].strip() for x in text.splitlines() if "ERROR" in x]
                raise LiveError("the job did not load (syntax error?): " + " ".join(cause)[-500:])
            if "AGENT-BRIDGE %s " % job in line and " END" in line:
                _, index, total, data = line.split("AGENT-BRIDGE ", 1)[1].split(" ")[:4]
                parts[int(index)] = data
                if len(parts) == int(total):
                    return json.loads(unquote("".join(parts[i] for i in range(int(total)))))
        time.sleep(0.1)
    raise LiveError("no answer in %d s; windows: %s. Look for an open dialog" % (timeout, ", ".join(windows())))


def install():
    os.makedirs(bridge_dir(), exist_ok=True)
    with open(os.path.join(bridge_dir(), "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(MANIFEST, handle, indent=1)
    with open(os.path.join(bridge_dir(), "main.js"), "w", encoding="utf-8") as handle:
        handle.write(MAIN)
    print("installed in %s. Quit and reopen Audacity once to load it." % bridge_dir())


def save():
    """Press the File menu entry whose shortcut is plain Cmd+S."""
    answer = tell('repeat with m in menu items of menu 1 of menu bar item 3 of menu bar 1\ntry\n'
                  'if (value of attribute "AXMenuItemCmdChar" of m) is "S" and '
                  '(value of attribute "AXMenuItemCmdModifiers" of m) is 0 then\nif not (enabled of m) then return "clean"\n'
                  'click m\nreturn "ok"\nend if\nend try\nend repeat\nreturn "missing"')
    if answer == "missing":
        raise LiveError("no Save entry found in the File menu")
    print("nothing to save" if answer == "clean" else "saved; windows: " + ", ".join(windows()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("install", "uninstall", "status", "run", "save"))
    parser.add_argument("job", nargs="?")
    parser.add_argument("-c", dest="code", help="inline job body")
    parser.add_argument("--arg", action="append", default=[], metavar="KEY=VALUE", help="available as ARGS.KEY (text)")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.command == "install":
            install()
        elif args.command == "uninstall":
            shutil.rmtree(bridge_dir(), ignore_errors=True)
            print("removed; the menu entry disappears after Audacity restarts")
        elif args.command == "status":
            print(json.dumps({"pid": pid(), "windows": windows(), "bridge_installed": os.path.isdir(bridge_dir()),
                              "bridge_loaded": has_menu()}, ensure_ascii=False))
        elif args.command == "save":
            save()
        else:
            if args.code is None and not args.job:
                raise LiveError("give a job file or -c CODE")
            body = args.code
            if body is None:
                with open(args.job, encoding="utf-8") as handle:
                    body = handle.read()
            answer = run_job(body, dict(a.split("=", 1) for a in args.arg), args.timeout)
            if "error" in answer:
                raise LiveError("%s (job line %s)" % (answer["error"], (answer.get("line") or 2) - 2))
            print(json.dumps(answer["value"], ensure_ascii=False, indent=1))
    except (LiveError, subprocess.TimeoutExpired) as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
