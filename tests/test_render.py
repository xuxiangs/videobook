# Modified for VideoBook to test the reader, source links, and attribution.
import os, re, sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import post_process as pp

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.bilibili.com/video/BV1xx/"


def test_bilibili_page_param_in_embed():
    html = pp.make_video_card("bilibili", "BV1xx", URL + "?p=2", "00:01:00", "desc")
    assert "page=2" in html and "t=60" in html


def test_open_url_keeps_query_and_overrides_t():
    html = pp.make_video_card("bilibili", "BV1xx", URL + "?p=3&t=5", "00:02:00", "desc")
    assert "p=3" in html and "t=120" in html and "t=5&" not in html


def test_screenshot_card_keeps_anchor():
    html = pp.make_video_card("bilibili", "BV1xx", URL, "00:00:55", "d",
                              image_rel="images/shot_00_00_55.png")
    assert "images/shot_00_00_55.png" in html and "回到原视频 (00:00:55)" in html


def test_slide_card_without_anchor_has_no_link():
    html = pp.make_video_card("bilibili", "BV1xx", URL, None, "d",
                              image_rel="images/slide_005.png")
    assert "images/slide_005.png" in html and "<a " not in html


def test_replace_screenshots_shot_and_slide(tmp_path):
    img = tmp_path / "images"
    img.mkdir()
    (img / "shot_00_01_00.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (img / "slide_007.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    md = "![a](SCREENSHOT:00:01:00)\n\n![b](images/slide_007.png)\n"
    out = pp.replace_screenshots_with_embeds(md, URL, images_dir=str(img))
    assert "shot_00_01_00.png" in out and "官方幻灯片" in out and "视频截图" in out


def test_missing_slide_image_keeps_markdown(tmp_path):
    md = "![b](images/slide_009.png)\n"
    out = pp.replace_screenshots_with_embeds(md, URL, images_dir=str(tmp_path))
    assert out == md


def test_meta_section_warning():
    """「后记 / 本书是如何生成的」这类元信息章节要能被识别出来（只告警，不自动删）。"""
    md = ("# 书名\n\n## 1. 第一章\n\n正文\n\n## 后记：本书是如何生成的\n\n本书由 B 站 AI 字幕…\n")
    assert pp.find_meta_sections(md) == ["后记：本书是如何生成的"]
    assert pp.find_meta_sections("# 书名\n\n## 附：官方参考与延伸阅读\n\n- 链接\n") == []


def test_ensure_footer_appends_once():
    """文末固定许可页脚（铁律 7）由流水线兜底：缺失则补，已有则不动（幂等）。"""
    md = "# 书名\n\n## 1. 第一章\n\n正文\n"
    fixed, changed = pp.ensure_footer(md)
    assert changed and "本电子书由" in fixed and fixed.endswith("*\n")
    assert "https://github.com/xuxiangs/videobook" in fixed
    again, changed2 = pp.ensure_footer(fixed)
    assert again == fixed and changed2 is False


def test_slide_with_timestamp_is_labeled_as_a_slide(tmp_path):
    img = tmp_path / "images"
    img.mkdir()
    (img / "shot_00_01_00.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    md = "![a](images/shot_00_01_00.png)\n"
    plain = pp.replace_screenshots_with_embeds(md, URL, images_dir=str(img))
    slide = pp.replace_screenshots_with_embeds(md, URL, images_dir=str(img),
                                               slide_images={"shot_00_01_00.png": 3})
    assert "视频截图" in plain and "官方幻灯片" not in plain
    assert "官方幻灯片" in slide and "回到原视频 (00:01:00)" in slide


@pytest.mark.parametrize("line", ["*(参考时间: 12:34)*", "*(参考时间：12:34)*", "*(Source time: 12:34)*"])
def test_source_time_lines_link_to_the_video(line):
    out = pp.link_source_times(f"前文\n{line}\n后文\n", URL + "?p=2")
    assert "t=754" in out and "p=2" in out and "原视频 12:34" in out
    assert "前文" in out and "后文" in out


def test_source_time_only_matches_whole_lines():
    text = "正文里提到 *(参考时间: 12:34)* 这样的写法\n"
    assert pp.link_source_times(text, URL) == text


def test_adjacent_callouts_stay_separate():
    md = ("> **编者注：** 这段是补充。\n\n> **本节要点**\n>\n> - 第一点\n> - 第二点\n\n"
          "> 普通引用\n")
    html = pp.md_to_html(md, "t")
    assert 'class="callout callout-note"' in html and 'class="callout callout-key"' in html
    assert html.count("<blockquote") == 3


def test_page_structure_supports_the_layout():
    html = pp.md_to_html("# 书\n\n## 目录\n\n1. [甲](#_1)\n\n---\n\n## 甲\n\n| a |\n|---|\n| 1 |\n", "书")
    assert '<section class="inline-toc">' in html
    assert '<div class="table-scroll"><table>' in html
    assert '<a href="#book-content" class="reader-brand">书</a>' in html


def test_plain_images_become_numbered_figures():
    html = pp.md_to_html('![架构 "总览"](images/arch.png)\n', "书")
    assert '<figure class="video-card screenshot-card">' in html
    assert 'src="images/arch.png"' in html and "插图" in html and 'loading="lazy"' in html


def test_runs_of_figures_form_a_grid_and_pairs_do_not():
    three = "\n\n".join(f"![图 {n}](images/f{n}.png)" for n in range(3))
    two = "\n\n".join(f"![图 {n}](images/f{n}.png)" for n in range(2))
    assert pp.md_to_html(three, "书").count('class="figure-grid"') == 1
    assert 'class="figure-grid"' not in pp.md_to_html(two, "书")


def test_non_video_book_needs_no_url(tmp_path, monkeypatch):
    book = tmp_path / "book.md"
    book.write_text("# 对话\n\n<!--TOC-->\n\n## 结论\n\n*(参考时间: 01:00)*\n\n正文\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["post_process", str(book)])
    pp.main()
    text = book.read_text(encoding="utf-8")
    html = (tmp_path / "book.html").read_text(encoding="utf-8")
    assert "排版" in text and "视频、字幕" not in text
    assert "https://github.com/xuxiangs/videobook" in text
    assert "?t=" not in html


def test_video_book_keeps_the_source_footer(tmp_path, monkeypatch):
    book = tmp_path / "book.md"
    book.write_text("# 书\n\n<!--TOC-->\n\n## 章\n\n正文\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["post_process", URL, str(book)])
    pp.main()
    assert "视频、字幕" in book.read_text(encoding="utf-8")


def test_generic_footer_is_not_added_twice(tmp_path):
    fixed, changed = pp.ensure_footer("# 书\n", pp.GENERIC_FOOTER)
    assert changed and pp.ensure_footer(fixed, pp.GENERIC_FOOTER) == (fixed, False)


def test_missing_book_fails_the_command(tmp_path):
    with pytest.raises(SystemExit) as exit_info:
        pp.process_markdown(URL, str(tmp_path / "none.md"))
    assert exit_info.value.code


def test_html_path_only_replaces_the_extension(tmp_path):
    folder = tmp_path / "my.md.backup"
    folder.mkdir()
    book = folder / "book.md"
    book.write_text("# 书\n\n<!--TOC-->\n\n## 章\n\n正文\n", encoding="utf-8")
    pp.process_markdown(URL, str(book))
    assert (folder / "book.html").exists()


def tokens(css, selector):
    block = css[css.index(selector):]
    block = block[block.index("{") + 1:block.index("}")]
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;", block))


def contrast(foreground, background):
    def luminance(color):
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in channels]
        return .2126 * r + .7152 * g + .0722 * b
    high, low = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (high + .05) / (low + .05)


@pytest.mark.parametrize("path,selector", [("reader.css", ":root {"),
                                           ("reader-layout.css", ':root[data-theme="dark"] {')])
def test_text_colors_meet_the_contrast_requirement(path, selector):
    css = (ROOT / "assets" / path).read_text(encoding="utf-8")
    colors = tokens(css, selector)
    for text in ("text-primary", "text-secondary", "text-muted", "accent", "note-text",
                 "tok-keyword", "tok-string", "tok-comment", "tok-number"):
        for surface in ("bg-primary", "bg-secondary", "bg-card", "bg-code", "note-bg"):
            assert contrast(colors[text], colors[surface]) >= 4.5, (text, surface)
