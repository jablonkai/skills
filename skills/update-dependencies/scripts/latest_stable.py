#!/usr/bin/env python3
"""Report the newest stable release of packages, straight from their registries.

Usage:
    latest_stable.py [--json] [--floor RUNTIME=VERSION]... SPEC...

SPEC is ECOSYSTEM:NAME[@CURRENT]. With @CURRENT the report also shows the newest
release within the current major version, and which kind of update is waiting.

    npm:react@18.2.0            npm:@types/node@22.1.0
    pypi:pydantic@1.10.13       cargo:rand@0.8.5        pub:http@1.2.0
    maven:com.squareup.okio:okio@3.9.0      (Maven Central, Google, Gradle plugins)
    plugin:org.jetbrains.kotlin.jvm@2.1.0   (Gradle plugin id)
    gradle:gradle@8.10                      (the Gradle distribution)
    git:apple/swift-argument-parser@1.3.0   (tags; owner/repo on GitHub, or a URL)
    go:github.com/spf13/cobra@v1.8.0        gem:rails@7.1.0
    nuget:Serilog@3.1.1                     composer:monolog/monolog@2.9.0

--floor names the oldest runtime the project supports (node=20, python=3.11,
rust=1.75, sdk=3.5 for Dart, flutter=3.24, ruby=3.2, php=8.2). The report then has a
"fits_floor" column: the newest release that still supports it, or that declares no
requirement. It stays empty for registries that don't publish this (maven, plugin, git,
go, nuget); for Maven artifacts "needs" shows the Java version of the newest release.

Pre-releases, yanked, retracted and deprecated releases are left out. Only the
public registries are queried, without credentials. Exits 1 if a lookup failed.
"""

import argparse
import gzip
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

TIMEOUT = 10  # seconds without a byte on one connection
DEADLINE = 60  # seconds for the whole run; a trickling connection never hits TIMEOUT
MAVEN_REPOS = (
    "https://repo1.maven.org/maven2",
    "https://dl.google.com/dl/android/maven2",
    "https://plugins.gradle.org/m2",
)
# Qualifiers that mark a pre-release in version schemes without a formal grammar.
PRE = re.compile(
    r"(?:^|[^a-z])(?:alpha|beta|a|b|rc|cr|m|milestone|snapshot|eap|dev|preview|pre|canary|"
    r"nightly|next|incubating|experimental|insiders?)(?=$|[^a-z])",
    re.I,
)
FINAL = {"", "final", "ga", "release"}


def get(url):
    # Registry documents run to many megabytes uncompressed.
    headers = {"User-Agent": "latest-stable-check/1.0", "Accept-Encoding": "gzip"}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        body = response.read()
        return gzip.decompress(body) if response.headers.get("Content-Encoding") == "gzip" else body


def get_json(url):
    return json.loads(get(url))


def quote(name):
    return urllib.parse.quote(name, safe="@")


def numbers(version):
    """Leading numeric part as a tuple without trailing zeros: v1.10.0-jre -> (1, 10)."""
    match = re.match(r"[vV]?(\d+(?:\.\d+)*)", version)
    parts = [int(p) for p in match.group(1).split(".")] if match else []
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def qualifier(version):
    """What follows the numeric part, without build metadata: 33.0-jre -> jre."""
    rest = re.sub(r"^[vV]?\d+(?:\.\d+)*", "", version).split("+")[0]
    return rest.strip(".-_").lower()


def build_number(version):
    """Dart uses +N as an ordered revision; elsewhere it is only a tie-breaker."""
    match = re.search(r"\+(\d+)$", version)
    return int(match.group(1)) if match else 0


def order(version):
    post = re.search(r"post(\d+)", version)
    return numbers(version), int(post.group(1)) if post else 0, build_number(version)


def is_pre(version):
    return bool(PRE.search(qualifier(version)))


