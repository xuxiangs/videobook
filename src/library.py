"""Organize finished books by course and build the local bookshelf.

A new book starts in output/<video_id>/. Filing moves it to
output/<course>/<slug>/ and records its details in lecture.json. Every other
command keeps taking the video id and finds the book wherever it is.

Usage:
    python src/library.py file <video_id> --course <course-slug> --slug <lecture-slug>
                               [--order 1.1] [--speaker NAME] [--title TEXT]
                               [--course-title TEXT] [--topic TEXT] [--site URL]
    python src/library.py list
    python src/library.py index

--course-title is required the first time a course is used. Later lectures of the
same course reuse its course.json. Filing rebuilds output/index.html, which lists
every book by topic and course; run `index` after editing the metadata by hand.
"""
import argparse
import json
import os
import re
import shutil
import sys
from html import escape
from urllib.parse import quote

from common import format_hms
from config import COURSE_FILE, LECTURE_FILE, OUTPUT_DIR, all_books, book_dir

UNSORTED = "未归类"
# Folder names stay ASCII: paths pass through shells and tools on Windows.
SLUG = re.compile(r"[a-z0-9][a-z0-9._-]*")


def read_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def book_title(folder: str) -> str:
    path = os.path.join(folder, "book.md")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("# "):
                    return line[2:].strip()
    return read_json(os.path.join(folder, "transcript.json")).get("title") or os.path.basename(folder)


