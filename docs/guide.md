<!-- Adapted from the VideoBook README for the 2026-12-13 public release. -->
# VideoBook guide

[Overview](../README.md) · [Quick start](../README.md#quick-start) · [中文说明](../README.zh-CN.md)

The [video workflow](../.agents/skills/videobook/SKILL.md) walks through a
lecture from transcript to book. For articles and conversations, start with
[longread](../.agents/skills/longread/SKILL.md). Both use the same
[writing guide](../prompts/book_style.md). The [video prompt](../prompts/stitcher_system.md)
adds rules for timestamps, source references, and figures.

## Setup

### Requirements

- Python 3.12 or later and [uv](https://docs.astral.sh/uv/)
- Google Chrome, for frame capture and slide rendering
- An AI coding assistant for drafting books from source material
- Optional: an NVIDIA GPU for fast local transcription

### Installation

```powershell
git clone https://github.com/xuxiangs/videobook.git
cd videobook
uv sync --locked
```

Add `--extra gpu` for GPU transcription. This installs about 2 GB of CUDA libraries.

```powershell
uv sync --locked --extra gpu
```

If a video requires sign-in for subtitles or higher quality, set up a dedicated
Chrome profile once.

```powershell
uv run python src/capture_frames.py --setup-profile
```

Log in to Bilibili or YouTube in the window that opens, then close it. The login
stays in a local `.capture-profile/` folder. Close that window before running any
other command, because the profile can only be used by one browser at a time.

## Command reference

Run each command with `uv run python`. Video commands take the video id, such as
`BV1g83w6DETm`, and find the book wherever it is filed.

| Stage | Command | Purpose |
|---|---|---|
| Transcript | `src/dump_transcript.py "<URL>"` | Fetch platform subtitles |
| Transcript | `src/asr_transcript.py <id>` | Transcribe locally with faster-whisper |
| Sources | `src/course_assets.py <id> --course-url "<URL>"` | Fetch official notes and slides |
| Sources | `src/course_assets.py <id> --slides-pdf "<PDF>" --pages 42-82` | Use a PDF deck as the slides |
| Writing | `src/plan_chunks.py <id>` | Split a long lecture into writing chunks |
| Writing | `src/plan_chunks.py <id> --merge` | Merge the finished drafts into `book.md` |
| Writing | `src/build_toc.py <book.md>` | Generate the table of contents |
| Images | `src/capture_frames.py <id> "<URL>"` | Capture frames from the video player |
| Render | `src/post_process.py "<URL>" <book.md>` | Render a video book |
| Render | `src/post_process.py <book.md>` | Render any other book |
| Check | `src/verify_book.py <id> --contact-sheet` | Check the book and review all images |
| Check | `src/verify_book.py <slug> --no-transcript` | Check a book that has no transcript |
| Library | `src/library.py file <id> --course <name> --slug <name>` | File a book under a course |
| Library | `src/library.py list` | List books by topic and course |
| Optional | `src/make_corrected.py <id>` | Create a corrected transcript |
| Optional | `src/publish.py <id>` | Prepare a local `pages` branch |

Every command supports `--help`.

The first time you use a course, also pass `--course-title "<TITLE>"`. You can add
`--topic`, `--site`, `--order`, and `--speaker`.

```powershell
uv run python src/library.py file BV1g83w6DETm `
  --course lcpu-ai-infra-seminars --slug 1.1-cuda-programming-model `
  --order 1.1 --speaker "<NAME>" --course-title "<TITLE>" --topic "AI Infra"
```

Folder names use lowercase letters, digits, `.`, `_`, and `-`. Titles can be in any
language.

## Output layout

A new book starts in `output/<video_id>/`. Filing moves it into its course and creates a local bookshelf.

```text
output/
├── index.html                  Bookshelf
└── <course>/
    ├── course.json             Course title, topic, and site
    └── <lecture>/
        ├── book.html           The book
        ├── book.md             Editable source
        ├── lecture.json        Order, speaker, and duration
        ├── images/             Figures
        ├── _assets/            Offline reader, Mermaid, and KaTeX
        └── transcript.json     Source transcript
```

Keep `book.html`, `_assets/`, and `images/` together when you move a book.
To browse filed books at <http://127.0.0.1:8080>, run the following command.
Press Ctrl+C to stop the server.

```sh
uv run python -m http.server 8080 --bind 127.0.0.1 --directory output
```

## Configuration

**Whisper model.** The default is `large-v3`, downloaded on first use. If the
download stalls, pass a local copy with `--model <dir>`. Audio is treated as
Chinese unless you set `--language`.

**Correction dictionaries.** `make_corrected.py` applies none by default. Dictionaries
are specific to a subject, so choose one with `--dict <name>`. See
[data/corrections](../data/corrections/README.md).

**Book format.** Write formulas as `$x_i$` and `$$...$$`, and diagrams in fenced
`mermaid` blocks. Each diagram can be copied as raw source or as Markdown.

## Development

```powershell
uv sync --locked
uv run python -m pytest tests -q
uv run python tools/verify_local.py
```

`verify_local.py` runs the real commands on synthetic input without contacting any
online service. A plain `uv sync` removes the GPU libraries, so add `--extra gpu`
if you use them.

```text
src/        Command-line tools
assets/     Reader styles, scripts, and bundled Mermaid and KaTeX
prompts/    Writing rules
data/       Correction dictionaries
tests/      Automated tests
tools/      Local verification and helpers
.agents/    Skills for AI assistants
```

Keep each file in `prompts/` synchronized with its copy under
`.agents/skills/videobook/references/`. A test enforces this. See
[AGENTS.md](../AGENTS.md) and the
[verification skill](../.agents/skills/videobook-verify/SKILL.md).

## Limitations

- Offline tests cannot prove that live platforms work. The full pipeline has been
  run on one Bilibili lecture so far.
- Multi-part Bilibili videos and YouTube capture have not been run end to end.
  YouTube frames have no quality lock, so check the reported source size.
- The course parser expects `lectN.md` and `slidesN.html` links. Other sites need an
  adapter, or a PDF deck through `--slides-pdf`.
- `verify_book.py` warnings are heuristics with uncalibrated thresholds. Read the
  flagged passage before changing it.
- Bilibili's subtitle endpoint can return empty lists and other videos' subtitles.
  The tools verify each track, but sign in before deciding a video has none.

## Privacy and copyright

Generated books, cookies, browser profiles, environment files, and working media
are ignored by Git. Nothing is published automatically. Keep local servers bound to
`127.0.0.1`, and check the access controls of any host before publishing.

Videos, subtitles, notes, and slides belong to their owners. This project's license
does not grant any rights to them, so follow each source's terms before sharing a
book.
