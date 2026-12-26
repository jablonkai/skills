#!/usr/bin/env bash
# Import, build (C#), parse-check and run a Godot 4 project headless, then judge the run from
# the log. Godot exits 0 even after script errors, so this script greps the log and
# exits non-zero when it finds any.
#
#   bash gd-run.sh PROJECT_DIR [options] [-- user args]
#
#   --scene RES      run this scene instead of the main scene (res://levels/one.tscn)
#   --test SCRIPT    run a SceneTree test script (--script); it must call quit(code),
#                    and that exit code is part of the verdict. Lines it prints that
#                    start with TEST, PASS or FAIL are echoed
#   --frames N       quit after N frames (default 120, at a fixed 60 fps: 2 s of game time)
#   --timeout SEC    kill Godot after SEC seconds per step (default 90)
#   --check          only import, verify scenes (gd-verify.py) and parse-check every
#                    .gd file; do not run
#   --no-build       skip the C# build (the run then uses the last DLL that compiled)
#   --no-import      skip the import step (faster when nothing new was added)
#   --no-check       skip the scene verification and the parse check
#   --log FILE       keep the combined log here (default: a temp file, path printed)
#   -- ARGS          passed to the game as user args (OS.get_cmdline_user_args())
#
# Exit codes: 0 clean, 1 errors in the log or the test script failed,
#             2 usage or install problem, 124 a step timed out.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
GODOT=(bash "$here/godot.sh")

usage() { awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "${BASH_SOURCE[0]}"; exit 2; }

[[ $# -ge 1 ]] || usage
case "$1" in -h | --help) usage ;; esac
project=$1
shift
scene="" test="" frames=120 timeout=90 check_only=0 do_import=1 do_check=1 do_build=1 log=""
extra=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --scene) scene=$2; shift 2 ;;
    --test) test=$2; shift 2 ;;
    --frames) frames=$2; shift 2 ;;
    --timeout) timeout=$2; shift 2 ;;
    --check) check_only=1; shift ;;
    --no-import) do_import=0; shift ;;
    --no-check) do_check=0; shift ;;
    --no-build) do_build=0; shift ;;
    --log) log=$2; shift 2 ;;
    --) shift; extra=(-- "$@"); break ;;
    -h | --help) usage ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ ! -f "$project/project.godot" ]]; then
  echo "no project.godot in $project" >&2
  exit 2
fi
project=$(cd "$project" && pwd)
[[ -n "$log" ]] || log=$(mktemp -t gd-run).log
: >"$log"

# macOS ships no timeout(1); perl's alarm survives exec and SIGALRM ends Godot.
run_step() {
  local name=$1 rc=0
  shift
  echo "## $name" >>"$log"
  # The subshell swallows bash's "Alarm clock" notice when the alarm fires.
  (perl -e 'alarm shift; exec @ARGV' "$timeout" "${GODOT[@]}" "$@" >>"$log" 2>&1 || exit $?) 2>/dev/null || rc=$?
  # Strip ANSI colours so the log greps cleanly.
  perl -pi -e 's/\e\[[0-9;]*m//g' "$log"
  if [[ $rc -eq 142 ]]; then
    echo "TIMEOUT: $name did not finish in ${timeout}s" >>"$log"
    return 124
  fi
  return "$rc"
}

common=(--headless --path "$project" -l en)
status=0

# A failed C# build stops here: Godot would run the previous DLL without a word.
if [[ $do_build -eq 1 ]] && bash "$here/godot.sh" --is-dotnet "$project"; then
  echo "## build" >>"$log"
  build_rc=0
  bash "$here/gd-build.sh" "$project" >>"$log" 2>&1 || build_rc=$?
  if [[ $build_rc -ne 0 ]]; then
    cat "$log"
    echo "--- C# build failed; nothing was run (the old DLL would hide the errors)"
    exit "$build_rc"
  fi
