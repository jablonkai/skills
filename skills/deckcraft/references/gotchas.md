# Gotchas (DeckCraft 0.21.0)

Each of these was hit while building and verifying the skill.

## Building decks

- **Every new presentation starts with one empty title slide** — `run` without `--in`,
  `file.new`, MCP `new_presentation`. Commands that add slides insert *after* it, so a
  deck built by hand is one slide too long, with an empty first slide. Delete it before
  adding slides (`slide.delete {"index":0}` works on the only slide; the deck may be
  empty until the next `slide.new`). The exception is `file.new {"blank": true}` (MCP
  `new_presentation {blank: true}`), which starts with no slide.
- **`slide.fromOutline {markdown: true}`** turns every heading (`#` and `##` alike) into a
  *Title and Content* slide and list items into bullets. It makes no title slide, drops
  images and puts `Notes:` lines in the body. Fine for a quick draft, wrong for a
  finished deck — use `dk_build.py`.
- **Insert position:** `slide.new` and `slide.fromOutline` insert after the current
  slide. `slide.fromOutline` does not move the current slide, so a `slide.new` after it
  lands at index 1, before the outline's slides. Pass `at` (`slide.new {"at": N}`).
- **`pictureWithCaption` is a trap.** `insert.picture` on its own adds a free picture next
  to the placeholder. (`slide.new {"layout":"pictureWithCaption", "body":"…"}` puts the text
  into the caption since 0.21.0; before, it landed in the *picture* placeholder.) It fills an empty
  placeholder (`pic`, or an empty `obj` content box) only when that placeholder is
  selected first (`edit.select {"ids": [id]}`); the picture then takes the placeholder's
  box and is cropped to fill it, not fitted.
  For an image slide use `titleOnly` + `insert.picture {path, rect}` sized to the
  image's aspect ratio; for image + bullets, `twoContent` with the picture over the empty
  right-hand box.
- **`insert.picture` without `rect`** centres the image at its natural size, which may
  cover the title. Always pass a rect; `dklib.fit()` keeps the aspect ratio.
- **Bullet levels** come from leading tabs in `body`/`text.set` text (`"one\n\tsub"`);
  `text` in `slide.inspect` shows the text without the tabs.
- **Charts** show a literal "Chart Title" until `chart.options {"title": "…"}` (or
  `null` for none).

## Silent no-ops

- **Unknown parameters are ignored.** `slide.new {"titel": "x"}` makes an untitled slide
  and returns success. Copy parameter names from `describe`.
- **Several silent no-ops became errors in 0.21.0:** `slide.new` text without a matching
  placeholder (`layout has no placeholder for body text`), `format.*` with nothing to set,
  `slide.delete {ids}` and `transition.set {index}` naming no slide. A `run` that passed
  before can now stop there with nothing saved.
- **An unknown theme falls back to the default** in `file.new {"theme":"Harbour"}` and
  MCP `new_presentation {theme}` (success, theme stays DeckCraft); since 0.14.1
  `design.theme {"name":"Harbour"}` fails with `no theme`. Check the name against `design.themes` and read `theme` back from
  `info`.
- `slide.notes` returns `null` on success; `text.set` too. Read back to know.

## Indices and ids

- Commands, `render --slide` and `file.export {slide}` count slides from 0; people count
  from 1. Convert once, at the boundary (`dk_edit.py` takes 1-based numbers).
- `file.export {"slides": [0, 2]}` is 0-based, but the **range string `"slides": "1-3"`
  is 1-based**, as in the app's dialog.
- `file.export {"all": true, "path": "x/slide.png"}` writes `slide1.png`, `slide2.png` …
  (1-based, no padding); `render --all DIR` writes `slide-01.png` ….
- **Shape ids are looked up on the current slide only.** `text.set {"id": 258}` on the
  wrong slide fails with `no such shape` and, in `run`, aborts the whole batch. `slide.go`
  first, or pass `slide` (0-based, new in 0.21.0; also on `shape.move`, `shape.setBounds` and
  `shape.fill`); take ids from `slide.inspect` in the same session.
- Slide ids (from `info`) are global: `slide.delete {"ids": [...]}` deletes several
  slides without the index shift that sequential `slide.delete {index}` calls cause.
- Placeholder types: the title slide's title is `ctrTitle` and its subtitle `subTitle`;
  other slides use `title`, and `obj` (Title and Content) or `body` for the text box.

## Export and conversion

- **Hidden slides are left out of PDF exports** (and `convert X.pdf`) unless
  `includeHidden: true`. A PDF with fewer pages than `info` has slides is usually this.
- `--export x.png` / `convert X x.png` write **one slide** (the current one / the first),
  not the deck.
- Notes pages and handouts default to US Letter portrait; pass `paper`.
- `convert X.md` writes the outline with tab-indented lines, not Markdown bullets. `.txt` is
  the same with CRLF line ends since 0.21.0.
- **`run --save x.pdf` is refused since 0.21.0**; use `--export x.pdf`.
- `.pptx` round trips keep titles, layouts, notes, pictures, tables and charts in
  0.21.0; check anything exotic (SmartArt, media, animations) with `info` and a render.

## Running it

- **One failing `--cmd` stops `run`; nothing is saved.** Fix the command and rerun the
  batch — partial output never appears.
- **`deckcraft-cli mcp` accepts repeated `--automation-read-root` / `--automation-write-root`**
  since 0.14.1 (0.13.1 rejected a second one). `dklib.Session` still uses the common parent
  of the folders (and refuses one as wide as `/` or `/Users`), which also works on both.
- **Plain `deckcraft-cli mcp` may act on the person's open window since 0.21.0** (see
  [cli.md](cli.md#mcp-tools-deckcraft-cli-mcp)). By hand, always add `--headless` or the roots.
- Paths in commands should be absolute; `run` resolves relative ones against the
  current directory, MCP roots compare resolved paths (`/tmp` → `/private/tmp` on macOS).
- Do not run the app binary (`/Applications/DeckCraft.app/Contents/MacOS/DeckCraft`)
  to probe options — it opens the GUI. Everything headless goes through `deckcraft-cli`.
