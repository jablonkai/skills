# Security posture

## What the skill runs

Only `figcraft-cli` subcommands, headless, as the current user: `info`, `export`, `convert`,
`render`, `run`, `commands`, and `mcp --headless` over stdio. Nothing listens on a network
port. `--headless` matters: without it, `mcp` hands calls to the open app (starting it)
when the ArtCraft Launcher's AI agents switch is on.

## File roots

`figcraft-cli` subcommands and `mcp` take `--automation-read-root DIR` and
`--automation-write-root DIR` (repeatable; the folders must exist). With roots given,
reads are allowed only inside a read or write root and writes only inside a write root;
everything else is refused (`automation path rejected`). Without them a subcommand reads
and writes as the user who started it.

`fc_session.py`, `fc_build.py` and `fc_verify.py doc` always start `mcp` with roots:
`--root` (default the current directory, or the spec's folder for `fc_build.py`) for both,
or separate `--read-root` / `--write-root`. Keep roots as narrow as the task allows — the
folder with the inputs and the output folder, not `$HOME`.

## No live-app bridge

The desktop app can be started with `figcraft --control PORT` and attached to with
`figcraft-cli mcp --attach PORT` (deprecated since 0.20.0). In 0.21.0 `mcp --help` and the app's usage line
(`figcraft [--control PORT] [--automation-read-root DIR]… [--automation-allow-server URL]…`) still show **no token or key**
option. The 0.21.0 app binary does carry a token handshake (`… control channel
needs its token: send "token" with the first request, read from the token file the app
wrote`; the 0.21.0 CLI binary does not contain that text), but that was only read from the binary: the app was not started, and the
`docs/control-protocol.md` it points to is not shipped. Until the handshake is verified
live against this repository's bridge rules (token auth, cross-origin rejection, a
documented stop path), treat the port as open to any local process that can reach it —
it could drive the app and, within the app's roots, read and write files. The skill
ships no launcher or client for it and never starts the app with `--control`.

If the user runs a controlled app themselves, the confinement comes from the roots the
app was started with (`--attach` refuses its own root flags). Once the token
handshake is verified, a live bridge can be added as a MINOR version.

## Data handling

Designs and fonts stay local; nothing is uploaded. `plugin publish` (sends a plugin to a
figcraft-server) and library publishing commands are outside this skill's scope.
