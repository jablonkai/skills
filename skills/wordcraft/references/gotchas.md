# Gotchas (WordCraft 0.22.0)

Each of these was hit while building or testing this skill. Most fail **silently**: the
command succeeds and the document is wrong.

## Saving
- **`run --save A --save B` writes only A up to 0.19.1.** Since 0.20.0 both are written
  (after any script `save`). On older CLIs use a script: `"save": ["out.docx", "out.pdf"]`.
  The extension picks the format.
- **Relative paths in a `--script` file resolve against the script's folder**, not the
  shell's cwd. A script in `/tmp` saving `out.docx` writes `/tmp/out.docx`. Use absolute
  paths, or keep the script next to the files.
- `.doc` and PDF cannot be written back as `.doc` or opened for editing. They convert
  to something else.

## Find and replace
- **`edit.replaceAll` reach changed in 0.20.2**: it now replaces in the body, headers,
  footers, footnotes, endnotes and text boxes wherever the caret is (verified: one call
  fills body, header and footer). Up to 0.20.1 it acted on the caret's story only, and
  header and footer placeholders survived a body replace; there, put the caret in each
  part (`caret.set {"pos": {"story": {"part": ID}, "path": [0], "off": 0}}`) or use
  `wc_fill.py`, which works on both. `insert.editHeader {"page": n}` **creates** a
  header when that page has none.
- **Special codes are on by default** in `with`:
  - `^p` becomes a paragraph break;
  - `^&` re-inserts the found text (so `{{item}}` comes back);
  - `^^` becomes `^`;
  - with AutoFormat smart quotes on (the default), `"` and `'` go in curly (`Say "hi"`
    becomes `Say “hi”`), as typing does.

  Literal data needs `"special": false`.
- Placeholders split across differently formatted runs (`{{na` plain + `me}}` italic)
  **are** found. The replacement takes the formatting of the match's first character.
- Use `"matchCase": true`. Replace longer keys first when one key is a prefix of another
  inside the braces. `wc_fill.py` sorts by length.

## Table of contents and fields
- **`references.toc` at `caret.docStart` puts the TOC cleanly at the top** (checked on 0.21.0
  and 0.22.0, with a heading or body text first). Older versions left an empty
  heading-styled paragraph above it. Don't carry over the old cleanup: `caret.docStart` +
  `text.delete` now deletes the "C" of "Contents".
- `wc_batch.py --toc` still opens a Normal paragraph first (`caret.docStart`,
  `text.newParagraph`, `caret.up`, `para.style Normal`, then `references.toc`). That works on
  every version and leaves one empty Normal paragraph between the TOC and the content.
- A TOC after edits needs `references.updateFields {"all": true}` (or
  `convert --update-fields`). Otherwise it shows stale entries: `references.toc` lists the headings that exist when
  it is inserted, and a TOC inserted before any heading shows only "Contents". Since
  0.21.0 `updateFields {"all": true}` (and `convert --update-fields`) then adds headings
  written later and fills a TOC inserted first. `updateFields`
  without `all` updates only the caret's story.

## Review
- **`inspect` shows revisions and comments without their authors**: runs carry
  `ins: n`/`del: n` and comments are `parts` of kind `comment`. Verify authors with
  `wc_verify.py doc FILE --author NAME`, which reads `w:author` from the package, or ask
  the engine: `wordcraft-cli run --file F --cmd review.changes --cmd review.comments --print`
  lists every revision and comment with author, date, text and position.
- Without `--author` (or `file.setAuthor`) every mark is by "WordCraft User".
- Revision dates in `document.xml` are local time with a `Z`, as Word writes them, so
  `wc_verify.py` can show them an hour or more off from `review.changes` (true UTC) and
  from the comment dates.
- Track changes must be **on before** the edit. Turning it on afterwards marks nothing.
- `text.newParagraph` under tracking adds an empty `w:ins` for the paragraph mark, plus
  one with the text. Both are by the author, as Word does it.
- A plain PDF export drops comments and revision marks. Use `--markup` or
  `file.printMarkup {"value": true}`.
- `render` rejects a `.pdf` input, so you can't look at the markup PDF directly. Preview
  the same markup with `convert OUT.docx markup.png --markup`. The page comes out wider
  to make room for the comment margin.

## Commands
- Ids are not always the obvious ones: `format.bold` (not `font.bold`),
  `para.style {"style": "Heading 1"}`. An unknown id stops `run` with
  ``unknown command `x` ``. Check with `wc_commands.py`.
- `wordcraft-cli <sub> --help` lists CLI flags only. Command params are in the
  registry (`wc_commands.py --id ID`), not in the CLI help.
- Run offsets in `inspect` are UTF-8 **bytes**: `€` counts as 3.
- **Misspelt keys are only partly caught.** Since 0.22.0 `edit.replaceAll` rejects an
  unknown option, and `--cmd` rejects params that aren't a JSON object. A wrong key on a
  script step (`"parms"`) is still ignored, and the command runs with its defaults.
- **Scripts that test exit codes need updating for 0.22.0**: a `--strict` refusal is 1, not
  3, and `validate` no longer uses 2 or 3 for its verdict (see [cli.md](cli.md)).
- **`"template": "t.dotx"` stopped working in 0.22.0** (``unknown template `t.dotx` ``, exit
  2): only built-in names are accepted. Use `file.newFromTemplate {"path"}` as the first command.

## Environment
- Paper size follows the locale (A4 vs Letter), and so do page counts. Set
  `WORDCRAFT_REGION=en-US` (or the user's region) for reproducible output.
- `/Applications/WordCraft.app/Contents/MacOS/WordCraft --help` is safe (it prints
  usage), but running the binary with anything else opens a window. Headless work needs
  only `wordcraft-cli`.
