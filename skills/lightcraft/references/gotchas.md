# LightCraft gotchas (verified on lightcraft-cli 0.24.0)

Everything here was reproduced against the real CLI. Most of these fail **silently**:
the command replies `"ok": true` and exits 0, and the result is still wrong. That is
why the workflow reads every result back.

## Contents

- [Library upgrade](#library-upgrade)
- [Active photo vs ids](#active-photo-vs-ids)
- [Auto tone](#auto-tone)
- [Absolute vs relative values](#absolute-vs-relative-values)
- [One process per dependent sequence](#one-process-per-dependent-sequence)
- [Export paths, formats and re-runs](#export-paths-formats-and-re-runs)
- [Import](#import)
- [Queries and filters](#queries-and-filters)
- [Originals and sidecars](#originals-and-sidecars)
- [Exit status](#exit-status)
- [Live app port](#live-app-port)

## Library upgrade

From the vendor's 0.24.0 notes; not reproduced here, since it needs a library made by an
older release:

- Opening a library in 0.24.0, a read-only query included, upgrades its catalog from format 17
  to 30. **0.23.0 and earlier then refuse to open it.** Ask before the first `--library` run on
  a user's existing library, and copy the whole folder first (including `prefs.json`).
- LightCraft keeps the old `catalog.snap` and `catalog.log` in the library folder, but not
  `prefs.json`, and nothing done after the upgrade is in that copy.
- Photos edited earlier keep their look, because each photo stores its rendering process
  (`develop.get` → `process`, 28 for a new photo in 0.24.0). New photos render differently
  from 0.23.0: Exposure on JPEG/PNG/TIFF no longer burns out highlights, and Highlights,
  Colour Grading and the colour mixer respond differently. The same settings can therefore
  look different on old and new photos.
- `develop.updateProcess {ids?}` moves photos to the current process and can change their
  look, so run it only on request. It fails with "already on the current process" when there
  is nothing to do.

## Active photo vs ids

Some commands take `ids` (`develop.set`, `develop.quickAdjust`, `develop.paste`,
`develop.reset`, `preset.apply`, `photo.rate`, `photo.flag`, `photo.label`,
`photo.setMeta`, `app.export`). Others act on the **active photo only**:
`develop.adjust`, `develop.wb`, `develop.profile`, `develop.treatment`, `develop.curve`
and most `crop.*`, `mask.*` and `spot.*` commands.

- An `ids` param passed to an active-photo command is **ignored without an error**.
  `develop.wb mode=daylight ids=[2]` changed photo 1, the active one.
- A multi-selection does not help either for `develop.wb`, `develop.adjust`,
  `develop.treatment` and the like: they change only the active photo (re-checked on
  0.24.0 with three photos selected). The exception is `develop.auto`, which since
  0.21.1 tones **every selected photo** from its own content (it toned only the active
  photo up to 0.20.0) and since 0.23.0 also honours `ids`. Do not rely on that on older
  versions: `forEach` works on every version.
- Fix: one `library.select {ids:[n], active:n}` per photo, followed by the command.
  `lc_run.py`'s `forEach` writes that loop for you.
- Check the signature in the registry (`lc_query.py commands <id>`). If `ids?` isn't
  listed, the command works on the active photo.

## Auto tone

- `develop.auto` computes the values from **the photo's own content**. On 5 different
  images it gave exposures of −1.04, −1.09, −0.84, −1.16 and +0.53.
- Up to 0.20.0, `develop.autoSync on=true` followed by `develop.auto` copied the active
  photo's auto result to every selected photo (all five got −0.54). Since 0.21.1
  (re-checked on 0.24.0) it no longer does; each selected photo gets its own auto
  values, with the mode on or off. Keep it off and use `forEach` so the result does not depend on the version.
- `develop.autoSync` is a mode switch (`{on}`, toggles when omitted), not an action.
  Leave it off.
- The auto result is in the reply (`exposure`, `contrast`, `highlights`, `shadows`,
  `whites`, `blacks`, `vibrance`, `saturation`). Keep it if the task asks for "auto +
  something".

## Absolute vs relative values

- `develop.set control=light.exposure value=0.5` sets the value **to** 0.5. After an
  auto tone of −1.04, the result is +0.5, not −0.54.
- "Auto tone and +0.5 EV" means relative to the auto result. Use
  `develop.quickAdjust {control, delta, ids}`, which adds to each photo's own value, or
  `develop.adjust {control, delta}` on the active photo.
- `develop.quickAdjust` is the only relative command that takes `ids`.

## One process per dependent sequence

- Each `lightcraft-cli run` is a new process. The develop **clipboard is lost** at the end
  of a run: `develop.paste` in a second `run` fails with "no settings copied".
- The selection **is persisted** (`view.json` in the library). A later run that relies on
  "the active photo" may hit a photo picked several runs ago. Select explicitly in every
  run.
- Filters (`library.filter`) are **not** persisted.
- Put `select → copy → select → paste` (or `select → develop.sync`) in one `run` or one
  `--script`. `lc_run.py` always uses one process.

## Export paths, formats and re-runs

- **`app.export path=` is for one file.** For a folder use `dir=<folder>`, and always pass
  `format`. Since 0.24.0 `path` with several ids fails ("an export path requires exactly one
  photo (use dir for a batch)"). Up to 0.23.0 it wrote `IMG_0001.png`, … into the
  **current directory** with `ok: true`. One id with `path=/x/stem` still writes a file named
  exactly `stem`, with no extension.
- A `path` that names an original in the library is refused, even with `conflict=overwrite`
  ("LightCraft never writes over an original").
- Use absolute paths. 0.24.0 creates a missing `dir` (parents included); creating it
  yourself first still keeps a typo from becoming a new folder tree.
- `conflict` defaults to `unique`. Exporting again into the same folder adds
  `IMG_0001-2.jpg`, `-3`… silently. That doubles the file count on a retry. Export into
  a fresh folder, or pass `conflict=overwrite` when re-running into a folder you own.
  Since 0.24.0 a single `path=` follows the same policy: a second export to `one.jpg` wrote
  `one-2.jpg`. Take the name from the reply's `files[].path`.
- `longEdge` defaults to **3000**, not full size (`longEdge=0` is full size). Exports
  are not upscaled by default: `longEdge=5000` on a 3000 px source gave 3000 px. Only an
  explicit `dontEnlarge=false` enlarges (5000×3333 in 0.24.0). The reply's `width`/`height` show the real size, so report them, not
  the requested one.
- `quality` is 1..100 (default 92).
- `metadata` defaults to `all`. Pass `metadata=allExceptCamera` or `removeLocation=true`
  for public sharing.
- `format=dng` works for raw photos only; a JPEG among the ids fails the command with
  "DNG export needs a raw photo".
- `addToPhotos=true` / `photosAlbum=NAME` add the exported files to the user's **Apple
  Photos** library (per the 0.24.0 help; not run here). Use them only on request.
- `app.export destinationMode=sameAsOriginal` writes **beside the originals**. Use it only on
  request; otherwise pass an explicit `dir` outside the source folder.

## Import

- **Byte-identical files are skipped as duplicates without an error**: 5 copies of
  one JPEG imported as `total: 1`. Check `catalog.query` totals after every import.
- The default `mode=add` references files in place, which is what you want for "leave the
  originals alone". `copy` and `move` relocate files into
  `<library>/Originals/YYYY/YYYY-MM-DD/`, and `move` deletes the sources after
  verification. Use `move` only when the user asked for it.
- `--import PATH` is repeatable and recursive for folders. Re-running with the same
  `--import` re-checks and finds duplicates, so it is harmless but slow on big folders.
- `captured` comes from EXIF. With no EXIF date, LightCraft uses the file date.

## Queries and filters

- **Unknown filter keys are refused since 0.24.0** (``unknown field `keywords`, expected one
  of …``). Up to 0.23.0 they were ignored, so `{"keywords": "x"}` (plural) returned every
  photo. `lc_query.py` refuses them on every version.
- `rating` means **at least** by default (`ratingOp: atLeast`). "Photos rated 3" needs
  `ratingOp: exactly`. For 5 it makes no difference.
- Dates: `date: "YYYY-MM-DD"` (or `"YYYY"`, `"YYYY-MM"` prefixes), or `dateFrom`/`dateTo`.
  An object such as `{"year": 2024}` is an error.
- `catalog.query` takes `offset`/`limit`, and `total` is always the full match count.
  Compare `len(photos)` with `total`, or page with `offset` (`lc_query.py photos` does),
  so a long list can't be cut off silently.
- `keyword` matches the keyword name **case-insensitively** (`beach` finds `Beach`).
  Keywords are stored as typed.
- `catalog.stats` gives totals per date, picks, rejects and edited counts. It's quicker
  than paging when only numbers are needed.

## Originals and sidecars

- Develop edits live in the library (`catalog.snap`/`catalog.log`). The image files are
  never rewritten, and with default settings no XMP sidecar appears next to them.
- `library.toggleAutoWriteXmp`, `photo.saveMetadataToFile` and `folder.saveMetadata` (new in
  0.24.0: a whole folder) **do** write next to the
  originals (XMP, or into DNG/JPEG metadata). Use them only on request.
- `photo.delete` moves photos to the library's *Recently Deleted*.
  `photo.deletePermanently` and `library.emptyRecentlyDeleted` remove the photos from
  the library for good, with their edits, ratings and keywords. In 0.24.0 the image
  files stay on disk, both referenced ones and copies under `<library>/Originals/`,
  but do not count on that in other versions. `emptyRecentlyDeleted` lists them in
  `keptPaths`. Never call them without an explicit request.
- **`photo.trashFiles` (new in 0.24.0) and `library.emptyRecentlyDeleted {"files": "trash"}`
  move the image files and their sidecars to the system Trash** at once, with no
  confirmation. `"noTrash": "delete"` erases files for good on a disk without a Trash. Not
  run here. `photo.trashFiles` without `ids` takes the selection, so always name the ids, and
  only on an explicit request.
- `photo.rename`, `photo.moveToFolder`, `folder.rename`, `folder.move` and
  `library.import mode=move` rename or move the **files on disk**. Use them only on
  request.

## Exit status

- `run` exits **1** when any command fails, and stops at the failed command unless
  `--keep-going` is set. The failing reply is `{"ok": false, "error": "..."}`.
- An unknown control id fails (``unknown control `light.nope` ``). An unknown photo id usually fails
  (`no such photo 99`, or `no such photo PhotoId(99)` from `photo.rate`), but
  `develop.set` with an unknown id in `ids` replies `ok` and does nothing. An unknown **param** on a command that does not take it
  is often **ignored** (see `ids` above), while `app.export` rejects unknown params.
- Piping `run` into `grep`/`head` hides the exit status. Keep the replies, or use
  `lc_run.py`, which reports `failed` and exits 1.

## Live app port

- `LightCraft --control PORT` (and `lightcraft-cli run --connect`) is a JSON-lines
  channel on 127.0.0.1 **with no authentication** in 0.16.0 (not re-checked in 0.24.0: that needs the GUI app). Any local process can
  drive the app and read the library through it.
- This skill does not start it or connect to it. If the user insists on watching the
  edits live, say this plainly, let them start the app with `--control` themselves, and
  have them close it afterwards.
