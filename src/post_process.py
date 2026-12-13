# Modified for this project on 2026-10-30: source attribution, copyable Mermaid, figure and source links.
"""
post_process.py
将 AI 生成的 book.md 转换为精美的 book.html，
并将 SCREENSHOT 占位符替换为嵌入式视频播放器卡片。
"""
import argparse
from html import escape, unescape
import os
import re
import sys
import urllib.parse as urlparse
import markdown
from common import (SOURCE_TIME_LINE, detect_platform, extract_bilibili_bvid, extract_youtube_id,
                    to_seconds)
from course_assets import load_file_slide_map
from mermaid_blocks import MermaidExtension
from reader_assets import copy_reader_assets

# ─────────────────────────────────────────────
# 嵌入式视频卡片生成
# ─────────────────────────────────────────────

def timestamp_url(video_url: str, seconds: int = None) -> str:
    """回链保留原 URL 的全部查询参数（如 B 站分 P 的 p=），仅覆盖时间戳 t"""
    parsed = urlparse.urlsplit(video_url)
    query = urlparse.parse_qs(parsed.query)
    if seconds is not None:
        query["t"] = [str(seconds)]
    return urlparse.urlunsplit(parsed._replace(query=urlparse.urlencode(query, doseq=True)))


def make_video_card(platform: str, video_id: str, video_url: str, timestamp: str, description: str,
                    image_rel: str = None, is_slide: bool = False) -> str:
    """根据平台生成图注卡片；官方幻灯片与视频截图用文字区分（SKILL 交付要求）"""
    description = escape(description, quote=True)
    image_rel = escape(image_rel, quote=True) if image_rel else None
    seconds = to_seconds(timestamp) if timestamp else None
    open_url = timestamp_url(video_url, seconds)
    page = urlparse.parse_qs(urlparse.urlsplit(video_url).query).get("p", ["1"])[0]  # B 站分 P 页码

    # 若已提供页内截图，则渲染静态截图卡片（真·截图模式）
    if image_rel:
        kind = "官方幻灯片" if is_slide or timestamp is None else "视频截图"
        # 官方课件图可能没有视频时间锚点，此时只有图片 + 点击放大
        source = (f'<a class="figure-source" href="{escape(open_url, quote=True)}" target="_blank" '
                  f'rel="noopener">回到原视频 ({timestamp})</a>' if timestamp else "")
        return f'''<figure class="video-card screenshot-card">
  <img src="{image_rel}" alt="{description}" loading="lazy">
  <figcaption class="video-caption"><span class="figure-kind">{kind}</span>{description}{source}</figcaption>
</figure>'''

    if platform == "youtube":
        # 使用 nocookie 域名 + 清洁参数，尽可能隐藏悬浮 UI
        embed_url = f"https://www.youtube-nocookie.com/embed/{video_id}?start={seconds}&rel=0&modestbranding=1&iv_load_policy=3&showinfo=0&controls=1&playsinline=1&cc_load_policy=0"
        open_url = f"https://www.youtube.com/watch?v={video_id}&t={seconds}s"
        return f'''<figure class="video-card youtube-card">
  <div class="video-wrapper">
    <iframe src="{escape(embed_url, quote=True)}" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen loading="lazy"></iframe>
  </div>
  <figcaption class="video-caption"><span class="figure-kind">视频片段</span>{description}<a class="figure-source" href="{escape(open_url, quote=True)}" target="_blank" rel="noopener">在 YouTube 中打开 ({timestamp})</a></figcaption>
</figure>'''

    elif platform == "bilibili":
        embed_url = (f"https://player.bilibili.com/player.html?bvid={video_id}"
                     f"&page={page}&t={seconds}&autoplay=0&high_quality=1")
        return f'''<figure class="video-card">
  <div class="video-wrapper">
    <iframe src="{escape(embed_url, quote=True)}" frameborder="0" allowfullscreen scrolling="no" loading="lazy"></iframe>
  </div>
  <figcaption class="video-caption"><span class="figure-kind">视频片段</span>{description}<a class="figure-source" href="{escape(open_url, quote=True)}" target="_blank" rel="noopener">在 B 站中打开 ({timestamp})</a></figcaption>
</figure>'''

    # 未知平台，返回纯文本提示
    safe_url = escape(video_url, quote=True)
    return f'<div class="video-card fallback"><p>⚠️ 视频参考：{description}（{timestamp}）—— <a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a></p></div>'


# ─────────────────────────────────────────────
# Markdown → HTML 转换
# ─────────────────────────────────────────────

