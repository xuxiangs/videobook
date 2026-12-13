<!-- Modified: English guidance with verified implementation limits, 2026-10-30. -->
# Troubleshooting

## Missing dependencies

Run `uv sync --locked` and use `uv run python` or the project's virtualenv
interpreter. The project declares runtime and development dependencies
in `pyproject.toml`; using an unrelated system interpreter can still miss them.

## YouTube transcript or embedded-player failures

Check the actual terminal/browser error. Network restrictions, login
requirements, playback restrictions, and embed configuration can have different
causes. Where the platform requires a proxy, both transcript retrieval and the
reader's browser need appropriate access. Do not classify every error 153 as a
proxy failure without evidence.

For a login-restricted source, prefer an authenticated dedicated profile or an
explicit Netscape cookie file. See `transcript.md`.

## Preview via HTTP

Use `python -m http.server 8080 --bind 127.0.0.1 --directory output/<id>` and
open `http://localhost:8080/book.html`. Local file viewing supports the offline
reader; embedded video playback can still require HTTP and platform access.
Keep `_assets/` beside `book.html`: it contains the reader, Mermaid, KaTeX,
and formula fonts. Regenerate the HTML to restore missing reader resources.

## Login or high-quality access

Initialize the dedicated profile with `--setup-profile`, then use
`--cookies-from-profile <dir>` or `--cookies-file <path>` as appropriate.
Do not default to the primary Windows Chrome profile's encrypted cookie store.
The account and source constrain image quality; do not promise a fixed
resolution for every video or account tier.

If screenshots become unauthenticated, refresh login in `.capture-profile/`.
Existing screenshots are cached and skipped. To replace low-quality captures,
back up and remove the affected image files before rerunning capture.

## Browser permission errors

Capture, login-profile setup, cookie export, slide rendering, and slide probing
launch a browser. Inspect the active environment's permissions and the error.
Do not blindly request an unavailable sandbox override. Pure local rendering,
correction, and branch preparation generally do not need browser access.

## No subtitles or low coverage

A single Bilibili subtitle response proves nothing: the endpoint can return an
empty list or another video's subtitles, and AI subtitles need a login. Let
`dump_transcript.py` retry with a logged-in profile; it verifies each track's
owner. If the platform really has only danmaku, use local ASR as
described in `transcript.md`. Danmaku is not a substitute transcript. If coverage
is below 50% or the duration is unknown (exit code 3), resolve acquisition or
transcription before writing.
Distinguish a partial authenticated fetch from genuinely absent subtitles.

## Blurry, obstructed, or incomplete frames

Inspect the actual images. Check login/source quality, then use confirmed
official slide matches when available. The capture code already hides player
controls and targets the video element; avoid substituting desktop screenshots.
Do not blindly enlarge a low-resolution frame. Check nearby timestamps if the
visual was captured during a transition or progressive slide reveal.

## ASR

- Missing `cublas64_12.dll`: run `uv sync --locked --extra gpu`; the script
  registers the DLL directories.
- `open() got an unexpected keyword argument 'metadata_errors'`: PyAV is newer
  than faster-whisper supports. The project pins `av<19`; use the locked environment.
- Model download stuck at 0 bytes: see the local ASR notes in `transcript.md`.
- Limited GPU memory: try `--compute-type int8_float16`; CPU int8 is supported
  but slower. Do not claim inference was tested merely because imports succeed.
- Interrupted run: rerun to resume `_asr_progress.jsonl`.
- Sample to full video: samples are stored separately, so a normal run is enough.
- Wrong language: set `--language` to the source language; the default is `zh`.
- Poor terminology: provide a concise English domain prompt in
  `_asr_prompt.txt`, preserving proper-name spellings. Pass it as a UTF-8 file,
  not a long PowerShell string with ambiguous quotation marks.

## Transcript correction

- Hash mismatch: regenerate the proposal from current transcript segments.
- Large edit rejection: review the specific changes before enabling
  `--allow-large-edits`; do not weaken the guard to bypass uncertainty.
- Existing output: back up valued edits, then use `--force` when rebuilding.
- Successive proposals: the script rebuilds the baseline each time;
  include earlier accepted changes in the complete proposal.
- Incorrect domain replacements: check which `--dict` was passed and compare
  with the raw transcript. Dictionaries are course-specific.

## Duplicate contents numbers or stale anchors

```bash
python src/build_toc.py output/<id>/book.md
python src/build_toc.py output/<id>/book.md --check
python src/post_process.py "<URL>" output/<id>/book.md
```

Handwritten contents can duplicate list numbering with numbers already present
in heading text. New books should use `<!--TOC-->`. The builder derives links
from headings and strips duplicate numbering. Rendering automatically writes
cosmetic fixes back to Markdown; structural changes can be used only in the
HTML until the builder is run explicitly. Rerender after saving a rebuilt TOC.

## Unresolved slides or Mermaid blocks

Fetch course assets before drafting, then rerun `course_assets.py` with
`--no-render` after writing to materialize `SLIDE:` markers. Audit before
rendering. Course sites without `lectN.md` / `slidesN.html` may need adaptation.
Diagrams must use an explicit fenced `mermaid` code block. Both `flowchart` and
`graph` are supported; ordinary code is not guessed from its prefix. If a
diagram has invalid syntax, its source remains visible and copyable. A failed
diagram must not prevent other diagrams from rendering.

For formulas, use `$...$` inline or `$$...$$` in a separate paragraph with no
blank lines inside the display block. Code spans and fenced examples are kept
literal. Unsupported TeX stays readable rather than disappearing. Keep the
bundled `_assets/vendor/katex/` directory, including its `fonts/` subdirectory.

## Book verification warnings

`verify_book.py` errors must be fixed. Its warnings are heuristics with
uncalibrated thresholds: read the flagged passage, then fix it or report why it
stands. A lecture with a long silent demonstration can trip the time-reference
warning, and a heavily visual lecture can trip the length warning.

## Cookie handling and publication

The dedicated-profile export uses temporary files removed by its callers.
Git ignores `.capture-profile/`, `cookies/`, common cookie filenames, environment
files, and `output/`; this is not a substitute for checking selected files
before a push. Keep exported login state out of the repository.
See `publish.md` for the local defaults and which files the publisher selects.