def meets(version, operator, bound):
    """Whether a full version satisfies one comparator such as >=20.19 or ^18."""
    wanted = [int(p) for p in re.findall(r"\d+", re.split(r"[-+]", bound)[0])[:3]]
    if not wanted:
        return True  # "*", "x"
    low = tuple(wanted + [0] * (3 - len(wanted)))
    if operator in ("", "=", "==", "==="):
        return version[: len(wanted)] == tuple(wanted)
    if operator == "!=":
        return version[: len(wanted)] != tuple(wanted)
    if operator in ("^", "~", "~=", "~>"):
        if operator == "^":
            keep = next((i for i, part in enumerate(low) if part), len(wanted) - 1) + 1
        elif operator == "~":
            keep = min(len(wanted), 2)
        else:
            keep = max(len(wanted) - 1, 1)
        return version >= low and version[:keep] == low[:keep]
    if operator == ">" and len(wanted) < 3:
        return version[: len(wanted)] > tuple(wanted)
    if operator == "<=" and len(wanted) < 3:
        return version[: len(wanted)] <= tuple(wanted)
    return {">=": version >= low, ">": version > low, "<=": version <= low, "<": version < low}[
        operator
    ]


def supports(constraint, floor):
    """Whether a range (npm, Python, Dart, Ruby or Composer syntax) admits the floor."""
    parts = [int(p) for p in re.findall(r"\d+", floor)[:3]]
    version = tuple(parts + [0] * (3 - len(parts)))
    constraint = re.sub(r"(\S+)\s+-\s+(\S+)", r">=\1 <=\2", constraint)
    for option in re.split(r"\|\|?", constraint):
        comparators = re.findall(r"([<>=!~^]*)\s*v?([\dx*][\w.*+-]*)", option)
        if all(meets(version, operator, bound) for operator, bound in comparators):
            return True
    return False


def fits(release, floors):
    return all(
        supports(constraint, floors[runtime])
        for runtime, constraint in release.get("requires", {}).items()
        if runtime in floors
    )


def breaking_key(version):
    """The part whose change signals a breaking release (0.x: the minor)."""
    padded = numbers(version) + (0, 0)
    return padded[:2] if padded[0] == 0 else padded[:1]


# Each source returns a list of {"version", "date", "needs"} for usable releases, plus
# "requires" ({runtime: range}) where the registry publishes it.


def from_npm(name):
    data = get_json(f"https://registry.npmjs.org/{quote(name)}")
    tagged = data.get("dist-tags", {}).get("latest", "")
    out = []
    for version, meta in data["versions"].items():
        # Something above the `latest` tag has not been released to everyone yet.
        if meta.get("deprecated") or "-" in version:
            continue
        if tagged and "-" not in tagged and order(version) > order(tagged):
            continue
        engines = meta.get("engines")
        node = engines.get("node") if isinstance(engines, dict) else None
        peers = meta.get("peerDependencies") or {}
        needs = [f"node {node}"] if node else []
        needs += [f"peer {k} {v}" for k, v in peers.items()]
        # No CommonJS entry point: require() fails on Node older than 20.19.
        esm_only = meta.get("type") == "module" and '"require"' not in json.dumps(
            meta.get("exports") or ""
        )
        if esm_only:
            needs.append("ESM-only")
        out.append(
            {
                "version": version,
                "date": data.get("time", {}).get(version, "")[:10],
                "needs": "; ".join(needs),
                "requires": {"node": node} if node else {},
                "esm_only": esm_only,
            }
        )
    return out


def from_pypi(name):
    data = get_json(f"https://pypi.org/pypi/{quote(name)}/json")
    out = []
    for version, files in data["releases"].items():
        files = [f for f in files if not f.get("yanked")]
        if not files or re.search(r"\d(a|b|rc|\.?dev)\d*", version, re.I):
            continue
        needs = files[0].get("requires_python")
        out.append(
            {
                "version": version,
                "date": files[0].get("upload_time", "")[:10],
                "needs": f"python {needs}" if needs else "",
                "requires": {"python": needs} if needs else {},
            }
        )
    return out