def replace_screenshots_with_embeds(md_content: str, video_url: str, images_dir: str = None,
                                    slide_images=()) -> str:
    """将 Markdown 中的 ![desc](SCREENSHOT:HH:MM:SS) 替换为 HTML 视频卡片

    slide_images: 实际内容是官方幻灯片的图片文件名（带时间戳的幻灯片也叫 shot_*.png）。
    """
    platform = detect_platform(video_url)
    video_id = None
    if platform == "youtube":
        video_id = extract_youtube_id(video_url)
    elif platform == "bilibili":
        video_id = extract_bilibili_bvid(video_url)

    # 匹配 ![任意描述](SCREENSHOT:HH:MM:SS) 或 ![任意描述](SCREENSHOT:HH:MM:SS.xxx)
    # 匹配两种形态：
    #   1) 占位符 ![描述](SCREENSHOT:HH:MM:SS[.xxx])
    #   2) 已物化图片链接 ![描述](images/shot_HH_MM_SS.png) 或 ![描述](shot_HH_MM_SS.png)
    pattern = (
        r'!\[([^\]]*)\]\('
        r'(?:SCREENSHOT:(\d{2}:\d{2}:\d{2}(?:\.\d+)?)'
        r'|(?:images/)?shot_(\d{2})_(\d{2})_(\d{2})\.png'
        r'|(?:images/)?slide_(\d{3})\.png'
        r')\)'
    )

    def replacer(match):
        desc = match.group(1)
        if match.group(2):
            ts = match.group(2).split('.')[0]
        elif match.group(6):
            ts = None  # 官方课件图，无时间锚点
        else:
            ts = ":".join(match.group(i) for i in (3, 4, 5))
        image_rel = None
        if images_dir:
            fname = ("slide_" + match.group(6) + ".png" if ts is None
                     else "shot_" + ts.split('.')[0].replace(":", "_") + ".png")
            if os.path.exists(os.path.join(images_dir, fname)):
                image_rel = "images/" + fname
        if ts is None and image_rel is None:
            return match.group(0)  # 幻灯片图缺失时保留原 Markdown，不生成空锚点卡片
        is_slide = bool(image_rel) and os.path.basename(image_rel) in slide_images
        return make_video_card(platform, video_id, video_url, ts, desc,
                               image_rel=image_rel, is_slide=is_slide)

    return re.sub(pattern, replacer, md_content)


def link_source_times(md_content: str, video_url: str) -> str:
    """把独占一行的 *(参考时间: 12:34)* 变成跳回原视频对应时间的链接。"""
    if not video_url:
        return md_content

    def replace(line):
        match = SOURCE_TIME_LINE.match(line)
        if not match:
            return line
        stamp = match.group(1)
        url = escape(timestamp_url(video_url, to_seconds(stamp)), quote=True)
        return f'\n<p class="source-time"><a href="{url}" target="_blank" rel="noopener">原视频 {stamp}</a></p>\n'
    return "\n".join(replace(line) for line in md_content.split("\n"))


CALLOUTS = {"编者注": "note", "Editor's note": "note", "本节要点": "key", "Key takeaways": "key"}
_CALLOUT_NAMES = "|".join(re.escape(name) for name in CALLOUTS)
_ADJACENT_QUOTES = re.compile(r"^(>[^\n]*\n)\n(?=>)", re.M)
_CALLOUT_QUOTE = re.compile(rf"<blockquote>(\s*<p><strong>({_CALLOUT_NAMES}))")
_INLINE_TOC = re.compile(r'(<h2 id="[^"]*">目录</h2>\s*<ol>.*?</ol>)', re.S)
_PLAIN_FIGURE = re.compile(r'<p><img alt="([^"]*)" src="([^"]*)"\s*/?></p>')
# 连续三张以上的图（如幻灯片附录）排成网格，避免整屏整屏地堆大图
_FIGURE_RUN = re.compile(r'(?:<figure class="video-card screenshot-card">(?:(?!</figure>).)*</figure>\s*){3,}', re.S)


def separate_quotes(md_content: str) -> str:
    """Python-Markdown 会合并空行隔开的引用块；用注释隔开，编者注和本节要点才能各成一块。"""
    return _ADJACENT_QUOTES.sub(r"\1\n<!-- -->\n\n", md_content)