def natural_key(text: str) -> list:
    """Sort 1.2 before 1.10, and numbered lectures before W.1 or G.1."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", text or "") if p]


def file_book(video_id: str, course: str, slug: str, root: str = None, order: str = "", speaker: str = "",
              title: str = "", course_title: str = "", topic: str = "", site: str = "") -> str:
    root = root or OUTPUT_DIR
    for name in (course, slug):
        if not SLUG.fullmatch(name):
            sys.exit(f"{name!r} is not a valid folder name: use lowercase letters, digits, '.', '_' and '-'")
    source = book_dir(video_id, root)
    if not os.path.isdir(source):
        sys.exit(f"no book found for {video_id}")
    course_dir = os.path.join(root, course)
    target = os.path.join(course_dir, slug)
    if os.path.exists(target) and os.path.abspath(target) != os.path.abspath(source):
        sys.exit(f"{os.path.relpath(target, root)} already exists")

    course_path = os.path.join(course_dir, COURSE_FILE)
    meta = read_json(course_path)
    if not meta and not course_title:
        sys.exit(f"course {course} is new; pass --course-title")
    updates = {"title": course_title, "topic": topic, "site": site}
    meta.update({key: value for key, value in updates.items() if value})
    meta.setdefault("topic", UNSORTED)
    os.makedirs(course_dir, exist_ok=True)
    write_json(course_path, meta)

    transcript = read_json(os.path.join(source, "transcript.json"))
    lecture = {**read_json(os.path.join(source, LECTURE_FILE)), "id": video_id}
    details = {"order": order, "speaker": speaker, "title": title or book_title(source),
               "url": transcript.get("video_url", ""), "duration": transcript.get("duration", 0)}
    lecture.update({key: value for key, value in details.items() if value})
    write_json(os.path.join(source, LECTURE_FILE), lecture)

    if os.path.abspath(source) != os.path.abspath(target):
        shutil.move(source, target)
    return target


def read_library(root: str = None) -> dict:
    """Return {topic: [(course metadata, [lectures])]}, with unfiled books last."""
    root = root or OUTPUT_DIR
    courses, unfiled = {}, []
    for book_id, folder in all_books(root):
        if not os.path.exists(os.path.join(folder, "book.html")):
            continue
        rel = os.path.relpath(folder, root).replace(os.sep, "/")
        lecture = read_json(os.path.join(folder, LECTURE_FILE))
        entry = {**lecture, "id": book_id, "path": rel, "title": lecture.get("title") or book_title(folder)}
        if "/" in rel:
            courses.setdefault(rel.split("/")[0], []).append(entry)
        else:
            unfiled.append(entry)
    topics = {}
    for course, lectures in sorted(courses.items()):
        meta = {**read_json(os.path.join(root, course, COURSE_FILE)), "slug": course}
        lectures.sort(key=lambda item: natural_key(item.get("order", "")))
        topics.setdefault(meta.get("topic", UNSORTED), []).append((meta, lectures))
    if unfiled:
        topics.setdefault(UNSORTED, []).append(({"title": "尚未归类的书", "slug": ""}, unfiled))
    return dict(sorted(topics.items(), key=lambda item: (item[0] == UNSORTED, item[0])))


def lecture_row(item: dict) -> str:
    href = "/".join(quote(part) for part in item["path"].split("/")) + "/book.html"
    details = [escape(item["speaker"])] if item.get("speaker") else []
    if item.get("duration"):
        details.append(format_hms(item["duration"]))
    order = escape(item.get("order", ""))
    return (f'<li><span class="order">{order}</span>'
            f'<a href="{href}">{escape(item["title"])}</a>'
            f'<span class="details">{" · ".join(details)}</span></li>')


def course_section(meta: dict, lectures: list) -> str:
    site = meta.get("site", "")
    link = f' <a class="site" href="{escape(site, quote=True)}">课程主页</a>' if site else ""
    rows = "\n".join(lecture_row(item) for item in lectures)
    return (f'<section class="course">\n<h3>{escape(meta.get("title") or meta["slug"])}</h3>\n'
            f'<p class="count">{len(lectures)} 本{link}</p>\n<ol>\n{rows}\n</ol>\n</section>')


def build_index(root: str = None) -> str:
    root = root or OUTPUT_DIR
    topics = read_library(root)
    body = "\n".join(f'<h2>{escape(topic)}</h2>\n' + "\n".join(course_section(m, l) for m, l in courses)
                     for topic, courses in topics.items()) or '<p class="count">还没有书。</p>'
    page = INDEX_TEMPLATE.replace("{body}", body)
    path = os.path.join(root, "index.html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    return path


INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>书架</title>
<style>
  :root {
    color-scheme: light dark;
    --paper: #fbfaf7; --ink: #24272b; --soft: #4e545b; --muted: #646a71;
    --accent: #1d5b85; --rule: #dedad0; --rule-soft: #ebe8e0;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --paper: #17181a; --ink: #e8e6e1; --soft: #bdbcb7; --muted: #a3a29d;
      --accent: #8fc1e3; --rule: #3a3d41; --rule-soft: #2e3033;
    }
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--paper); color: var(--ink); font-size: 17px; line-height: 1.75;
    font-family: system-ui, -apple-system, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', 'Noto Sans CJK SC', sans-serif;
    text-autospace: normal; overflow-wrap: break-word;
  }
  main { max-width: 46em; margin: 0 auto; padding: 64px 24px 96px; }
  h1, h2, h3 { font-family: 'Noto Serif CJK SC', 'Source Han Serif SC', 'Songti SC', inherit; line-height: 1.4; }
  h1 { font-size: 1.95em; margin-bottom: 1.2em; }
  h2 { font-size: .86em; font-weight: 600; color: var(--muted); margin: 2.6em 0 .4em; padding-bottom: .4em; border-bottom: 1px solid var(--rule); }
  h3 { font-size: 1.15em; margin-top: 1.2em; }
  .count { font-size: .8em; color: var(--muted); }
  .site { color: var(--accent); margin-left: .6em; }
  ol { list-style: none; margin-top: .6em; }
  li { display: grid; grid-template-columns: 3em minmax(0, 1fr) auto; gap: 0 .6em; padding: .55em 0; border-top: 1px solid var(--rule-soft); }
  .order { color: var(--muted); font-size: .86em; font-variant-numeric: tabular-nums; padding-top: .12em; }
  li a { color: var(--ink); text-decoration: none; }
  li a:hover { color: var(--accent); text-decoration: underline; text-underline-offset: .2em; }
  .details { color: var(--muted); font-size: .8em; padding-top: .18em; white-space: nowrap; font-variant-numeric: tabular-nums; }
  a:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
  @media (max-width: 560px) {
    main { padding: 40px 16px 64px; }
    li { grid-template-columns: 2.6em minmax(0, 1fr); }
    .details { grid-column: 2; }
  }
</style>
</head>
<body>
<main>
<h1>书架</h1>
{body}
</main>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Organize books by course")
    commands = ap.add_subparsers(dest="command", required=True)
    filing = commands.add_parser("file", help="move a book into a course folder")
    filing.add_argument("video_id")
    filing.add_argument("--course", required=True, help="course folder name, e.g. mit-6.824")
    filing.add_argument("--slug", required=True, help="lecture folder name, e.g. 1.1-cuda-programming-model")
    filing.add_argument("--order", default="", help="position within the course, e.g. 1.1")
    filing.add_argument("--speaker", default="")
    filing.add_argument("--title", default="", help="default: the book's own title")
    filing.add_argument("--course-title", default="", help="required for a new course")
    filing.add_argument("--topic", default="", help="shelf heading, e.g. AI Infra")
    filing.add_argument("--site", default="", help="course home page")
    commands.add_parser("list", help="list every book by topic and course")
    commands.add_parser("index", help="rebuild output/index.html")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if args.command == "file":
        target = file_book(args.video_id, args.course, args.slug, order=args.order, speaker=args.speaker,
                           title=args.title, course_title=args.course_title, topic=args.topic, site=args.site)
        print(f">> filed {args.video_id} -> {os.path.relpath(target, OUTPUT_DIR)}")
    if args.command == "list":
        for topic, courses in read_library().items():
            print(topic)
            for meta, lectures in courses:
                print(f"  {meta.get('title') or meta['slug']}")
                for item in lectures:
                    print(f"    {item.get('order', ''):<6} {item['id']:<16} {item['title']}")
        return
    print(">> bookshelf:", build_index())


if __name__ == "__main__":
    main()