def from_cargo(name):
    key = name.lower()
    if len(key) <= 2:
        path = f"{len(key)}/{key}"
    elif len(key) == 3:
        path = f"3/{key[0]}/{key}"
    else:
        path = f"{key[:2]}/{key[2:4]}/{key}"
    out = []
    for line in get(f"https://index.crates.io/{path}").decode().splitlines():
        entry = json.loads(line)
        if entry.get("yanked") or "-" in entry["vers"].split("+")[0]:
            continue
        rust = entry.get("rust_version")
        out.append(
            {
                "version": entry["vers"],
                "date": (entry.get("pubtime") or "")[:10],
                "needs": f"rust {rust}" if rust else "",
                "requires": {"rust": f">={rust}"} if rust else {},
            }
        )
    return out


def from_pub(name):
    out = []
    for entry in get_json(f"https://pub.dev/api/packages/{quote(name)}")["versions"]:
        if entry.get("retracted") or "-" in entry["version"].split("+")[0]:
            continue
        environment = entry["pubspec"].get("environment") or {}
        out.append(
            {
                "version": entry["version"],
                "date": entry.get("published", "")[:10],
                "needs": "; ".join(f"{k} {v}" for k, v in environment.items()),
                "requires": environment,
            }
        )
    return out


def from_maven(name):
    group, _, artifact = name.partition(":")
    if not artifact:
        raise ValueError("expected maven:GROUP:ARTIFACT")
    path = f"{group.replace('.', '/')}/{artifact}/maven-metadata.xml"

    def versions(repo):
        try:
            root = ET.fromstring(get(f"{repo}/{path}"))
        except urllib.error.HTTPError as error:
            if error.code in (403, 404):
                return []
            raise
        return [node.text for node in root.iter("version") if node.text]

    with ThreadPoolExecutor(len(MAVEN_REPOS)) as pool:
        found = {v for versions_ in pool.map(versions, MAVEN_REPOS) for v in versions_}
    return [{"version": v, "date": "", "needs": ""} for v in found if not is_pre(v)]


def maven_details(name, version):
    """Release date and required Java of one version, from the POM and Gradle metadata."""
    group, _, artifact = name.partition(":")
    base = f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}"
    details = {"date": "", "needs": ""}
    for repo in MAVEN_REPOS:
        try:
            with urllib.request.urlopen(f"{repo}/{base}.pom", timeout=TIMEOUT) as response:
                modified = response.headers.get("Last-Modified")
        except urllib.error.URLError:
            continue
        if modified:
            details["date"] = parsedate_to_datetime(modified).strftime("%Y-%m-%d")
        try:
            variants = get_json(f"{repo}/{base}.module").get("variants", [])
        except (urllib.error.URLError, ValueError):
            break  # published without Gradle metadata
        java = [v.get("attributes", {}).get("org.gradle.jvm.version") for v in variants]
        java = [int(j) for j in java if j]
        if java:
            details["needs"] = f"java {min(java)}"
        break
    return details


def from_plugin(name):
    return from_maven(f"{name}:{name}.gradle.plugin")


def from_gradle(_name):
    return [
        {
            "version": entry["version"],
            "date": f"{entry['buildTime'][:4]}-{entry['buildTime'][4:6]}-{entry['buildTime'][6:8]}",
            "needs": "",
        }
        for entry in get_json("https://services.gradle.org/versions/all")
        if not (
            entry.get("snapshot")
            or entry.get("nightly")
            or entry.get("releaseNightly")
            or entry.get("broken")
            or entry.get("rcFor")
            or entry.get("milestoneFor")
            or qualifier(entry["version"])
        )
    ]


