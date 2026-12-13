---
name: videobook
description: Turn a YouTube or Bilibili lecture into a detailed illustrated Markdown and HTML e-book using this repository's transcript, ASR, course-material, frame-capture, correction, and rendering tools. Use for video-to-book requests, illustrated guides, corrected transcripts, or requested publishing of an existing VideoBook output. Not for standalone video downloading, editing, or unrelated web scraping.
metadata:
  short-description: Video to illustrated Markdown and HTML books
---

<!-- Modified: English adaptation, 2026-10-30. -->
# VideoBook

Produce `output/<video_id>/book.md` and `book.html`, with screenshot cards,
official slide renders when available, image zoom, and Mermaid diagrams.
Keep diagrams as fenced `mermaid` source and mathematical notation as TeX in
Markdown. The HTML reader supports diagram/source copying, KaTeX formulas,
a responsive chapter sidebar, and light/dark mode. Keep `_assets/` beside the
HTML for offline rendering; video playback still requires platform access.
Optionally produce `transcript.corrected.txt`. Publishing is a separate,
user-requested workflow; local generation does not authorize public hosting.

This skill is an orchestration layer. Its instructions are self-contained in
this directory; executable tools live in the project at `src/*.py`. Use each
script's `--help` as the command reference instead of rewriting its logic.
Do not copy evolving correction-map data into the skill. The canonical writing
prompts are `prompts/stitcher_system.md` and `prompts/book_style.md`; synchronized
fallback copies are in `references/stitcher-prompt.md` and `references/book-style.md`.
For long material that is not a video, use the `longread` skill.

## Prerequisites

1. Work in the project root, identified by `src/dump_transcript.py`
   and `prompts/`. Do not automatically clone the public upstream or switch
   repositories. If separately installed, locate the user's intended checkout.
2. Use Python 3.12 or later and install with `uv sync --locked`, or
   `python -m pip install -r requirements.txt`. For GPU transcription add
   `--extra gpu` to the `uv sync` command. Run commands through the project
   interpreter: `uv run python` or `.venv\Scripts\python.exe`. References use
   `python` as shorthand for that interpreter.
3. When authenticated capture is needed, initialize the dedicated Chrome
   profile with `python src/capture_frames.py --setup-profile`. The user signs
   in to the required platform and closes the window; cookies persist locally
   in `.capture-profile/`. Account entitlements affect image quality.
4. Ensure both terminal and browser access to the source platform. Configure a
   proxy if required by the actual network, not merely by the video's language.
5. Use the active tool environment's permission model for browser operations.
   Do not assume a sandbox override is needed or available.

## Workflow

| Step | Action | Command or instruction | Reference |
|---|---|---|---|
| 1 | Extract platform subtitles | `python src/dump_transcript.py "<URL>"` | `references/transcript.md` |
| 1b | Use local ASR if subtitles do not exist | `python src/asr_transcript.py <video_id>` | `references/transcript.md` |
| 1.5 | Check for official course notes and slides | `python src/course_assets.py <video_id> --course-url "<COURSE_URL>"` | `references/course-assets.md` |
| 1.7 | Split a video over about 30 minutes into writing chunks | `python src/plan_chunks.py <video_id>` | `references/writing.md` |
| 2 | Write `book.md` from the transcript and sources | Follow the canonical editorial prompt | `references/writing.md` |
| 2b | Build the contents from headings | `python src/build_toc.py output/<id>/book.md` | `references/writing.md` |
| 2c | Optionally create a corrected transcript | `python src/make_corrected.py <video_id>` | `references/correction.md` |
| 3 | Capture and materialize missing frames | `python src/capture_frames.py <video_id> "<URL>"` | `references/capture.md` |
| 4 | Render and preview locally | `python src/post_process.py "<URL>" output/<id>/book.md` | Below |
| 4b | Check the finished book and review every image | `python src/verify_book.py <video_id> --contact-sheet` | `references/capture.md` |
| 4c | File the book under its course | `python src/library.py file <video_id> --course <slug> --slug <lecture-slug>` | Below |
| 5 | Deliver files and actual verification status | See delivery requirements | Below |
| 6 | Optionally prepare/push a publishing branch | Only when requested | `references/publish.md` |

