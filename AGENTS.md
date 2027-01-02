# skills

Personal skill catalog: one directory per reusable, task-oriented skill. See
[README.md](README.md) for the full overview.

## Reference

Skills in this repo follow the open **Agent Skills** format — see
[agentskills.io](https://agentskills.io/) for the authoritative
[specification](https://agentskills.io/specification) of `SKILL.md`, its frontmatter
fields, and the progressive disclosure model. The conventions below are this repo's
house rules on top of that format; when the two disagree, the spec wins.

## AI agent guidance

- `skills/<name>/` is the main workspace surface; changes to skills belong there.
- Every skill directory must contain exactly one `SKILL.md` with YAML frontmatter `name:`, `description:`, `summary:`, `category:`, `compatibility:`, `license:`, `metadata.version` and `metadata.author`.
- Any change to a skill's files must raise its `metadata.version` (see [Versioning](#versioning)).
- The `name:` value must match the directory name. The `description:` value must explain what the skill does and when to use it, in English only — no Hungarian (or other non-English) trigger phrases.
- The `compatibility:` value must name the application versions the skill was built and verified for (see [Compatibility](#compatibility)); update it whenever the skill is re-verified against a newer release.
- Validate every change with `bash .github/scripts/validate.sh`, and any change under
  `scripts/` with `bash .github/scripts/lint.sh` as well.
- The **Available Skills** sections of `README.md` and `AGENTS.md` are generated — never
  hand-edit them. Change `summary:`/`category:` in the skill instead and run
  `.github/scripts/generate-catalog.sh`.
- Prefer updating existing skills and documentation over adding new repository conventions.

## Layout

| Path | Purpose |
|------|---------|
| `skills/<name>/SKILL.md` | Skill entry point — one directory per skill |
| `skills/<name>/references/` | Optional reference docs the skill loads on demand |
| `skills/<name>/scripts/` | Optional helper scripts shipped with the skill |
| `skills/<name>/assets/` | Optional templates, fonts, images used by the skill |
| `.github/scripts/validate.sh` | Local validation (run before committing) |
| `.github/scripts/lint.sh` | Static checks for the shipped `scripts/` (run before committing) |
| `.github/scripts/generate-catalog.sh` | Renders the Available Skills sections from frontmatter |
| `.github/scripts/catalog-lib.sh` | Helpers shared by the scripts above |

## Available Skills

<!-- Generated from the `summary:` and `category:` frontmatter of each skill.
     Edit skills/<name>/SKILL.md, then run .github/scripts/generate-catalog.sh -->
<!-- BEGIN GENERATED SKILLS -->
- `affinity`: remote-control Affinity (the unified Affinity by Canva app) with JavaScript via its local automation endpoint — document edits, batch operations, and reusable library scripts, with no MCP client configuration
- `anicraft`: automate AniCraft headless with anicraft-cli — tweened and rigged vector animation from a step spec with symbols, motion paths, easing, shape hints, bone rigs and a camera, frame actions checked by script.check and test_movie, MP4/GIF/PNG-sequence/sprite-sheet/Lottie/HTML export, info and render read-back verified
- `apple-calendar`: list, find, create and export Apple Calendar events via EventKit and JXA — date-range queries with recurring occurrences, free-slot search, events with alarms and recurrence, .ics/CSV export and .ics import, read-back verified
- `apple-contacts`: search, export and import Apple Contacts via the Contacts framework and JXA — group and search exports to vCard/CSV, duplicate and incomplete-card reports, contacts and groups created from CSV or vCard, read-back verified
- `apple-mail`: search, export, draft and organise Apple Mail via JXA and the Envelope Index — sender, subject and date searches, attachment export, reply drafts with attachments left in Drafts, bulk move, flag and archive with preview, read-back verified
- `apple-motion`: author and install Apple Motion templates for Final Cut Pro as ozml XML — lower-third titles, generators and effects with published parameters, branded variant sets, headless renders through Compressor and use in FCPXML timelines
- `apple-notes`: search, export and write Apple Notes via JXA — text, folder and date searches, folder export to Markdown with attachments, notes created or appended from Markdown with checklists and tables, read-back verified
- `apple-photos`: query, export and organise the Apple Photos library with osxphotos and AppleScript — searches by date, place, people and keywords, yearly statistics, original or edited exports with XMP sidecars, albums from a query, and file import
- `apple-reminders`: list, create, complete and move Apple Reminders via EventKit and JXA — open, overdue and completed reminders by list, bulk creation from Markdown checklists with due dates, matched completion and cleanup with preview, read-back verified
- `apple-shortcuts`: list, inspect and run Apple Shortcuts from the CLI — file and text input and output, folder batches, timeout-guarded agent steps, decoding exported .shortcut files, and generating signed shortcuts for one-click import
- `aubio`: analyse audio with the aubio CLI — corrected BPM and beat grids, onsets, pitch and note extraction to CSV or MIDI, silence detection, exported as marker JSON/EDL or FCPXML marker CSV
- `audacity`: automate Audacity 4 without its missing CLI — .aup4 projects from a JSON spec with fades, envelopes and labels, ripple cuts and silence removal on .aup3/.aup4 copies, mix, stem and per-label renders, SRT/VTT/chapter label conversion, JavaScript in the open project, tested extensions and Nyquist effects
- `blender`: remote-control a running Blender by Python via a local bridge — bmesh/modifier modeling, shader and geometry nodes, animation, rigging, physics, Grease Pencil and the VSE, EEVEE/Cycles stills and video, glTF/FBX/USD/OBJ/STL export
- `brl-cad`: model CSG solids headless with BRL-CAD — mged command scripts for primitives, boolean regions and materials, rt raytraced views, gqa overlap, volume and mass checks, STL/OBJ/STEP export
- `cadcraft`: draft and convert 2D CAD drawings headless with cadcraft-cli — layers, filleted polylines, hatches, dimensions and attributed title blocks from a JSON spec, JSON commands or .scr scripts, DXF/DWG/PDF/SVG/PNG export with explicit framing, folder batches, info and ezdxf read-back verified
- `calibre`: manage e-books and calibre libraries from the CLI — EPUB/AZW3/KEPUB/PDF/DOCX/Markdown conversion with cover, TOC and metadata, EPUB builds from Markdown chapters, PDF-to-EPUB repair with a quality report, and bulk library metadata edits with dry run, backup and read-back
- `cavalry`: remote-control Cavalry (Scene Group's 2D motion-design app) via a scriptable bridge — build scenes procedurally, animate with keyframes and per-letter text effects, then render PNG frames or alpha overlay videos
- `code-analyzer`: holistic read-only project audit for bugs, security vulnerabilities, code quality issues, performance risks, missing tests, documentation gaps, and prioritized improvement ideas
- `comfyui`: drive a local ComfyUI server over its HTTP API — parameterised workflow runs, prompt and image-folder batches with seed control, img2img and inpainting uploads, node and model inspection, editor-to-API workflow conversion, pre-queue validation, scoped cancel, outputs with params sidecars and PNG-metadata checks
- `compressor`: batch-transcode with Apple Compressor via its CLI — ProRes, H.264, HEVC and image-sequence deliverables from files or folders, built-in and custom settings lookup, derived custom settings, monitored, stoppable and resumable batches, ffprobe-verified outputs
- `davinci-resolve`: remote-control a running DaVinci Resolve by Python via its scripting API — media import and bins, timeline assembly, markers, titles and lower thirds, subtitles, LUT/CDL grades, render queue deliverables, EDL/FCPXML/OTIO export
- `deckcraft`: automate DeckCraft headless with deckcraft-cli — decks from a Markdown outline with theme, layouts, images and presenter notes, title, text, picture and slide-order edits in .deckcraft or .pptx, PDF/PPTX/PNG/GIF export and folder conversion, info read-back and rendered slides verified
- `designcraft`: automate DesignCraft headless with designcraft-cli — multi-page layouts with parent pages, auto page numbers, styles, threaded text and placed images from a spec, CSV data merge for badges and catalogues, style and image edits, PDF/X-4 with bleed and marks checked by validate-pdf, per-page PNG, inspect read-back verified
- `documentation-generator`: generate and refresh documentation from code — doc comments and API reference via Dokka, dartdoc, DocC, rustdoc and Doxygen, OpenAPI-driven REST docs, README scaffolding, conventional-commit changelogs, and architecture diagrams
- `drawio`: remote-control the draw.io desktop app with JavaScript over its DevTools port — live shape building, ELK auto-layout, pages, save — or author .drawio XML directly and export PNG/SVG/PDF or convert Mermaid/CSV with the headless CLI
- `duv`: search and analyse the DUV Ultramarathon Statistics database (statistik.d-u-v.org) — runner profiles, event results and course records, rankings, calendars, national/continental records and their progression, IAU championships, head-to-head and mileage statistics
- `effectcraft`: automate EffectCraft headless with effectcraft-cli — comps with text, shape and footage layers, keyframes, expressions and effects from a spec, .ecproj edits, Essential Graphics templates filled from JSON or CSV, PNG stills and H.264/ProRes 4444 alpha renders, info, get and ffprobe read-back verified
- `emu-branding`: brand guidelines and visual identity for EMU (Egyesület a Magyar Ultrafutásért), including logo, color palette, and typography
- `error-debugging`: analyze a stack trace, crash report, panic or error log down to its root cause, then propose a fix and a way to verify it — Kotlin/Android, KMP/Compose, Flutter/Dart, Swift, Rust and C++, including deobfuscation and symbolication of release traces
- `feature-scout`: find feature ideas and improvement opportunities for a product — profile the repo or a named app, research comparable apps on the web, build a feature matrix, and write a ranked, source-linked opportunity report
- `ffmpeg`: cut, convert and process video and audio with the ffmpeg CLI — lossless keyframe-aware trims and joins, H.264/HEVC/AV1/ProRes encodes and proxies incl. VideoToolbox, two-pass loudnorm, subtitle burn-in and muxing, 9:16 reframes, crossfades, GIF loops and contact sheets, ffprobe-verified outputs
- `figcraft`: automate FigCraft headless with figcraft-cli — UI screens from a spec with auto layout, components and text styles, .fig and REST JSON import with dropped-feature report, text and property edits, PNG @2x, SVG and print PDF with bleed and crop marks, info and inspect read-back verified
- `filmcraft`: automate FilmCraft headless with filmcraft-cli — projects and sequences from imported media, rough cuts with B-roll, titles and transitions, markers from timecode lists, in/out ranges, preset or format exports (H.264, ProRes, DNxHR, image sequences) at full or reduced scale, inspect and ffprobe read-back verified
- `final-cut-pro`: build and inspect Final Cut Pro timelines through FCPXML — rough cuts with gaps, connected clips, transitions, titles, markers and keywords, exact rational-time math, DTD validation, import with AppleScript read-back, FCPXML parsing and Resolve interchange
- `fl-studio`: build, edit and render FL Studio projects from the CLI — .flp songs from a JSON spec with factory samples, stock synth presets, patterns and playlist, edits on copies, WAV/MP3/FLAC renders, stems and folder batches with level checks, MIDI import and export, tested piano roll and MIDI controller scripts
- `fontforge`: build, edit and validate fonts headless with FontForge — icon fonts from SVG folders, glyph import, side bearings, kerning and name tables, subsetting, SFD/UFO/OTF/TTF/WOFF2 conversion, overlap, direction and extrema fixes
- `freecad`: remote-control a running FreeCAD (parametric CAD) by Python via a local bridge — primitives and booleans, constrained Sketcher profiles, PartDesign features, metrics and viewport screenshots, STEP/IGES/STL/OBJ export
- `gimp`: remote-control a running GIMP by Python through its built-in Script-Fu server — layer stacks, selections and masks, brush and gradient drawing, text layers, non-destructive GEGL filters, and PNG/JPEG/.xcf export or batch conversion in the live session
- `github-audit-to-issues`: audit a project and file the findings as GitHub issues in one run — scoped severities, duplicate checks, one review table, security findings kept out of public issues
- `github-commit-pr`: end-to-end workflow for committing changes, pushing a branch, and opening or updating a GitHub pull request
- `github-do-all-issues`: work through every open GitHub issue unattended — confirm the queue once, then implement, verify and open one PR per issue, skipping blocked ones with a reason
- `github-do-issue`: fetch GitHub issues — the named ones, or every open one when none is named — and implement them one at a time, each reviewed, committed and shipped as its own PR
- `github-fix-ci-error`: diagnose the latest failing GitHub Actions run on the current branch, apply a targeted fix locally, and — after user approval — commit and push; refuses to run on main/master/develop or the default branch
- `github-issues`: standardized issue creation (including batch filing from audit reports), labeling, triage, commenting, and issue management through the GitHub CLI
- `github-land-all-issues`: implement every open GitHub issue with subagents and merge each as its own PR once CI or the local checks are green, without stopping until all are landed or provably blocked
- `godot`: build, run, test and export Godot 4 projects headless from the CLI — author scenes, GDScript or C# (.NET) scripts and project settings as text, catch script and compiler errors, test gameplay and UI signals with headless test scripts, capture Movie Maker frames, export Web and macOS builds
- `gramps`: work with Gramps family trees headless — GEDCOM/Gramps XML import, export and backup, every Gramps report as PDF/ODT/HTML/SVG/PNG, ancestor, descendant and relationship queries, data-quality audits, people and family edits with dry run and read-back, duplicate merges, and privacy-filtered exports without living people
- `gridcraft`: automate GridCraft headless with gridcraft-cli — workbooks from CSV with formulas, number formats, tables and charts, input edits with recalculated read-back, formula eval, xlsx/csv/pdf conversion and folder batches, cached-value and round-trip checks
- `gyroflow`: stabilize video with the Gyroflow CLI from embedded or external gyro data, or optical flow when there is none — single clips and parallel folder batches with progress, reusable JSON presets, .gyroflow project and STMap export for Resolve and Nuke, ffprobe-verified outputs
- `hammerspoon`: automate macOS with Hammerspoon via the hs CLI — window layouts for multi-monitor setups, hotkeys that run shell scripts, app and screen watchers, screen/app/window inventory, modular init.lua files with reload and console error checks
- `handbrake`: transcode and compress video with HandBrakeCLI — file and folder batches, DVD/Blu-ray title selection, built-in and GUI-exported presets, H.265/AV1 quality targets, audio and subtitle track picking with burn-in, ffprobe-verified outputs
- `imagemagick`: batch-process images with the ImageMagick 7 CLI — folder resize and WebP/AVIF/HEIC/JPEG conversion without touching originals, logo and text watermarks, labelled contact sheets, blurred-pad social sizes, trim, borders and rounded corners, sRGB and metadata strip, compare diffs, identify-verified outputs
- `init`: create or improve a repository's AGENTS.md — verified build, lint and test commands, high-level architecture, conventions and gotchas, merged from existing CLAUDE.md, README, Cursor and Copilot instructions
- `inkscape`: drive Inkscape headless from the CLI — author SVG illustrations directly, run actions such as text to path, boolean path ops, simplify and bitmap trace, then export PNG at any DPI or @2x, PDF, EPS and plain SVG, one file or whole folders
- `keynote`: automate Apple Keynote via AppleScript/JXA — build decks from an outline with themes, layouts and presenter notes, edit .key text without losing formatting, skip or reorder slides, and PDF/PPTX/image export or batch conversion
- `kicad`: automate KiCad 10 — DRC/ERC with JSON violation summaries, JLCPCB-ready fabrication zips (Gerbers, drill, CPL, BOM, STEP), board renders, and scripted footprint placement in a running PCB editor via the IPC API
- `krita`: remote-control a running Krita by Python through a local bridge — layer stacks, brush-engine strokes and QPainter pixels, SVG vector text, filters, masks, animation frames, and PNG/JPEG/.kra export or batch conversion in the running session
- `libreoffice`: automate documents with headless LibreOffice and UNO — ODF/OOXML/PDF and PDF/A batch conversion, Calc recalculation with real values, Writer template fill and mail merge, Impress/Draw page export
- `lightcraft`: automate LightCraft headless with lightcraft-cli — folder import into libraries, rating, flags and keywords, library queries, raw and JPEG develop with auto tone, white balance and presets, settings sync, sized JPEG/TIFF/AVIF/DNG export, read-back verified with originals untouched
- `markitdown`: convert PDF, Office, HTML, data, notebook, e-book, audio, and ZIP files (or YouTube URLs) to clean Markdown using Microsoft's markitdown tool, via CLI, batch script or Python API
- `materialcraft`: automate MaterialCraft headless with materialcraft-cli — procedural .sbs material graphs from a node spec or the pbr template, primitive nodes and pixel-processor function graphs, exposed inputs, graph edits, tileable PBR map export in any format and bit depth with a seam check, .mcmat hand-off to TextureCraft, 3D and 2D renders, info and cook read-back verified
- `musescore`: write, engrave and convert sheet music headless with MuseScore Studio 4 — MusicXML lead sheets and arrangements from a compact spec, PDF/PNG/SVG/MP3/MIDI export, folder batch conversion, transposition and part extraction, score-meta verified output
- `musio-studio`: drive Musio Studio through its local agent server — songs from a JSON spec with Musio instruments, articulations and dynamics, edits on copies, range and articulation checks, download guard, mix levels, mastering to a loudness target, hit points to picture, MIDI import, WAV/MP3/stems/MIDI/MusicXML/PDF/video export
- `notecraft`: automate NoteCraft headless with notecraft-cli — notebooks, sections and Markdown or HTML pages from a spec with templates, paper and attachments, page read, write and search, open To Do and tag reports, Obsidian, Joplin and OneNote import, export, backup and version restore, .ics follow-up tasks, read-back and notebook.check verified
- `nuke`: build and render Nuke comps headless with Nuke Non-commercial — .nk scripts authored as text, plate-swap templates, slates and burn-ins, Roto via Python hooks, EXR/DPX/PNG or ProRes renders with frame-count checks
- `numbers`: automate Apple Numbers via AppleScript/JXA — build spreadsheets from CSV with formulas and formats, read recalculated values back, and XLSX/CSV/PDF export or batch conversion
- `obs`: remote-control a running OBS Studio by Python over obs-websocket v5 — scenes, sources and filters, scene-item transforms, recording, streaming, replay buffer and virtual camera, screenshot verification, and scene collections built from a JSON spec
- `pages`: automate Apple Pages via AppleScript/JXA — fill templates and {{placeholders}} without losing formatting, swap images, CSV mail merge, and PDF/DOCX/EPUB export or batch conversion of .pages files
- `pdfcraft`: automate PdfCraft headless with pdfcraft-cli — merge, split, extract, rotate and reorder pages, metadata, batch OCR and optimize, redaction proven by audit, form fill, comments and watermarks, JSON tool scripts, info, text and render read-back verified
- `photocraft`: automate PhotoCraft headless with photocraft-cli — layered compositions with text, shape and adjustment layers and styles, filters, PSD template edits, layer-comp, layer and CSV data-set export, folder batches from JSON actions, .atn sets or droplets, info read-back verified
- `pixelmator-pro`: remote-control Pixelmator Pro via AppleScript — layered compositions with image, text and shape layers, adjustments and effects, ML Super Resolution, Remove Background and Enhance, .pxd template fill, and single-file or folder-batch export to PNG, JPEG, HEIC, WebP and PSD
- `poppler`: split, merge and inspect PDFs with the poppler and qpdf CLIs — page extract, reorder, rotate and remove, text with layout, original-format image extraction, DPI page renders, password add and remove, linearise and repair, qpdf --check verified
- `qcad`: draft 2D CAD drawings headless with QCAD — ECMAScript scripts for layers, entities, blocks, dimensions and hatches, title blocks on existing DXF, batch DXF/DWG to PDF/PNG, ezdxf-verified output
- `qgis`: automate QGIS 4 headless with PyQGIS and qgis_process — GPX/GeoJSON/GeoPackage/raster loading, reprojection, Processing algorithms (buffer, clip, heatmap), graduated styling, and print-layout PDF/PNG map export with verified feature counts and CRS
- `readme`: create or improve a repository's README.md — what the project is, install steps and usage examples that were run, stale facts corrected against the code, hand-written prose, translations and inbound links kept intact
- `reaper`: build, edit and render REAPER projects headless with the real engine — .rpp sessions from a JSON spec with FX, sends, sidechain ducking, envelopes and MIDI, edits on copies with a change report, pause tightening, mix, stem and region renders at a loudness target, tested ReaScripts and JSFX, Lua in the open project
- `rebelle`: remote-control Rebelle and Rebelle Motion IO with JSON events — live WebSocket painting in Rebelle Pro, batch-rendered painted animation frames, and visual verification through canvas exports
- `refactoring`: behavior-preserving refactoring — duplication extraction, complexity reduction, dead-code removal, naming and idiom cleanups, driven by each stack's own linter and verified step by step against the tests
- `scribus`: lay out print documents headless with Scribus — multi-page layouts with master pages, styles, threaded text and images, CSV-driven badges and catalogues, PDF/X-4 export with bleed and marks
- `solidcraft`: automate SolidCraft headless with solidcraft-cli — parametric parts from sketch and feature scripts (extrude, holes, fillets, patterns, booleans), named-parameter edits with re-evaluation, volume, bounding-box and mass read-back, STEP/STL/3MF export and import, iso and section snapshots, eval read-back verified
- `sonic-pi`: live-code music in Sonic Pi 5 via a headless OSC session — run and live re-evaluate live_loops, record exact-length WAV takes, stop jobs, surface runtime and syntax errors with line numbers
- `soundcraft`: automate SoundCraft headless with soundcraft-cli — multitrack sessions from a spec with clips, fades, clip gain, pan, volume automation and ducking, built-in EQ, dynamics and reverb inserts, range or full bounces, batch conversion with normalize and dither, inspect read-back verified
- `stencilcraft`: automate StencilCraft headless with stencilcraft-cli — cut files from a spec with shapes, live text, imported art and traced images on cut, score, draw and engrave layers, offsets, welds, weeding boxes, stickers and kerf, SVG/DXF/PDF/PNG and laser G-code export, sheet tiling with marks, mat layout and cutter dry runs that never touch hardware, read-back verified
- `supercollider`: make sound with SuperCollider 3 — SynthDefs and patterns rendered offline in NRT mode to WAV, or a headless live sclang/scsynth session to play, re-evaluate, record and stop, with post-window errors surfaced
- `test-generator`: write unit, integration and UI tests for existing code to at least 80% coverage — framework detection from the build files, case selection for boundaries and error paths, correct source-set placement, and measured coverage gap analysis across Kotlin/KMP, Compose, Flutter/Dart, Swift, Rust and C++
- `texturecraft`: automate TextureCraft headless with texturecraft-cli — projects from meshes or built-ins, AO/curvature and high-poly bakes with a cage, fill-layer stacks with smart materials, masks and edge-wear generators, .tcraft edits, glTF/Unreal/Unity/Godot PBR texture export checked against the plan, textured GLB export, 3D and UV renders, info read-back verified
- `tiled`: author, edit and export Tiled maps headless — maps and tilesets from a JSON spec via Tiled's JS API, bulk typed object properties, TMX/TMJ/TSX validation, JSON/Lua/Godot .tscn export with a Godot import check, and custom export formats as extensions
- `update-dependencies`: update a project's dependencies to the latest stable versions — registry lookups without pre-releases, runtime limits and deliberate pins respected, majors migrated one at a time, proven by the project's own build and tests
- `vectorcraft`: automate VectorCraft headless with vectorcraft-cli — vector art on multiple artboards from a spec, text and colour edits, CSV data-set variants, per-artboard PNG, outlined SVG, multi-page PDF and AI/EPS/DXF export, folder conversion, info read-back verified
- `video-review-notes`: read and act on timecoded, scene and on-frame review notes left in the Video Review app — list open notes, extract the marked frames with the box or point drawn on, map them to editing-timeline timecode, and mark them done atomically
- `wordcraft`: automate WordCraft with wordcraft-cli — docx template fill with formatting kept (headers and footers too), documents from Markdown with heading styles, tables and an updated TOC, tracked changes and comments by a named author, markup PDFs, docx/odt/rtf/html/md/pdf conversion and folder batches, inspect read-back verified
- `yt-dlp`: download video, audio and subtitles with yt-dlp — resolution and codec capped downloads, audio-only M4A/MP3, manual or auto subtitles as SRT, frame-accurate time-range clips, resumable playlist and channel batches with a download archive, metadata and format reports without downloading, ffprobe-verified outputs
- `zotero`: search, export and grow a Zotero library via its local API — topic and collection searches with metadata summaries, BibTeX/BibLaTeX/CSL-JSON export for LaTeX and Typst, CSL-styled citations and bibliographies, adding papers by DOI and books by ISBN with undo
<!-- END GENERATED SKILLS -->

## Conventions

### Skill directories (`skills/`)
- Directory name: **kebab-case** (e.g. `github-commit-pr`)
- Every skill dir must contain exactly one `SKILL.md`
- The frontmatter `name:` **must** equal the directory name
- Required YAML frontmatter fields: `name`, `description`, `summary`, `category`,
  `compatibility`, `license`, `metadata.version`, `metadata.author`
- Optional fields: `risk`, `tags`, `allowed-tools`, `argument-hint`
- No other top-level frontmatter keys, and no `metadata:` keys besides `version` and `author` — the
  validator rejects unknown fields so that tooling-generated keys (e.g. the repo URL and
  tree SHA `gh skill install` writes into `metadata:`) don't drift into the catalog

### Frontmatter fields

| Field | Required | Value |
|-------|----------|-------|
| `name` | yes | kebab-case, equal to the directory name — max 64 characters |
| `description` | yes | what the skill does **and** when to use it (see below) — max 1024 characters |
| `summary` | yes | single line, lowercase start, no trailing period — the catalog entry (see below) |
| `category` | yes | single token grouping the skill (e.g. `testing`, `git`, `3d`), mapped to a README theme (see below) |
| `compatibility` | yes | the application versions the skill was built for (see below) — max 500 characters |
| `license` | yes | SPDX identifier — `GPL-3.0-only`, the repo's [LICENSE](LICENSE); bundled third-party assets keep their own |
| `metadata.version` | yes | the skill's own SemVer, quoted `MAJOR.MINOR.PATCH` (e.g. `"1.2.0"`) — see [Versioning](#versioning) |
| `metadata.author` | yes | the skill's author, quoted — `"Tamás Jablonkai"` |
| `risk` | no | one of `low`, `medium`, `high` — see the scale below |
| `tags` | no | YAML list of lowercase keywords |
| `allowed-tools` | no | comma-separated tool names the skill needs |
| `argument-hint` | no | usage string shown for `/`-invocation |

### Risk scale

`risk` describes the blast radius of the skill running as intended — not how likely it
is to go wrong:

| Value | Meaning |
|-------|---------|
| `low` | Reads, analyzes, or makes changes that are cheap to review and undo — local file edits, generated docs, issue comments. |
| `medium` | Drives an external application or mutates shared state: pushes commits, opens or merges pull requests, edits documents in a running app. |
| `high` | Destructive or irreversible: deletes data, force-pushes, publishes, or spends money. |

There is no separate `safe` level — read-only skills are `low`.

### Versioning

Each skill is versioned independently through the spec's `metadata` map:

```yaml
metadata:
  version: "1.2.0"
  author: "Tamás Jablonkai"
```

Bump it in the same change that touches the skill's directory:

| Bump | When |
|------|------|
| MAJOR | the skill's contract breaks — renamed or removed scripts, changed arguments or output format, dropped capability |
| MINOR | new capability, scripts, references or trigger phrases |
| PATCH | fixes, wording, docs-only changes |

New skills start at `1.0.0`. The validator fails when a skill's files differ from the
base branch (`origin/main`, or the PR target in CI) but its version did not increase.

### Writing a description
The `description` is the only thing an agent sees when deciding whether to load the
skill, so it carries the whole triggering burden:

- state what the skill does **and** when to use it
- list concrete trigger phrases — the agent matches a description against its
  understanding of the task, not against the user's literal wording, so a handful of
  representative phrasings beats an exhaustive list of variants in the one field that
  is always in context
- say explicitly when *not* to use it if a neighbouring skill overlaps
- write it in English only — no Hungarian trigger phrases, even when the user often
  asks in Hungarian; the agent matches the task's meaning, not its language. Proper
  names (e.g. an organisation's official name) are the only exception

Use an existing skill (e.g. [code-analyzer](skills/code-analyzer/SKILL.md)) as
a template.

### Compatibility

`compatibility` is the Agent Skills spec field for environment requirements. Here it
records which application versions the skill was built and verified for, so a skill
that breaks after an app update can be traced to the version change:

- name the app and its exact version, plus the OS without a version number, e.g.
  `"Built for Blender 5.2.2 LTS (bundled Python 3.13)."` or
  `"Built for Keynote Creator Studio 16.0 on macOS."`; give an OS version only when it is
  a real requirement (e.g. a feature that needs macOS 13+)
- add the companion tools and their versions the skill depends on (osxphotos, Node,
  obs-websocket, Better BibTeX, …)
- keep the body's *Verified against* line in step with it
- a skill not tied to any application says so (e.g. the project's own toolchain)

### The generated catalog (`summary` and `category`)

`description` is written for an agent deciding whether to load the skill; `summary` is
written for a human scanning the catalog. The **Available Skills** sections of
[README.md](README.md) and this file are rendered from `summary` and `category`, so each
skill is described in exactly one place and CI catches any drift:

```bash
.github/scripts/generate-catalog.sh            # rewrite both sections
.github/scripts/generate-catalog.sh --check    # fail on drift, write nothing
```

- `summary` is one line, lowercase start, no trailing period — it is spliced into
  ``- `name`: <summary>``. Keep it single-line: the generator reads it as plain text,
  not as folded YAML. Quote it, and avoid quote characters inside.
- `category` is the fine-grained grouping. README rolls categories up into themes via
  `CATALOG_SECTIONS` in the generator; a category no theme covers is a hard error, so a
  new grouping means adding it there deliberately rather than a skill quietly vanishing
  from README. A theme titled `Theme/Subtheme` renders as a `###` theme heading with
  `####` subsections (e.g. `App automation/Graphics & design`); AGENTS.md stays one
  flat alphabetical list.

Skill directories listed in `.gitignore` are local-only: `skill_dirs()` in
`catalog-lib.sh` skips them, so they are left out of the catalog, validation and lint.

Everything between the `<!-- BEGIN GENERATED SKILLS -->` and
`<!-- END GENERATED SKILLS -->` markers is overwritten — edit the frontmatter, not the
docs.

### Progressive disclosure
Keep `SKILL.md` short and load detail on demand. Anything long — API references, format
specs, lookup tables — belongs in `references/` and should be pulled in only when the
task needs it. Ship deterministic work as `scripts/` rather than prose instructions.

The validator warns — it does not fail — when a `SKILL.md` runs past **250 lines** and
the skill has no `references/` directory, since that combination means detail that
could load on demand is loaded on every invocation instead. Splitting the detail out
clears the warning; so does deciding the skill genuinely has nothing to split.

## Validation

Always run before committing:

```bash
bash .github/scripts/validate.sh
```

Checks: frontmatter completeness and strict YAML parsing (PyYAML), the allowed frontmatter field set and `risk`
vocabulary, `metadata.version` format and that every changed skill bumped it, `name:` and `description:` length caps, `name:`↔directory match, skill
directory structure, kebab-case names, README/AGENTS catalog sync (by regenerating both
sections and failing on any difference), and broken relative Markdown links (links
inside fenced code blocks are examples, not targets, and are skipped). It also
warns — without failing — on a `SKILL.md` over the progressive-disclosure line budget.

There is no test suite — `validate.sh` and `lint.sh` are the whole check set, and
neither takes arguments (they always cover every published skill).

The version-bump check compares against the merge base with `origin/main` (CI uses
`origin/$GITHUB_BASE_REF`) and counts uncommitted changes too. Locally it uses
whatever `origin/main` was last fetched, so run `git fetch origin main` first; when
the ref is missing it prints `Skipping version bump check` and passes silently.

### Linting the shipped scripts

Whenever a `scripts/` file changes, also run:

```bash
bash .github/scripts/lint.sh
```

Checks every `.sh`, `.py`, `.js` and `.mjs` under `.github/scripts/` and the
`scripts/` of each published skill: `shellcheck` for shell, `python3 -m py_compile`
for Python, `node --check` for JavaScript. These are static checks only — the app
bridges need a live Blender, FreeCAD, Cavalry, GIMP, Krita, Rebelle or Affinity on
the other end, so CI cannot execute them, which makes a syntax error the failure
mode most likely to reach a consumer.

`python3` and `node` you already have; shellcheck is the one extra tool:

```bash
brew install shellcheck
```

The same script runs as the `lint` job in
[.github/workflows/validate.yml](.github/workflows/validate.yml), where all three
tools are preinstalled on the runner.

## Adding a new skill

Use Anthropic's **skill-creator** skill to author the skill body — it walks through
scaffolding, description writing, and evaluation:
<https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md>
(available as the `skill-creator` skill in Claude Code). Then apply this repo's
conventions on top:

1. Create `skills/<kebab-name>/SKILL.md` with valid frontmatter, including `summary`, `category`,
   `license: GPL-3.0-only`, `metadata.version: "1.0.0"` and `metadata.author`
2. Run `.github/scripts/generate-catalog.sh` to render the **Available Skills** entry into
   [README.md](README.md) and this file
3. Run `bash .github/scripts/validate.sh`, plus `bash .github/scripts/lint.sh` if the
   skill ships anything under `scripts/`

skill-creator eval runs leave `skills/<name>-workspace/` directories behind; they
are gitignored (`*-workspace/`), so `skill_dirs()` skips them. Don't commit them.

## Re-verifying a skill against a new app version

This is the most common change in the history. In one commit per skill (or group of
skills): update `compatibility:` and the body's *Verified against* line to the
newly installed versions, fix whatever the new release broke, and bump
`metadata.version` (PATCH for a version-only re-verification, MINOR or MAJOR when the
skill's capabilities or contract change).

## Git workflow

- Never commit to `main`: branch, then land the change through a pull request (CI
  runs `validate` and `lint` on every PR).
- Conventional Commits, scoped to the skill or skill group, e.g.
  `chore(comfyui): verify against 0.48.2`,
  `chore(craft-skills): verify photocraft and solidcraft against installed versions`,
  `fix(scripts): …` for `.github/scripts/` changes.