def polish_html(body_html: str) -> str:
    """给 Markdown 输出补上阅读器需要的结构：提示框、插图、可滚动表格、可隐藏的正文目录。"""
    body_html = _PLAIN_FIGURE.sub(
        r'<figure class="video-card screenshot-card"><img src="\2" alt="\1" loading="lazy">'
        r'<figcaption class="video-caption"><span class="figure-kind">插图</span>\1</figcaption></figure>',
        body_html)
    body_html = _FIGURE_RUN.sub(lambda m: f'<div class="figure-grid">{m.group(0)}</div>', body_html)
    body_html = _CALLOUT_QUOTE.sub(
        lambda m: f'<blockquote class="callout callout-{CALLOUTS[m.group(2)]}">{m.group(1)}', body_html)
    body_html = body_html.replace("<table>", '<div class="table-scroll"><table>').replace("</table>", "</table></div>")
    return _INLINE_TOC.sub(r'<section class="inline-toc">\1</section>', body_html, count=1)


def md_to_html(md_content: str, title: str) -> str:
    """将 Markdown 内容转为完整的 HTML 页面"""
    # 先将 markdown 转为 HTML 片段
    renderer = markdown.Markdown(
        extensions=['tables', 'fenced_code', 'codehilite', 'toc',
                    'pymdownx.arithmatex', MermaidExtension()],
        extension_configs={
            'codehilite': {'css_class': 'highlight', 'guess_lang': False},
            'pymdownx.arithmatex': {'generic': True},
        }
    )
    body_html = polish_html(renderer.convert(separate_quotes(md_content)))
    entries = []

    def add_headings(tokens):
        for item in tokens:
            name = unescape(re.sub(r"<[^>]*>", "", item['name']))
            if item['level'] in (2, 3) and name.strip() != '目录':
                anchor = escape(item['id'], quote=True)
                entries.append(f'<li class="toc-level-{item["level"]}"><a href="#{anchor}">{escape(name)}</a></li>')
            add_headings(item.get('children', []))

    add_headings(renderer.toc_tokens)
    toc = '<ol>' + ''.join(entries) + '</ol>' if entries else '<p>本书暂无章节标题</p>'
    values = {"title": escape(title), "content": body_html, "sidebar": toc}
    return re.sub(r"\{(title|content|sidebar)\}", lambda match: values[match.group(1)], HTML_TEMPLATE)


# ─────────────────────────────────────────────
# 主流程
# ─────────────────────────────────────────────

FOOTER = ("*本电子书由 [VideoBook](https://github.com/xuxiangs/videobook) 生成。"
          "视频、字幕、讲义与幻灯片的版权及许可归各自权利人，"
          "请以书中注明的来源与许可为准。*")
# 非视频内容（长对话、文章、笔记）不涉及视频和字幕的来源说明
GENERIC_FOOTER = ("*本文由 [VideoBook](https://github.com/xuxiangs/videobook) 排版。"
                  "原始内容的版权及许可归各自权利人。*")
FOOTER_LINE = re.compile(r"^\*本(?:电子书|文)由")


def ensure_footer(md_content: str, footer: str = FOOTER) -> tuple:
    """保证文末有固定的流水线 + 许可页脚（铁律 7），返回 (文本, 是否改动)。

    stitcher 指令要求模型不要自己写页脚（“由流水线自己加”），所以这里把它补上：
    已经有时不动（幂等），缺失时追加。
    """
    if any(FOOTER_LINE.match(l) for l in md_content.split("\n")):
        return md_content, False
    return md_content.rstrip("\n") + "\n\n---\n\n" + footer + "\n", True


def find_meta_sections(md_content: str) -> list:
    """找出「后记 / 本书是如何生成的」这类元信息章节标题（只告警，不自动删）。"""
    pat = re.compile(r"^#{2,6}\s*(后记[^\n]*|(?:关于|有关)?本书(?:是)?如何生成[^\n]*|"
                     r"生成说明[^\n]*|整理说明[^\n]*|致谢[^\n]*)\s*$", re.MULTILINE)
    return [m.group(1).strip() for m in pat.finditer(md_content)]


