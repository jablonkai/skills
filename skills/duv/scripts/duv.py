#!/usr/bin/env python3
"""Command-line client for the DUV Ultramarathon Statistics site.

Standard library only. Every subcommand fetches one or more public HTML pages
of statistik.d-u-v.org, scrapes the result table into rows and prints them as
CSV (default), Markdown or JSON. (The `json/m*.php` endpoints earlier versions
used answer HTTP 401 since late 2026: they are reserved for DUV's own app.)

    records        national / continental best performances per age group
    rankings       international best list for a year (or all-time), paginated
    runner         one runner: header, personal bests, every performance
    search-runner  find runner IDs by name ("Smith" or "Smith, John")
    search-event   find event IDs by name ("Spartathlon" or "York,100,USA")
    event          finisher list of one event
    event-detail   metadata of one event (organizer, venue, limits, editions)
    calendar       races in a year (past or future) with optional filters
    event-history  every edition of a race, its winners and course records
    multiple-finishers  runners ranked by finishes of one race series
    event-list     past events with finisher counts, km bounds, surface filter
    club           results of a club's runners, by partial club name
    champions      IAU (or German) championship medallists per edition
    stats          statistics pages: lifetime mileage, km per year, oldest
                   finishers, time spans, female overall winners, results
                   abroad, long-running races, 100x100 mi club, doping cases
    head-to-head   two runners' shared races and who finished ahead
    progression    best-so-far progression of a national/world best
    get            the result table of any other DUV page, as rows

`records` is the workhorse: `--nat` and `--dist` are repeatable, so one call can
pull a whole country's record table across every distance, or one distance
across several countries, into a single CSV. The site's own page shows one
country x one distance at a time, which is why this exists.

Examples:

    duv.py records --nat HUN --dist all --overall-only --format md
    duv.py records --nat HUN --nat SVK --nat CZE --dist 100km --dist 24h
    duv.py records --nat 1 --dist 24h --type track --cat YOB --out europe-24h-track.csv
    duv.py rankings --year 2024 --dist 100km --gender W --nat HUN
    duv.py rankings --year all --dist 24h --gender M --pages all --primary-only --out 24h-alltime.csv
    duv.py runner --name "Berces, Edit"
    duv.py event --id 100580 --format md
    duv.py calendar --year 2024 --country HUN --dist 100km
    duv.py event-history --id 100580 --format md
    duv.py progression --nat HUN --dist 24h --gender W
    duv.py head-to-head --runner 3510 --runner 10017
    duv.py stats lifetime-mileage --country HUN --gender W
    duv.py champions --dist 24hWC --cnt 3
    duv.py club --name "Sri Chinmoy" --year 2024
    duv.py get "recordsGER.php?dist=100km"

DUV rarely reports a bad parameter value: it shows an empty or unfiltered
table. The client exits or prints a note where that can be told apart from a
genuinely empty list.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import NoReturn

BASE = "https://statistik.d-u-v.org/"

RECORD_DISTANCES = ["50km", "50mi", "100km", "100mi", "1000km", "1000mi",
                    "6h", "12h", "24h", "48h", "6d"]
RECORD_TYPES = {"overall": "0", "road": "1", "track": "2", "indoor": "3"}
RANKING_CAP = 10000  # getintbestlist.php never lists more performances than this
SPLIT_FLAGS = {"S": "split", "T": "track", "I": "indoor"}


def describe_flags(code: str) -> str:
    """DUV marks a record with up to three letters: S(plit), T(rack), I(ndoor)."""
    return ",".join(SPLIT_FLAGS.get(ch, ch) for ch in code.strip())


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #

_last_request = 0.0
_use_curl = False
RETRIES = 4


class Transient(Exception):
    """A failure worth retrying: refused/dropped connection, timeout, HTTP 5xx."""


def fetch_text(url: str, delay: float) -> str:
    """GET a URL politely, returning the body with any UTF-8 BOM stripped.

    urllib is tried first; when the local
    Python has no CA bundle (a common macOS python.org install) the SSL
    verification fails, and curl — which uses the system trust store — takes
    over transparently. The server refuses or drops connections in bursts,
    so transient failures are retried with a growing pause.
    """
    for attempt in range(RETRIES):
        try:
            return _fetch_once(url, delay)
        except Transient as exc:
            if attempt == RETRIES - 1:
                sys.exit(f"error: cannot reach {url} after {RETRIES} tries: {exc}")
            pause = 5 * 2 ** attempt
            print(f"note: {exc}; retrying in {pause}s", file=sys.stderr)
            time.sleep(pause)
    raise AssertionError("unreachable")


def _fetch_once(url: str, delay: float) -> str:
    global _last_request, _use_curl
    wait = delay - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    _last_request = time.monotonic()

    if not _use_curl:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "duv-skill/2.0"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                return resp.read().decode("utf-8-sig", errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code >= 500:
                raise Transient(f"HTTP {exc.code}") from exc
            http_error(url, exc.code)
        except urllib.error.URLError as exc:
            if not isinstance(exc.reason, ssl.SSLError) or not shutil.which("curl"):
                raise Transient(str(exc.reason)) from exc
            _use_curl = True
        except (TimeoutError, ConnectionError) as exc:
            raise Transient(str(exc) or type(exc).__name__) from exc
    proc = subprocess.run(["curl", "-sSL", "--max-time", "90", "-w", "\n%{http_code}", url],
                          capture_output=True)
    if proc.returncode:
        raise Transient(f"curl: {proc.stderr.decode(errors='replace').strip()}")
    body, _, code = proc.stdout.decode("utf-8-sig", errors="replace").rpartition("\n")
    if code.startswith("2"):
        return body
    if code.startswith("5") or code == "000":
        raise Transient(f"HTTP {code}")
    http_error(url, int(code))


def http_error(url: str, code: int) -> NoReturn:
    hint = {400: "DUV answers 400 to an unknown id; resolve it with search-runner/search-event.",
            401: "DUV now requires a login for this page."}.get(code, "")
    sys.exit(f"error: HTTP {code} for {url}" + (f"\n       {hint}" if hint else ""))


def page_url(page: str, params: dict) -> str:
    query = {k: v for k, v in params.items() if v not in (None, "")}
    query["language"] = "EN"
    return BASE + page + "?" + urllib.parse.urlencode(query)


def fetch_page(page: str, params: dict, delay: float) -> str:
    return fetch_text(page_url(page, params), delay)


def hit_count(text: str) -> tuple[int, int] | None:
    """(last row shown, total) from "1 to 1000 of 9943 search results"."""
    m = re.search(r"\d+ to (\d+) of (\d+) search results", text)
    return (int(m.group(1)), int(m.group(2))) if m else None


def fetch_pages(page: str, params: dict, pages: str, delay: float) -> list[str]:
    """Consecutive result pages of a list, up to `pages` (a count or 'all')."""
    texts, number = [], 1
    while True:
        text = fetch_page(page, {**params, "page": number if number > 1 else None}, delay)
        texts.append(text)
        more = re.search(rf"[?&;]page={number + 1}\b", text)
        if not more:
            return texts
        if pages != "all" and number >= int(pages):
            shown = hit_count(text)
            print(f"note: stopped after page {number}"
                  + (f" ({shown[0]} of {shown[1]} rows)" if shown else "")
                  + "; use --pages all for the rest", file=sys.stderr)
            return texts
        number += 1


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #

def emit(rows: list[dict], fmt: str, out: str | None, raw=None) -> None:
    """Write rows as csv/md, or as json: `raw` if given (a nested form), else the rows."""
    if fmt == "json":
        text = json.dumps(raw if raw is not None else rows, ensure_ascii=False, indent=1)
    elif fmt == "md":
        text = to_markdown(rows)
    else:
        text = to_csv(rows)
    if out:
        with open(out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        print(f"{len(rows)} rows -> {out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def columns(rows: list[dict]) -> list[str]:
    """Union of the rows' keys in first-seen order (scraped rows can differ)."""
    return list(dict.fromkeys(k for row in rows for k in row))


