# Security posture

## What the skill runs

Everything is local and headless:

- **One-shot CLI calls:** `cadcraft-cli run`, `convert`, `info`, `sample`, `commands`.
  They read and write only the paths on their command line.
- **A session:** `cadcraft-cli mcp --headless`. It is a child process on stdio,
  opens **no network port**, and lives only as long as the script that started it
  (closing its stdin ends it — that is the stop path, #35). `cclib.Session` checks the
  server's instructions say "headless" and refuses otherwise.
- **No app process.** `/Applications/CADCraft.app` is never launched.

The one-shot CLI calls have no file-root confinement in CADCraft 0.22.1, so the scripts
confine themselves. (The engine only limits xref and data-link paths *stored in a
drawing* to this computer or the drawing's share — see [gotchas.md](gotchas.md); paths
passed to commands are used as given.)

Since 0.21.0 the headless session can be confined by the CLI itself:
`cadcraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR`. Reproduced
on 0.22.1:
`open` outside the read root, and `save`, `saveas` and `render` outside the write root
(the read root included), fail with `automation path rejected: outside the … root` and
write nothing. `cclib.Session` does not pass these flags yet — the scripts' own checks
below still do the confining — so add them when you start a session by hand.

- `cc_session.py` rejects any path outside `--root` (default: the current directory)
  and refuses to save over a drawing it opened.
- `cc_build.py`, `cc_titleblock.py` and `cc_batch.py` refuse to overwrite existing
  outputs without `--overwrite`, and never write to their inputs.
- `cc_batch.py` refuses an output folder inside the input folder and hashes every input
  before and after.

The `lisp` and `appload` commands run arbitrary AutoLISP inside the engine. Don't run
LISP the user didn't write or ask for.

## Why there is no live-app bridge

The app can be remote-controlled: started with `--control PORT` (or
`CADCRAFT_CONTROL_PORT`), it listens for commands, and
`cadcraft-cli mcp --connect 127.0.0.1:PORT [--lazy] [--launch]` bridges to it
(`--launch` starts the app). The port binds `127.0.0.1` and speaks JSON lines, with no
file roots (the automation roots are headless only): an authenticated client can run any of the ~495 commands, including LISP and
file writes. It closes a connection at the first line that is not a JSON request — an
HTTP request line included — and bounds idle time, blocked writes and queued requests.

Since **0.12.0** (storytold/cadcraft#1844) the server issues a 256-bit per-session token
at startup, stores it owner-only (`0600`) as `cadcraft-control-<port>.token` in the
per-user runtime directory, and rejects any request without it before dispatch; the
`--connect` bridge reads that file itself. This was taken from the release notes and the
PR, not reproduced here — the skill never starts the app.

Since **0.22.1** there is a second route: plain `cadcraft-cli mcp` finds and drives the **open
CADCraft window** by itself while the person has agents turned on in ArtCraft Launcher ›
Settings › AI agents, and `--connect` is deprecated. This comes from `mcp --help` and the
release notes, not reproduced here. It is the person's switch, not the skill's: the scripts
pass `--headless`, so they never reach an open window even with the switch on.

This repo's bridge rules require token authentication (#32), rejection of cross-origin
requests (#17), a documented posture (#22, this file) and a stop path (#35). 0.12.0 makes
#32 achievable, but the skill still ships no launcher and never passes
`--connect`/`--launch`: every job it covers runs headless, and a live bridge would need
its own stop path and tests against a running app.

If the user explicitly wants to watch edits happen live, point them at the Launcher's AI
agents switch (not verified by this skill). For the deprecated control port, tell them: it is open
until they quit the app, it binds 127.0.0.1 only, and anyone who can read their token
file can drive it. Leave starting it to them. A bridge script would be a MINOR version
bump of this skill.
