"""Split a long transcript into writing chunks and merge the finished drafts.

Writing a long lecture in one pass tends to compress its second half. This tool
cuts the transcript at chapter starts or natural pauses, so each part can be
drafted with the same attention and then merged.

Usage:
    python src/plan_chunks.py <video_id> [--minutes 15]
    python src/plan_chunks.py <video_id> --merge [--force]

Outputs under output/<video_id>/:
    chunks/plan.json        index, start, end, chapter titles, source lines
    chunks/chunk_NN.txt     transcript lines of one chunk
    drafts/chunk_NN.md      written by the assistant, one per chunk
"""
import argparse
import glob
import json
import os
import sys

from common import format_hms, to_seconds
from config import OUTPUT_DIR, book_dir

# A cut may land this far from the target length to reach a natural pause.
SEARCH_WINDOW = 0.2
# A closing chunk shorter than this share of the target joins the previous one.
MIN_TAIL_SHARE = 0.4


def pause_near(segments, target, window):
    """Return the segment start near target after the longest pause; ties go to the closest."""
    candidates = []
    for previous, current in zip(segments, segments[1:]):
        start = to_seconds(current["start"])
        if abs(start - target) <= window:
            candidates.append((start - to_seconds(previous["end"]), -abs(start - target), start))
    return max(candidates)[2] if candidates else None


def plan_boundaries(segments, chapters, duration, target):
    """Return cut times: chapter starts first, then pauses inside long spans."""
    cuts = [0]
    for chapter in chapters:
        start = to_seconds(chapter["start"])
        if start - cuts[-1] >= target / 2:
            cuts.append(start)
    cuts.append(duration)

    filled = [0]
    for end in cuts[1:]:
        while end - filled[-1] > target * 1.5:
            aim = filled[-1] + target
            filled.append(pause_near(segments, aim, target * SEARCH_WINDOW) or aim)
        filled.append(end)
    if len(filled) > 2 and filled[-1] - filled[-2] < target * MIN_TAIL_SHARE:
        del filled[-2]
    return filled


def write_plan(video_dir, transcript, minutes):
    segments = transcript["segments"]
    duration = int(transcript.get("duration") or to_seconds(segments[-1]["end"]))
    chapters = transcript.get("chapters") or []
    bounds = plan_boundaries(segments, chapters, duration, minutes * 60)

    chunk_dir = os.path.join(video_dir, "chunks")
    os.makedirs(chunk_dir, exist_ok=True)
    os.makedirs(os.path.join(video_dir, "drafts"), exist_ok=True)
    plan = []
    for index, (start, end) in enumerate(zip(bounds, bounds[1:]), 1):
        lines = [s for s in segments if start <= to_seconds(s["start"]) < end]
        name = f"chunk_{index:02d}"
        with open(os.path.join(chunk_dir, name + ".txt"), "w", encoding="utf-8", newline="\n") as f:
            f.writelines(f"[{s['start']}] {s['text']}\n" for s in lines)
        plan.append({"index": index, "file": f"chunks/{name}.txt", "draft": f"drafts/{name}.md",
                     "start": format_hms(start), "end": format_hms(end),
                     "chapters": [c.get("title", "") for c in chapters
                                  if start <= to_seconds(c["start"]) < end],
                     "segments": len(lines)})
    with open(os.path.join(chunk_dir, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    return plan


def merge_drafts(video_dir, force):
    book = os.path.join(video_dir, "book.md")
    if os.path.exists(book) and not force:
        sys.exit("book.md already exists; pass --force to replace it")
    with open(os.path.join(video_dir, "chunks", "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    missing = [p["draft"] for p in plan if not os.path.exists(os.path.join(video_dir, p["draft"]))]
    if missing:
        sys.exit("missing drafts: " + ", ".join(missing))
    extra = (set(glob.glob(os.path.join(video_dir, "drafts", "*.md")))
             - {os.path.join(video_dir, p["draft"].replace("/", os.sep)) for p in plan})
    if extra:
        sys.exit("drafts not in the plan: " + ", ".join(sorted(os.path.basename(p) for p in extra)))
    parts = []
    for item in plan:
        with open(os.path.join(video_dir, item["draft"]), encoding="utf-8") as f:
            parts.append(f.read().strip())
    with open(book, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n\n".join(parts) + "\n")
    return len(parts)


def main():
    ap = argparse.ArgumentParser(description="Split a transcript into writing chunks")
    ap.add_argument("video_id")
    ap.add_argument("--minutes", type=int, default=15, help="target chunk length (default: 15)")
    ap.add_argument("--merge", action="store_true", help="merge drafts/chunk_*.md into book.md")
    ap.add_argument("--force", action="store_true", help="replace an existing book.md when merging")
    args = ap.parse_args()

    video_dir = book_dir(args.video_id, OUTPUT_DIR)
    if args.merge:
        print(f">> merged {merge_drafts(video_dir, args.force)} drafts into book.md")
        return
    with open(os.path.join(video_dir, "transcript.json"), encoding="utf-8") as f:
        plan = write_plan(video_dir, json.load(f), args.minutes)
    for item in plan:
        titles = " / ".join(item["chapters"])
        print(f"  {item['index']:>2}  {item['start']} - {item['end']}  "
              f"{item['segments']:>5} lines  {titles}")
    print(f">> {len(plan)} chunk(s) in chunks/; write each to its drafts/ file, then run --merge")


if __name__ == "__main__":
    main()