def to_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    import io
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns(rows), restval="")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def to_markdown(rows: list[dict]) -> str:
    if not rows:
        return "(no rows)\n"
    cols = columns(rows)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(c, "")).replace("|", "\\|") for c in cols) + " |")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# HTML scraping
# --------------------------------------------------------------------------- #

ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
CELL_RE = re.compile(r"<t([hd])[^>]*>(.*?)</t[hd]>", re.S)
RUNNER_LINK = re.compile(r"getresultperson\.php\?runner=(\d+)")
EVENT_LINK = re.compile(r"(?:getresultevent|eventdetail)\.php\?event=(\d+)")
COLUMN_NAMES = {"surname, first name": "name", "nat.": "nat", "nationality": "nat",
                "m/f": "gender", "rank m/f": "rank_gender", "cat. rank": "rank_cat",
                "year of birth": "yob", "event (country)": "event"}


def cell_text(raw: str) -> str:
    raw = re.sub(r"<span class='hideSpan'>.*?</span>", "", raw, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).replace("\xa0", " ").split())


def column_key(text: str, index: int) -> str:
    """Snake-case column name; "" for an unlabelled icon column (dropped)."""
    t = text.lower()
    if not t:
        return "rank" if index == 0 else ""
    if t.endswith("surname, first name"):  # header may carry an "Original name" toggle
        return "name"
    return COLUMN_NAMES.get(t) or re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def scrape_table(text: str, blank: str = "") -> list[dict]:
    """Rows of the result table(s) below a DUV page's filter form.

    Handles the page shapes the statistics, champions and list pages share: a
    <th> header row, one-cell group rows ("men", "10/2024") carried into a
    `group` column, "<b>Date: </b>" label rows that set context for the
    tables after them, and rowspan continuation rows (the second race of a
    time-span pair) folded into the previous row as `<column>_2`. `blank` names
    the header-less column (the I/T/S flag of rankings and records).
    """
    start = text.rfind("</form>")
    rows, cols, group, context = [], [], "", {}
    for tr in ROW_RE.findall(text[start:] if start != -1 else text):
        cells = CELL_RE.findall(tr)
        if not cells:
            continue
        texts = [cell_text(c[1]) for c in cells]
        if [c[0] for c in cells].count("h") >= 3:
            cols, group = [column_key(t, i) or blank for i, t in enumerate(texts)], ""
            continue
        label = re.match(r"\s*<b>\s*([^<:]+):\s*</b>", cells[0][1])
        if label and len(cells) <= 3:
            key = column_key(label.group(1), 1)
            context[key] = texts[1] if len(texts) > 1 else ""
            event = EVENT_LINK.search(tr)
            if event:
                context["event_id"] = event.group(1)
            continue
        if not cols:
            continue
        runner, event = RUNNER_LINK.search(tr), EVENT_LINK.search(tr)
        if len(cells) == 1:
            group = texts[0]
        elif len(cells) == len(cols):
            rec = {**context, **({"group": group} if group else {}),
                   **{k: v for k, v in zip(cols, texts) if k}}
            if runner:
                rec["person_id"] = runner.group(1)
            if event:
                rec["event_id"] = event.group(1)
            rows.append(rec)
        elif rows and len(cells) < len(cols):
            # rowspan continuation: these cells fill the table's last columns
            for key, value in zip(cols[-len(cells):], texts):
                if key:
                    rows[-1][f"{key}_2"] = value
            if event:
                rows[-1]["event_id_2"] = event.group(1)
    return rows


def iso_dates(raw: str) -> tuple[str, str]:
    """DUV's "28.-29.09.2024" -> ("2024-09-28", "2024-09-29"); end is "" for one day.

    Other shapes come back unchanged, so nothing is lost on an odd entry.
    """
    m = re.fullmatch(r"(?:(\d\d)\.(?:(\d\d)\.(\d{4})?)?-)?(\d\d)\.(\d\d)\.(\d{4})", raw.strip())
    if not m:
        return raw.strip(), ""
    d1, m1, y1, d2, m2, y2 = m.groups()
    end = f"{y2}-{m2}-{d2}"
    if not d1:
        return end, ""
    m1 = m1 or m2
    y1 = y1 or (str(int(y2) - 1) if m1 > m2 else y2)
    return f"{y1}-{m1}-{d1}", end


def split_venue(raw: str) -> tuple[str, str]:
    """"Mile End South, SA (AUS)" -> ("Mile End South, SA", "AUS")."""
    m = re.fullmatch(r"(.*?)\s*\(([A-Z]{3})\)", raw.strip())
    return (m.group(1), m.group(2)) if m else (raw.strip(), "")


def split_name(raw: str) -> tuple[str, str]:
    last, _, first = raw.partition(",")
    return last.strip(), first.strip()


def nation(token: str | None) -> str | None:
    """IOC codes are uppercase on DUV; `all` and the continent digits are not."""
    return token.upper() if token and token.isalpha() and token.lower() != "all" else token


