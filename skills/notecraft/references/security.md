# Security posture

## Headless (default)

- `notecraft-cli run/tree/check/search/import/mcp` read and write only the notebooks folder
  (and the paths named in parameters: `page.attach source`, `task.create folder`,
  `backup.now folder`, `export.write folder`, import sources). Nothing listens on the network.
- The default notebooks folder is the person's own (`~/Documents/NoteCraft`). The scripts
  need it named explicitly and refuse to write there without `--real`; back it up first
  with `nc_session.py --backup`.
- Since 0.0.43 an MCP session cannot reach paths outside the notebooks folder. `run` can, as the
  local person, and the scripts use it for those commands: pass only files and folders the
  user named.
- Imports only read their source; prove it with `nc_verify.py hash SRC --against`.
- Settings (`~/.config/notecraft/settings.toml`) hold the default format, recent notebooks
  and backup folder. In tests set `XDG_CONFIG_HOME` to a scratch folder.
- `export.prepare` lists `externalLinks` and `dependencies`: check them before sharing an
  export; pages can link to local files outside the notebook (export refuses those and
  symbolic links).

## Live app (not used by this skill)

The window is reached with `notecraft-cli open PATH --connect PORT` or
`notecraft-cli mcp --connect PORT` after starting the app with `notecraft --control 0`
(port chosen by the app; the CLI authenticates with `NOTECRAFT_CONTROL_KEY`). This was
not verified for 0.0.46; the 0.0.44 notes say a `--connect` session reconnects after the
window drops an idle connection (30 seconds). Only drive the person's open window when they ask for it, and
never leave a control port running: quit the instance you started.
