"""Check a finished book against its transcript before delivery.

Errors are defects that must be fixed: unresolved markers, missing images, a
stale table of contents, timestamps past the end of the video, or a failing
slide audit. Warnings are heuristics that point at likely weak spots. The
thresholds are starting values, not calibrated limits, so read the flagged
passage before changing it.

Usage:
    python src/verify_book.py <video_id> [--strict] [--contact-sheet]
    python src/verify_book.py <slug> --no-transcript

--no-transcript is for books without a video source; it skips the comparison
with the transcript, so coverage of the source is not measured.

Exit code 1 means errors were found, or warnings too with --strict.
--contact-sheet writes review/sheet_NN.png thumbnails of every book image for
visual inspection, with a numbered key in review/sheets.txt.
"""
import argparse
import json
import os
import re
import sys

from build_toc import build_toc
from common import MIN_TAIL_COVERAGE, coverage_report, format_hms, to_seconds
from config import OUTPUT_DIR, book_dir
from course_assets import audit, dhash, hamming
from post_process import find_meta_sections

PLACEHOLDER = re.compile(r"!\[[^\]]*\]\(((?:SCREENSHOT|SLIDE):[^)]*)\)")
LOCAL_IMAGE = re.compile(r"!\[([^\]]*)\]\((?!https?://|SCREENSHOT:|SLIDE:)([^)\s]+)\)")
TIME_ANCHOR = re.compile(
    r"SCREENSHOT:(\d{2}:\d{2}:\d{2})"
    r"|SLIDE:\d+@(\d{2}:\d{2}:\d{2})"
    r"|shot_(\d{2}_\d{2}_\d{2})\.png"
    r"|^\*\((?:参考时间|Source time)[:：]\s*(\d{1,2}:\d{2}(?::\d{2})?)\)\*", re.M)
NON_PROSE = re.compile(r"!\[[^\]]*\]\([^)]*\)|^```mermaid.*?^```[ \t]*$", re.M | re.S)
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")

# Share of transcript weight a full reconstruction should keep.
MIN_DENSITY = 0.3
# The second half is flagged when it keeps less than this share of the first's density.
MIN_HALF_BALANCE = 0.6
# Book stretches without a time anchor longer than this are flagged.
MAX_ANCHOR_GAP_SECONDS = 600
MAX_BULLET_SHARE = 0.45
MAX_BOLD_PER_1000 = 12
CLICHE_LIMIT = 3
CLICHES = ("值得注意的是", "总而言之", "综上所述", "不难发现", "众所周知", "毋庸置疑",
           "不可或缺", "至关重要", "深入探讨", "让我们")
# Near-identical dHash bits out of 256; used to spot repeated frames.
DUPLICATE_BITS = 10
MIN_IMAGE_WIDTH = 960
MIN_MEAN_BRIGHTNESS = 8
SHEET_COLUMNS, SHEET_ROWS = 5, 4
THUMB_SIZE = (320, 180)


def text_weight(text: str) -> int:
    """Language-neutral length: one Latin word counts as two Chinese characters."""
    cjk = len(re.findall(r"[㐀-鿿]", text))
    words = len(re.findall(r"[A-Za-z0-9][\w'-]*", text))
    return cjk + 2 * words


def prose_weight(text: str) -> int:
    return text_weight(NON_PROSE.sub("", text))


def time_anchors(book: str) -> list:
    """Return (document offset, seconds) for every source-time reference."""
    anchors = []
    for match in TIME_ANCHOR.finditer(book):
        stamp = next(group for group in match.groups() if group).replace("_", ":")
        anchors.append((match.start(), to_seconds(stamp)))
    return anchors


