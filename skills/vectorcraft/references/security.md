# Security posture

## What the skill runs

Everything runs locally and headless. There are three kinds of process:

- **One-shot CLI calls:** `vectorcraft-cli run`, `convert`, `info` and `commands`.
  They read and write only the paths on their command line.
- **A session:** `vectorcraft-cli mcp --headless --automation-read-root R --automation-write-root W`.
  - It is a child process on stdio. It opens **no network port** and lives only as
    long as the script that started it, which closes its stdin on exit.
  - Every file the session's commands read must be under `R`, and every file they
    write must be under `W`. Links are followed before the check.
  - A root left out grants no access of that kind, as long as the other is given; with
    neither flag the session can read and write anywhere. Each flag may be given more
    than once; the scripts always pass one of each.
  - The scripts default both roots to the narrowest directory that holds the inputs
    and outputs: the current directory for `vc_session.py`, or a root given with
    `--root`/`--read-root`/`--write-root`.
- **No app process.** The desktop app is never launched.

## Why there is no live-app bridge

VectorCraft can expose a running app for remote control:

- `vectorcraft --control PORT` (or `VECTORCRAFT_CONTROL_PORT`) starts a localhost
  JSON-lines server.
- `vectorcraft-cli mcp --connect ADDR` bridges to it. Since 0.25.3 the help marks
  `--connect` **deprecated** (to be removed) and names `VECTORCRAFT_CONTROL_TOKEN` for
  it; that token path was not verified here.
- Since 0.25.3, plain `vectorcraft-cli mcp` without `--headless` sends every tool call
  to the **open VectorCraft window** while the person lets AI agents use it
  (Preferences › AI Integrations, or ArtCraft Launcher › Settings › AI agents when the
  suite's AI-MCP flag is on), found through a connection file the window publishes (no port
  or token to configure). Its files stay in the agent folders set in Preferences › AI
  Integrations (default `Documents/ArtCraft/Agents/VectorCraft`; the `agent_folders`
  tool names them). `--when-closed launch|headless|error` picks what happens when
  agents are allowed but the app is closed. Otherwise the call runs in a windowless
  session, which is **unconfined** when no automation root was given (verified:
  `agent_folders` reports `unrestricted: true`).

Treat the `--control` port as open: any local process that can reach it can run any of
the 1719 commands. The app does offer `--automation-read-root` and
`--automation-write-root` to confine its file access, but that is not authentication.
The window route is the person's switch, not the skill's; the scripts always pass
`--headless` with both roots, so they never reach an open window.

This repo's bridge rules require four things of a live bridge:

- token authentication (#32);
- rejection of cross-origin or browser-originated requests (#17);
- a documented posture (#22);
- an explicit stop path (#35).

The first two can't be met on top of an unauthenticated port, so this skill ships no
launcher for it. It also always passes `--headless`, so a port someone else opened, or
a window with AI agents turned on, is never used by accident.

If the user explicitly wants to watch edits live, point them at the app's AI
Integrations switch (0.26.0, not verified by this skill) or, for the deprecated port, tell
them all of the following:

- the port is unauthenticated while it is open;
- the app should be started with both automation roots set to a scratch folder;
- the port should be closed by quitting the app when they're done.

Leave starting it to them. Once VectorCraft documents its token auth and it is verified,
a `vc_live.py` would be justified (a MINOR version bump of this skill).

## Data handling

- The originals are never written:
  - `vc_batch.py` refuses an output folder inside the input folder.
  - `vc_build.py`, `vc_variants.py` and `vc_batch.py` refuse to overwrite existing
    outputs without `--overwrite`.
  - `vc_variants.py` refuses `--save-template` equal to the template.
- `--replace-lossy` (convert writing over a lossily read input) needs the user's
  explicit consent.
- Nothing is sent over the network.
