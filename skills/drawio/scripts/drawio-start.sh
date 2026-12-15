#!/usr/bin/env bash
# Launch draw.io desktop with the DevTools port open so drawio-eval.mjs can
# drive it, optionally opening (or creating) a .drawio file.
#
#   bash drawio-start.sh [path/to/file.drawio]
#
# Exit codes: 0 ready, 2 bad usage / app missing, 3 draw.io already running
# without the port (the user has to quit it first), 4 timed out or the running
# draw.io did not open the file.
# Env: DRAWIO_PORT (default 9338), DRAWIO_APP (default /Applications/draw.io.app).
set -euo pipefail

PORT="${DRAWIO_PORT:-9338}"
APP="${DRAWIO_APP:-/Applications/draw.io.app}"
BIN="$APP/Contents/MacOS/draw.io"
HERE="$(cd "$(dirname "$0")" && pwd)"

if [[ ! -x "$BIN" ]]; then
  echo "draw.io not found at $APP — install it (brew install --cask drawio) or set DRAWIO_APP" >&2
  exit 2
fi

listening=0
if curl -fs "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
  listening=1
elif pgrep -f "$BIN" >/dev/null 2>&1; then
  echo "draw.io is running without the control port. Ask the user to save their work and quit draw.io (Cmd+Q), then run this again." >&2
  exit 3
fi

args=(--remote-debugging-port="$PORT" --disable-update)
if [[ $# -gt 0 ]]; then
  file="$1"
  case "$file" in
    *.drawio|*.xml) ;;
    *) echo "expected a .drawio file, got: $file" >&2; exit 2 ;;
  esac
  mkdir -p "$(dirname "$file")"
  file="$(cd "$(dirname "$file")" && pwd)/$(basename "$file")"
  if [[ ! -e "$file" ]]; then
    # A file passed on the command line counts as user intent, so draw.io
    # lets the window save back to it. Start from an empty one-page diagram.
    printf '%s\n' '<mxfile><diagram id="page-1" name="Page-1"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel></diagram></mxfile>' > "$file"
  fi
  args+=("$file")
fi

if [[ $listening -eq 1 ]]; then
  if [[ -z "${file:-}" ]]; then
    node "$HERE/drawio-eval.mjs" --port "$PORT" --ping
    exit 0
  fi
  # Already open in some window: don't hand it over a second time.
  open_path="$(node "$HERE/drawio-eval.mjs" --port "$PORT" --window "$(basename "$file")" \
    -c 'return D.info().path' 2>/dev/null || true)"
  if grep -qF "\"$file\"" <<<"$open_path"; then
    node "$HERE/drawio-eval.mjs" --port "$PORT" --window "$(basename "$file")" --ping
    exit 0
  fi
  # 32.8.8+: a second launch hands the file to the running app, which opens it in
  # a new window, and exits. Older versions ignore it and the wait below times out.
  args=("$file")
fi

nohup "$BIN" "${args[@]}" >/dev/null 2>&1 &

# The editor answers before the file has loaded (the window is briefly
# Untitled), so with a file wait until it is the one open.
# A cold start of 32.8.0 (Fusion UI, first launch after an update) can take
# well over 30s, so allow 90s.
tries=180
[[ $listening -eq 1 ]] && tries=40
for _ in $(seq 1 "$tries"); do
  if out="$(node "$HERE/drawio-eval.mjs" --port "$PORT" ${file:+--window "$(basename "$file")"} --ping 2>/dev/null)" &&
     { [[ -z "${file:-}" ]] || grep -qF "\"path\": \"$file\"" <<<"$out"; }; then
    echo "$out"
    exit 0
  fi
  sleep 0.5
done
if [[ $listening -eq 1 ]]; then
  echo "the running draw.io did not open $file (needs 32.8.8+) — ask the user to open it with File > Open" >&2
  exit 4
fi
echo "draw.io did not answer on port $PORT within 90s" >&2
exit 4
