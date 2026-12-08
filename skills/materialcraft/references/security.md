# Security and the live app (0.5.0)

## Headless (what this skill uses)

`materialcraft-cli` subcommands read the files named on the command line and write the
outputs named there (`-o`, `save`, `export DIR`, `render OUT`, `publish OUT`, `file.exportMaterial path`).
Nothing listens on a port. `file.sendToTextureCraft` writes into
`~/Documents/TextureCraft/library` — the user's TextureCraft shelf — so run it only when
asked. `.sbs` packages are XML and `.mcmat` files (version 3) are zips of a JSON stub and the source `.sbs`; a package
from someone else can embed bitmaps (`file.importBitmap`) and function graphs (a fixed op set,
no scripting), but no code.

## `mcp` and `serve`

- `materialcraft-cli mcp` runs an MCP server on stdio. When the user has turned on Edit >
  Preferences > AI Agents > Let AI agents use this window, every call goes to the **open window**
  and files are read and saved only in that page's agent folders
  (`Documents/ArtCraft/Agents/MaterialCraft` by default). While the app is closed, that page (or
  `--when-closed launch|headless|error`) decides. `--headless` forces a session without a window
  with file access only below `--read-root` / `--write-root`; set both to the project folder.
- `materialcraft-cli serve` speaks JSON lines (`{"id", "method", "params"}`) on stdio, or on
  `127.0.0.1:PORT` with a token when given `--port`. Any local process that has the token
  can drive the engine with your file permissions; keep the token out of logs and stop the
  server (Ctrl-C / kill the process) when done.

## Driving the running app

In 0.5.0 the live route is `mcp` without `--headless`, gated by the app's own AI Agents
preference: no port and no token. Use it only when the user wants their open, unsaved document
changed; it edits the live session, including undo history. It acts on whatever window is open,
so confirm which document that is first.

The older route, `materialcraft --control PORT` with `materialcraft-cli mcp --bridge PORT --token
T`, is deprecated and goes away in the next release. If you still use it: bind to `127.0.0.1`
with a fresh random token, never expose the port beyond localhost, and stop the app's control
channel and the bridge afterwards.

The headless route covers every task in this skill, so prefer it: work on a copy, show the
result, and let the user open it.