Find and read course materials before drafting. After drafting, rerun the course
step with `--no-render` to materialize `SLIDE:` markers, then pass `--audit`
before capture/rendering. If the site's layout is unsupported, report that
limitation rather than claiming there are no materials.

For preview, run
`python -m http.server 8080 --bind 127.0.0.1 --directory output/<id>` and open
`http://localhost:8080/book.html`. The renderer handles contents normalization
and the standard attribution footer. For failures, consult only the relevant
section of `references/troubleshooting.md`.

## Filing by course

A new book works in `output/<video_id>/`, and references use that path. Once a
video belongs to a course, file it:

```bash
python src/library.py file <video_id> --course mit-6.824 --slug 01-introduction \
  --order 1 --speaker "<NAME>" --course-title "<COURSE TITLE>" --topic "<TOPIC>" --site "<URL>"
```

This moves the folder to `output/<course>/<lecture-slug>/`, writes `lecture.json`,
and rebuilds the bookshelf `output/index.html`. `--course-title` is needed only the
first time a course is used. Use lowercase ASCII for both folder names, and keep
a series on one course even when its videos arrive separately. All commands keep
taking the video id and find the book wherever it is; only paths passed to
`post_process.py` and `build_toc.py` change. Run `python src/library.py list` to see
existing courses and reuse their names.

## Required invariants

1. Do not write from a transcript whose coverage guard fails (exit code 3:
   final segment ending before 50% of the duration, or unknown duration). Fix
   acquisition or use ASR. Review any reported gaps; the guard alone does not
   prove continuity.
2. Prefer logged-in player capture. Do not download media during browser
   capture; ffmpeg/source download is the last resort when browser methods fail.
3. Keep cookie exports temporary and outside tracked files. Never commit login
   state or share it in issues or pull requests.
4. Keep `output/` independent of Git publishing. Code belongs in `main`; optional
   published artifacts belong in an orphan `pages` branch.
5. Corrected transcripts retain source wording, order, and segment boundaries.
   Only transcription correction and limited filler cleanup are permitted.
   AI proposals may not delete segments or introduce multiline replacements.
6. A book is a full teaching reconstruction, not a terse summary. Preserve
   analogies, examples, derivations, and reasoning. Label editorial additions.
   `verify_book.py` must report no errors before delivery; review its warnings.
7. Preserve source links, author attribution, and each source's actual license.
8. Every official slide must appear exactly once; `--audit` must pass.
9. Follow existing user authorization for cleanup. Without such authorization,
   ask before deleting large media or probe frames; retain referenced images.
10. Keep normal-text contrast at least 4.5:1 when editing HTML.
11. Preserve `book.tagged.md` for recapture. Existing screenshots are skipped;
    changing login alone does not replace them. Back up targeted images first
    when a quality upgrade requires recapture.

Instructions are in English; books default to Chinese unless the user requests
otherwise. Correction dictionaries and original source text retain their actual
language. Do not translate linguistic data merely to match the prompt language.

## Delivery

Provide the book's Markdown path, course folder, preview address, and Ctrl+C shutdown
instruction. Report `verify_book.py` results, including any warning you accepted
and why. Explain any platform/network requirements and the actual image
quality achieved. Distinguish official rendered slides from video frames.
Once materialized, referenced images live in `images/`; `course/` is working
data. Identify large optional working files (`audio.m4a`, `video_source.mp4`,
`course/_probe_frames/`) for any requested cleanup. Report incomplete live
checks candidly and do not describe a local branch as a deployed website.

## Maintenance

- Keep this skill and its references synchronized with CLI changes and workflow
  invariants. The repository prompts are canonical; update the fallback copies
  when they change.
- Keep project guidance under `.agents/skills/`. Preserve the upstream
  attribution in `NOTICE` and the terms in `LICENSE`.
- This skill can be copied or linked into a personal skill directory if the user
  requests installation. It does not contain runtime code, cookies, or books.
- Use `sys.executable -m yt_dlp` for external yt-dlp calls.
- Most stages support reruns, but screenshot caching, ASR resumption, and
  corrected-transcript overwrite protection behave differently. Preserve
  intermediate evidence when fixing a failure.
