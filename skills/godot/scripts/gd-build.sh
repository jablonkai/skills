#!/usr/bin/env bash
# Build the C# assembly of a Godot .NET project and report compiler errors as
# file(line,col). Godot itself never rebuilds on a headless run: it loads the last
# DLL that compiled, silently, so every run has to be preceded by this step.
#
#   bash gd-build.sh PROJECT_DIR [--config C] [--timeout SEC]
#   bash gd-build.sh PROJECT_DIR --init    write the .csproj and .sln, then build
#
#   --config C     Debug (default; what runs from the project use), ExportDebug or
#                  ExportRelease
#   --init         create the files the editor would create with its first C# script;
#                  existing ones are kept
#   --timeout SEC  kill the build after SEC seconds (default 180)
#
# A project without C# is left alone (exit 0). The first build of a new Godot version
# downloads Godot.NET.Sdk and GodotSharp from nuget.org.
# Exit codes: 0 built, 1 compile errors, 2 setup problem, 124 timeout.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

usage() { awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "${BASH_SOURCE[0]}"; exit 2; }

[[ $# -ge 1 ]] || usage
case "$1" in -h | --help) usage ;; esac
project=$1
shift
config=Debug init=0 timeout=180
while [[ $# -gt 0 ]]; do
  case "$1" in
    --config) config=$2; shift 2 ;;
    --init) init=1; shift ;;
    --timeout) timeout=$2; shift 2 ;;
    -h | --help) usage ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
if [[ ! -f "$project/project.godot" ]]; then
  echo "no project.godot in $project" >&2
  exit 2
fi
project=$(cd "$project" && pwd)
if [[ $init -eq 0 ]] && ! bash "$here/godot.sh" --is-dotnet "$project"; then
  echo "no C# in $project — nothing to build"
  exit 0
fi
if ! command -v dotnet >/dev/null 2>&1; then
  echo "dotnet not found — C# needs the .NET SDK (brew install dotnet)" >&2
  exit 2
fi

# Godot loads <assembly name>.dll. The name is project/assembly_name when set, else
# config/name with the characters that are invalid in file names replaced.
setting() { sed -n "s|^$1=\"\\(.*\\)\"\$|\\1|p" "$project/project.godot" | head -n1; }
assembly=$(setting project/assembly_name)
[[ -n "$assembly" ]] || assembly=$(setting config/name | sed 's/\\"/-/g' | tr '/\\:*?"<>|' '-')
[[ -n "$assembly" ]] || assembly=UnnamedProject
csproj="$project/$assembly.csproj"

if [[ $init -eq 1 ]]; then
  bin=$(GODOT_DOTNET=1 bash "$here/godot.sh" --bin)
  sharp=""
  for d in "$(dirname "$bin")/../Resources/GodotSharp" "$(dirname "$bin")/GodotSharp"; do
    [[ -d "$d" ]] && sharp=$d && break
  done
  # The SDK version and target framework have to match this Godot build.
  sdk=$(find "${sharp:-/nonexistent}/Tools/nupkgs" -name 'Godot.NET.Sdk.*.nupkg' 2>/dev/null |
    sed -E 's/.*Godot\.NET\.Sdk\.(.*)\.nupkg/\1/' | head -n1)
  tfm=$(sed -n 's/.*"tfm": *"\([^"]*\)".*/\1/p' "${sharp:-/nonexistent}/Tools/GodotTools.runtimeconfig.json" 2>/dev/null | head -n1)
  if [[ -z "$sdk" || -z "$tfm" ]]; then
    echo "cannot read the Godot.NET.Sdk version next to $bin; set GODOT_BIN to the real binary, not a wrapper" >&2
    exit 2
  fi
  if ! grep -q '^\[dotnet\]' "$project/project.godot"; then
    printf '\n[dotnet]\n\nproject/assembly_name="%s"\n' "$assembly" >>"$project/project.godot"
  fi
  ns=$(tr -cd '[:alnum:]_' <<<"$assembly")
  [[ "$ns" =~ ^[A-Za-z_] ]] || ns="Game$ns"
  if [[ ! -f "$csproj" ]]; then
    cat >"$csproj" <<EOF
<Project Sdk="Godot.NET.Sdk/$sdk">
  <PropertyGroup>
    <TargetFramework>$tfm</TargetFramework>
    <EnableDynamicLoading>true</EnableDynamicLoading>
    <RootNamespace>$ns</RootNamespace>
    <Nullable>enable</Nullable>
  </PropertyGroup>
  <!-- C# test scripts live in the game assembly; keep them out of release exports. -->
  <ItemGroup Condition="'\$(Configuration)' == 'ExportRelease'">
    <Compile Remove="tests/**" />
  </ItemGroup>
</Project>
EOF
    echo "created $csproj ($sdk, $tfm)"
  fi
  # Exports need a .sln; without one they drop the C# code and still exit 0.
  # Newer SDKs default to .slnx, which Godot does not look for.
  if [[ ! -f "$project/$assembly.sln" ]]; then
    (cd "$project" &&
      { dotnet new sln --format sln -n "$assembly" || dotnet new sln -n "$assembly"; } &&
      dotnet sln "$assembly.sln" add "$csproj") >/dev/null 2>&1 || true
    [[ -f "$project/$assembly.sln" ]] || { echo "could not create $assembly.sln" >&2; exit 2; }
    echo "created $project/$assembly.sln"
  fi
fi

if [[ ! -f "$csproj" ]]; then
  echo "Godot will look for the assembly \"$assembly\", but there is no $assembly.csproj in $project" >&2
  found=$(find "$project" -maxdepth 1 -name '*.csproj' -exec basename {} .csproj \;)
  if [[ -n "$found" ]]; then
    echo "found \"$found\": set project/assembly_name=\"$found\" under [dotnet] in project.godot" >&2
  else
    echo "create one with: bash $here/gd-build.sh $project --init" >&2
  fi
  exit 2
fi

log=$(mktemp -t gd-build)
rc=0
# No build servers or reused nodes: nothing is left running after the build.
(perl -e 'alarm shift; exec @ARGV' "$timeout" env DOTNET_CLI_UI_LANGUAGE=en DOTNET_NOLOGO=1 \
  dotnet build "$csproj" -c "$config" -v q -nodeReuse:false --disable-build-servers \
  >"$log" 2>&1 || exit $?) 2>/dev/null || rc=$?
if [[ $rc -eq 142 ]]; then
  echo "TIMEOUT: dotnet build did not finish in ${timeout}s; log: $log"
  exit 124
fi
# One line per diagnostic, project-relative, without the trailing [csproj].
diagnostics() {
  grep -E ": $1 [A-Z]+[0-9]+:" "$log" | sed -E 's/ \[[^]]*\]$//' |
    awk -v p="$project/" '{ i = index($0, p); if (i) $0 = substr($0, 1, i - 1) substr($0, i + length(p)); if (!seen[$0]++) print }' |
    head -n 40 || true
}
diagnostics warning | sed 's/^/WARNING: C# /'
if [[ $rc -ne 0 ]]; then
  errors=$(diagnostics error)
  if [[ -n "$errors" ]]; then
    awk '{ print "ERROR: C# " $0 }' <<<"$errors"
  else
    echo "ERROR: C# build failed (dotnet status $rc)"
    tail -n 15 "$log"
  fi
  echo "log: $log"
  exit 1
fi
rm -f "$log"
echo "BUILD OK $assembly.dll ($config)"
