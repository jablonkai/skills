# The running app and MCP

The headless CLI is the default. Use these only when the user wants to watch the
edits in PdfCraft's window, or wants PdfCraft's tools as an MCP server.

## Driving a running app (`ui --control`)

PdfCraft's own control channel. This skill ships no bridge of its own.

The app takes `--control PORT` plus `--control-token-file FILE` (exactly 64 hex
characters, mode 600; the app writes one itself if the file doesn't exist), and
`pdfcraft-cli 0.23.2 ui` takes the same pair, so no control file is needed. (Up
to 0.22.0 both sides used `--control FILE`, a `{pid, port, token}` JSON; since
0.23.0 a file path is rejected with `expected a port`.)

```sh
umask 077                                    # the token stays private
T=$PWD/pdfcraft-token.txt; PORT=47831
python3 -c 'import secrets; print(secrets.token_hex(32), end="")' > "$T"
/Applications/PdfCraft.app/Contents/MacOS/PdfCraft --control $PORT --control-token-file "$T" &
ui() { bash $S/pf.sh ui --control $PORT --control-token-file "$T" "$@"; }
until ui state >/dev/null 2>&1; do sleep 0.5; done       # opens the window
ui open path="$PWD/report.pdf"
ui commands                                  # menu commands, enabled state
ui command id=page.rotate
ui command id=file.save                      # saves in place: work on a copy
ui quit                                      # stop path
rm -f "$T"
```

- Pick a fixed free port. `--control 0` takes any free port but reports it nowhere
  (not on stdout, not in the log), so it has to be dug out with
  `lsof -nP -a -p <pid> -iTCP -sTCP:LISTEN`.
- `ui` refuses a token file that group or others can read (`control token file
  is readable by group or others (mode 644)`, exit 1; checked on 0.23.2), hence
  the `umask 077`.
- The token can also come from `--control-token TOKEN`, or the
  `PDFCRAFT_CONTROL_TOKEN_FILE` / `PDFCRAFT_CONTROL_TOKEN` environment variables.
  Without one, `ui` stops with `bridge mode needs --control-token…`.
- **`screenshot --out FILE` writes the PNG** (the reply's `base64` then reads
  `written to FILE`, next to `mime`, `width`, `height`, `pixels_per_point`).
  Without `--out` the reply carries the image as base64.
  A call can hang and fail after 60 s with `timeout: no reply in 60s … the app was
  not drawing frames` (seen while the window was not in front). Bring the app to
  the front and retry:
  `osascript -e 'tell application "System Events" to set frontmost of (first process whose unix id is '$(pgrep -x PdfCraft)') to true'`.
- **Save before `quit`.** With unsaved changes it answers
  `{"needs_confirmation": true, "quitting": false}` and the app stays open waiting
  for an answer in the window, so a scripted run never ends until someone
  answers it or the process is killed. It can be answered by script: `state` then
  shows `close_prompt: true`, and `inspect` lists the prompt, whose three
  `Button` widgets are, in 0.23.1 (last checked live), **Don't Save, Cancel, Save** in that order
  (0.22.0 listed Save, Cancel, Don't Save). `click id=<id>` on Don't Save
  answers `null` and the app is gone within about a second; check with
  `pgrep -x PdfCraft`. Button labels follow the app's UI language (Hungarian:
  Nincs mentés, Mégse, Mentés), and the order has changed between versions, so
  read the labels from `inspect` before clicking rather than trusting a position.
  With nothing unsaved, `quit` answers
  `{"needs_confirmation": false, "quitting": true}` and exits.
- **Killing the app with unsaved changes can leave a Recovery dialog for the next
  start** (seen in 0.22.0; on 0.23.1 a `kill -9` six seconds after an unsaved
  rotate left none). If it shows, `state` has `dialog: "Recovery"`, and an `open`
  stays in `pending_opens` (`active` stays null, every page command is "disabled
  right now") until it is answered. Find its two buttons (Discard, Restore) with
  `inspect` and `click id=…` Discard.

- Methods (last checked live on 0.23.1): `state`, `inspect`, `click`, `focus`, `move`, `release`,
  `wheel`, `key`, `type`, `ime`, `drop`, `capsLock`, `dialog.*`, `pick`, `window`,
  `dock.apply`, `dock.reset`, `panel`, `resize`, `quit`, `command`, `commands`,
  `set`, `open`, `screenshot`. There is no `drag` any more. An unknown method
  answers `unknown method "ui.x"` with this list, exit 1.
- `click` and `focus` take one of `id=` (from `inspect`) or `label=`, not both.
  A label that is not on screen is an error (`no widget labelled …`).
- `open` returns `pending: true`. Poll `state` until `active` is non-null
  (it carries `doc`, `page`, `zoom_percent`) before sending commands.
- `command id=<registry id>` runs a menu command on the active document
  (`{"ran": "page.rotate"}`; an unknown id is an `unknown command` error).
  `pf_tool.py --commands WORD` lists the ids.
- **Security posture:** the app listens on `127.0.0.1` only and takes the token
  from the token file you wrote (`umask 077` keeps it at mode 600). `ui` sends
  the token. It is a raw TCP protocol, not HTTP, so a browser page can't reach it
  cross-origin. Anyone who can read the file can drive the app, so keep it in a
  private folder and delete it after `quit`. Prefer the token file to
  `--control-token`, which puts the token on the command line.
- Verify the result from the saved file with the usual read-back (`pf_verify.py`).
  A screenshot only shows the window.

## MCP server

```sh
bash $S/pf.sh mcp --compact \
     --automation-read-root "$PWD/in" --automation-write-root "$PWD/out"
```

- stdio MCP server with the same 217 tools. `--compact` lists 17 tools: a core set of 15 plus
  `tool_search` and `tool_call`.
- `--automation-read-root` / `--automation-write-root` confine what the tools
  may open and write (links followed). **A root left out grants no access of
  that kind.** That is the sandboxed option when an MCP client, not this skill,
  is in control. `--root DIR`, when also given, applies as well. Register it
  in the client's MCP config. Don't start it from a
  task: it waits on stdin.
