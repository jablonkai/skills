# Security posture

## What the skill runs

The skill runs only `solidcraft-cli` subcommands, headless, as the current user:
`eval`, `run`, `script`, `snapshot`, `commands`, and `mcp --headless` over stdio. Nothing
listens on a network port (the scripts never pass `mcp --http`) and no window opens. Designs, parts and renders stay on the
machine.

## File access

`sc_run.py`, `sc_params.py` and `sc_commands.py` start `mcp --headless --param-check
strict`. Each `--allow-path` is one folder of the task: the input's folder and the output
folders, and since 0.79.0 the scripts add `--require-allow-path`, so a server without a folder limit
does not start; `sc_commands.py`, which needs no files, allows only an empty temp folder.
The server also always allows the open design's folder, its own temp folder and
SolidCraft's recovery folder, and refuses any other path. The skill never passes
`--allow-any-path`. The plain `eval`, `run` and `snapshot` subcommands read and write as
the user, so keep their paths to the task's folders.

**Without `--allow-path`, an MCP server since 0.79.0 can read, write and delete in every folder the user
can** (reproduced: a save to an unrelated folder works; 0.78.0 refused it with "outside the folders
this agent may use"). `--allow-any-path` also cancels an `--allow-path` beside it. This applies to the
plain `solidcraft-cli mcp` entry described [below](#config-the-app-writes) too, and to agents
used in the app's Assistant, which the *Allowed folders* preference no longer limits (vendor notes).
To limit such an entry, add `--allow-path DIR` to its arguments: it is the user's config, so
propose it and change it only when asked.

The scripts never overwrite their input. They refuse existing outputs unless given
`--overwrite`, and they check the input's hash before and after.

## The running app (optional live route)

SolidCraft's own control channel serves a running app to `solidcraft-cli mcp --connect`
and `--connect` on other subcommands. It starts when the app is launched with
`--control PORT`, or with *Settings › Assistant › Let AI agents connect*. These checks
were made against 0.29.0:

- **Loopback only:** it listens on 127.0.0.1 (27878 by default, or the next free port).
- **Token auth:** every request must carry a token made fresh at every start, in
  `~/Library/Application Support/SolidCraft/control/PORT.token` with mode `0600`. A
  request with no token or a wrong one gets `unauthorized`. `mcp --connect` reads the file
  itself when it runs as the same user. Never print, log or pass the token to anyone; it
  stays out of reports and out of prompts to delegate tools. (#32)
- **Browser requests are rejected.** The channel speaks JSON lines, not HTTP. An HTTP
  request, such as a web page's cross-origin `fetch`, gets one JSON `unauthorized` line
  back, not an HTTP response, so a page cannot read it (0.25.0 closed the connection with
  no reply). It could not carry the token anyway. (#17)
- **Stop path:** quitting the app closes the port. A control channel the skill opened
  for a task (`SolidCraft --control PORT`) is quit when the task ends. (#35) The
  `PORT.token` file can stay behind after a normal quit. It keeps mode `0600`, opens
  nothing once the port is closed, and the next start writes a fresh token.

The skill ships **no bridge of its own** and prefers headless work. It uses the live
route only when the user wants changes made in their open design, and asks before any
`open` or `new_design`, because those discard the app's unsaved work.

## Config the app writes

*Preferences › Assistant › Add SolidCraft to AI apps* (renamed in 0.60.2; unticking it
removes the entries that run `solidcraft-cli mcp`), and `solidcraft-cli mcp
setup`, add a `solidcraft` MCP entry to the AI clients the app finds: Claude Code, Claude
Desktop, Cursor, OpenCode and others. They back up each file first. The skill never runs
`mcp setup` unless asked, and it mentions this when it finds such an entry. (#22)

That entry is a plain `solidcraft-cli mcp` (stdio, no `--headless`). The client starts
one copy for every session, so one `solidcraft-cli mcp` process per open session shows
in `ps`. Each copy runs until its session ends. It is not started by the skill and is
not a leak. To stop the per-session server for good, remove the entry, but only when
the user asks: for Claude Code, run `claude mcp remove solidcraft -s user` (the entry
lives in `~/.claude.json`, under `mcpServers`). `solidcraft-cli mcp setup` puts it back.

## Processes the skill starts

Each script starts one `solidcraft-cli mcp --headless` child (the app's copy shows in `ps` as
`SolidCraft --cli mcp --headless …`; check with `pgrep -ifl 'solidcraft.*mcp --headless'`) and stops it before it
exits, on success, on an error, on Ctrl-C, SIGTERM or SIGHUP, and at interpreter exit.
The order is EOF on stdin, then terminate, then kill (`sclib.Session.close`). A script
killed with SIGKILL cannot clean up, but its child gets EOF on stdin and exits on its
own once its current call ends. Checked against 0.80.0:
no headless server was left after success, an error, Ctrl-C, SIGTERM or SIGKILL.