def check_structure(book: str, video_dir: str):
    errors, warnings = [], []
    unresolved = PLACEHOLDER.findall(book)
    if unresolved:
        errors.append(f"{len(unresolved)} unresolved marker(s), first: {unresolved[0]}")
    missing = [path for _, path in LOCAL_IMAGE.findall(book)
               if not os.path.exists(os.path.join(video_dir, path))]
    if missing:
        errors.append(f"{len(missing)} missing image(s), first: {missing[0]}")
    if build_toc(book)[1]:
        errors.append("table of contents does not match the headings; run src/build_toc.py")
    meta = find_meta_sections(book)
    if meta:
        warnings.append("production-note section(s): " + ", ".join(meta))
    html_path = os.path.join(video_dir, "book.html")
    if not os.path.exists(html_path):
        errors.append("book.html is missing; run src/post_process.py")
    elif os.path.getmtime(html_path) < os.path.getmtime(os.path.join(video_dir, "book.md")):
        warnings.append("book.html is older than book.md; rerender it")
    return errors, warnings


def check_fidelity(book: str, transcript: dict):
    """Compare the book with the transcript as a defense against silent summarizing."""
    errors, warnings = [], []
    segments = transcript.get("segments") or []
    duration = int(float(transcript.get("duration") or 0))
    if not segments or duration <= 0:
        return ["transcript.json has no segments or duration; coverage cannot be checked"], []

    report = coverage_report(segments, duration)
    if report["tail"] < MIN_TAIL_COVERAGE:
        errors.append(f"transcript ends at {report['tail']:.0%} of the video")
    warnings += [f"transcript has no text from {start} to {end}" for start, end in report["gaps"]]

    anchors = time_anchors(book)
    late = sorted({sec for _, sec in anchors if sec > duration})
    if late:
        errors.append(f"{len(late)} timestamp(s) past the video end, first: {format_hms(late[0])}")

    source = sum(text_weight(s["text"]) for s in segments)
    density = prose_weight(book) / source if source else 0
    if density < MIN_DENSITY:
        warnings.append(f"book keeps {density:.0%} of the transcript's length; "
                        f"this may be a summary rather than a reconstruction")

    moments = sorted({0, duration} | {sec for _, sec in anchors if sec <= duration})
    for start, end in zip(moments, moments[1:]):
        if end - start > MAX_ANCHOR_GAP_SECONDS:
            warnings.append(f"no time reference covers {format_hms(start)} to {format_hms(end)}")

    middle = duration // 2
    split = next((offset for offset, sec in anchors if sec >= middle), None)
    source_first = sum(text_weight(s["text"]) for s in segments if to_seconds(s["start"]) < middle)
    if split is None:
        warnings.append("no time reference in the second half of the video")
    elif source_first and source > source_first:
        first = prose_weight(book[:split]) / source_first
        second = prose_weight(book[split:]) / (source - source_first)
        if first and second / first < MIN_HALF_BALANCE:
            warnings.append(f"second half keeps {second:.0%} of its transcript against {first:.0%} "
                            f"in the first; check for compression toward the end")
    return errors, warnings


def check_style(book: str):
    warnings = []
    body = NON_PROSE.sub("", book)
    lines = [line for line in body.splitlines() if line.strip()]
    bullets = sum(1 for line in lines if BULLET.match(line))
    if lines and bullets / len(lines) > MAX_BULLET_SHARE:
        warnings.append(f"{bullets / len(lines):.0%} of lines are list items; prefer connected prose")
    weight = text_weight(body)
    bold = body.count("**") // 2
    if weight and bold * 1000 / weight > MAX_BOLD_PER_1000:
        warnings.append(f"{bold} bold spans in {weight} characters; reserve bold for key terms")
    overused = [f"{phrase}×{body.count(phrase)}" for phrase in CLICHES
                if body.count(phrase) >= CLICHE_LIMIT]
    if overused:
        warnings.append("stock phrases: " + "、".join(overused))
    return warnings


def book_images(book: str, video_dir: str) -> list:
    """Return (caption, path) for each distinct local image, in reading order."""
    seen, images = set(), []
    for caption, rel in LOCAL_IMAGE.findall(book):
        path = os.path.join(video_dir, rel)
        if rel not in seen and os.path.exists(path):
            seen.add(rel)
            images.append((caption, path))
    return images


