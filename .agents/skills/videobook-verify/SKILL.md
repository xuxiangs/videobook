---
name: videobook-verify
description: Set up and verify VideoBook's Python environment, offline rendering pipeline, and local publication mechanics after repository changes. Use for project setup or code verification; live video processing uses the separate videobook skill.
---

# Verify VideoBook

Work from the project root containing `pyproject.toml` and `src/`.
On Windows use PowerShell 7 and explicit UTF-8 reads. Keep verification artifacts
out of the repository's `output/` book collection.

## Environment and checks

```powershell
uv sync --locked
uv run --frozen python -m pytest tests -q
uv run --frozen python tools/verify_local.py
```

The first command installs the locked Python dependencies, including the
development test runner. No global Python packages are changed. Add `--extra gpu`
to keep the CUDA libraries, because a plain `uv sync` removes them.

The original tests cover rendered video/image cards, Bilibili part links,
contents anchors/numbering, and transcript-correction validation.
`tests/test_pipeline.py` covers transcript parsing and coverage, ASR chunking,
capture URLs and frame QA, correction dictionaries, slide audits, chunk planning,
book verification, course filing, and prompt-copy synchronization. `tests/test_render.py` also
checks every theme's text colors against the 4.5:1 contrast minimum. The local
smoke script runs actual CLIs on synthetic input in a temporary directory. It
checks Markdown-to-HTML rendering, Unicode text, image links, fallback cards,
TOC validation, repeated rendering, loopback HTTP serving, and publication to
an isolated Git repository. It never pushes or changes this project's branches.

When Python source changes, also run:

```powershell
uv run --frozen python -m compileall -q src tools
node --check assets/reader.js
```

For prompt changes, inspect the canonical files in `prompts/` and their copies
in `../videobook/references/` together. The instructions
must remain English while source-language data and Chinese output defaults are
preserved. The skill validator checks frontmatter only; it does not establish
runtime correctness.

Reader changes additionally require browser verification: actual SVG and KaTeX
output, both clipboard formats, ordinary code remaining literal, safe quotes in
titles/captions, desktop/mobile TOC navigation, theme persistence, and local-file
loading with the network disabled. Check lightbox and catalog text contrast
against their actual backgrounds at a minimum of 4.5:1. Keep browser artifacts
in ignored working directories. `tests/test_reader.py` covers source retention,
math protection, escaping, navigation targets, and pinned resource integrity.

## Live integrations

Offline checks do not prove access to YouTube/Bilibili, authenticated capture,
official course sites, or ASR inference. For a requested real-video run, use
the `videobook` skill and record the actual URL, acquisition result, coverage,
and image inspection. ASR imports do not prove that weights downloaded or
inference succeeded. Do not initialize login, download model weights, or publish
books merely to repeat an offline verification.

For a local preview of an existing book:

```powershell
uv run python -m http.server 8080 --bind 127.0.0.1 --directory output/<video_id>
```

Use `http://localhost:8080/book.html`; stop with Ctrl+C. Website publication is a
separate user-requested operation. Follow existing authorization when cleaning
up working media and retain book-referenced images.
