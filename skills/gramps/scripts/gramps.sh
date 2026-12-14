#!/usr/bin/env bash
# Gramps CLI wrapper: finds the app, forces English output, hides progress noise.
#
#   gramps.sh check                          app version, user directory, family trees
#   gramps.sh trees                          family trees as TSV (name, people, families, locked, path)
#   gramps.sh backup TREE [DIR]              timestamped .gramps export, verified
#   gramps.sh options TREE REPORT [OPTION]   a report's options, or one option's values
#   gramps.sh report TREE REPORT OUT [key=value ...]
#                                            run a report; format from OUT's extension
#                                            (or off=...), fails unless OUT is written;
#                                            for navwebpage/WebCal OUT is a directory
#   gramps.sh ARGS...                        any other Gramps CLI call, passed through
#                                            with -y -q added and stdin closed, so a
#                                            tool never waits for an answer
#
# GRAMPS_BIN overrides the executable; GRAMPSHOME selects another user directory
# (Gramps then keeps its data in $GRAMPSHOME/gramps).
set -euo pipefail

gramps=${GRAMPS_BIN:-/Applications/Gramps.app/Contents/MacOS/Gramps}
if [[ ! -x $gramps ]]; then
  echo "Gramps not found at $gramps: install it (brew install --cask gramps) or set GRAMPS_BIN" >&2
  exit 2
fi
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8 LANGUAGE=en

userdir() {
  if [[ -n ${GRAMPSHOME:-} ]]; then echo "$GRAMPSHOME/gramps"
  else echo "$HOME/Library/Application Support/gramps"; fi
}

# Gramps draws progress with carriage returns, percentages and a spinner; strip
# them and its fixed chatter. It exits 1 when a tree or input file is missing,
# but 0 when a report or tool fails, so callers must still check their output.
quiet() {
  local rc
  set +o pipefail
  "$gramps" -y -q "$@" </dev/null 2>&1 | tr '\r' '\n' |
    sed -E 's/ *[0-9]{1,3}% ?//g; s/( +[-/|\\])+ *$//' |
    grep -vE '^(Opened successfully!|Cleaning up\.|Performing action: .*|Using options string: .*)$' |
    grep -v '^[[:space:]]*$'
  rc=${PIPESTATUS[0]}
  set -o pipefail
  return "$rc"
}

trees_tsv() {
  # -t prints a header line before each tree's row (the columns differ for a
  # locked tree, which has no counts), values quoted and tab-separated.
  "$gramps" -t 2>/dev/null | python3 -c '
import csv, sys
want = ["Family Tree", "Number of people", "Number of families", "Locked?", "Last accessed", "Path"]
print("\t".join(want))
head = None
for row in csv.reader((l for l in sys.stdin if "\t" in l), delimiter="\t"):
    if row[0] == "Family Tree":
        head = row
        continue
    if head:
        rec = dict(zip(head, row))
        print("\t".join(rec.get(w, "-") for w in want))
'
}

usage() { echo "usage: gramps.sh $1" >&2; exit 2; }

case ${1:-} in
  check)
    "$gramps" -v 2>/dev/null | grep -E '^ (gramps|python) +:' || true
    echo "user directory: $(userdir)"
    echo "family trees:"
    trees_tsv | sed 's/^/  /'
    ;;
  trees)
    trees_tsv
    ;;
  backup)
    [[ $# -ge 2 ]] || usage "backup TREE [DIR]"
    tree=$2
    dir=${3:-$HOME/Documents/Gramps backups}
    mkdir -p "$dir"
    out="$dir/$(printf '%s' "$tree" | tr -c 'A-Za-z0-9._-' '_')-$(date +%Y%m%d-%H%M%S).gramps"
    quiet -O "$tree" -e "$out" -f gramps
    [[ -s $out ]] || { echo "backup failed: $out was not written" >&2; exit 1; }
    gzip -t "$out" || { echo "backup is not a valid gzip: $out" >&2; exit 1; }
    people=$(gzip -dc "$out" | grep -c '<person ' || true)
    echo "backup: $out ($people people)"
    ;;
  options)
    [[ $# -ge 3 ]] || usage "options TREE REPORT [OPTION]"
    quiet -O "$2" -a report -p "name=$3,show=${4:-all}"
    ;;
  report)
    [[ $# -ge 4 ]] || usage "report TREE REPORT OUT [key=value ...]"
    tree=$2 report=$3 out=$4
    shift 4
    opts="name=$report"
    has_off=0
    for kv in "$@"; do
      [[ $kv == *,* ]] && { echo "option values cannot contain commas: $kv" >&2; exit 2; }
      [[ $kv == off=* ]] && has_off=1
      opts+=",$kv"
    done
    if [[ $report == navwebpage || $report == WebCal ]]; then
      mkdir -p "$out"
      opts+=",target=$out"
      check_path="$out/index.html"
    else
      mkdir -p "$(dirname "$out")"
      [[ $has_off == 0 ]] && opts+=",off=${out##*.}"
      opts+=",of=$out"
      check_path=$out
    fi
    rm -f "$check_path"
    log=$(quiet -O "$tree" -a report -p "$opts") || true
    if [[ -n $log ]]; then printf '%s\n' "$log"; fi
    if grep -qE 'Ignoring unknown option|not valid|Failed to write|is not in the Database|Error' <<<"$log"; then
      echo "report failed: see the messages above (gramps.sh options \"$tree\" $report)" >&2
      exit 1
    fi
    [[ -s $check_path ]] || { echo "report failed: $check_path was not written" >&2; exit 1; }
    echo "report: $check_path ($(du -h "$check_path" | cut -f1 | tr -d ' '))"
    ;;
  ''|-h|--help)
    sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
    ;;
  *)
    quiet "$@"
    ;;
esac