def check_images(images: list):
    from PIL import Image, ImageStat
    warnings, hashes = [], []
    for _, path in images:
        name = os.path.basename(path)
        with Image.open(path) as image:
            width = image.width
            brightness = ImageStat.Stat(image.convert("L")).mean[0]
        if width < MIN_IMAGE_WIDTH:
            warnings.append(f"{name} is only {width}px wide")
        if brightness < MIN_MEAN_BRIGHTNESS:
            warnings.append(f"{name} is nearly black")
        bits = dhash(path)
        twin = next((other for other, known in hashes if hamming(bits, known) <= DUPLICATE_BITS), None)
        if twin:
            warnings.append(f"{name} looks the same as {twin}")
        hashes.append((name, bits))
    return warnings


def write_contact_sheets(images: list, video_dir: str) -> list:
    """Save numbered thumbnail pages so a reviewer can see every image at once."""
    from PIL import Image, ImageDraw
    review = os.path.join(video_dir, "review")
    os.makedirs(review, exist_ok=True)
    per_page = SHEET_COLUMNS * SHEET_ROWS
    width, height = THUMB_SIZE
    sheets, key = [], []
    for start in range(0, len(images), per_page):
        sheet = Image.new("RGB", (SHEET_COLUMNS * width, SHEET_ROWS * height), "#202225")
        draw = ImageDraw.Draw(sheet)
        for offset, (caption, path) in enumerate(images[start:start + per_page]):
            number = start + offset + 1
            x, y = offset % SHEET_COLUMNS * width, offset // SHEET_COLUMNS * height
            with Image.open(path) as image:
                thumb = image.convert("RGB")
            thumb.thumbnail((width - 4, height - 4))
            sheet.paste(thumb, (x + 2, y + 2))
            draw.rectangle((x + 2, y + 2, x + 40, y + 20), fill="#000000")
            draw.text((x + 6, y + 5), f"#{number}", fill="#ffffff")
            key.append(f"#{number}\t{os.path.basename(path)}\t{caption}")
        out = os.path.join(review, f"sheet_{len(sheets) + 1:02d}.png")
        sheet.save(out)
        sheets.append(out)
    with open(os.path.join(review, "sheets.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(key) + "\n")
    return sheets


def main():
    ap = argparse.ArgumentParser(description="Check a finished book before delivery")
    ap.add_argument("video_id")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--contact-sheet", action="store_true", help="write review/sheet_NN.png pages")
    ap.add_argument("--no-transcript", action="store_true", help="skip the transcript comparison")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    video_dir = book_dir(args.video_id, OUTPUT_DIR)
    book_path = os.path.join(video_dir, "book.md")
    if not os.path.exists(book_path):
        sys.exit(f"no book found: {book_path}")
    with open(book_path, encoding="utf-8") as f:
        book = f.read()

    errors, warnings = check_structure(book, video_dir)
    transcript_path = os.path.join(video_dir, "transcript.json")
    if os.path.exists(transcript_path) and not args.no_transcript:
        with open(transcript_path, encoding="utf-8") as f:
            found_errors, found_warnings = check_fidelity(book, json.load(f))
        errors += found_errors
        warnings += found_warnings
    elif not args.no_transcript:
        errors.append("transcript.json is missing; fidelity cannot be checked")
    warnings += check_style(book)
    images = book_images(book, video_dir)
    warnings += check_images(images)

    course_dir = os.path.join(video_dir, "course")
    if os.path.exists(os.path.join(course_dir, "slides.json")) and audit(book_path, course_dir):
        errors.append("official slide audit failed")
    if args.contact_sheet:
        sheets = write_contact_sheets(images, video_dir)
        print(f">> {len(sheets)} contact sheet(s) in {os.path.join(video_dir, 'review')}")

    for message in errors:
        print("ERROR  ", message)
    for message in warnings:
        print("WARNING", message)
    print(f">> {len(errors)} error(s), {len(warnings)} warning(s), {len(images)} image(s)")
    if errors or (args.strict and warnings):
        sys.exit(1)


if __name__ == "__main__":
    main()
