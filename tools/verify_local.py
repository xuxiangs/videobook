"""Exercise the local VideoBook workflow without external services or user data."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hashlib
from html import unescape
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
VIDEO_ID = "BVtestOffline"
VIDEO_URL = f"https://www.bilibili.com/video/{VIDEO_ID}/?p=2"


def run(args, cwd=ROOT):
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(
        [str(arg) for arg in args], cwd=cwd, env=env, capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    if result.returncode:
        raise RuntimeError(f"Command failed: {args}\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def snapshot(folder):
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*") if p.is_file()
    }


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def check_rendering(book_dir):
    images = book_dir / "images"
    images.mkdir(parents=True)
    for name in ("shot_00_00_12.png", "slide_001.png"):
        frame = Image.new("RGB", (1280, 720), "#172033")
        ImageDraw.Draw(frame).text((40, 40), "Synthetic verification image", fill="white")
        frame.save(images / name)

    book = book_dir / "book.md"
    unicode_heading = "\u672c\u5730\u9a8c\u8bc1"
    book.write_text(
        f"# VideoBook local check\n\n<!--TOC-->\n\n## 1. {unicode_heading}\n\n"
        "This is synthetic test content, not a source lecture.\n\n"
        "![Captured frame](SCREENSHOT:00:00:12)\n\n"
        "![Missing frame fallback](SCREENSHOT:00:00:13)\n\n"
        "## 2. Official slide\n\n![Slide](images/slide_001.png)\n\n"
        "```mermaid\ngraph TD\nA[Transcript] --> B[Book]\n```\n",
        encoding="utf-8",
    )
    run([sys.executable, ROOT / "src/build_toc.py", book])
    run([sys.executable, ROOT / "src/build_toc.py", book, "--check"])
    render = [sys.executable, ROOT / "src/post_process.py", VIDEO_URL, book]
    run(render)
    html_path = book.with_suffix(".html")
    html = html_path.read_text(encoding="utf-8")
    require(unicode_heading in html, "Unicode heading was lost")
    require('src="images/shot_00_00_12.png"' in html, "Captured image card is missing")
    require('src="images/slide_001.png"' in html, "Official slide image is missing")
    require("page=2&t=13" in unescape(html), "Fallback player lost part or timestamp")
    require("p=2&t=12" in unescape(html), "Captured image lost the original part link")
    require("SCREENSHOT:" not in html, "Unprocessed screenshot marker")
    require("creativecommons.org/licenses/by-nc/4.0" not in html,
            "Renderer assigned a course-specific license to synthetic content")
    require("mermaid" in html and "Transcript" in html, "Diagram source is missing")
    first = html_path.read_bytes()
    run(render)
    require(first == html_path.read_bytes(), "Repeated rendering changed the HTML")
    run([sys.executable, ROOT / "src/build_toc.py", book, "--check"])

    handler = partial(QuietHandler, directory=str(book_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        with opener.open(base + "/book.html", timeout=10) as response:
            require(response.read() == first, "HTTP preview differs from rendered HTML")
        with opener.open(base + "/images/shot_00_00_12.png", timeout=10) as response:
            require(response.read().startswith(b"\x89PNG"), "Preview image is unavailable")
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
    print("PASS: TOC, Unicode, cards, part links, repeat rendering, and loopback HTTP")


def check_publication(temp_root, book_dir):
    sandbox = temp_root / "publish-repo"
    sandbox.mkdir()
    run(["git", "init", "-b", "main"], cwd=sandbox)
    run(["git", "config", "user.name", "VideoBook Local Check"], cwd=sandbox)
    run(["git", "config", "user.email", "check@example.invalid"], cwd=sandbox)
    run(["git", "config", "commit.gpgsign", "false"], cwd=sandbox)
    run(["git", "config", "core.autocrlf", "false"], cwd=sandbox)
    (sandbox / ".gitignore").write_text("output/\n__pycache__/\n", encoding="utf-8")
    (sandbox / "src").mkdir()
    for name in ("publish.py", "config.py"):
        shutil.copy2(ROOT / "src" / name, sandbox / "src" / name)
    run(["git", "add", ".gitignore", "src"], cwd=sandbox)
    run(["git", "commit", "-m", "Synthetic publisher fixture"], cwd=sandbox)
    head_before = run(["git", "rev-parse", "HEAD"], cwd=sandbox)
    destination = sandbox / "output" / VIDEO_ID
    shutil.copytree(book_dir, destination)
    (destination / "transcript.json").write_text(
        json.dumps({"title": "Offline verification book", "segments": []}), encoding="utf-8"
    )
    (destination / "transcript.corrected.txt").write_text(
        "[00:00:12] Synthetic corrected transcript.\n", encoding="utf-8"
    )
    before = snapshot(destination)
    publish = [sys.executable, sandbox / "src/publish.py", VIDEO_ID]
    run(publish, cwd=sandbox)
    require(run(["git", "branch", "--show-current"], cwd=sandbox) == "main",
            "Publisher switched the working branch")
    require(run(["git", "rev-parse", "HEAD"], cwd=sandbox) == head_before,
            "Publisher changed main")
    require(before == snapshot(destination), "Publisher modified output files")
    files = run(["git", "ls-tree", "-r", "--name-only", "pages"], cwd=sandbox).splitlines()
    require(any(p.endswith("/book.html") for p in files), "Published HTML is missing")
    require(any(p.endswith("/_assets/vendor/mermaid/mermaid.min.js") for p in files),
            "Offline diagram resources were not published")
    require(any(p.endswith("/_assets/vendor/katex/katex.min.js") for p in files),
            "Offline math resources were not published")
    require(any(p.endswith("/transcript.corrected.txt") for p in files),
            "Corrected transcript was not included")
    require(not any(p.endswith("/transcript.json") for p in files),
            "Raw transcript was incorrectly included")
    parents = run(["git", "rev-list", "--parents", "-n", "1", "pages"], cwd=sandbox).split()
    require(len(parents) == 1, "First pages commit is not an orphan")
    index = run(["git", "show", "pages:index.html"], cwd=sandbox)
    require("Offline verification book" in index, "Catalog does not contain the book")
    require("\u751f\u6210\u5f0f\u8f6f\u4ef6\u5de5\u7a0b" not in index,
            "Catalog retained the excluded course identity")
    tip = run(["git", "rev-parse", "pages"], cwd=sandbox)
    run(publish, cwd=sandbox)
    require(run(["git", "rev-parse", "pages"], cwd=sandbox) == tip,
            "Unchanged publication created another commit")
    require(run(["git", "status", "--porcelain"], cwd=sandbox) == "",
            "Publication dirtied the working tree")
    print("PASS: isolated orphan publication, artifact selection, main/output preservation, and rerun")


def main():
    with tempfile.TemporaryDirectory(prefix="videobook_local_verify_") as name:
        temp_root = Path(name)
        book_dir = temp_root / "book"
        check_rendering(book_dir)
        check_publication(temp_root, book_dir)
    print("All local smoke checks passed. No live platforms, ASR models, or remotes were contacted.")


if __name__ == "__main__":
    main()
