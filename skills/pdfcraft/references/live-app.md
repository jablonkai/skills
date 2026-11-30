# The running app and MCP

The headless CLI is the default. Use these only when the user wants to watch the
edits in PdfCraft's window, or wants PdfCraft's tools as an MCP server.

## Driving a running app (`ui --control`)

PdfCraft's own control channel. This skill ships no bridge of its own.

**PdfCraft.app 0.23.0 changed how the channel starts.** Up to 0.22.0 the app took
`--control FILE` and wrote `{pid, port, token}` into FILE itself. 0.23.0 takes
`--control PORT` plus `--control-token-file FILE` (a token you supply, exactly 64
hex characters) and rejects a file path. `pdfcraft-cli 0.22.0 ui --control FILE`
still reads the old JSON, so write that file yourself:

```sh
umask 077                                    # token and control file stay private
T=$PWD/pdfcraft-token.txt; C=$PWD/pdfcraft-control.json; PORT=47831
python3 -c 'import secrets; print(secrets.token_hex(32), end="")' > "$T"
/Applications/PdfCraft.app/Contents/MacOS/PdfCraft --control $PORT --control-token-file "$T" &
APP=$!                                       # opens the window
python3 - "$C" $APP $PORT "$T" <<'PY'
import json, sys
json.dump({"pid": int(sys.argv[2]), "port": int(sys.argv[3]),
           "token": open(sys.argv[4]).read().strip()}, open(sys.argv[1], "w"))
PY
until bash $S/pf.sh ui --control "$C" state >/dev/null 2>&1; do sleep 0.5; done
bash $S/pf.sh ui --control "$C" open path="$PWD/report.pdf"
bash $S/pf.sh ui --control "$C" commands                 # menu commands, enabled state
bash $S/pf.sh ui --control "$C" command id=page.rotate
bash $S/pf.sh ui --control "$C" quit                     # stop path
rm -f "$C" "$T"
```

- Pick a fixed free port. `--control 0` takes any free port but reports it nowhere
  (not on stdout, not in the log), so it has to be dug out with `lsof`.
- **`screenshot --out FILE` writes no file with this pairing.** The reply is JSON on
  stdout (`base64`, `mime`, `width`, `height`, `pixels_per_point`), so decode it:
  `… screenshot | python3 -c 'import sys,json,base64; open("shot.png","wb").write(base64.b64decode(json.load(sys.stdin)["base64"]))'`.
  A call can fail with `Resource temporarily unavailable (os error 35)` (seen on the
  home screen right after start and while the quit prompt is up). Retry it once a
  document is open.
- **Save before `quit`.** With unsaved changes it answers
  `{"needs_confirmation": true, "quitting": false}` and the app stays open waiting
  for an answer in the window (0.18.0 to 0.23.0; in 0.15.0 it exited about 3 s
  later and the changes were lost), so a scripted run never ends until someone
  answers it or the process is killed. It can be answered by script: `state` then
  shows `close_prompt: true`, and `inspect` lists only the prompt, whose three
  labelled `Button` widgets are, in 0.23.0, **Don't Save, Cancel, Save** in that
  order (0.22.0 listed Save, Cancel, Don't Save). `click id=<id>` on Don't Save
  quits within about 5 s; the click itself may report `os error 35` because the
  app goes away before replying, so check with `pgrep -x PdfCraft`. Button labels
  follow the app's UI language, and the order has changed between versions, so
  read the labels from `inspect` before clicking rather than trusting a position.
  With nothing unsaved, `quit` answers `{"quitting": true}` and exits.
- **Killing the app with unsaved changes leaves a Recovery dialog for the next
  start** (seen in 0.22.0, not re-run on 0.23.0). `state` shows
  `dialog: "Recovery"`, and an `open` stays in `pending_opens` (`active` stays
  null, every page command is "disabled right now") until it is answered. Find
  its two buttons (Discard, Restore) with `inspect` and `click id=…` Discard.

- Methods (0.22.0 CLI): `state`, `inspect`, `click`, `focus`, `resize`, `move`,
  `drag`, `type`, `key`, `command`, `commands`, `set`, `open`, `screenshot`,
  `quit`. Against the 0.23.0 app an unknown method answers a bare `error`.
- `click` and `focus` take exactly one of `id=` (from `inspect`) or `label=`.
- `open` returns `pending: true`. Poll `state` until `active` is non-null
  (it carries `doc`, `page`, `zoom_percent`) before sending commands.
- `command id=<registry id>` runs a menu command on the active document
  (`{"ran": "page.rotate"}`). `pf_tool.py --commands WORD` lists the ids.
- **Security posture:** the app listens on `127.0.0.1` only and takes the token
  from the token file you wrote (`umask 077` keeps it and the control file at
  mode 600). `ui` sends the token. It is a raw TCP
  protocol, not HTTP, so a browser page can't reach it cross-origin. Anyone who
  can read either file can drive the app, so keep both in a private folder and
  delete them after `quit`.
- Verify the result from the saved file with the usual read-back (`pf_verify.py`).
  A screenshot only shows the window.

## MCP server

```sh
bash $S/pf.sh mcp --compact \
     --automation-read-root "$PWD/in" --automation-write-root "$PWD/out"
```

- stdio MCP server with the same 216 tools. `--compact` lists a core set plus
  `tool_search` and `tool_call`.
- `--automation-read-root` / `--automation-write-root` confine what the tools
  may open and write (links followed). **A root left out grants no access of
  that kind.** That is the sandboxed option when an MCP client, not this skill,
  is in control. `--root DIR`, when also given, applies as well. Register it
  in the client's MCP config. Don't start it from a
  task: it waits on stdin.
