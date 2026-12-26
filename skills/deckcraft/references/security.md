# Security posture

## What the skill runs

Only `deckcraft-cli` subcommands, headless, as the current user: `info`, `render`,
`convert`, `run`, `commands`, `describe`, and `mcp` over stdio. Nothing listens on a
network port, and no window opens.

## File roots

`deckcraft-cli mcp` takes `--automation-read-root DIR` and
`--automation-write-root DIR` (repeatable since 0.14.1; 0.13.1 allowed one each). With them, every file a command reads (open, pictures,
audio, video) must lie inside the read root and every file it writes (save, export)
inside the write root, links followed; anything else is refused (`automation path
rejected: outside the write roots …`). A kind left out grants none of its access.
The roots also keep the session off the person's open window, which a plain `mcp` may drive
since 0.21.0 (checked: roots refuse `--when-closed`, "the automation roots never use it").
`dk_build.py` and `dk_edit.py` always start `mcp` with roots: the common parent of the
input folders (outline, images, source deck) for reading and of the output folders for
writing, and they refuse a root as wide as `/` or `/Users`. The plain `run`, `convert`
and `render` subcommands read and write as the user who started them, so keep their
paths to the task's folders.

## No live-app bridge

DeckCraft 0.21.0 can be driven while it is open in two ways, both read from its help and not
exercised here:

- a plain `deckcraft-cli mcp` finds the open window by itself while AI agents are allowed in
  ArtCraft Launcher › Settings › AI agents; files then stay in the agent folders set there;
- the control port (`deckcraft --control PORT`, used by `deckcraft-cli app` and the deprecated
  `mcp --connect PORT`) requires the app's per-launch token since 0.21.0
  (`--control-token-file PATH`). Up to 0.20.0 it had **no authentication**.

`--automation-*-root` don't confine a running app. The skill ships no launcher or client for
either and never starts the app with a control port: cross-origin rejection and the stop path
this repository asks of a bridge (issues #32, #17, #22, #35) are not verified yet. If the user
runs a control port themselves, it should be on only while in use and stopped by quitting the
app; never print or pass on its token.

## Data handling

Presentations, images and exports stay local; nothing is uploaded.
