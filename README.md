<!-- Adapted from Luke-Evan/videobook for this edition. -->
<p align="center">
  <img src="docs/images/videobook.svg" width="100%" alt="VideoBook — Turn lectures into illustrated books" />
</p>

<p align="center">
  <a href="https://github.com/xuxiangs/videobook/actions/workflows/checks.yml"><img src="https://github.com/xuxiangs/videobook/actions/workflows/checks.yml/badge.svg?branch=main" alt="Checks on main" /></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.12%2B-326ba8?logo=python&amp;logoColor=white&amp;labelColor=202d47" alt="Python 3.12 or newer" /></a>
  <a href="https://docs.astral.sh/uv/"><img src="https://img.shields.io/badge/uv-locked-6b54c2?logo=uv&amp;logoColor=white&amp;labelColor=202d47" alt="Dependencies locked with uv" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-177b71?labelColor=202d47" alt="Apache License 2.0" /></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
  <br />
  <a href="#quick-start">Quick start</a> · <a href="#make-a-book">Make a book</a> · <a href="docs/guide.md#command-reference">CLI reference</a> · <a href="#contributing">Contributing</a>
</p>

**VideoBook** turns YouTube and Bilibili lectures into illustrated books. Read a proof at your own pace, jump back to the moment the lecturer drew a diagram, or copy the diagram into your notes.

You get editable **Markdown** and a local **HTML reader** with a chapter sidebar, light and dark themes, and typeset math. Articles, conversations, and personal notes use the same reader.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/reader-dark.png" />
  <img src="docs/images/reader-light.png" width="100%" alt="Binary search example with a chapter sidebar, typeset math, a Mermaid diagram, and a takeaway box" />
</picture>

<p align="center">
  <a href="examples/binary-search.md">Example source</a> · <a href="docs/images/reader-light.png">Light preview</a> · <a href="docs/images/reader-dark.png">Dark preview</a>
</p>

## Quick start

Install [uv](https://docs.astral.sh/uv/) and Git. VideoBook uses Python 3.12 or newer. You can try the reader without a video, a platform account, or an AI assistant.

```sh
git clone https://github.com/xuxiangs/videobook.git
cd videobook
uv sync --locked
```

Copy the [binary search example](examples/binary-search.md) into a working directory. The renderer updates the Markdown as it builds the table of contents and adds attribution.

**macOS and Linux**

```sh
mkdir -p output/quickstart
cp examples/binary-search.md output/quickstart/book.md
uv run python src/post_process.py output/quickstart/book.md
```

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Path output/quickstart -Force
Copy-Item examples/binary-search.md output/quickstart/book.md
uv run python src/post_process.py output/quickstart/book.md
```

Open **`output/quickstart/book.html`** in your browser. Try **复制 Markdown** in the diagram toolbar, then paste the editable Mermaid block into a note. Keep `_assets/` and any `images/` next to the HTML file when moving a book.

## Make a book

Open the repository in an AI coding assistant such as Codex or Claude Code. Choose a workflow and paste a request. Books default to Chinese, and you can specify a different language in your request.

**From a video** · [VideoBook skill](.agents/skills/videobook/SKILL.md)

> Use the videobook skill to turn this lecture into an illustrated book in English. Keep the worked examples and link the key steps back to the video. <code>&lt;URL&gt;</code>

**From text** · [Longread skill](.agents/skills/longread/SKILL.md)

> Use the longread skill to turn these notes into a reading page. Walk through the main example and typeset the equations.

Your assistant writes the chapters. The toolkit makes no direct calls to an LLM API. If you already have Markdown, run `uv run python src/post_process.py path/to/book.md` on a working copy.

| Stage | What VideoBook does |
| --- | --- |
| Gather sources | Fetches timestamped subtitles, supports local Whisper transcription, and collects available course notes and slides. |
| Build chapters | Splits long transcripts into writing tasks. The assistant follows the [writing guide](prompts/book_style.md) and [video instructions](prompts/stitcher_system.md). |
| Illustrate | Matches slides and captures missing frames in Chrome. Video figures link back to the source. |
| Read and review | Renders diagrams and math offline, flags missing images and transcript gaps, and files books on a local course shelf. |

**For video capture**, install Google Chrome. See the [setup guide](docs/guide.md#setup) for sign-in and optional NVIDIA support. Video playback and source links need internet access. Multi-part Bilibili videos and YouTube capture still need live end-to-end validation. See [known limitations](docs/guide.md#limitations).

## Contributing

Bug reports and pull requests are welcome. Include a minimal example and the command you ran. For code changes, run the same offline checks as the [test workflow](.github/workflows/checks.yml).

```sh
uv run --frozen python -m pytest tests -q
uv run --frozen python tools/verify_local.py
```

See the [developer guide](docs/guide.md#development) for the project layout and [verification instructions](.agents/skills/videobook-verify/SKILL.md) for reader changes.

## Privacy and licensing

Books stay local by default. Keep login data, browser profiles, and personal transcripts out of commits and issue reports. Check the terms of each video, slide deck, and transcript before sharing a book.

This edition builds on [Luke-Evan/videobook](https://github.com/Luke-Evan/videobook/tree/1a56e776ef376e2279dabf59ec2634a5f4b2579c) under the [Apache License 2.0](LICENSE). [NOTICE](NOTICE) records the upstream snapshot, changes, and third-party credits. The bundled [Mermaid](assets/vendor/mermaid/LICENSE) and [KaTeX](assets/vendor/katex/LICENSE) scripts use the MIT license. [KaTeX fonts](assets/vendor/katex/fonts/OFL.txt) use the SIL Open Font License 1.1.~n