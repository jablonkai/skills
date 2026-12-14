#!/usr/bin/env bash
# Run a Python script inside Gramps against a family tree.
#   run_script.sh TREE SCRIPT.py [ARGS...]
# The script sees the open tree as `db` and its arguments in sys.argv[1:].
# Exits non-zero when the tree cannot be opened or the script raises.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: $(basename "$0") TREE SCRIPT.py [ARGS...]" >&2
  exit 2
fi
tree=$1 script=$2
shift 2

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
gramps=${GRAMPS_BIN:-/Applications/Gramps.app/Contents/MacOS/Gramps}
[[ -x $gramps ]] || { echo "Gramps not found at $gramps (set GRAMPS_BIN)" >&2; exit 2; }
[[ -f $script ]] || { echo "script not found: $script" >&2; exit 2; }

# Install or refresh the plugin in the active Gramps user directory.
base=${GRAMPSHOME:+$GRAMPSHOME/gramps}
base=${base:-$HOME/Library/Application Support/gramps}
plugdir="$base/gramps60/plugins/pyscript"
mkdir -p "$plugdir"
cp "$here/pyscript/pyscript.gpr.py" "$here/pyscript/pyscript.py" "$plugdir/"

status=$(mktemp)
trap 'rm -f "$status"' EXIT
argv=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@")

GRAMPS_PYSCRIPT="$(cd "$(dirname "$script")" && pwd)/$(basename "$script")" \
GRAMPS_PYSCRIPT_ARGV="$argv" GRAMPS_PYSCRIPT_STATUS="$status" \
LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8 LANGUAGE=en \
  "$gramps" -q -y -O "$tree" -a tool -p name=pyscript </dev/null 2> >(grep -vE '^(Opened successfully|Performing action|Using options string|Cleaning up)' >&2)

result=$(cat "$status")
if [[ $result != ok ]]; then
  if [[ -z $result ]]; then echo "script did not run: tree '$tree' missing or locked (gramps.sh trees)" >&2; fi
  exit 1
fi