def labelled_values(text: str) -> dict[str, str]:
    """The "<b>Label: </b></td><td>value</td>" pairs of a detail or profile page."""
    pairs = re.findall(r"<b>([^<:]+):(?:\s|&nbsp;)*</b>\s*</td>\s*<td[^>]*>(.*?)</td>", text, re.S)
    return {cell_text(k): cell_text(v) for k, v in pairs}


# --------------------------------------------------------------------------- #
# Subcommands
# --------------------------------------------------------------------------- #

def fetch_records(nat: str, dist: str, surface: str, scheme: str, delay: float) -> list[dict]:
    text = fetch_page("bestperfcountry.php", {
        "nat": nat, "dist": dist, "type": RECORD_TYPES[surface], "cat": scheme}, delay)
    titles = re.findall(r"Best Performances ([^<]*)", text)
    if titles and not titles[0].split(" for ", 1)[-1].strip():
        # an unknown nation still gets a table: runners filed without a country
        sys.exit(f"error: DUV knows no nation {nat!r} (use an IOC-3 code or continent 1-6)")
    if not titles:
        print(f"note: no {dist} best performances for {nat}", file=sys.stderr)
    return scrape_table(text, blank="flag")


def cmd_records(args) -> None:
    distances = RECORD_DISTANCES if "all" in args.dist else args.dist
    unknown = [d for d in distances if d not in RECORD_DISTANCES]
    if unknown:  # DUV would answer with an empty page or an unlabelled list
        sys.exit(f"error: unknown distance {', '.join(unknown)}; use {', '.join(RECORD_DISTANCES)} or all")
    rows = []
    for nat in map(nation, args.nat):
        for dist in distances:
            for rec in fetch_records(nat, dist, args.type, args.cat, args.delay):
                gender = rec["cat"][:1]
                if args.gender != "all" and gender != args.gender:
                    continue
                if args.overall_only and not rec["cat"].endswith("Overall"):
                    continue
                date, end = iso_dates(rec["date"])
                city, country = split_venue(rec["venue_country"])
                name, athlete_nat = split_venue(rec["name"])  # "(UKR)" on continental lists
                rows.append({
                    "nat": nat, "dist": dist, "type": args.type, "scheme": args.cat,
                    "gender": gender, "cat": rec["cat"], "perf": rec["performance"],
                    "flag": describe_flags(rec["flag"]), "name": name,
                    "athlete_nat": athlete_nat or nat,
                    "person_id": rec.get("person_id", ""), "dob": rec["dob"], "club": rec["club"],
                    "event_id": rec.get("event_id", ""), "city": city, "country": country,
                    "date": end or date})
    emit(rows, args.format, args.out)


def fetch_rankings(params: dict, pages: str, delay: float) -> tuple[list[dict], int]:
    """Rows of getintbestlist.php (2000 per page) and the total DUV reports."""
    texts = fetch_pages("getintbestlist.php", params, pages, delay)
    total = hit_count(texts[0])
    rows = []
    for text in texts:
        for r in scrape_table(text, blank="flag"):
            last, first = split_name(r["name"])
            city, country = split_venue(r["venue_country"])
            rows.append({
                "rank": r["rank"], "perf": r["performance"], "flag": describe_flags(r["flag"]),
                "first_name": first, "last_name": last, "nat": r["nat"], "dob": r["dob"],
                "cat": r["cat"], "cat_rank": r["rank_cat"], "date": iso_dates(r["date"])[0],
                "city": city, "country": country, "event_id": r.get("event_id", ""),
                "person_id": r.get("person_id", ""),
                "age_graded": r.get("age_graded_performance", "")})
    if not rows:
        print("note: 0 results; an unrecognised dist/nat/cat token looks the same as an empty "
              "list on DUV", file=sys.stderr)
    return rows, total[1] if total else len(rows)


def cmd_rankings(args) -> None:
    rows, total = fetch_rankings({
        "year": args.year, "dist": args.dist, "gender": args.gender, "nat": nation(args.nat),
        "cat": args.cat, "label": args.label, "tt": args.tt}, args.pages, args.delay)
    if total >= RANKING_CAP:
        print(f"note: DUV cuts this list at {RANKING_CAP} performances; filter by nat, cat or "
              "year to see beyond them", file=sys.stderr)
    if args.primary_only:
        rows = [r for r in rows if not r["rank"].startswith("(")]
    emit(rows, args.format, args.out)


def resolve_runner(args) -> str:
    return args.id or resolve_name(args.name, args.delay)


def search_runners(name: str, delay: float) -> list[dict]:
    """Hits of searchrunner.php; a single hit redirects straight to the profile."""
    text = fetch_page("searchrunner.php", {"sname": name}, delay)
    info = labelled_values(text)
    if "RunnerID" in info:
        last, first = split_name(info.get("Name", ""))
        years = re.findall(r"<th colspan='3'[^>]*><b>(\d{4})</b></th>", text)
        return [{"person_id": info["RunnerID"], "last_name": last, "first_name": first,
                 "nat": info.get("Nationality", ""), "yob": info.get("Year of birth", ""),
                 "gender": "", "club": info.get("Club", ""), "city": info.get("Residence", ""),
                 "active": f"{min(years)}-{max(years)}" if years else ""}]
    rows = []
    for r in scrape_table(text):
        last, first = split_name(r["name"])
        rows.append({"person_id": r.get("person_id", ""), "last_name": last, "first_name": first,
                     "nat": r["nat"], "yob": r["yob"], "gender": r["gender"], "club": r["club"],
                     "city": r["residence"], "active": r["time_span"]})
    return rows


def resolve_name(name: str, delay: float) -> str:
    """Runner id for a name that must match exactly one DUV runner."""
    matches = search_runners(name, delay)
    if not matches:
        sys.exit(f"error: no runner matches {name!r}; try without accents, or surname only")
    if len(matches) != 1:
        listing = "\n".join(f"  {h['person_id']:>8}  {h['last_name']}, {h['first_name']}  {h['nat']}  "
                            f"b.{h['yob'] or '?'}  {h['club']}  active {h['active']}"
                            for h in matches[:30])
        sys.exit(f"error: {len(matches)} runners match {name!r}; pass the id instead\n{listing}")
    return matches[0]["person_id"]


