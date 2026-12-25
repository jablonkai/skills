---
name: duv
description: "Search, retrieve and analyse data from the DUV Ultramarathon Statistics database (statistik.d-u-v.org, 10M+ results, 2.4M+ runners, 115k+ events). Use whenever the user asks about ultramarathon results, runners, races or rankings: national, continental and age-group records and their progression, personal bests, race results and course records, race history and winners, race calendars, IAU championship medallists, head-to-head comparisons, lifetime or yearly ultra mileage, oldest finishers, women who won outright, doping cases. Examples: 'Hungarian 100 km record', 'Spartathlon 2024 results', 'top 24 h women in 2024', 'course record at Ultrabalaton', 'who ran the most km in 2025', 'compare runner A and B'. Not for training data from Garmin/Strava or ITRA trail scores."
summary: "search and analyse the DUV Ultramarathon Statistics database (statistik.d-u-v.org) — runner profiles, event results and course records, rankings, calendars, national/continental records and their progression, IAU championships, head-to-head and mileage statistics"
category: data-lookup
compatibility: "Built against the DUV Ultramarathon Statistics site (statistik.d-u-v.org) public HTML pages as of December 2026; needs Python 3 and network access."
risk: low
tags:
  - ultrarunning
  - duv
  - race-results
  - records
  - statistics
  - web-scraping
allowed-tools: Bash, Read, WebFetch
argument-hint: "[runner name, event name, ranking or record query]"
license: GPL-3.0-only
metadata:
  version: "2.0.0"
  author: "Tamás Jablonkai"
---

# DUV Ultramarathon Statistics

`https://statistik.d-u-v.org/` is the canonical database of ultramarathon results worldwide.
It has no public API: the `json/m*.php` endpoints belong to DUV's own app and answer HTTP 401 to
everyone else since late 2026. Every page a visitor can open is still public, and
`scripts/duv.py` scrapes those. Don't look for a way around the login. The site is
volunteer-run, so keep requests sequential and spaced.

## Fastest path: the bundled client

`scripts/duv.py` (Python 3, standard library) turns the pages into rows and prints CSV by
default (`--format md|json`, `--out FILE`). Run it from the skill directory:

```bash
python3 scripts/duv.py records --nat HUN --dist 100km --dist 24h            # national records
python3 scripts/duv.py records --nat HUN --dist all --overall-only --format md
python3 scripts/duv.py records --nat 1 --dist 24h --type track --gender W     # Europe, track, women
python3 scripts/duv.py rankings --year 2024 --dist 100km --gender W --nat HUN
python3 scripts/duv.py rankings --year all --dist 24h --gender M --pages all --primary-only --out 24h.csv
python3 scripts/duv.py runner --name "Berces, Edit"          # or --id 5752
python3 scripts/duv.py search-runner "Sipos"                 # ids, birth year, active years
python3 scripts/duv.py search-event "Spartathlon"            # or "York,100,USA"
python3 scripts/duv.py event --id 100580                     # finisher list
python3 scripts/duv.py event-detail --id 100580              # organizer, venue, editions
python3 scripts/duv.py calendar --year 2024 --country HUN --dist 100km
```

Derived views and statistics pages, also one command each:

```bash
python3 scripts/duv.py event-history --id 100580 --format md   # editions, winners, course records
python3 scripts/duv.py multiple-finishers --id 100580           # most finishes of a race series
python3 scripts/duv.py event-list --year 2024 --country HUN --from 80 --to 120 --sort finishers
python3 scripts/duv.py progression --nat HUN --dist 24h --gender W   # record progression
python3 scripts/duv.py head-to-head --runner 3510 --runner 10017
python3 scripts/duv.py champions --dist 24hWC --cnt 3           # IAU WC/EC medallists, every edition
python3 scripts/duv.py stats lifetime-mileage --country HUN     # also: year-km, oldest-finishers,
#   timespan, female-winners, top-abroad, long-running-races, 100x100mi, doping
python3 scripts/duv.py get "recordsGER.php?dist=100km"          # table of any other DUV page
```

`python3 scripts/duv.py <subcommand> -h` lists every flag. Read stderr as well as the rows: the
script says there when a list was cut short, capped by DUV, or empty in a way that suggests a
bad token. The server drops or refuses connections in bursts; the script already retries those
with a growing pause, so don't wrap it in your own retry loop. If a page itself starts
answering 401, tell the user that DUV has closed it.

## Records — the most asked-for thing

DUV lists *best performances*, not ratified records, and says so on every records page. Report
a "national record" from here with that one-sentence caveat; for official world records send
the user to the IAU table (linked from `overview_records.php`). What exists:

| Ask | Do |
|---|---|
| National record, country X, distance D, either gender | `records --nat X --dist D` — both genders and every age group come back in one call |
| All records of a country / several countries | `--dist all`, repeat `--nat`; add `--overall-only` for just the open records |
| Continental bests | `--nat 1..6` (1 Europe, 2 Asia, 3 Africa, 4 N. America, 5 S. America, 6 Oceania) |
| Road / track / indoor only | `--type road|track|indoor` (default `overall`) |
| Age-group (masters) records | every row is an age group; `--cat DOB` = IAU groups (U23/23/35/40…), `--cat YOB` = German year-of-birth groups (U20/20/30/35…) |
| World record | not on DUV → IAU; the unofficial "best ever" is `rankings --year all --dist D --gender G`, first row |
| German official records | `recordsGER.php?dist=D` (HTML only) |

Read [references/records.md](references/records.md) before answering any records question — it
covers the `S`/`T`/`I` split-track-indoor flags (a 100 km *split* inside a 24 h is not a
stand-alone race record), scheme differences, and how to phrase the answer.

## Choosing a command

| Need | Command (page) |
|---|---|
| Runner ID from a name | `search-runner` (`searchrunner.php`) |
| Profile, PBs, every result, year-by-year comparison | `runner` (`getresultperson.php`); `--format json` adds the per-year bests and the comparison table. PBs cover ranking-eligible distances only; odd distances (81 km, 111 km) are in the performance list |
| Event ID from a name or town | `search-event` (`searchevent.php`) |
| Finisher list | `event` (`getresultevent.php`, 2000 rows per page, all pages by default) |
| Host town, organizer, limits, past editions | `event-detail` (`eventdetail.php`) |
| Course record, winners per edition | `event-history` (same page) |
| Top-N in a year / all-time list | `rankings` (`getintbestlist.php`): 2000 rows per page, **10 000 at most**. Rows carry athlete, nation, date and venue, so don't follow links |
| National / continental records | `records` (`bestperfcountry.php`), see above |
| Races in a year, past or future | `calendar` (`calendar.php`); finished ones have `results` `Complete` |
| Past events with finisher counts, km bounds, sort by finishers | `event-list` (`geteventlist.php`) |
| Club results | `club --name "<part of the name>" --year 2024` (`getresultclub.php`) |
| German lists, other pages with a plain header row (not the cup tables) | `get "<page>?<params>"`, with the page from [references/statistics.md](references/statistics.md) or [references/endpoints.md](references/endpoints.md) |

[references/endpoints.md](references/endpoints.md) covers each page's parameters and quirks,
[references/parameters.md](references/parameters.md) the shared value vocabularies. Read the
section for the page you're about to use rather than all of it.

## Questions that need more than one call

Course records, record progression, head-to-head, a runner's career curve, "who ran the most",
medal tables, the biggest races of a country: [references/analysis.md](references/analysis.md)
maps each to a recipe, with the limits to state in the answer (ranking-eligible results only,
splits, netto vs brutto, derived vs listed figures). Read it for any question that is not a
single lookup.

## Traps worth knowing before the first request

- **Exact tokens or nothing.** `dist=100km` not `100 km`; `gender=W` not `F`; `nat=1` not
  `Europe`; `surface=Backy`/`Indoo` (5-char truncation, case-sensitive). DUV rarely reports a
  bad token: it returns 0 rows, drops the filter, or shows a tiny `Error - Invalid input` page.
  A suspicious result is usually a bad parameter, not missing data.
- **`nat` filters by athlete nationality, not venue.** "Best 24 h run in Europe" needs the world
  list filtered client-side on the event `Country`.
- **Multi-performance rows** in rankings are ranked `(2)`, `(3)` … — strip them before counting
  distinct athletes (`--primary-only`).
- **No world scope on records.** `nat=all` returns nothing there.
- **Same concept, different token per page:** `label=Y` on `geteventlist.php` vs `label=IAU` on
  the rankings; `country=` on the calendar vs `nat=` on rankings and records; `sort=1|2`
  numeric on the HTML lists.
- **Rankings stop at 10 000 performances.** A world all-time list (24 h men, 100 km men) is
  cut there, so `progression` without `--nat` can miss early, slower steps. The script prints
  the cut-off; pass it on.
- **Calendar.** `--year all` lists past races only, `--year futur` upcoming ones. `--country` is
  the venue, so a championship hosted abroad needs `--country all --cupname "NC 24h"`.
- **Never guess IDs.** Runner, event and club IDs are opaque — resolve them by search first.
  When a name search returns several people, `active` (years active) and `yob` separate
  namesakes faster than opening each profile.
- **Privacy.** Some runners asked DUV to anonymise them; don't work around it.

## Answering well

Give DUV IDs or links so the user can check, and say when a figure is derived (course record
from edition winners, progression replayed from the ranking) rather than listed by DUV. Name
the scope you used (country vs nationality, year vs all-time, surface, age scheme, splits
included or not). Dates are ISO in most commands, but `event-list`, `stats`, `champions` and `get`
keep DUV's own `dd.mm.yyyy`; convert before sorting across them. For races over several days,
rankings and records give the **end** date, while the other ISO commands give the start in
`date` and the end in `end_date` (`event-history` and `head-to-head` show the start only).
When a question is ambiguous — "best women's 24 h in Europe" — pick the more likely
reading, say which one, and offer the other.
