# Modified for this project on 2026-10-30: part-aware ids, playlist isolation, VTT handling.
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import http.cookiejar
import urllib.request
import glob
import shutil
from typing import Dict, Any, List
import webvtt

try:
    from youtube_transcript_api import YouTubeTranscriptApi
except ImportError:
    YouTubeTranscriptApi = None

# 避免 Windows gbk 控制台打印 emoji/中文时崩溃
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 作为 skills 包被导入时兜底
from common import (extract_bilibili_bvid, extract_youtube_id, format_hms, split_part,
                    to_seconds, video_id_from_url)
from login_utils import export_cookies, DEFAULT_PROFILE_DIR, has_login_cookie

_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# 接口间歇性返回空列表，也可能先返回其他视频的字幕，需要多次请求
BILIBILI_SUBTITLE_ATTEMPTS = 20


def fetch_via_transcript_api(video_id: str) -> List[Dict[str, Any]]:
    """使用 youtube-transcript-api 获取字幕（兼容新版实例化 API）"""
    if not YouTubeTranscriptApi:
        raise ImportError("youtube-transcript-api is not installed")

    ytt_api = YouTubeTranscriptApi()
    try:
        transcript = ytt_api.fetch(video_id, languages=['zh-CN', 'zh', 'zh-Hans', 'zh-Hant', 'en', 'en-US'])
        return transcript.to_raw_data()
    except Exception:
        pass
    try:
        transcript = ytt_api.fetch(video_id)
        return transcript.to_raw_data()
    except Exception as e:
        raise ValueError(f"无法获取任何可用字幕，详情: {e}")


def convert_vtt_to_json(vtt_file: str) -> List[Dict[str, Any]]:
    """解析 VTT 内容到统一 JSON 格式（时间戳统一为 HH:MM:SS）"""
    results, previous = [], []
    for caption in webvtt.read(vtt_file):
        lines = [l.strip() for l in caption.text.splitlines() if l.strip()]
        # YouTube 自动字幕是滚动显示的：新 cue 会重复上一条的行，只保留新增内容
        fresh = [l for l in lines if l not in previous]
        previous = lines
        if not fresh:
            continue
        results.append({"start": format_hms(to_seconds(caption.start)),
                        "end": format_hms(to_seconds(caption.end)), "text": " ".join(fresh)})
    return results


def convert_srt_to_json(srt_file: str) -> List[Dict[str, Any]]:
    """原生解析 SRT（不依赖 ffmpeg 做 vtt 转换）"""
    results = []
    blocks = re.split(r"\n\s*\n", open(srt_file, encoding="utf-8-sig").read().strip())
    for b in blocks:
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        m = re.match(r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})", lines[1])
        if not m:
            continue
        results.append({
            "start": format_hms(to_seconds(m.group(1).replace(",", "."))),
            "end": format_hms(to_seconds(m.group(2).replace(",", "."))),
            "text": " ".join(lines[2:]),
        })
    return results


def _lang_zh(path):
    b = os.path.basename(path)
    return any(k in b for k in (".zh", "-zh", "ai-zh", "zh-", "zh_Hans", "zh_CN"))


def _lang_en(path):
    b = os.path.basename(path)
    return any(k in b for k in (".en", "-en", "ai-en", "en-", "en_US"))


def _ffmpeg_location():
    """venv 里装了 imageio-ffmpeg 时自动提供 ffmpeg 路径"""
    try:
        import imageio_ffmpeg
        return os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        return None


def fetch_via_ytdlp(video_url: str, cookies_from: str = None, cookies_file: str = None) -> List[Dict[str, Any]]:
    """使用 yt-dlp 作为兜底方案获取字幕（支持 B 站等）"""
    tmp_dir = tempfile.mkdtemp(prefix="videobook_subs_")  # 每次独立，并行处理时互不干扰

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--no-playlist",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs", "en.*,zh.*,ai-zh,ai-en",
        "--skip-download",
        "--sub-format", "vtt/best",
        "--no-check-certificates",
        "--ignore-errors",
        "-o", os.path.join(tmp_dir, "%(id)s.%(ext)s"),
        video_url
    ]
    loc = _ffmpeg_location()
    if loc:
        cmd.extend(["--ffmpeg-location", loc])
    if cookies_from:
        cmd.extend(["--cookies-from-browser", cookies_from])
    if cookies_file:
        cmd.extend(["--cookies", cookies_file])

    print(f">> 正在使用 yt-dlp 获取字幕...")
    sub_files = []
    proc = None
    for attempt in (1, 2):
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        sub_files = sorted(glob.glob(os.path.join(tmp_dir, "*.vtt")) + glob.glob(os.path.join(tmp_dir, "*.srt")))
        if any(_lang_zh(f) for f in sub_files) or not sub_files:
            break
        print(">> 未得到中文字幕，重试一次（瞬时错误可能被 --ignore-errors 吞掉）...")

    if not sub_files:
        stderr_msg = proc.stderr.strip() if proc.stderr else "未知错误"
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise ValueError(f"yt-dlp 未能获取到任何字幕文件: {stderr_msg}")

    target = sub_files[0]
    for sf in sub_files:  # 中文优先，其次英文
        if _lang_zh(sf):
            target = sf
            break
    else:
        for sf in sub_files:
            if _lang_en(sf):
                target = sf
                break

    print(f">> 找到字幕文件: {os.path.basename(target)}")
    try:
        if target.endswith(".srt"):
            segments = convert_srt_to_json(target)
        else:
            segments = convert_vtt_to_json(target)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return segments


