<!-- Adapted from Luke-Evan/videobook for this edition. -->
<p align="center">
  <img src="docs/images/videobook.svg" width="100%" alt="VideoBook — 把视频讲座变成图文书" />
</p>

<p align="center">
  <a href="https://github.com/xuxiangs/videobook/actions/workflows/checks.yml"><img src="https://github.com/xuxiangs/videobook/actions/workflows/checks.yml/badge.svg?branch=main" alt="Checks on main" /></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.12%2B-326ba8?logo=python&amp;logoColor=white&amp;labelColor=202d47" alt="Python 3.12 or newer" /></a>
  <a href="https://docs.astral.sh/uv/"><img src="https://img.shields.io/badge/uv-locked-6b54c2?logo=uv&amp;logoColor=white&amp;labelColor=202d47" alt="Dependencies locked with uv" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-177b71?labelColor=202d47" alt="Apache License 2.0" /></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
  <br />
  <a href="#快速开始">快速开始</a> · <a href="#用自己的材料做一本书">用自己的材料做一本书</a> · <a href="docs/guide.md#command-reference">命令速查</a> · <a href="#参与开发">参与开发</a>
</p>

**VideoBook** 能把 B 站和 YouTube 的长视频整理成带插图的书。推导没看懂，可以停下来逐行读。想看老师怎么画出这张图，点一下插图就能跳回视频对应的时刻。

每本书都有一份可编辑的 **Markdown 源稿**和一个能离线打开的 **HTML 阅读器**。阅读器支持章节导航、明暗主题、数学公式和可复制的 Mermaid 图表。长对话、文章和笔记也能用同一套工具排版。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/reader-dark.png" />
  <img src="docs/images/reader-light.png" width="100%" alt="二分查找示例，包含章节目录、公式、可复制的 Mermaid 图表和本节要点" />
</picture>

<p align="center">
  <a href="examples/binary-search.md">示例源稿</a> · <a href="docs/images/reader-light.png">浅色预览</a> · <a href="docs/images/reader-dark.png">深色预览</a>
</p>

## 快速开始

先装好 Git 和 [uv](https://docs.astral.sh/uv/)。项目使用 Python 3.12 或更高版本。试读示例无需登录视频平台，也无需 AI 助手。

```sh
git clone https://github.com/xuxiangs/videobook.git
cd videobook
uv sync --locked
```

把[二分查找示例](examples/binary-search.md)复制到工作目录。渲染时会把目录和来源说明写回 Markdown，所以建议保留原稿。

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Path output/quickstart -Force
Copy-Item examples/binary-search.md output/quickstart/book.md
uv run python src/post_process.py output/quickstart/book.md
```

**macOS 和 Linux**

```sh
mkdir -p output/quickstart
cp examples/binary-search.md output/quickstart/book.md
uv run python src/post_process.py output/quickstart/book.md
```

用浏览器打开 **`output/quickstart/book.html`**。点图表工具栏的 **复制 Markdown**，粘贴到笔记里，就能继续编辑图表。移动电子书时，记得把同目录的 `_assets/` 和已有的 `images/` 一起带走。

## 用自己的材料做一本书

在 Codex 或 Claude Code 等 AI 编程助手里打开项目目录，然后按材料类型给出指令。默认成书语言是中文，需要其他语言可以在指令里说明。

**视频讲座** · [视频工作流](.agents/skills/videobook/SKILL.md)

> 用 videobook 把这节课做成一本图文书。保留老师讲过的例子，把推导一步步写清楚，关键步骤链接到视频对应的时间点。视频链接是 <code>&lt;URL&gt;</code>。

**长对话、文章或笔记** · [长文工作流](.agents/skills/longread/SKILL.md)

> 用 longread 把这份笔记整理成一篇可以离线阅读的文章。用一个完整例子讲清楚核心思路，公式单独排版。

AI 助手负责写作，工具本身不直接调用大模型 API。已经有 Markdown 时，也可以在副本上直接运行 `uv run python src/post_process.py path/to/book.md`。

| 步骤 | 具体做什么 |
| --- | --- |
| 收集材料 | 提取带时间戳的字幕，缺少字幕时可用本地 Whisper 转写。课程网站有讲义和幻灯片时，可以一并整理。 |
| 组织章节 | 把长视频拆成多个写作任务，助手按[写作规范](prompts/book_style.md)和[视频讲解要求](prompts/stitcher_system.md)逐段成稿。 |
| 选图配图 | 匹配课程幻灯片，用 Chrome 补拍缺少的画面。读者可以从插图跳回原视频。 |
| 阅读和检查 | 在本地渲染公式和图表，检查缺图和字幕空档，按课程整理到本地书架。 |

截取视频画面需要 Google Chrome。登录和可选的 NVIDIA 加速见[安装指南](docs/guide.md#setup)。回看原视频需要联网。B 站多分 P 视频和 YouTube 截帧还没有完整的线上端到端验证，详情见[已知限制](docs/guide.md#limitations)。

## 参与开发

欢迎提交 Issue 或 Pull Request。反馈问题时，请附上可复现的最小示例和运行命令。修改代码后，可以在本地运行和[自动测试](.github/workflows/checks.yml)相同的检查。

```sh
uv run --frozen python -m pytest tests -q
uv run --frozen python tools/verify_local.py
```

目录结构见[开发指南](docs/guide.md#development)，修改阅读器时请参考[验证说明](.agents/skills/videobook-verify/SKILL.md)。

## 隐私和许可

生成的书默认保存在本地。请勿把登录信息、浏览器配置或私人逐字稿放进提交记录和 Issue。分享电子书前，请先核对原视频、幻灯片和字幕的使用条款。

本项目基于 [Luke-Evan/videobook](https://github.com/Luke-Evan/videobook/tree/1a56e776ef376e2279dabf59ec2634a5f4b2579c) 开发，沿用 [Apache License 2.0](LICENSE)。上游版本、修改记录和第三方署名见 [NOTICE](NOTICE)。内置的 [Mermaid](assets/vendor/mermaid/LICENSE) 和 [KaTeX](assets/vendor/katex/LICENSE) 脚本使用 MIT 许可，[KaTeX 字体](assets/vendor/katex/fonts/OFL.txt)使用 SIL Open Font License 1.1。~n