def from_git(name):
    url = name if "://" in name else f"https://github.com/{name}"
    if not url.startswith("https://"):
        raise ValueError("only https:// repositories are supported")
    result = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", "--", url],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        env={"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"},
        check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip().splitlines()[-1])
    tags = [line.split("refs/tags/", 1)[1] for line in result.stdout.splitlines()]
    return [
        {"version": tag, "date": "", "needs": ""}
        for tag in tags
        if numbers(tag) and not is_pre(tag)
    ]


def from_go(name):
    base = re.sub(r"/v\d+$", "", name)
    current = re.search(r"/v(\d+)$", name)
    major = int(current.group(1)) if current else 1
    out = []
    # Every major from v2 on is a separate module path: probe upwards until one is missing.
    while True:
        module = base if major < 2 else f"{base}/v{major}"
        escaped = re.sub(r"[A-Z]", lambda m: "!" + m.group().lower(), module)
        try:
            listed = get(f"https://proxy.golang.org/{escaped}/@v/list").decode().split()
        except urllib.error.HTTPError as error:
            if error.code not in (404, 410):
                raise
            listed = []
        if not listed and out:
            return out
        if not listed:
            raise ValueError("no tagged versions on proxy.golang.org")
        needs = f"module path {module}" if module != name else ""
        out += [{"version": v, "date": "", "needs": needs} for v in listed if "-" not in v]
        major += 1


def from_gem(name):
    return [
        {
            "version": entry["number"],
            "date": entry.get("created_at", "")[:10],
            "needs": f"ruby {entry['ruby_version']}" if entry.get("ruby_version") else "",
            "requires": {"ruby": entry["ruby_version"]} if entry.get("ruby_version") else {},
        }
        for entry in get_json(f"https://rubygems.org/api/v1/versions/{quote(name)}.json")
        if not entry.get("prerelease") and entry.get("platform") == "ruby"
    ]


def from_nuget(name):
    data = get_json(f"https://api.nuget.org/v3-flatcontainer/{quote(name.lower())}/index.json")
    return [{"version": v, "date": "", "needs": ""} for v in data["versions"] if "-" not in v]


def from_composer(name):
    data = get_json(f"https://repo.packagist.org/p2/{urllib.parse.quote(name)}.json")
    out, php = [], ""
    # Minified metadata: a field that is absent is unchanged from the previous entry.
    for entry in data["packages"][name]:
        if "require" in entry:
            require = entry["require"]
            php = require.get("php", "") if isinstance(require, dict) else ""
        if not is_pre(entry["version"]):
            out.append(
                {
                    "version": entry["version"],
                    "date": entry.get("time", "")[:10],
                    "needs": f"php {php}" if php else "",
                    "requires": {"php": php} if php else {},
                }
            )
    return out


SOURCES = {
    "npm": from_npm,
    "pypi": from_pypi,
    "cargo": from_cargo,
    "pub": from_pub,
    "maven": from_maven,
    "plugin": from_plugin,
    "gradle": from_gradle,
    "git": from_git,
    "go": from_go,
    "gem": from_gem,
    "nuget": from_nuget,
    "composer": from_composer,
}