def fetch_runner(runner_id: str, delay: float) -> dict:
    """Profile page -> header, personal_bests, performances, comparison."""
    text = fetch_page("getresultperson.php", {"runner": runner_id}, delay)
    info = labelled_values(text)
    if "Name" not in info:
        sys.exit(f"error: no runner {runner_id!r} on DUV")
    cats = {k: v for k, v in re.findall(r">Cat\. (german|internat\.)</a>:\s*([^)<]*)\)", text)}
    totals = re.search(r"\d+ search results \((\d+) Events?, ([\d.]+) km\)", text)
    header = {"person_id": runner_id, "name": info["Name"], "nat": info.get("Nationality", ""),
              "dob": info.get("Date of birth", ""), "yob": info.get("Year of birth", ""),
              "club": info.get("Club", ""), "residence": info.get("Residence", ""),
              "cat_int": cats.get("internat.", ""), "cat_ger": cats.get("german", ""),
              "events": totals.group(1) if totals else "", "km": totals.group(2) if totals else ""}
    # the anchors also appear as links in a <noscript> menu, so match the <a name>
    runs, _, rest = text.partition("<a name='PersonalBest'>")
    bests, _, comparison = rest.partition("<a name='comparison'>")
    return {"header": header, "personal_bests": parse_bests(bests),
            "performances": parse_performances(runs), "comparison": parse_comparison(comparison)}


def parse_performances(text: str) -> list[dict]:
    """Two table rows per race: date/event/distance, then performance and ranks."""
    rows, race = [], None
    for tr in ROW_RE.findall(text):
        cells = [cell_text(c[1]) for c in CELL_RE.findall(tr)]
        event = EVENT_LINK.search(tr)
        if event and len(cells) == 3:
            date, end = iso_dates(cells[0])
            name, country = split_venue(cells[1])
            race = {"date": date, "end_date": end, "event": name, "country": country,
                    "dist": cells[2], "event_id": event.group(1)}
        elif race and len(cells) == 6:
            cat, _, rank_cat = cells[5].removeprefix("Cat").rpartition(":")
            rows.append({**{k: race[k] for k in ("date", "end_date", "event", "country", "dist")},
                         "perf": cells[0], "rank_overall": cells[3].rpartition(":")[2].strip(),
                         "rank_gender": cells[4].rpartition(":")[2].strip(),
                         "cat": cat.strip(), "rank_cat": rank_cat.strip(), "club": cells[2],
                         "event_id": race["event_id"]})
            race = None
    return rows


def parse_bests(text: str) -> list[dict]:
    """PB table: one row per distance, one column per year ("7:25:21 (3/1)")."""
    years, rows = [], []
    for tr in ROW_RE.findall(text):
        cells = [cell_text(c[1]) for c in CELL_RE.findall(tr)]
        if len(cells) > 1 and cells[1] == "PB":
            years = cells[2:]
        elif years and len(cells) == len(years) + 2:
            per_year = {}
            for year, cell in zip(years, cells[2:]):
                perf, _, rank = cell.partition("(")
                if perf.strip():
                    per_year[year] = {"perf": perf.strip(), "rank_int_nat": rank.strip(" )")}
            best = next((y for y in per_year if per_year[y]["perf"] == cells[1]), "")
            rows.append({"dist": cells[0], "pb": cells[1], "pb_year": best,
                         "rank_int_nat": per_year.get(best, {}).get("rank_int_nat", ""),
                         "per_year": per_year})
    return rows


def parse_comparison(text: str) -> list[dict]:
    years, rows = [], []
    for tr in ROW_RE.findall(text):
        cells, event = [cell_text(c[1]) for c in CELL_RE.findall(tr)], EVENT_LINK.search(tr)
        if not event and len(cells) > 2 and cells[2].isdigit():
            years = cells[2:]
        elif event and years and len(cells) == len(years) + 2:
            rows.append({"event": cells[0], "event_id": event.group(1), "finishes": cells[1],
                         "per_year": {y: c for y, c in zip(years, cells[2:]) if c}})
    return rows


def cmd_runner(args) -> None:
    data = fetch_runner(resolve_runner(args), args.delay)
    rows, header = data["performances"], data["header"]
    if args.format == "json":
        emit(rows, "json", args.out, data)
        return
    pbs = [{**{k: v for k, v in b.items() if k != "per_year"},
            "years_ranked": ", ".join(b["per_year"])} for b in data["personal_bests"]]
    summary = [
        f"# {header['name']}  (DUV id {header['person_id']})",
        f"Nationality: {header['nat']}  DOB: {header['dob'] or header['yob']}  "
        f"Club: {header['club']}  Residence: {header['residence']}",
        f"Age groups: {header['cat_int']} (int) / {header['cat_ger']} (ger)  "
        f"Events: {header['events']}  Total: {header['km']} km",
        "", "## Personal bests (ranking-eligible distances only)", "", "",
    ]
    text = "\n".join(summary) + to_markdown(pbs) + "\n## All performances\n\n"
    text += to_markdown(rows) if args.format == "md" else to_csv(rows)
    write_text(text, args.out, f"{len(rows)} performances")


