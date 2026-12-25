#!/usr/bin/env python3
"""Filtered lookup over the NoteCraft command registry (`notecraft-cli commands`).

    nc_commands.py WORD...          ids whose id, label or parameters contain every word
    nc_commands.py --prefix page.   every id under a namespace
    nc_commands.py --id page.save   one command in full

There is no `--help` on run and no `describe`: this is the lookup. The registry is ~74
commands in 0.0.43; print only the part you need.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nclib import cli, parse_commands  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*")
    ap.add_argument("--prefix")
    ap.add_argument("--id")
    ap.add_argument("--ids", action="store_true", help="ids and labels only, no parameters")
    a = ap.parse_args()
    text = subprocess.run([cli(), "commands"], capture_output=True, text=True, check=True).stdout
    hits = []
    for c in parse_commands(text):
        hay = " ".join([c["id"], c["label"]] + c["params"]).lower()
        if a.id and c["id"] != a.id:
            continue
        if a.prefix and not c["id"].startswith(a.prefix):
            continue
        if any(w.lower() not in hay for w in a.words):
            continue
        hits.append(c)
    if not hits:
        print("no match")
        return 1
    for c in hits:
        print("%s  %s" % (c["id"], c["label"]))
        if not a.ids:
            for p in c["params"]:
                print("    " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
