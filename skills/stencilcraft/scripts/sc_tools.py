#!/usr/bin/env python3
"""Look up StencilCraft MCP tools without dumping all ~134 of them.

    sc_tools.py WORD [WORD...]     # tools whose name or description has every word
    sc_tools.py --prefix shapes_   # tools by name prefix
    sc_tools.py --name text_add    # one tool's full description and argument schema
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sclib  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*")
    ap.add_argument("--prefix")
    ap.add_argument("--name")
    a = ap.parse_args()
    if not (a.words or a.prefix or a.name):
        ap.error("give words, --prefix or --name")
    with sclib.Session() as s:
        tools = s.tools()
    if a.name:
        hit = [t for t in tools if t["name"] == a.name]
        if not hit:
            sys.exit("no tool %s" % a.name)
        print(hit[0]["description"])
        print(json.dumps(hit[0]["inputSchema"].get("properties", {}), indent=1))
        print("required:", hit[0]["inputSchema"].get("required", []))
        return
    for t in tools:
        text = (t["name"] + " " + t.get("description", "")).lower()
        if a.prefix and not t["name"].startswith(a.prefix):
            continue
        if all(w.lower() in text for w in a.words):
            print("%-28s %s" % (t["name"], t.get("description", "")[:140]))


if __name__ == "__main__":
    main()