def write_text(text: str, out: str | None, what: str) -> None:
    if out:
        with open(out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        print(f"{what} -> {out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def cmd_search_runner(args) -> None:
    rows = search_runners(args.name, args.delay)
    if not rows:
        print(f"note: no runner matches {args.name!r}; try without accents, "
              "or surname only", file=sys.stderr)
    emit(rows, args.format, args.out)


def race_row(r: dict, venue: str) -> dict:
    """Columns the event search and the calendar have in common."""
    date, end = iso_dates(r["date"])
    city, country = split_venue(venue)
    return {"date": date, "end_date": end, "event": r["event"],
            "dist": r.get("distance") or r.get("distance_duration", ""),
            "city": city, "country": country, "iau_label": r.get("iau_label", ""),
            "results": r.get("results", ""), "event_id": r.get("event_id", "")}


def cmd_search_event(args) -> None:
    text = fetch_page("searchevent.php", {"sname": args.name}, args.delay)
    rows = [{**race_row(r, r["venue_country"]), "record_proof": r["ranking_eligible"]}
            for r in scrape_table(text)]
    if not rows:
        # a single hit may redirect to that event instead of listing it
        event = EVENT_LINK.search(text)
        info = labelled_values(text)
        if event and "Event" in info:
            date, end = iso_dates(info.get("Date", ""))
            rows = [{"date": date, "end_date": end, "event": info["Event"],
                     "dist": info.get("Distance", info.get("Length/Duration", "")),
                     "event_id": event.group(1)}]
        else:
            print(f"note: no event matches {args.name!r}; try a shorter name or the town",
                  file=sys.stderr)
    emit(rows, args.format, args.out)


def html_cells(row: str) -> list[str]:
    """Text of each <td> in one table row, tags and entities stripped."""
    return [html.unescape(re.sub(r"<[^>]+>", "", cell)).replace("\xa0", " ").strip()
            for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]


# Result-table headers of getresultevent.php (language=EN) -> output column.
EVENT_COLUMNS = {"Rank": "rank", "Performance": "perf", "Surname, first name": "name",
                 "Club": "club", "Nat.": "nat", "YOB": "yob", "M/F": "gender",
                 "Rank M/F": "rank_gender", "Cat": "cat", "Cat. Rank": "rank_cat",
                 "Avg.Speed km/h": "speed_kmh", "Age graded performance": "age_graded"}


def cmd_event(args) -> None:
    rows, page = [], 1
    while True:
        text = fetch_text(f"{BASE}getresultevent.php?event={args.id}&language=EN&page={page}",
                          args.delay)
        if page == 1:
            info = dict(re.findall(r"<b>([^<:]+):\s*</b></td>\s*<td[^>]*>(.*?)</td>", text, re.S))
            info = {k: html.unescape(re.sub(r"<[^>]+>|\s+", " ", v)).strip() for k, v in info.items()}
            if "Event" not in info:
                sys.exit(f"error: no event {args.id!r} on DUV (check the id with search-event)")
            total = re.search(r"(\d+) search results", text)
            print(f"# {info.get('Event', '')}  {info.get('Date', '')}  {info.get('Distance', '')}  "
                  f"finishers: {info.get('Finishers', '')}  "
                  f"ranking-eligible: {info.get('Ranking eligible', '')}", file=sys.stderr)
            heads = [re.sub(r"<[^>]+>|\s+", " ", h).strip()
                     for h in re.findall(r"<th[^>]*>(.*?)</th>", text, re.S)]
            # the name header also carries an "Original name" toggle link
            cols = ["name" if h.endswith("first name") else EVENT_COLUMNS.get(h, h) for h in heads]
        for tr in re.findall(r"<tr class='(?:odd|even)'>(.*?)</tr>", text, re.S):
            rec = dict(zip(cols, html_cells(tr)))
            orig = re.search(r"class='hideSpan'>(.*?)</span>", tr, re.S)
            if orig:  # the name cell also holds the original-script name, hidden
                rec["name"] = rec.get("name", "").replace(
                    html.unescape(re.sub(r"<[^>]+>", "", orig.group(1))).replace("\xa0", " ").strip(), "").strip()
            last, _, first = rec.pop("name", "").partition(",")
            runner = re.search(r"getresultperson\.php\?runner=(\d+)", tr)
            rows.append({"rank": rec.get("rank", ""), "perf": rec.get("perf", ""),
                         "last_name": last.strip(), "first_name": first.strip(),
                         **{k: v for k, v in rec.items() if k not in ("rank", "perf")},
                         "person_id": runner.group(1) if runner else ""})
        more = f"page={page + 1}'" in text
        if not more or (args.pages != "all" and page >= int(args.pages)):
            if more:
                print(f"note: stopped after page {page} ({len(rows)} of "
                      f"{total.group(1) if total else '?'} rows; use --pages all)", file=sys.stderr)
            break
        page += 1
    emit(rows, args.format, args.out, rows)


def fetch_event(event_id: str, delay: float) -> tuple[dict, list[dict]]:
    """eventdetail.php -> its labelled fields and every edition with its winners.

    Splits (an intermediate time filed as its own event) are in the page as
    hidden rows and come back with split=True.
    """
    text = fetch_page("eventdetail.php", {"event": event_id}, delay)
    info = labelled_values(text)
    if not info.get("Event"):  # an unknown id gets an empty page, not an error
        sys.exit(f"error: no event {event_id!r} on DUV (check the id with search-event)")
    block = text.partition("id='EvtRslt'")[2].partition("</tbody>")[0]
    editions = []
    for attrs, tr in re.findall(r"<tr([^>]*)>(.*?)</tr>", block, re.S):
        event, cells = EVENT_LINK.search(tr), CELL_RE.findall(tr)
        if not event or len(cells) != 3:
            continue
        first = cell_text(cells[0][1])
        length = cell_text(re.search(r"<a [^>]*>(.*?)</a>", cells[0][1], re.S).group(1))
        field = re.search(r"\((\d+) M, (\d+) F\)", first)
        men, women = parse_winner(cell_text(cells[1][1])), parse_winner(cell_text(cells[2][1]))
        editions.append({
            "date": iso_dates(first.split()[0])[0], "event_id": event.group(1), "length": length,
            "finishers_m": field.group(1) if field else "",
            "finishers_w": field.group(2) if field else "",
            "winner_m": men["name"], "perf_m": men["perf"],
            "winner_w": women["name"], "perf_w": women["perf"], "split": "hideSpan" in attrs})
    return info, editions


def cmd_event_detail(args) -> None:
    info, editions = fetch_event(args.id, args.delay)
    if args.format == "json":
        emit([], "json", args.out, {"details": info, "editions": editions})
        return
    render = to_markdown if args.format == "md" else to_csv
    write_text(render([{"field": k, "value": v} for k, v in info.items()]) + "\n"
               + render([{k: v for k, v in e.items() if not k.startswith(("winner", "perf"))}
                         for e in editions]), args.out, f"event {args.id}")


def cmd_calendar(args) -> None:
    texts = fetch_pages("calendar.php", {
        "year": args.year, "country": nation(args.country), "dist": args.dist,
        "cups": args.cups, "rproof": args.rproof}, args.pages, args.delay)
    rows = [{**race_row(r, r["venue_country"]), "status": r["status"]}
            for text in texts for r in scrape_table(text)
            if not args.cupname or args.cupname.lower() in r["status"].lower()]
    if not rows:
        print("note: no races; an unrecognised dist/country token looks the same as an empty "
              "calendar on DUV", file=sys.stderr)
    emit(rows, args.format, args.out)


# --------------------------------------------------------------------------- #
# Statistics and list pages
# --------------------------------------------------------------------------- #

def emit_scraped(page: str, params: dict, args) -> None:
    pages = getattr(args, "pages", None)
    texts = (fetch_pages(page, params, pages, args.delay) if pages
             else [fetch_page(page, params, args.delay)])
    rows = [row for text in texts for row in scrape_table(text)]
    count = hit_count(texts[-1])
    if not pages and count and count[0] < count[1]:
        print(f"note: DUV shows {count[0]} of {count[1]} rows; narrow the filters",
              file=sys.stderr)
    if not rows:
        print(f"note: no rows on {page} for {params}; an unrecognised token often looks "
              "like this", file=sys.stderr)
    emit(rows, args.format, args.out)


# stats <kind> -> page, and which filters that page understands
STATS_PAGES = {
    "lifetime-mileage": ("lifetimemileage.php", "country gender"),
    "year-km": ("yearkm.php", "country year gender"),
    "oldest-finishers": ("oldestfinishers.php", "country year gender"),
    "timespan": ("timespan.php", "country type years"),
    "female-winners": ("femalewinners.php", "country year dist"),
    "top-abroad": ("toprankabroad.php", "country year dist gender cnt"),
    "long-running-races": ("longrunningraces.php", "country dist"),
    "100x100mi": ("100x100miclub.php", "country gender"),
    "doping": ("doping.php", "country gender"),
}


def cmd_stats(args) -> None:
    page, allowed = STATS_PAGES[args.kind]
    params = {k: getattr(args, k) for k in allowed.split()}
    ignored = [k for k in ("country", "year", "gender", "dist", "type", "years", "cnt")
               if k not in allowed.split() and getattr(args, k) not in (None, "")]
    if ignored:
        print(f"note: {args.kind} has no {', '.join(ignored)} filter; ignored", file=sys.stderr)
    emit_scraped(page, params, args)


def cmd_champions(args) -> None:
    page = "championsGER.php" if args.ger else "championsIAU.php"
    emit_scraped(page, {"dist": args.dist, "cnt": args.cnt, "cat": args.cat or "all"}, args)


def cmd_multiple_finishers(args) -> None:
    emit_scraped("multiplefinish.php", {"event": args.id, "gender": args.gender}, args)


def cmd_club(args) -> None:
    """getresultclub.php has no header row; year and runner are heading lines."""
    text = fetch_page("getresultclub.php", {
        "club": args.name, "year": args.year, "racetype": "Y" if args.eligible else None}, args.delay)
    rows, last, first, person = [], "", "", ""
    for tr in ROW_RE.findall(text[text.rfind("</form>"):]):
        cells = [cell_text(c[1]) for c in CELL_RE.findall(tr)]
        runner, event = RUNNER_LINK.search(tr), EVENT_LINK.search(tr)
        if len(cells) == 1 and runner:
            (last, first), person = split_name(cells[0]), runner.group(1)
        elif len(cells) == 8 and event:
            cat, _, rank_cat = cells[5].removeprefix("Cat").rpartition(":")
            date, end = iso_dates(cells[6])
            rows.append({"last_name": last, "first_name": first, "date": date, "end_date": end,
                         "event": cells[7], "dist": cells[1], "perf": cells[0],
                         "rank_overall": cells[3].rpartition(":")[2].strip(),
                         "rank_gender": cells[4].rpartition(":")[2].strip(),
                         "cat": cat.strip(), "rank_cat": rank_cat.strip(),
                         "event_id": event.group(1), "person_id": person})
    total = re.search(r"(\d+) search results", text)
    if total and int(total.group(1)) != len(rows):
        print(f"note: read {len(rows)} of {total.group(1)} results", file=sys.stderr)
    if not rows:
        print(f"note: no results for club {args.name!r}; try a shorter part of its name",
              file=sys.stderr)
    emit(rows, args.format, args.out)


def cmd_event_list(args) -> None:
    emit_scraped("geteventlist.php", {
        "year": args.year, "country": args.country, "dist": args.dist, "surface": args.surface,
        "label": "Y" if args.iau else None, "from": args.km_from, "to": args.km_to,
        "sort": "2" if args.sort == "finishers" else None, "club": args.club}, args)


# --------------------------------------------------------------------------- #
# Derived views
# --------------------------------------------------------------------------- #

def perf_value(perf: str) -> float | None:
    """Comparable number for a DUV performance: seconds for a time, km for a distance.

    Times look like "7:25:21 h", "07:25:21" or "2d 03:04:05"; distances like
    "250.106 km" or "250.106". Lower is better for times, higher for distances.
    """
    p = perf.replace("h", "").replace("km", "").strip()
    if ":" not in p:
        try:
            return float(p)
        except ValueError:
            return None
    days = 0
    if "d" in p:
        d, _, p = p.partition("d")
        days = int(d.strip() or 0)
    parts = [int(x) for x in p.strip().split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    return days * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]


def is_timed(dist: str) -> bool:
    """True for fixed-time events (6h, 24h, 6d), where more km is better."""
    return bool(re.fullmatch(r"\d+\s*[hd]", dist.strip()))


def better(a: float, b: float, timed: bool) -> bool:
    return a > b if timed else a < b


def parse_winner(raw: str) -> dict:
    """"Miklos Ori 04:39:08 h" -> name, performance."""
    m = re.fullmatch(r"(.*?)\s*((?:\d+d\s*)?\d[\d:.]*\s*(?:h|km)?)", raw.strip())
    return {"name": m.group(1), "perf": m.group(2)} if m else {"name": raw.strip(), "perf": ""}


def cmd_event_history(args) -> None:
    info, editions = fetch_event(args.id, args.delay)
    rows = [{k: v for k, v in e.items() if k != "split"}
            for e in editions if args.splits or not e["split"]]
    best = {}
    for e in rows:
        for gender, side in (("M", "m"), ("W", "w")):
            value = perf_value(e[f"perf_{side}"])
            if not value:
                continue
            key = (e["length"], gender)
            timed = is_timed(e["length"].removesuffix("Split").strip())
            if key not in best or better(value, best[key][0], timed):
                best[key] = (value, {"length": e["length"], "gender": gender,
                                     "perf": e[f"perf_{side}"], "name": e[f"winner_{side}"],
                                     "date": e["date"], "event_id": e["event_id"]})
    records = [rec for _, (_, rec) in sorted(best.items())]
    if args.format == "json":
        emit([], "json", args.out, {"event": info["Event"], "venue": info.get("Start in (Country)", ""),
                                    "editions": rows, "course_records": records})
        return
    md = args.format == "md"
    render = to_markdown if md else to_csv
    text = (f"# {info['Event']} — {info.get('Start in (Country)', '')}, {len(rows)} editions\n\n"
            if md else "") + render(rows)
    if records:
        text += ("\n## Course records (best winning performance per length)\n\n"
                 if md else "\n") + render(records)
    write_text(text, args.out, f"{len(rows)} editions")


SPLIT_NAME = re.compile(r"\bsplit\b", re.I)


def runner_results(runner_id: str, delay: float, splits: bool) -> tuple[str, dict]:
    """A runner's name and performances keyed by event id.

    DUV files an intermediate time (the 100 km split of a 24 h) as its own
    event named "... Split"; left in, one race would count twice.
    """
    data = fetch_runner(runner_id, delay)
    return data["header"]["name"], {p["event_id"]: p for p in data["performances"]
                                    if splits or not SPLIT_NAME.search(p["event"])}


def cmd_head_to_head(args) -> None:
    if len(args.runner) != 2:
        sys.exit("error: pass exactly two --runner values (DUV id or name)")
    ids = [r if r.isdigit() else resolve_name(r, args.delay) for r in args.runner]
    (name_a, perfs_a), (name_b, perfs_b) = (runner_results(i, args.delay, args.splits)
                                            for i in ids)
    rows, wins = [], [0, 0]
    for evt in sorted(set(perfs_a) & set(perfs_b), key=lambda e: perfs_a[e]["date"], reverse=True):
        a, b = perfs_a[evt], perfs_b[evt]
        ahead = ""
        if a["rank_overall"].isdigit() and b["rank_overall"].isdigit():
            ra, rb = int(a["rank_overall"]), int(b["rank_overall"])
            if ra != rb:
                wins[rb < ra] += 1
                ahead = name_b if rb < ra else name_a
            else:
                ahead = "tie"
        rows.append({"date": a["date"], "event": a["event"], "dist": a["dist"], "event_id": evt,
                     "perf_a": a["perf"], "rank_a": a["rank_overall"],
                     "perf_b": b["perf"], "rank_b": b["rank_overall"], "ahead": ahead})
    print(f"# {name_a} (a) vs {name_b} (b): {len(rows)} shared races, "
          f"{name_a} ahead {wins[0]}x, {name_b} ahead {wins[1]}x", file=sys.stderr)
    emit(rows, args.format, args.out)


def cmd_progression(args) -> None:
    """Best-so-far progression from the all-time ranking, oldest first."""
    perfs, total = fetch_rankings({"year": "all", "dist": args.dist, "gender": args.gender,
                                   "nat": nation(args.nat), "cat": args.cat, "tt": "brutto"},
                                  "all", args.delay)
    if total >= RANKING_CAP:
        print(f"note: DUV cuts the all-time list at {RANKING_CAP} performances, here at "
              f"{perfs[-1]['perf']}; early steps slower than that are missing", file=sys.stderr)
    perfs.sort(key=lambda r: r["date"])
    timed, best, rows = is_timed(args.dist), None, []
    for r in perfs:
        value = perf_value(r["perf"])
        if value and (best is None or better(value, best, timed)):
            best = value
            rows.append({k: r[k] for k in ("date", "perf", "flag", "first_name", "last_name", "nat",
                                           "cat", "city", "country", "event_id", "person_id")})
    emit(rows, args.format, args.out)


def cmd_get(args) -> None:
    url = args.url if args.url.startswith("http") else BASE + args.url.lstrip("/")
    if not url.startswith(BASE):
        sys.exit(f"error: not a DUV page: {url}")
    if "language=" not in url:
        url += ("&" if "?" in url else "?") + "language=EN"
    rows = scrape_table(fetch_text(url, args.delay))
    if not rows:
        print("note: no result rows found on that page", file=sys.stderr)
    emit(rows, args.format, args.out)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def build_parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=["csv", "md", "json"], default="csv",
                        help="csv (default), md table, or json")
    common.add_argument("--out", help="write to this file instead of stdout")
    common.add_argument("--delay", type=float, default=0.5,
                        help="seconds between requests (site is volunteer-run; default 0.5)")
    sub = top.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("records", parents=[common],
                       help="national/continental best performances per age group")
    p.add_argument("--nat", action="append", required=True,
                   help="IOC-3 country (HUN) or continent 1-6; repeatable. No world scope exists.")
    p.add_argument("--dist", action="append", required=True,
                   help=f"{', '.join(RECORD_DISTANCES)} or all; repeatable")
    p.add_argument("--type", choices=list(RECORD_TYPES), default="overall",
                   help="surface: overall (default), road, track, indoor")
    p.add_argument("--cat", choices=["DOB", "YOB"], default="DOB",
                   help="age-group scheme: DOB = IAU (U23/23/35/40..., default), "
                        "YOB = German year-of-birth groups (U20/20/30/35...)")
    p.add_argument("--gender", choices=["M", "W", "all"], default="all")
    p.add_argument("--overall-only", action="store_true",
                   help="keep just the open (MOverall/WOverall) rows")
    p.set_defaults(func=cmd_records)

    p = sub.add_parser("rankings", parents=[common], help="international best list")
    p.add_argument("--year", required=True, help="4-digit year or all")
    p.add_argument("--dist", required=True, help="50km, 100km, 24h, 6d, 1000mi ...")
    p.add_argument("--gender", choices=["M", "W"], required=True)
    p.add_argument("--nat", default="all", help="athlete nationality: IOC-3, continent 1-6, all")
    p.add_argument("--cat", help="age group, gender-prefixed: M40, WU23 ...")
    p.add_argument("--label", choices=["IAU"], help="IAU-labelled events only")
    p.add_argument("--tt", choices=["netto", "brutto"],
                   help="time type; DUV defaults to netto, which can differ by seconds from the "
                        "brutto time shown on event results and records pages")
    p.add_argument("--pages", default="1", help="how many 2000-row pages to fetch, or all")
    p.add_argument("--primary-only", action="store_true",
                   help="drop an athlete's secondary results (rows ranked '(2)', '(3)' ...)")
    p.set_defaults(func=cmd_rankings)

    p = sub.add_parser("runner", parents=[common], help="profile, PBs and all performances")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--id", help="DUV runner id")
    g.add_argument("--name", help='"Surname" or "Surname, Given" — must match exactly one runner')
    p.set_defaults(func=cmd_runner)

    p = sub.add_parser("search-runner", parents=[common], help="find runner ids")
    p.add_argument("name", help='"Smith" (prefix match) or "Smith, John"')
    p.set_defaults(func=cmd_search_runner)

    p = sub.add_parser("search-event", parents=[common], help="find event ids")
    p.add_argument("name", help='"Spartathlon" (name or town) or "York,100,USA"')
    p.set_defaults(func=cmd_search_event)

    p = sub.add_parser("event", parents=[common], help="finisher list")
    p.add_argument("--id", required=True, help="DUV event id")
    p.add_argument("--pages", default="all", help="how many 2000-row pages to fetch (default all)")
    p.set_defaults(func=cmd_event)

    p = sub.add_parser("event-detail", parents=[common], help="event metadata + editions")
    p.add_argument("--id", required=True, help="DUV event id")
    p.set_defaults(func=cmd_event_detail)

    p = sub.add_parser("calendar", parents=[common], help="races in a year, past or future")
    p.add_argument("--year", default="futur",
                   help="4-digit year, futur, past1, all")
    p.add_argument("--country", default="all", help="IOC-3 or continent 1-6")
    p.add_argument("--dist", help="100km, 24h, range code 1/2/4/8, or surface Road/Trail/...")
    p.add_argument("--cups", help="0 all, 1 DUV-Cup, 2 DUV-50km-Cup, 3 DUV-6h-Cup, "
                                  "4 IAU-50k-Trophy, 5 Championships, 6 ECU, 7 Anglo Celtic Plate")
    p.add_argument("--rproof", help="ranking-eligible: 0 all, 1 yes, 2 no")
    p.add_argument("--cupname", help="keep races whose status (cup/championship label) contains "
                                     "this, e.g. 'NC 24h' (national championships), 'IAU'")
    p.add_argument("--pages", default="all", help="how many 1000-row pages to fetch (default all)")
    p.set_defaults(func=cmd_calendar)

    p = sub.add_parser("event-history", parents=[common],
                       help="every edition of a race with its winners, plus course records")
    p.add_argument("--id", required=True, help="DUV event id of any edition")
    p.add_argument("--splits", action="store_true",
                   help="also list split results (intermediate times filed as own events)")
    p.set_defaults(func=cmd_event_history)

    p = sub.add_parser("multiple-finishers", parents=[common],
                       help="runners ranked by number of finishes of one race series")
    p.add_argument("--id", required=True, help="DUV event id of any edition")
    p.add_argument("--gender", choices=["all", "M", "W"])
    p.set_defaults(func=cmd_multiple_finishers)

    p = sub.add_parser("event-list", parents=[common],
                       help="past events with finisher counts (geteventlist.php)")
    p.add_argument("--year", default="all", help="4-digit year or all")
    p.add_argument("--country", help="venue country: IOC-3 or continent 1-6")
    p.add_argument("--dist", help="100km, 24h, range code 1/2/4/8 ...")
    p.add_argument("--surface", choices=["Road", "Trail", "Stage", "Track", "Indoo", "Elim",
                                         "Backy", "Walk"])
    p.add_argument("--iau", action="store_true", help="IAU-labelled events only")
    p.add_argument("--from", dest="km_from", help="minimum length in km")
    p.add_argument("--to", dest="km_to", help="maximum length in km")
    p.add_argument("--sort", choices=["date", "finishers"], default="date")
    p.add_argument("--club", help="events with finishers from this club (partial name)")
    p.add_argument("--pages", default="1", help="how many 1000-row pages to fetch, or all")
    p.set_defaults(func=cmd_event_list)

    p = sub.add_parser("club", parents=[common], help="results of a club's runners")
    p.add_argument("--name", required=True, help="part of the club name (3-25 characters)")
    p.add_argument("--year", default="all", help="4-digit year from 2001, or all")
    p.add_argument("--eligible", action="store_true", help="ranking-eligible races only")
    p.set_defaults(func=cmd_club)

    p = sub.add_parser("champions", parents=[common],
                       help="IAU (or German) championship medallists, every edition")
    p.add_argument("--dist", required=True,
                   help="IAU: 100kmWC 100kmEC 100kmAC 24hWC 24hEC 24hAC TrailWC 50kmWC; "
                        "German (--ger): 50km, '50km Track', 100km, '100km Track', 6h, 24h, "
                        "Ultratrail")
    p.add_argument("--cnt", choices=["1", "3", "10"], default="3", help="top N per gender")
    p.add_argument("--ger", action="store_true", help="German championships instead of IAU")
    p.add_argument("--cat", help="German only: age group (JUN, 20, 35 … 90), default all")
    p.set_defaults(func=cmd_champions)

    p = sub.add_parser("stats", parents=[common],
                       help="DUV statistics pages: mileage, longevity, oldest finishers ...")
    p.add_argument("kind", choices=list(STATS_PAGES))
    p.add_argument("--country", help="runner nationality: IOC-3, continent 1-6, or all")
    p.add_argument("--year", help="4-digit year or all")
    p.add_argument("--gender", help="M or W (all where the page allows it)")
    p.add_argument("--dist", help="distance token (female-winners, top-abroad, long-running-races)")
    p.add_argument("--type", help="timespan: 1 wins, 2 finishes >=160 km, 3 >=100 km, "
                                  "4 >=80 km, 5 >=45 km")
    p.add_argument("--years", help="timespan: minimum span 20/25/30/35/40/45 years")
    p.add_argument("--cnt", help="top-abroad: 1 wins, 3 podiums, 10 top tens, 10000 all")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("head-to-head", parents=[common],
                       help="two runners' shared races and who finished ahead")
    p.add_argument("--runner", action="append", required=True,
                   help="DUV id or unambiguous name; pass twice")
    p.add_argument("--splits", action="store_true",
                   help="also count split results (intermediate times filed as own events)")
    p.set_defaults(func=cmd_head_to_head)

    p = sub.add_parser("progression", parents=[common],
                       help="best-performance progression over time (record history)")
    p.add_argument("--dist", required=True, help="50km, 100km, 24h, 6d ...")
    p.add_argument("--gender", choices=["M", "W"], required=True)
    p.add_argument("--nat", default="all", help="athlete nationality: IOC-3, continent 1-6, all")
    p.add_argument("--cat", help="age group, gender-prefixed: M40, W55 ...")
    p.set_defaults(func=cmd_progression)

    p = sub.add_parser("get", parents=[common], help="result table of any other DUV page")
    p.add_argument("url", help="full URL or path such as recordsGER.php?dist=100km")
    p.set_defaults(func=cmd_get)
    return top


GLOBAL_FLAGS = ("--format", "--out", "--delay")


def hoist_global_flags(argv: list[str]) -> list[str]:
    """Move --format/--out/--delay given before the subcommand to after it.

    The shared flags live on each subcommand, so `duv.py --delay 2 runner …`
    would otherwise fail; both placements now work.
    """
    front, i = [], 0
    while i < len(argv) and argv[i].startswith("-") and argv[i] not in ("-h", "--help"):
        flag = argv[i].split("=", 1)[0]
        if flag not in GLOBAL_FLAGS:
            break
        take = 1 if "=" in argv[i] else 2
        front += argv[i:i + take]
        i += take
    if not front or i >= len(argv):
        return argv
    return [argv[i]] + front + argv[i + 1:]


def main(argv: list[str] | None = None) -> None:
    argv = hoist_global_flags(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