fi
if [[ $do_import -eq 1 ]]; then
  # Godot 4.8 crashes on the way out of about one --import in ten, after the import
  # itself is done. Retry on that signature only, and drop the crashed attempt's log.
  cp "$log" "$log.before"
  skip=$(wc -l <"$log")
  for attempt in 1 2 3 4; do
    status=0
    run_step import "${common[@]}" --import || status=$?
    if [[ $attempt -eq 4 ]] || ! grep -q 'at: is_cmdline_mode' <<<"$(tail -n +$((skip + 1)) "$log")"; then
      break
    fi
    cp "$log.before" "$log"
  done
  rm -f "$log.before"
fi
if [[ $status -ne 124 && $do_check -eq 1 ]]; then
  # Static scene checks first: a [connection] to a missing method is silent at runtime.
  { echo "## verify"; python3 "$here/gd-verify.py" "$project" | grep -vE '^(OK|---)'; } >>"$log" || true
  run_step check "${common[@]}" --script "$here/gd-check.gd" || status=$?
fi
if [[ $status -ne 124 && $check_only -eq 0 ]]; then
  if [[ -n "$test" ]]; then
    run_step "test $test" "${common[@]}" --fixed-fps 60 --script "$test" ${extra[@]+"${extra[@]}"} || status=$?
  else
    args=("${common[@]}" --fixed-fps 60 --quit-after "$frames")
    [[ -n "$scene" ]] && args+=("$scene")
    run_step "run ${scene:-main scene}" "${args[@]}" ${extra[@]+"${extra[@]}"} || status=$?
  fi
fi

# Every engine and script error starts with one of these prefixes; the lines that
# follow (at:, GDScript backtrace) say where. A node whose parent path does not
# resolve is only a warning to Godot, but the node is gone, so count it as an error.
error_re='^(SCRIPT ERROR|USER SCRIPT ERROR|ERROR|USER ERROR|Parse Error|GD-CHECK FAIL|TIMEOUT|WARNING: Parent path .* has vanished)'
warning_re='^(WARNING|USER WARNING)'
# The import, check and run steps each report the same broken script, so show an error
# with the same text and location once. Up to 3 detail lines follow each error.
error_blocks=$(awk -v re="$error_re" '
  function flush() { if (block != "" && !(key in seen)) { seen[key] = 1; printf "%s", block } block = "" }
  $0 ~ re { flush(); key = $0; block = $0 "\n"; left = 3; next }
  left > 0 && /^## / { left = 0 }
  # C# backtraces are mostly engine frames; keep the ones in the project.
  left > 0 && /\/root\/godot\/|GodotInternal|C# backtrace/ { next }
  left > 0 && NF { if (left == 3) key = key $0; block = block $0 "\n" }
  left > 0 { left-- }
  END { flush() }' "$log")
errors=$(grep -cE "$error_re" <<<"$error_blocks" || true)
warnings=$(grep -E "$warning_re" "$log" | grep -cvE "$error_re" || true)

# Step headers, the parse-check summary, and what a test script prints as TEST/PASS/FAIL.
grep -E '^(## |BUILD OK|GD-CHECK [0-9]|TEST|PASS|FAIL)' "$log" || true
if [[ $errors -gt 0 ]]; then
  echo "--- errors ---"
  head -n 60 <<<"$error_blocks"
fi
if [[ $warnings -gt 0 ]]; then
  echo "--- warnings ---"
  grep -A1 -E "$warning_re" "$log" | grep -vE "$error_re" | grep -vE '^(--|\s*$)' | sort -u | head -n 20
fi
echo "--- $errors error(s), $warnings warning(s); godot status $status; log: $log"

if [[ $status -eq 124 ]]; then
  [[ -n "$test" ]] && echo "hint: a script error aborts the function, so quit() was never reached" >&2
  exit 124
fi
if [[ $errors -gt 0 || $status -ne 0 ]]; then
  exit 1
fi
exit 0