def _http_json(url: str):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_chapters(video_url: str, video_info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """官方章节信息：YouTube 用 yt-dlp chapters；B 站用 player/v2 view_points（分 P 取对应 cid）。"""
    chs = video_info.get("chapters") or []
    if chs:
        return [{"start": format_hms(c.get("start_time", 0)),
                 "end": format_hms(c.get("end_time", 0)),
                 "title": c.get("title", "")} for c in chs]
    bvid = extract_bilibili_bvid(video_url)
    if not bvid:
        return []
    _, part = split_part(video_info.get("id") or video_id_from_url(video_url) or "")
    try:
        view = _http_json(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
        pages = view["data"].get("pages") or []
        cid = pages[part - 1]["cid"] if part and part <= len(pages) else view["data"]["cid"]
        pv = _http_json(f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}")
        vps = (pv.get("data") or {}).get("view_points") or []
        out = []
        for i, vp in enumerate(vps):
            out.append({
                "start": format_hms(vp.get("from", 0)),
                "end": format_hms(vps[i + 1]["from"]) if i + 1 < len(vps) else "",
                "title": vp.get("content", ""),
            })
        return out
    except Exception:
        return []


def subtitle_fits_duration(segments: List[Dict[str, Any]], duration: float) -> bool:
    """字幕的结束时间是否与视频时长相符；用于无法从 URL 校验归属的字幕。"""
    if not segments or not duration:
        return False
    return 0.9 * duration <= to_seconds(segments[-1]["end"]) <= 1.02 * duration


def _ai_track_belongs_to(track: Dict[str, Any], aid: int, cid: int) -> bool:
    """AI 字幕的 URL 形如 .../ai_subtitle/prod/<aid><cid><hash>，据此判断归属。"""
    match = re.search(r"/ai_subtitle/prod/(\d+)", track.get("subtitle_url", ""))
    return bool(match) and match.group(1).startswith(f"{aid}{cid}")


def fetch_bilibili_subtitles(video_url: str, cookies_file: str) -> List[Dict[str, Any]]:
    """用登录态读取属于该视频的 B 站字幕（含 AI 字幕）；找不到时返回 []。

    播放器接口不可信：它会间歇性返回空列表，也会串发其他视频的字幕（实测一个没有
    字幕的视频连续 80 次请求，返回的字幕全部属于别的视频）。所以一次为空不能断定
    没有字幕，取到字幕也不能直接使用，必须校验归属。
    """
    bvid = extract_bilibili_bvid(video_url)
    _, part = split_part(video_id_from_url(video_url) or "")
    view = _http_json(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")["data"]
    pages = view.get("pages") or []
    page = pages[part - 1] if part and part <= len(pages) else None
    cid = page["cid"] if page else view["cid"]
    duration = page["duration"] if page else view.get("duration")

    jar = http.cookiejar.MozillaCookieJar(cookies_file)
    jar.load(ignore_discard=True, ignore_expires=True)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    request = urllib.request.Request(f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}", headers=_UA)
    foreign = set()
    for attempt in range(BILIBILI_SUBTITLE_ATTEMPTS):
        with opener.open(request, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8")).get("data") or {}
        for track in (data.get("subtitle") or {}).get("subtitles") or []:
            url = track.get("subtitle_url")
            if not url or url in foreign:
                continue
            is_ai = "/ai_subtitle/" in url
            if is_ai and not _ai_track_belongs_to(track, view["aid"], cid):
                foreign.add(url)
                continue
            body = _http_json("https:" + url if url.startswith("//") else url).get("body") or []
            segments = [{"start": format_hms(row["from"]), "end": format_hms(row["to"]), "text": row["content"].strip()}
                        for row in body if row.get("content", "").strip()]
            if is_ai or subtitle_fits_duration(segments, duration):
                print(f">> 第 {attempt + 1} 次请求取到本视频字幕: {track.get('lan')}")
                return segments
            foreign.add(url)
        time.sleep(0.5)
    print(f">> {BILIBILI_SUBTITLE_ATTEMPTS} 次请求没有本视频的字幕（跳过 {len(foreign)} 条其他视频的字幕）")
    return []


def get_transcript(video_url: str, cookies_from: str = None, cookies_file: str = None) -> Dict[str, Any]:
    """主入口：获取视频字幕并统一输出格式。

    cookies_from: yt-dlp --cookies-from-browser 的浏览器名（Windows 主 Chrome 通常不可用）。
    cookies_file: Netscape cookies 文件路径（推荐，见 login_utils.export_cookies）。
    B 站元数据与字幕均需登录态；未显式提供 cookies 且 .capture-profile
    可用时，预先导出临时 cookies（系统临时目录，finally 中删除）供全流程使用。
    """
    yt_id = extract_youtube_id(video_url)
    segments = None

    temp_cookies = None
    is_bili = ("bilibili.com" in video_url) or bool(re.search(r"BV\w+", video_url))
    profile_ready = (os.path.isdir(DEFAULT_PROFILE_DIR) and bool(os.listdir(DEFAULT_PROFILE_DIR)))
    if is_bili and not cookies_from and not cookies_file and profile_ready:
        try:
            temp_cookies = export_cookies()
            if has_login_cookie(temp_cookies):
                cookies_file = temp_cookies
                print(">> 已从 .capture-profile 自动导出登录态 cookies（临时文件，用完即删）")
            else:
                print(">> 专用配置无登录态，请先运行: python src/capture_frames.py --setup-profile")
        except Exception as e:
            print(f">> 自动导出 cookies 失败: {e}")
        if temp_cookies and not cookies_file:
            try:
                os.remove(temp_cookies)
            except OSError:
                pass
            temp_cookies = None

    try:
        def _cookie_args(extra):
            args = list(extra)
            if cookies_from:
                args.extend(["--cookies-from-browser", cookies_from])
            if cookies_file:
                args.extend(["--cookies", cookies_file])
            return args

        # 获取视频基础信息 (用 yt-dlp)
        cmd_info = [sys.executable, "-m", "yt_dlp", "-j", "--no-playlist"] + _cookie_args([]) + [video_url]
        print(f">> 正在拉取视频元数据...")
        info_proc = subprocess.run(cmd_info, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
        video_info = {}
        if info_proc.returncode == 0:
            try:
                video_info = json.loads(info_proc.stdout.splitlines()[0])
            except Exception:
                pass
        if not video_info:
            print(f">> 视频元数据获取失败: {(info_proc.stderr or '').strip()[-300:]}")

        # 策略 1: YouTube 专用 API (最快)
        if yt_id:
            try:
                print(f">> 尝试使用 youtube-transcript-api 抓取...")
                raw_segments = fetch_via_transcript_api(yt_id)
                segments = []
                for seg in raw_segments:
                    segments.append({
                        "start": format_hms(seg['start']),
                        "end": format_hms(seg['start'] + seg['duration']),
                        "text": seg['text'].replace('\n', ' ')
                    })
            except Exception as e:
                print(f">> youtube-transcript-api 失败: {e}")
                segments = None

        # 策略 2: B 站接口（需登录态，AI 字幕匿名不可见）
        if is_bili and cookies_file:
            try:
                print(">> 正在读取 B 站字幕接口...")
                segments = fetch_bilibili_subtitles(video_url, cookies_file)
            except Exception as e:
                print(f">> B 站字幕接口失败: {e}")

        # 策略 3: yt-dlp (B站和 YT 兜底)
        if not segments:
            try:
                segments = fetch_via_ytdlp(video_url, cookies_from, cookies_file)
            except ValueError as e:
                print(f"❌ 抓取失败: 该视频可能未提供字幕 ({e})")
                return None
            duration = video_info.get("duration")
            if is_bili and duration and not subtitle_fits_duration(segments, duration):
                print("❌ yt-dlp 取到的字幕与视频时长不符，可能属于其他视频，已丢弃")
                return None

        return {
            "video_url": video_url,
            "title": video_info.get("title", "Unknown Title"),
            "video_id": video_info.get("id") or video_id_from_url(video_url),
            "duration": video_info.get("duration", 0),
            "chapters": fetch_chapters(video_url, video_info),
            "segments": segments,
        }
    finally:
        if temp_cookies and os.path.exists(temp_cookies):
            os.remove(temp_cookies)