def look_up(spec, floors):
    ecosystem, _, rest = spec.partition(":")
    at = rest.rfind("@")
    name, current = (rest[:at], rest[at + 1 :]) if at > 0 else (rest, "")
    row = {"package": f"{ecosystem}:{name}", "current": current}
    try:
        if ecosystem not in SOURCES:
            raise ValueError(f"unknown ecosystem, use one of: {', '.join(SOURCES)}")
        releases = SOURCES[ecosystem](name)
        # Variants such as -jre/-android or -0.6.x-compat are parallel lines, not newer
        # releases: stay on the line the project is on, and default to the plain one.
        # A purely numeric suffix (KSP 2.1.0-1.0.29) is an old scheme, not a variant.
        line = qualifier(current) if current and not is_pre(current) else ""
        line = line if re.search(r"[a-z]", line) else ""
        plain = FINAL if line in FINAL else {line}
        same_line = [r for r in releases if re.sub(r"post\d+", "", qualifier(r["version"])) in plain]
        releases = same_line or releases
        if not releases:
            raise ValueError("no stable release found")
        newest = max(releases, key=lambda r: order(r["version"]))
        if ecosystem in ("maven", "plugin"):
            coordinates = name if ecosystem == "maven" else f"{name}:{name}.gradle.plugin"
            newest = {**newest, **maven_details(coordinates, newest["version"])}
        row.update(latest=newest["version"], date=newest["date"], needs=newest["needs"])
        if floors and any("requires" in r for r in releases):
            fitting = [r for r in releases if fits(r, floors)]
            best = max(fitting, key=lambda r: order(r["version"])) if fitting else {}
            row["fits_floor"] = best.get("version", "none")
            if best.get("esm_only"):
                row["fits_floor"] += " (ESM-only)"
        if current and numbers(current):
            within = [r for r in releases if breaking_key(r["version"]) == breaking_key(current)]
            if within:
                row["same_major"] = max(within, key=lambda r: order(r["version"]))["version"]
            if order(newest["version"]) < order(current):
                row["update"] = "ahead of stable"
            elif order(newest["version"]) == order(current):
                row["update"] = "to final" if is_pre(current) else "up to date"
            elif breaking_key(newest["version"]) == breaking_key(current):
                row["update"] = "same major"
            else:
                row["update"] = "MAJOR"
    except urllib.error.HTTPError as error:
        row["error"] = "not found" if error.code == 404 else f"HTTP {error.code}"
    except Exception as error:  # one bad lookup must not hide the others
        row["error"] = str(error) or type(error).__name__
    return row


def look_up_all(specs, floors):
    """Look the specs up in parallel; whatever is not back by the deadline is an error."""
    waiting, rows = queue.Queue(), {}
    for index, spec in enumerate(specs):
        waiting.put((index, spec))

    def work():
        while True:
            try:
                index, spec = waiting.get_nowait()
            except queue.Empty:
                return
            rows[index] = look_up(spec, floors)

    # Daemon threads: a hung lookup must not keep the process alive.
    threads = [threading.Thread(target=work, daemon=True) for _ in range(min(8, len(specs)))]
    end = time.monotonic() + DEADLINE
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(max(0, end - time.monotonic()))
    late = {"current": "", "error": f"no answer within {DEADLINE} s, try again"}
    return [rows.get(i) or {"package": spec, **late} for i, spec in enumerate(specs)]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("specs", nargs="+", metavar="SPEC")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    parser.add_argument("--floor", action="append", default=[], metavar="RUNTIME=VERSION")
    args = parser.parse_args()
    floors = dict(item.partition("=")[::2] for item in args.floor)
    known = {"node", "python", "rust", "sdk", "flutter", "ruby", "php"}
    if set(floors) - known or not all(re.match(r"\d", v) for v in floors.values()):
        parser.error(f"--floor takes RUNTIME=VERSION, RUNTIME one of: {', '.join(sorted(known))}")

    rows = look_up_all(args.specs, floors)

    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        columns = ["package", "current", "same_major", "latest", "update", "date", "needs"]
        if floors:
            columns.insert(4, "fits_floor")
        for row in rows:
            if "error" in row:
                row["update"] = f"ERROR: {row['error']}"
        table = [columns] + [[row.get(c) or "-" for c in columns] for row in rows]
        widths = [max(len(line[i]) for line in table) for i in range(len(columns) - 1)]
        for line in table:
            cells = [cell.ljust(width) for cell, width in zip(line, widths)]
            print("  ".join(cells + [line[-1]]))
    return 1 if any("error" in r for r in rows) else 0


if __name__ == "__main__":
    status = main()
    sys.stdout.flush()
    os._exit(status)  # skip waiting for the helper threads of a hung lookup
