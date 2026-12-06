# markitdown Python API and cloud options

Verified against markitdown 0.1.10. Load this when conversion is part of a Python program,
or when the user asks for LLM image captions, Azure OCR, or plugins.

## Basics

```python
from markitdown import MarkItDown

md = MarkItDown()                     # enable_plugins=False by default
result = md.convert("report.pdf")     # local path, http(s)/file/data URI, or binary stream
result.markdown                       # Markdown string; .text_content is an alias
result.title                          # detected title or None
str(result)                           # same as .markdown
```

Specific entry points, when you already know the source kind:

| Method | Input |
|--------|-------|
| `convert_local(path)` | File on disk |
| `convert_stream(fh, stream_info=...)` | Binary file-like object (`open(..., "rb")`, `io.BytesIO`) |
| `convert_uri(uri)` | `file:`, `data:`, `http(s):` URI |
| `convert_response(resp)` | A `requests.Response` you fetched yourself |

Streams carry no filename, so pass a hint — detection is usually right without one, but
a hint removes the guesswork:

```python
from markitdown import MarkItDown, StreamInfo

with open("upload.bin", "rb") as fh:
    result = MarkItDown().convert_stream(fh, stream_info=StreamInfo(extension=".docx"))
```

`StreamInfo` fields: `extension` (with the dot), `mimetype`, `charset`, `filename`, `url`.
The old `file_extension=` / `url=` keyword arguments are deprecated.

Per-call options go as keyword arguments to `convert*()`:

- `keep_data_uris=True` — keep inline base64 images instead of truncating them.
- `style_map="..."` — mammoth style map for `.docx` (custom Word styles → headings).
- `pdf_limits=PdfLimits(...)` / `archive_limits=ArchiveLimits(...)` — resource caps, see below.

### Resource limits

Since 0.1.10, PDF extraction and archive reads (ZIP, and the ZIP-based `.docx`/`.xlsx`/
`.pptx`/EPUB) run under finite limits. Exceeding one raises `ResourceLimitExceeded`
instead of exhausting memory. Defaults:

| `PdfLimits` | Default | `ArchiveLimits` | Default |
|-------------|---------|-----------------|---------|
| `max_input_bytes` | 128 MiB | `max_member_bytes` | 32 MiB |
| `max_chars_per_page` | 100 000 | `max_total_bytes` | 128 MiB |
| `max_total_chars` | 2 000 000 | `max_entries` | 10 000 |
| `max_output_chars` | 10 000 000 | `max_depth` / `max_compression_ratio` | 16 / 100 |

A very large but legitimate PDF or archive can trip them; raise the cap for that call
(the CLI has no flag for this, so use the API):

```python
from markitdown import MarkItDown, PdfLimits, ArchiveLimits

md = MarkItDown(archive_limits=ArchiveLimits(max_total_bytes=512 * 1024**2))
result = md.convert("huge.pdf", pdf_limits=PdfLimits(max_total_chars=20_000_000))
```

## Errors

All inherit from `MarkItDownException`:

| Exception | Meaning | Typical response |
|-----------|---------|------------------|
| `UnsupportedFormatException` | No converter accepts the file (e.g. legacy `.doc`) | Skip and report, or pre-convert |
| `MissingDependencyException` | A converter needs an extra that isn't installed | Install `markitdown[<extra>]` or `[all]` |
| `FileConversionException` | A converter tried and failed (corrupt/encrypted file) | Report per file; `.attempts` lists what was tried |
| `ResourceLimitExceeded` | A PDF or archive hit a `PdfLimits`/`ArchiveLimits` cap | Report it; raise the cap only for a trusted file |

A batch pipeline should catch these per file and keep going, then report failures —
and should also treat an empty `result.markdown.strip()` as a failure, since image-only
input converts "successfully" to nothing:

```python
from pathlib import Path
from markitdown import MarkItDown, MarkItDownException

md = MarkItDown()
for path in sorted(Path("inbox").rglob("*")):
    if not path.is_file():
        continue
    try:
        text = md.convert(str(path)).markdown
    except MarkItDownException as exc:
        print(f"FAILED {path}: {type(exc).__name__}")
        continue
    if not text.strip():
        print(f"EMPTY  {path} (image-only? needs OCR)")
        continue
    path.with_name(path.name + ".md").write_text(text, encoding="utf-8")
```

## LLM image captions

Images otherwise yield only EXIF metadata. With an OpenAI-compatible client, markitdown
appends a `# Description:` section (also used for images inside `.pptx`):

```python
from markitdown import MarkItDown
from openai import OpenAI

md = MarkItDown(llm_client=OpenAI(), llm_model="gpt-4o",
                llm_prompt="Transcribe any visible text, then describe the image.")
result = md.convert("diagram.png")
```

This calls a paid API and uploads the image — only on explicit request, with
`OPENAI_API_KEY` in the environment. Any client exposing
`client.chat.completions.create` works, so OpenAI-compatible gateways are fine.

EXIF extraction needs the `exiftool` binary on PATH (or `exiftool_path=` /
`EXIFTOOL_PATH`); without it, images convert to an empty string.

## Azure Document Intelligence (cloud OCR, layout)

Best for scanned or layout-heavy PDFs. Needs `markitdown[az-doc-intel]` and Azure
credentials (`DefaultAzureCredential`, or `AZURE_API_KEY`).

```bash
markitdown scan.pdf -d -e "https://<resource>.cognitiveservices.azure.com/"
# or set MARKITDOWN_DOCINTEL_ENDPOINT and pass just -d
```

```python
md = MarkItDown(docintel_endpoint="https://<resource>.cognitiveservices.azure.com/")
```

Since 0.1.10 the model and add-ons are selectable (CLI flag / constructor keyword):

- `--docintel-model-id` / `docintel_model_id=` — default `prebuilt-layout`; also
  `prebuilt-invoice`, `prebuilt-receipt` or a custom model ID.
- `--docintel-features` / `docintel_features=[...]` — comma-separated add-ons for OCR
  file types: `barcodes`, `formulas`, `keyValuePairs`, `languages`, `ocrHighResolution`,
  `styleFont` (`formulas`, `ocrHighResolution` and `styleFont` cost extra; `none` = none).
- `--docintel-query-fields` / `docintel_query_fields=[...]` — field names to extract via
  the billable queryFields add-on, e.g. `InvoiceTotal,VendorName`.

Each add-on adds cost: name it to the user before enabling.

## Azure Content Understanding

Newer Azure service that also handles images, audio and video. Needs
`markitdown[az-content-understanding]`.

```bash
markitdown clip.mp4 --use-cu --cu-endpoint "https://<resource>.services.ai.azure.com/"
# --cu-analyzer ID      pick an analyzer (auto-selected by file type otherwise)
# --cu-file-types pdf,jpeg   route only these types to Azure; the rest stay local
# MARKITDOWN_CU_ENDPOINT can replace --cu-endpoint
```

Both Azure routes upload the document — get the user's go-ahead first.

## Plugins

Third-party converters, found via the `#markitdown-plugin` GitHub hashtag. None ship by
default. `markitdown --list-plugins` shows installed ones; enable with `-p` on the CLI or
`MarkItDown(enable_plugins=True)`. Custom converters can also be registered in-process
with `md.register_converter(MyConverter())` (subclass `DocumentConverter`, implement
`accepts()` and `convert()`).
