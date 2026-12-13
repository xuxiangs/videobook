"""Reader behavior: editable diagrams, mathematical notation, and safe markup."""
from html.parser import HTMLParser
from pathlib import Path
import hashlib
import json
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import post_process as pp
import publish


class ParsedHTML(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.source = []
        self.title = ""
        self.math = []
        self.capture = None
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "code" and attrs.get("class") == "language-mermaid":
            self.source.append("")
            self.capture = "source"
        elif attrs.get("class") == "arithmatex":
            self.math.append("")
            self.capture = "math"
        elif tag == "title":
            self.capture = "title"

    def handle_endtag(self, tag):
        if (self.capture, tag) in (("source", "code"), ("math", "span"),
                                  ("math", "div"), ("title", "title")):
            self.capture = None

    def handle_data(self, data):
        if self.capture == "source":
            self.source[-1] += data
        elif self.capture == "math":
            self.math[-1] += data
        elif self.capture == "title":
            self.title += data


@pytest.mark.parametrize("fence,language", [("```", "mermaid"), ("~~~", "mermaid"),
                                           ("```", "{.mermaid}")])
def test_explicit_mermaid_preserves_source(fence, language):
    source = '%% comment before diagram\nflowchart LR\n    A["输入 <x> & {title}"] --> B["输出"]\n'
    parsed = ParsedHTML(pp.md_to_html(f"{fence}{language}\n{source}{fence}\n", "Book"))
    assert parsed.source == [source]
    assert sum(attrs.get("class") == "mermaid-card" for _, attrs in parsed.tags) == 1


@pytest.mark.parametrize("content", [
    "```python\npie = {'a': 1}\n```",
    "```text\ngraph TD\nA --> B\n```",
    "````markdown\n```mermaid\nflowchart TD\nA --> B\n```\n````",
])
def test_ordinary_code_and_nested_examples_are_not_diagrams(content):
    assert ParsedHTML(pp.md_to_html(content, "Book")).source == []


def test_title_and_description_cannot_break_markup():
    text = '\" onerror=\"alert(1)\"><script>bad()</script> & {content}'
    card = ParsedHTML(pp.make_video_card("bilibili", "BVtest", "https://www.bilibili.com/video/BVtest/?p=2",
                                        "00:00:12", text, "images/frame.png"))
    image = next(attrs for tag, attrs in card.tags if tag == "img")
    assert image["alt"] == text
    assert "onerror" not in image
    assert not any(tag == "script" for tag, _ in card.tags)
    parsed = ParsedHTML(pp.md_to_html("# Safe body", text))
    assert parsed.title == text
    assert sum(tag == "article" for tag, _ in parsed.tags) == 1


def test_tex_is_preserved_and_code_is_not_treated_as_math():
    content = r'''Inline $x_i + \alpha$ and \(y_j\).

$$
L = \frac{1}{n}\sum_{i=1}^n (y_i-\hat{y}_i)^2
$$

Literal `$x_i$`, price \$5, and $2.00 versus $10.00.

```python
label = "$z_i$"
```
'''
    parsed = ParsedHTML(pp.md_to_html(content, "Math"))
    assert len(parsed.math) == 3
    assert parsed.math[0] == r"\(x_i + \alpha\)"
    assert parsed.math[1] == r"\(y_j\)"
    assert r"\frac{1}{n}\sum_{i=1}^n" in parsed.math[2]
    assert not any(tag == "em" for tag, _ in parsed.tags)


def test_sidebar_links_target_the_actual_rendered_headings():
    content = "# Title\n\n## First\n\n### Detail\n\n## First\n\n```mermaid\n%% # not a heading\ngraph TD\nA --> B\n```"
    parsed = ParsedHTML(pp.md_to_html(content, "Book"))
    ids = {attrs["id"] for tag, attrs in parsed.tags if tag in {"h2", "h3"}}
    anchors = [attrs["href"][1:] for tag, attrs in parsed.tags if tag == "a"
               and attrs.get("href", "").startswith("#") and attrs["href"] != "#book-content"]
    assert set(anchors) == ids == {"first", "detail", "first_1"}


def test_offline_runtime_files_have_pinned_checksums_and_local_references():
    manifest = json.loads((ROOT / "assets/vendor/manifest.json").read_text(encoding="utf-8"))
    for package in manifest.values():
        for entry in package["files"]:
            data = (ROOT / "assets/vendor" / entry["path"]).read_bytes()
            assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    parsed = ParsedHTML(pp.md_to_html("# Book", "Book"))
    for tag, attrs in parsed.tags:
        resource = attrs.get("src") if tag == "script" else attrs.get("href") if tag == "link" else None
        if resource:
            assert resource.startswith("_assets/")
            assert (ROOT / "assets" / resource.removeprefix("_assets/")).is_file()


def test_catalog_titles_are_text_not_html():
    parsed = ParsedHTML(publish.build_index_html({"test": {
        "title": '<img src=x onerror="bad()">', "folder": "test", "updated": "2026-10-30"
    }}))
    assert not any(tag == "img" for tag, _ in parsed.tags)