def process_markdown(video_url: str, md_file: str):
    if not os.path.exists(md_file):
        sys.exit(f"[ERR] 找不到文件: {md_file}")

    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # 0) 目录由标题机械生成，避免模型手写编号与 Markdown 有序列表重复。
    #    只把显式占位符或外观修正写回源文件；章节增删导致的结构变化仅用于本次渲染。
    from build_toc import normalize_for_render
    normalized, toc_mode = normalize_for_render(content)
    if toc_mode != "noop":
        content = normalized
    if toc_mode == "cosmetic":
        with open(md_file, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
        print(">> 目录已规范化（去掉重复编号 / 重算锚点），已写回 book.md")
    elif toc_mode == "structural":
        print(">> 目录已按当前章节生成用于 HTML；源 book.md 未改动。需要保存目录时运行 src/build_toc.py")

    # 0.05) 文末许可页脚：stitcher 指令要求模型不写，由流水线兜底补上（铁律 7）
    content, footer_added = ensure_footer(content, FOOTER if video_url else GENERIC_FOOTER)
    if footer_added:
        with open(md_file, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
        print(">> 文末缺少许可页脚，已自动补上并写回 book.md")

    # 0.1) 元信息章节告警：「后记 / 本书是如何生成的」这类内容不属于课程，
    #      stitcher 指令已明确禁止；这里只告警不修改（避免误删讲师真讲过的收尾内容）。
    meta = find_meta_sections(content)
    if meta:
        print(f">> [警告] book.md 含元信息章节：{'、'.join(meta)}；"
              "书里应只有课程内容，建议删除（stitcher 指令已禁止生成这类章节）")

    # 从 MD 第一行提取标题
    title_match = re.search(r'^#\s+(.+)', content, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else "VideoBook"

    # 1) 将 SCREENSHOT 占位符替换为嵌入式视频卡片 HTML
    print(">> 正在将截图占位符替换为嵌入式视频播放器...")
    screenshot_pattern = (
        r'!\[[^\]]*\]\((?:SCREENSHOT:\d{2}:\d{2}:\d{2}(?:\.\d+)?'
        r'|(?:images/)?shot_\d{2}_\d{2}_\d{2}\.png'
        r'|(?:images/)?slide_\d{3}\.png)\)'
    )
    count = len(re.findall(screenshot_pattern, content))

    book_dir = os.path.dirname(os.path.abspath(md_file))
    if count > 0:
        content = replace_screenshots_with_embeds(content, video_url, images_dir=os.path.join(book_dir, "images"),
                                                  slide_images=load_file_slide_map(os.path.join(book_dir, "course")))
        print(f">> 已替换 {count} 处截图为视频播放器卡片")
    else:
        print(">> 未发现截图占位符，直接转换")

    # 2) 将 Markdown 转为精美的 HTML
    print(">> 正在生成 HTML 电子书...")
    html_output = md_to_html(link_source_times(content, video_url), title)

    # 3) 保存 HTML 文件
    html_file = os.path.splitext(md_file)[0] + '.html'
    copy_reader_assets(os.path.dirname(os.path.abspath(html_file)))
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(html_output)

    print(f"\n[OK] 电子书已生成: {html_file}")
    print(f"   请在浏览器中打开此文件阅读！")


def main():
    parser = argparse.ArgumentParser(description="将 book.md 转换为精美的 book.html 电子书")
    parser.add_argument("video_url", nargs="?", default="", help="原始视频的 URL；非视频内容省略")
    parser.add_argument("md_file", nargs="?", help="待转换的 Markdown 文件路径")
    args = parser.parse_args()
    if args.md_file is None:  # 只给一个参数时，它就是 Markdown 文件
        args.video_url, args.md_file = "", args.video_url
    if not args.md_file:
        parser.error("缺少 Markdown 文件路径")

    process_markdown(args.video_url, args.md_file)


# ─────────────────────────────────────────────
# HTML 模板与 CSS 样式
# ─────────────────────────────────────────────

HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <script>
        try {
            const saved = localStorage.getItem('videobook-theme');
            document.documentElement.dataset.theme = saved === 'dark' || saved === 'light'
                ? saved : (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
        } catch (_) {
            document.documentElement.dataset.theme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
        }
    </script>
    <link rel="stylesheet" href="_assets/reader.css">
    <link rel="stylesheet" href="_assets/reader-layout.css">
    <link rel="stylesheet" href="_assets/vendor/katex/katex.min.css">
    <script defer src="_assets/vendor/katex/katex.min.js"></script>
</head>
<body>
    <a class="skip-link" href="#book-content">跳到正文</a>
    <header class="reader-controls">
        <button id="toc-toggle" type="button" aria-expanded="false" aria-controls="reader-sidebar">章节目录</button>
        <a href="#book-content" class="reader-brand">{title}</a>
        <button id="theme-toggle" type="button" aria-pressed="false">深色模式</button>
    </header>
    <div class="reader-layout">
    <aside id="reader-sidebar" class="reader-sidebar">
        <p class="sidebar-title">章节目录</p>
        <nav aria-label="章节目录">{sidebar}</nav>
    </aside>
    <article id="book-content" class="book-content">
        {content}
    </article>
    </div>

    <!-- Copy controls work independently of the optional diagram engine. -->

    <!-- Lightbox：截图点击放大 -->

    <script defer src="_assets/reader.js"></script>
</body>
</html>
'''

if __name__ == "__main__":
    main()
