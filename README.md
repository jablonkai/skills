# skills

Personal catalog of reusable, task-oriented skills for AI coding agents (Claude Code and
compatible tools). One directory per skill, each with a `SKILL.md` entry point and any
reference material, scripts, or assets it needs.

Skills here follow the open **Agent Skills** format documented at
[agentskills.io](https://agentskills.io/) — the reference for the `SKILL.md` structure,
frontmatter fields, and progressive disclosure model used throughout this repo. The format
is supported by Claude Code and a growing number of other agents, so these skills are
portable beyond a single tool.

## Available Skills

<!-- Generated from the `summary:` and `category:` frontmatter of each skill.
     Edit skills/<name>/SKILL.md, then run .github/scripts/generate-catalog.sh -->
<!-- BEGIN GENERATED SKILLS -->
### App automation

#### Graphics & design
- `affinity`: remote-control Affinity (the unified Affinity by Canva app) with JavaScript via its local automation endpoint — document edits, batch operations, and reusable library scripts, with no MCP client configuration
- `comfyui`: drive a local ComfyUI server over its HTTP API — parameterised workflow runs, prompt and image-folder batches with seed control, img2img and inpainting uploads, node and model inspection, editor-to-API workflow conversion, pre-queue validation, scoped cancel, outputs with params sidecars and PNG-metadata checks
- `drawio`: remote-control the draw.io desktop app with JavaScript over its DevTools port — live shape building, ELK auto-layout, pages, save — or author .drawio XML directly and export PNG/SVG/PDF or convert Mermaid/CSV with the headless CLI
- `figcraft`: automate FigCraft headless with figcraft-cli — UI screens from a spec with auto layout, components and text styles, .fig and REST JSON import with dropped-feature report, text and property edits, PNG @2x, SVG and print PDF with bleed and crop marks, info and inspect read-back verified
- `fontforge`: build, edit and validate fonts headless with FontForge — icon fonts from SVG folders, glyph import, side bearings, kerning and name tables, subsetting, SFD/UFO/OTF/TTF/WOFF2 conversion, overlap, direction and extrema fixes
- `gimp`: remote-control a running GIMP by Python through its built-in Script-Fu server — layer stacks, selections and masks, brush and gradient drawing, text layers, non-destructive GEGL filters, and PNG/JPEG/.xcf export or batch conversion in the live session
- `imagemagick`: batch-process images with the ImageMagick 7 CLI — folder resize and WebP/AVIF/HEIC/JPEG conversion without touching originals, logo and text watermarks, labelled contact sheets, blurred-pad social sizes, trim, borders and rounded corners, sRGB and metadata strip, compare diffs, identify-verified outputs
- `inkscape`: drive Inkscape headless from the CLI — author SVG illustrations directly, run actions such as text to path, boolean path ops, simplify and bitmap trace, then export PNG at any DPI or @2x, PDF, EPS and plain SVG, one file or whole folders
- `krita`: remote-control a running Krita by Python through a local bridge — layer stacks, brush-engine strokes and QPainter pixels, SVG vector text, filters, masks, animation frames, and PNG/JPEG/.kra export or batch conversion in the running session
- `lightcraft`: automate LightCraft headless with lightcraft-cli — folder import into libraries, rating, flags and keywords, library queries, raw and JPEG develop with auto tone, white balance and presets, settings sync, sized JPEG/TIFF/AVIF/DNG export, read-back verified with originals untouched
- `photocraft`: automate PhotoCraft headless with photocraft-cli — layered compositions with text, shape and adjustment layers and styles, filters, PSD template edits, layer-comp, layer and CSV data-set export, folder batches from JSON actions, .atn sets or droplets, info read-back verified
- `pixelmator-pro`: remote-control Pixelmator Pro via AppleScript — layered compositions with image, text and shape layers, adjustments and effects, ML Super Resolution, Remove Background and Enhance, .pxd template fill, and single-file or folder-batch export to PNG, JPEG, HEIC, WebP and PSD
- `rebelle`: remote-control Rebelle and Rebelle Motion IO with JSON events — live WebSocket painting in Rebelle Pro, batch-rendered painted animation frames, and visual verification through canvas exports
- `stencilcraft`: automate StencilCraft headless with stencilcraft-cli — cut files from a spec with shapes, live text, imported art and traced images on cut, score, draw and engrave layers, offsets, welds, weeding boxes, stickers and kerf, SVG/DXF/PDF/PNG and laser G-code export, sheet tiling with marks, mat layout and cutter dry runs that never touch hardware, read-back verified
- `vectorcraft`: automate VectorCraft headless with vectorcraft-cli — vector art on multiple artboards from a spec, text and colour edits, CSV data-set variants, per-artboard PNG, outlined SVG, multi-page PDF and AI/EPS/DXF export, folder conversion, info read-back verified

#### Documents & publishing
- `calibre`: manage e-books and calibre libraries from the CLI — EPUB/AZW3/KEPUB/PDF/DOCX/Markdown conversion with cover, TOC and metadata, EPUB builds from Markdown chapters, PDF-to-EPUB repair with a quality report, and bulk library metadata edits with dry run, backup and read-back
- `deckcraft`: automate DeckCraft headless with deckcraft-cli — decks from a Markdown outline with theme, layouts, images and presenter notes, title, text, picture and slide-order edits in .deckcraft or .pptx, PDF/PPTX/PNG/GIF export and folder conversion, info read-back and rendered slides verified
- `designcraft`: automate DesignCraft headless with designcraft-cli — multi-page layouts with parent pages, auto page numbers, styles, threaded text and placed images from a spec, CSV data merge for badges and catalogues, style and image edits, PDF/X-4 with bleed and marks checked by validate-pdf, per-page PNG, inspect read-back verified
- `gridcraft`: automate GridCraft headless with gridcraft-cli — workbooks from CSV with formulas, number formats, tables and charts, input edits with recalculated read-back, formula eval, xlsx/csv/pdf conversion and folder batches, cached-value and round-trip checks
- `keynote`: automate Apple Keynote via AppleScript/JXA — build decks from an outline with themes, layouts and presenter notes, edit .key text without losing formatting, skip or reorder slides, and PDF/PPTX/image export or batch conversion
- `libreoffice`: automate documents with headless LibreOffice and UNO — ODF/OOXML/PDF and PDF/A batch conversion, Calc recalculation with real values, Writer template fill and mail merge, Impress/Draw page export
- `notecraft`: automate NoteCraft headless with notecraft-cli — notebooks, sections and Markdown or HTML pages from a spec with templates, paper and attachments, page read, write and search, open To Do and tag reports, Obsidian, Joplin and OneNote import, export, backup and version restore, .ics follow-up tasks, read-back and notebook.check verified
- `numbers`: automate Apple Numbers via AppleScript/JXA — build spreadsheets from CSV with formulas and formats, read recalculated values back, and XLSX/CSV/PDF export or batch conversion
- `pages`: automate Apple Pages via AppleScript/JXA — fill templates and {{placeholders}} without losing formatting, swap images, CSV mail merge, and PDF/DOCX/EPUB export or batch conversion of .pages files
- `pdfcraft`: automate PdfCraft headless with pdfcraft-cli — merge, split, extract, rotate and reorder pages, metadata, batch OCR and optimize, redaction proven by audit, form fill, comments and watermarks, JSON tool scripts, info, text and render read-back verified
- `scribus`: lay out print documents headless with Scribus — multi-page layouts with master pages, styles, threaded text and images, CSV-driven badges and catalogues, PDF/X-4 export with bleed and marks
- `wordcraft`: automate WordCraft with wordcraft-cli — docx template fill with formatting kept (headers and footers too), documents from Markdown with heading styles, tables and an updated TOC, tracked changes and comments by a named author, markup PDFs, docx/odt/rtf/html/md/pdf conversion and folder batches, inspect read-back verified

#### Video, motion & audio
- `anicraft`: automate AniCraft headless with anicraft-cli — tweened and rigged vector animation from a step spec with symbols, motion paths, easing, shape hints, bone rigs and a camera, frame actions checked by script.check and test_movie, MP4/GIF/PNG-sequence/sprite-sheet/Lottie/HTML export, info and render read-back verified
- `apple-motion`: author and install Apple Motion templates for Final Cut Pro as ozml XML — lower-third titles, generators and effects with published parameters, branded variant sets, headless renders through Compressor and use in FCPXML timelines
- `aubio`: analyse audio with the aubio CLI — corrected BPM and beat grids, onsets, pitch and note extraction to CSV or MIDI, silence detection, exported as marker JSON/EDL or FCPXML marker CSV
- `audacity`: automate Audacity 4 without its missing CLI — .aup4 projects from a JSON spec with fades, envelopes and labels, ripple cuts and silence removal on .aup3/.aup4 copies, mix, stem and per-label renders, SRT/VTT/chapter label conversion, JavaScript in the open project, tested extensions and Nyquist effects
- `cavalry`: remote-control Cavalry (Scene Group's 2D motion-design app) via a scriptable bridge — build scenes procedurally, animate with keyframes and per-letter text effects, then render PNG frames or alpha overlay videos
- `compressor`: batch-transcode with Apple Compressor via its CLI — ProRes, H.264, HEVC and image-sequence deliverables from files or folders, built-in and custom settings lookup, derived custom settings, monitored, stoppable and resumable batches, ffprobe-verified outputs
- `davinci-resolve`: remote-control a running DaVinci Resolve by Python via its scripting API — media import and bins, timeline assembly, markers, titles and lower thirds, subtitles, LUT/CDL grades, render queue deliverables, EDL/FCPXML/OTIO export
- `effectcraft`: automate EffectCraft headless with effectcraft-cli — comps with text, shape and footage layers, keyframes, expressions and effects from a spec, .ecproj edits, Essential Graphics templates filled from JSON or CSV, PNG stills and H.264/ProRes 4444 alpha renders, info, get and ffprobe read-back verified
- `ffmpeg`: cut, convert and process video and audio with the ffmpeg CLI — lossless keyframe-aware trims and joins, H.264/HEVC/AV1/ProRes encodes and proxies incl. VideoToolbox, two-pass loudnorm, subtitle burn-in and muxing, 9:16 reframes, crossfades, GIF loops and contact sheets, ffprobe-verified outputs
- `filmcraft`: automate FilmCraft headless with filmcraft-cli — projects and sequences from imported media, rough cuts with B-roll, titles and transitions, markers from timecode lists, in/out ranges, preset or format exports (H.264, ProRes, DNxHR, image sequences) at full or reduced scale, inspect and ffprobe read-back verified
- `final-cut-pro`: build and inspect Final Cut Pro timelines through FCPXML — rough cuts with gaps, connected clips, transitions, titles, markers and keywords, exact rational-time math, DTD validation, import with AppleScript read-back, FCPXML parsing and Resolve interchange
- `fl-studio`: build, edit and render FL Studio projects from the CLI — .flp songs from a JSON spec with factory samples, stock synth presets, patterns and playlist, edits on copies, WAV/MP3/FLAC renders, stems and folder batches with level checks, MIDI import and export, tested piano roll and MIDI controller scripts
- `gyroflow`: stabilize video with the Gyroflow CLI from embedded or external gyro data, or optical flow when there is none — single clips and parallel folder batches with progress, reusable JSON presets, .gyroflow project and STMap export for Resolve and Nuke, ffprobe-verified outputs
- `handbrake`: transcode and compress video with HandBrakeCLI — file and folder batches, DVD/Blu-ray title selection, built-in and GUI-exported presets, H.265/AV1 quality targets, audio and subtitle track picking with burn-in, ffprobe-verified outputs
- `musescore`: write, engrave and convert sheet music headless with MuseScore Studio 4 — MusicXML lead sheets and arrangements from a compact spec, PDF/PNG/SVG/MP3/MIDI export, folder batch conversion, transposition and part extraction, score-meta verified output
- `musio-studio`: drive Musio Studio through its local agent server — songs from a JSON spec with Musio instruments, articulations and dynamics, edits on copies, range and articulation checks, download guard, mix levels, mastering to a loudness target, hit points to picture, MIDI import, WAV/MP3/stems/MIDI/MusicXML/PDF/video export
- `nuke`: build and render Nuke comps headless with Nuke Non-commercial — .nk scripts authored as text, plate-swap templates, slates and burn-ins, Roto via Python hooks, EXR/DPX/PNG or ProRes renders with frame-count checks
- `obs`: remote-control a running OBS Studio by Python over obs-websocket v5 — scenes, sources and filters, scene-item transforms, recording, streaming, replay buffer and virtual camera, screenshot verification, and scene collections built from a JSON spec
- `reaper`: build, edit and render REAPER projects headless with the real engine — .rpp sessions from a JSON spec with FX, sends, sidechain ducking, envelopes and MIDI, edits on copies with a change report, pause tightening, mix, stem and region renders at a loudness target, tested ReaScripts and JSFX, Lua in the open project
- `sonic-pi`: live-code music in Sonic Pi 5 via a headless OSC session — run and live re-evaluate live_loops, record exact-length WAV takes, stop jobs, surface runtime and syntax errors with line numbers
- `soundcraft`: automate SoundCraft headless with soundcraft-cli — multitrack sessions from a spec with clips, fades, clip gain, pan, volume automation and ducking, built-in EQ, dynamics and reverb inserts, range or full bounces, batch conversion with normalize and dither, inspect read-back verified
- `supercollider`: make sound with SuperCollider 3 — SynthDefs and patterns rendered offline in NRT mode to WAV, or a headless live sclang/scsynth session to play, re-evaluate, record and stop, with post-window errors surfaced
- `video-review-notes`: read and act on timecoded, scene and on-frame review notes left in the Video Review app — list open notes, extract the marked frames with the box or point drawn on, map them to editing-timeline timecode, and mark them done atomically
- `yt-dlp`: download video, audio and subtitles with yt-dlp — resolution and codec capped downloads, audio-only M4A/MP3, manual or auto subtitles as SRT, frame-accurate time-range clips, resumable playlist and channel batches with a download archive, metadata and format reports without downloading, ffprobe-verified outputs

#### 3D, CAD & electronics
- `blender`: remote-control a running Blender by Python via a local bridge — bmesh/modifier modeling, shader and geometry nodes, animation, rigging, physics, Grease Pencil and the VSE, EEVEE/Cycles stills and video, glTF/FBX/USD/OBJ/STL export
- `brl-cad`: model CSG solids headless with BRL-CAD — mged command scripts for primitives, boolean regions and materials, rt raytraced views, gqa overlap, volume and mass checks, STL/OBJ/STEP export
- `cadcraft`: draft and convert 2D CAD drawings headless with cadcraft-cli — layers, filleted polylines, hatches, dimensions and attributed title blocks from a JSON spec, JSON commands or .scr scripts, DXF/DWG/PDF/SVG/PNG export with explicit framing, folder batches, info and ezdxf read-back verified
- `freecad`: remote-control a running FreeCAD (parametric CAD) by Python via a local bridge — primitives and booleans, constrained Sketcher profiles, PartDesign features, metrics and viewport screenshots, STEP/IGES/STL/OBJ export
- `kicad`: automate KiCad 10 — DRC/ERC with JSON violation summaries, JLCPCB-ready fabrication zips (Gerbers, drill, CPL, BOM, STEP), board renders, and scripted footprint placement in a running PCB editor via the IPC API
- `materialcraft`: automate MaterialCraft headless with materialcraft-cli — procedural .sbs material graphs from a node spec or the pbr template, primitive nodes and pixel-processor function graphs, exposed inputs, graph edits, tileable PBR map export in any format and bit depth with a seam check, .mcmat hand-off to TextureCraft, 3D and 2D renders, info and cook read-back verified
- `qcad`: draft 2D CAD drawings headless with QCAD — ECMAScript scripts for layers, entities, blocks, dimensions and hatches, title blocks on existing DXF, batch DXF/DWG to PDF/PNG, ezdxf-verified output
- `solidcraft`: automate SolidCraft headless with solidcraft-cli — parametric parts from sketch and feature scripts (extrude, holes, fillets, patterns, booleans), named-parameter edits with re-evaluation, volume, bounding-box and mass read-back, STEP/STL/3MF export and import, iso and section snapshots, eval read-back verified
- `texturecraft`: automate TextureCraft headless with texturecraft-cli — projects from meshes or built-ins, AO/curvature and high-poly bakes with a cage, fill-layer stacks with smart materials, masks and edge-wear generators, .tcraft edits, glTF/Unreal/Unity/Godot PBR texture export checked against the plan, textured GLB export, 3D and UV renders, info read-back verified

#### Maps & GIS
- `qgis`: automate QGIS 4 headless with PyQGIS and qgis_process — GPX/GeoJSON/GeoPackage/raster loading, reprojection, Processing algorithms (buffer, clip, heatmap), graduated styling, and print-layout PDF/PNG map export with verified feature counts and CRS

#### macOS
- `apple-calendar`: list, find, create and export Apple Calendar events via EventKit and JXA — date-range queries with recurring occurrences, free-slot search, events with alarms and recurrence, .ics/CSV export and .ics import, read-back verified
- `apple-contacts`: search, export and import Apple Contacts via the Contacts framework and JXA — group and search exports to vCard/CSV, duplicate and incomplete-card reports, contacts and groups created from CSV or vCard, read-back verified
- `apple-mail`: search, export, draft and organise Apple Mail via JXA and the Envelope Index — sender, subject and date searches, attachment export, reply drafts with attachments left in Drafts, bulk move, flag and archive with preview, read-back verified
- `apple-notes`: search, export and write Apple Notes via JXA — text, folder and date searches, folder export to Markdown with attachments, notes created or appended from Markdown with checklists and tables, read-back verified
- `apple-photos`: query, export and organise the Apple Photos library with osxphotos and AppleScript — searches by date, place, people and keywords, yearly statistics, original or edited exports with XMP sidecars, albums from a query, and file import
- `apple-reminders`: list, create, complete and move Apple Reminders via EventKit and JXA — open, overdue and completed reminders by list, bulk creation from Markdown checklists with due dates, matched completion and cleanup with preview, read-back verified
- `apple-shortcuts`: list, inspect and run Apple Shortcuts from the CLI — file and text input and output, folder batches, timeout-guarded agent steps, decoding exported .shortcut files, and generating signed shortcuts for one-click import
- `hammerspoon`: automate macOS with Hammerspoon via the hs CLI — window layouts for multi-monitor setups, hotkeys that run shell scripts, app and screen watchers, screen/app/window inventory, modular init.lua files with reload and console error checks

### GitHub workflows
- `github-audit-to-issues`: audit a project and file the findings as GitHub issues in one run — scoped severities, duplicate checks, one review table, security findings kept out of public issues
- `github-commit-pr`: end-to-end workflow for committing changes, pushing a branch, and opening or updating a GitHub pull request
- `github-do-all-issues`: work through every open GitHub issue unattended — confirm the queue once, then implement, verify and open one PR per issue, skipping blocked ones with a reason
- `github-do-issue`: fetch GitHub issues — the named ones, or every open one when none is named — and implement them one at a time, each reviewed, committed and shipped as its own PR
- `github-fix-ci-error`: diagnose the latest failing GitHub Actions run on the current branch, apply a targeted fix locally, and — after user approval — commit and push; refuses to run on main/master/develop or the default branch
- `github-issues`: standardized issue creation (including batch filing from audit reports), labeling, triage, commenting, and issue management through the GitHub CLI
- `github-land-all-issues`: implement every open GitHub issue with subagents and merge each as its own PR once CI or the local checks are green, without stopping until all are landed or provably blocked

### Development & analysis
- `code-analyzer`: holistic read-only project audit for bugs, security vulnerabilities, code quality issues, performance risks, missing tests, documentation gaps, and prioritized improvement ideas
- `documentation-generator`: generate and refresh documentation from code — doc comments and API reference via Dokka, dartdoc, DocC, rustdoc and Doxygen, OpenAPI-driven REST docs, README scaffolding, conventional-commit changelogs, and architecture diagrams
- `error-debugging`: analyze a stack trace, crash report, panic or error log down to its root cause, then propose a fix and a way to verify it — Kotlin/Android, KMP/Compose, Flutter/Dart, Swift, Rust and C++, including deobfuscation and symbolication of release traces
- `feature-scout`: find feature ideas and improvement opportunities for a product — profile the repo or a named app, research comparable apps on the web, build a feature matrix, and write a ranked, source-linked opportunity report
- `init`: create or improve a repository's AGENTS.md — verified build, lint and test commands, high-level architecture, conventions and gotchas, merged from existing CLAUDE.md, README, Cursor and Copilot instructions
- `markitdown`: convert PDF, Office, HTML, data, notebook, e-book, audio, and ZIP files (or YouTube URLs) to clean Markdown using Microsoft's markitdown tool, via CLI, batch script or Python API
- `poppler`: split, merge and inspect PDFs with the poppler and qpdf CLIs — page extract, reorder, rotate and remove, text with layout, original-format image extraction, DPI page renders, password add and remove, linearise and repair, qpdf --check verified
- `readme`: create or improve a repository's README.md — what the project is, install steps and usage examples that were run, stale facts corrected against the code, hand-written prose, translations and inbound links kept intact
- `refactoring`: behavior-preserving refactoring — duplication extraction, complexity reduction, dead-code removal, naming and idiom cleanups, driven by each stack's own linter and verified step by step against the tests
- `test-generator`: write unit, integration and UI tests for existing code to at least 80% coverage — framework detection from the build files, case selection for boundaries and error paths, correct source-set placement, and measured coverage gap analysis across Kotlin/KMP, Compose, Flutter/Dart, Swift, Rust and C++
- `update-dependencies`: update a project's dependencies to the latest stable versions — registry lookups without pre-releases, runtime limits and deliberate pins respected, majors migrated one at a time, proven by the project's own build and tests

### Research
- `gramps`: work with Gramps family trees headless — GEDCOM/Gramps XML import, export and backup, every Gramps report as PDF/ODT/HTML/SVG/PNG, ancestor, descendant and relationship queries, data-quality audits, people and family edits with dry run and read-back, duplicate merges, and privacy-filtered exports without living people
- `zotero`: search, export and grow a Zotero library via its local API — topic and collection searches with metadata summaries, BibTeX/BibLaTeX/CSL-JSON export for LaTeX and Typst, CSL-styled citations and bibliographies, adding papers by DOI and books by ISBN with undo

### Game development
- `godot`: build, run, test and export Godot 4 projects headless from the CLI — author scenes, GDScript or C# (.NET) scripts and project settings as text, catch script and compiler errors, test gameplay and UI signals with headless test scripts, capture Movie Maker frames, export Web and macOS builds
- `tiled`: author, edit and export Tiled maps headless — maps and tilesets from a JSON spec via Tiled's JS API, bulk typed object properties, TMX/TMJ/TSX validation, JSON/Lua/Godot .tscn export with a Godot import check, and custom export formats as extensions

### Ultrarunning domain
- `duv`: search and analyse the DUV Ultramarathon Statistics database (statistik.d-u-v.org) — runner profiles, event results and course records, rankings, calendars, national/continental records and their progression, IAU championships, head-to-head and mileage statistics
- `emu-branding`: brand guidelines and visual identity for EMU (Egyesület a Magyar Ultrafutásért), including logo, color palette, and typography
<!-- END GENERATED SKILLS -->

## Repository Layout

```
skills/<name>/
├── SKILL.md          # required — frontmatter + instructions
├── references/       # optional — docs loaded on demand
├── scripts/          # optional — helper scripts
└── assets/           # optional — templates, fonts, images
```

## Installing These Skills

Install straight from GitHub — no clone needed. Both installers below read this repo's
`skills/` directory and drop the chosen skills into the right place for your agent.

### With the `skills` CLI ([skills.sh](https://skills.sh))

```bash
# pick interactively from this repo
npx skills add jablonkai/skills

# a single skill, non-interactively (repeat the name for more)
npx skills add jablonkai/skills --skill error-debugging

# or address the skill by its path in the repo
npx skills add https://github.com/jablonkai/skills/tree/main/skills/error-debugging

# install globally (~/.claude/skills/) instead of into the current project
npx skills add jablonkai/skills --global
```

Other useful commands: `npx skills list`, `npx skills check`, `npx skills update`,
`npx skills remove <name>`.

### With the GitHub CLI (`gh` v2.90.0+)

```bash
# pick interactively from this repo
gh skill install jablonkai/skills

# a single skill
gh skill install jablonkai/skills error-debugging

# every skill in the repo, installed for Claude Code, user-wide
gh skill install jablonkai/skills --all --agent claude-code --scope user
```

`--scope project` (the default) installs into the current repository; `--scope user`
installs into your home directory so the skill is available everywhere. Pin a version
with `--pin <tag-or-sha>`, and update later with `gh skill update --all`.

## Adding a New Skill

Start with Anthropic's [skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md)
skill — it's the recommended way to scaffold a new skill, sharpen its description, and
evaluate whether it triggers reliably. It ships with Claude Code as the `skill-creator`
skill. Then apply this repo's conventions:

1. Create `skills/<kebab-name>/SKILL.md` with `name`, `description`, `summary`,
   `category`, `compatibility` (the app versions the skill is built for),
   `license` (`GPL-3.0-only`) and `metadata.version` (`"1.0.0"`) plus
   `metadata.author` frontmatter. The `name` must match the directory name.
2. Write the description so it triggers reliably — say what the skill does *and* when to
   use it, with concrete trigger phrases, in English only. Keep `summary` to the one line that should
   appear in the catalog.
3. Keep `SKILL.md` short; push long reference material into `references/` and
   deterministic work into `scripts/`.
4. Regenerate the **Available Skills** sections of this file and
   [AGENTS.md](AGENTS.md) — never edit them by hand:

   ```bash
   .github/scripts/generate-catalog.sh
   ```

   A `category` that no theme covers yet is an error; add it to `CATALOG_SECTIONS` in
   the script.
5. Run the validator, and the linter if the skill ships `scripts/`.

See [AGENTS.md](AGENTS.md) for the full conventions, and
[agentskills.io](https://agentskills.io/) for the format spec
([specification](https://agentskills.io/specification),
[quickstart](https://agentskills.io/skill-creation/quickstart)).

## Validation

```bash
bash .github/scripts/validate.sh
```

The validator checks:

- frontmatter parses as strict YAML and has the required fields (`name`, `description`,
  `summary`, `category`, `compatibility`, `license`)
- frontmatter `name` matches the directory name
- length caps: `name` 64, `description` 1024, `compatibility` 500 characters
- `metadata.author` is set
- `metadata.version` is `MAJOR.MINOR.PATCH`, and every skill changed since the base
  branch has a higher version than there
- only documented frontmatter fields are used, and `risk` is `low`, `medium` or `high`
  (see [AGENTS.md](AGENTS.md#frontmatter-fields))
- kebab-case skill directory names
- every skill directory contains a `SKILL.md`
- the README and AGENTS skill lists match what the frontmatter renders — the check
  regenerates them and fails on any difference
- broken relative Markdown links, ignoring links inside fenced code blocks

It also warns, without failing, when a `SKILL.md` runs past 250 lines with no
`references/` directory. The version check compares against the last-fetched
`origin/main`, so run `git fetch origin main` first.

Shipped scripts are checked statically (`shellcheck`, `python3 -m py_compile`,
`node --check`):

```bash
bash .github/scripts/lint.sh
```

Both scripts run in CI on every push and pull request
(see [.github/workflows/validate.yml](.github/workflows/validate.yml)).

## License

[GPL-3.0](LICENSE). Bundled third-party assets keep their own licenses — see the
license file shipped alongside each one (for example
[Nebula Sans](skills/emu-branding/assets/fonts/NebulaSans/license.txt) and
[cavalry-types](skills/cavalry/references/cavalry-types/LICENSE)).
