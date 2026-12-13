"""Shared helpers for timestamps, video identifiers, and transcript coverage."""
import re
import urllib.parse as urlparse

# A source-time marker on its own line, as written by the book prompt.
SOURCE_TIME_LINE = re.compile(r"^\*\((?:参考时间|Source time)[:：]\s*(\d{1,2}:\d{2}(?::\d{2})?)\)\*\s*$")

# Below this share of the duration a transcript is treated as a failed fetch.
MIN_TAIL_COVERAGE = 0.5
# Silence this long is reported for review; lectures can legitimately pause.
GAP_WARN_SECONDS = 300

_YOUTUBE_PATH = re.compile(r"^/(?:live|shorts|embed|v)/([\w-]{11})")


def to_seconds(ts) -> int:
    """Convert HH:MM:SS, MM:SS, or SS with optional fractions to whole seconds."""
    total = 0.0
    for part in str(ts).split(":"):
        total = total * 60 + float(part)
    return int(total)


def format_hms(seconds) -> str:
    """Format seconds as HH:MM:SS."""
    sec = max(0, int(float(seconds)))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def extract_youtube_id(url: str):
    parsed = urlparse.urlparse(url)
    host = parsed.netloc.lower()
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        found = urlparse.parse_qs(parsed.query).get("v", [None])[0]
        if found:
            return found
        match = _YOUTUBE_PATH.match(parsed.path)
        return match.group(1) if match else None
    if "youtu.be" in host:
        return parsed.path[1:].split("/")[0] or None
    return None


def extract_bilibili_bvid(text: str):
    match = re.search(r"(BV[0-9A-Za-z]+)", text)
    return match.group(1) if match else None


def split_part(video_id: str):
    """Split a yt-dlp multi-part id such as BVxxx_p2 into (BVxxx, 2)."""
    match = re.fullmatch(r"(.+)_p(\d+)", video_id or "")
    return (match.group(1), int(match.group(2))) if match else (video_id, None)


def video_id_from_url(url: str):
    """Derive the id yt-dlp would report, or None for an unrecognized source."""
    youtube_id = extract_youtube_id(url)
    if youtube_id:
        return youtube_id
    bvid = extract_bilibili_bvid(url)
    if not bvid:
        return None
    part = re.search(r"(?:_p|[?&]p=)(\d+)", url)
    return f"{bvid}_p{part.group(1)}" if part else bvid


def detect_platform(video_url: str = "", video_id: str = "") -> str:
    """Return "youtube", "bilibili", or "" when neither input identifies one."""
    url = video_url or ""
    if "youtube.com" in url or "youtu.be" in url:
        return "youtube"
    if "bilibili.com" in url:
        return "bilibili"
    if (video_id or "").startswith("BV"):
        return "bilibili"
    return ""


def coverage_report(segments, duration) -> dict:
    """Measure how much of a video a transcript spans.

    `tail` is where the last segment ends and `speech` the share of time inside
    segments, both as fractions of the duration. `gaps` lists silent stretches
    of at least GAP_WARN_SECONDS, which an end-position check cannot see.
    """
    cursor = covered = 0
    gaps = []
    for start, end in sorted((to_seconds(s["start"]), to_seconds(s["end"])) for s in segments):
        if start - cursor >= GAP_WARN_SECONDS:
            gaps.append([format_hms(cursor), format_hms(start)])
        covered += max(0, end - max(start, cursor))
        cursor = max(cursor, end)
    if duration - cursor >= GAP_WARN_SECONDS:
        gaps.append([format_hms(cursor), format_hms(duration)])
    return {"tail": round(cursor / duration, 4), "speech": round(covered / duration, 4), "gaps": gaps}
