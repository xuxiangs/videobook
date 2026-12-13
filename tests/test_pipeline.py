import json, os, re, sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import asr_transcript as asr
import capture_frames as cf
import common
import config
import course_assets as ca
import dump_transcript as dt
import library as lib
import make_corrected as mc
import post_process as pp
import plan_chunks as pc
import scraper
import verify_book as vb

ROOT = Path(__file__).resolve().parents[1]
GSE = mc.compile_rules(mc.load_dictionaries(["gse-course"]))


@pytest.mark.parametrize("ts,expected", [
    ("00:59:58.500", 3598), ("01:02:03", 3723), ("12:34", 754), ("7", 7),
])
def test_to_seconds_accepts_every_transcript_format(ts, expected):
    assert common.to_seconds(ts) == expected


def test_to_seconds_rejects_garbage_instead_of_returning_zero():
    with pytest.raises(ValueError):
        common.to_seconds("not a time")


@pytest.mark.parametrize("url,expected", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1", "dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ?si=x", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/live/dQw4w9WgXcQ?feature=share", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.bilibili.com/video/BV1xx411c7mD/", "BV1xx411c7mD"),
    ("https://www.bilibili.com/video/BV1xx411c7mD/?p=3&t=9", "BV1xx411c7mD_p3"),
    ("BV1xx411c7mD_p2", "BV1xx411c7mD_p2"),
    ("https://example.com/video", None),
])
def test_video_id_from_url(url, expected):
    assert common.video_id_from_url(url) == expected


def test_coverage_report_finds_a_gap_the_tail_check_misses():
    segs = [{"start": "00:00:00", "end": "00:10:00"}, {"start": "00:40:00", "end": "01:00:00"}]
    report = common.coverage_report(segs, 3600)
    assert report["tail"] == 1.0 and report["gaps"] == [["00:10:00", "00:40:00"]]
    assert report["speech"] == pytest.approx(0.5)


def test_vtt_timestamps_pass_the_coverage_guard(tmp_path):
    vtt = tmp_path / "a.vtt"
    vtt.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:05.000\nhello\n\n"
                   "00:59:50.000 --> 00:59:58.500\nend\n", encoding="utf-8")
    segs = scraper.convert_vtt_to_json(str(vtt))
    assert segs[-1] == {"start": "00:59:50", "end": "00:59:58", "text": "end"}
    assert dt.check_coverage(segs, 3600)["tail"] > 0.99


def test_vtt_rolling_captions_are_not_repeated(tmp_path):
    vtt = tmp_path / "a.vtt"
    vtt.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nfirst line\n\n"
                   "00:00:02.000 --> 00:00:02.010\nfirst line\n\n"
                   "00:00:02.010 --> 00:00:04.000\nfirst line\nsecond line\n", encoding="utf-8")
    assert [s["text"] for s in scraper.convert_vtt_to_json(str(vtt))] == ["first line", "second line"]


def test_srt_timestamps_are_normalized(tmp_path):
    srt = tmp_path / "a.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:05,500\nhello\n", encoding="utf-8")
    assert scraper.convert_srt_to_json(str(srt)) == [
        {"start": "00:00:01", "end": "00:00:05", "text": "hello"}]


def run_dump(result, tmp_path):
    with mock.patch.object(dt, "get_transcript", return_value=result), \
         mock.patch.object(dt, "get_video_dir", return_value=str(tmp_path)), \
         mock.patch.object(sys, "argv", ["dump", "https://youtu.be/x"]):
        dt.main()


def test_unknown_duration_fails_closed(tmp_path):
    segs = [{"start": "00:00:01", "end": "00:00:10", "text": "only ten seconds"}]
    with pytest.raises(SystemExit) as exit_info:
        run_dump({"video_id": "x", "title": "t", "duration": 0, "chapters": [], "segments": segs}, tmp_path)
    assert exit_info.value.code == 3
    assert not (tmp_path / "transcript.json").exists()


def test_metadata_failure_keeps_the_real_video_id():
    failed = NS(returncode=1, stdout="", stderr="HTTP 412")
    segs = [{"start": "00:00:01", "end": "00:00:10", "text": "x"}]
    with mock.patch.object(scraper.subprocess, "run", return_value=failed), \
         mock.patch.object(scraper, "fetch_via_ytdlp", return_value=segs), \
         mock.patch.object(scraper, "fetch_chapters", return_value=[]), \
         mock.patch.object(scraper, "DEFAULT_PROFILE_DIR", "/nonexistent"):
        result = scraper.get_transcript("https://www.bilibili.com/video/BV1xx411c7mD/?p=2")
    assert result["video_id"] == "BV1xx411c7mD_p2"


def fake_bilibili(tmp_path, responses):
    """Stub the Bilibili endpoints: `responses` are the successive subtitle lists."""
    cookies = tmp_path / "c.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    replies = iter(responses)

    class Opener:
        def open(self, *_args, **_kwargs):
            payload = json.dumps({"data": {"subtitle": {"subtitles": next(replies)}}}).encode("utf-8")
            return mock.MagicMock(__enter__=lambda s: NS(read=lambda: payload), __exit__=lambda *a: False)

    def http_json(url):
        if "web-interface/view" in url:
            return {"data": {"aid": 111, "cid": 7, "duration": 100, "pages": [{"cid": 7, "duration": 100}]}}
        if "short" in url:
            return {"body": [{"from": 1.5, "to": 4.2, "content": " 第一句 "}, {"from": 5, "to": 6, "content": " "}]}
        return {"body": [{"from": 1.5, "to": 4.2, "content": " 第一句 "}, {"from": 5, "to": 99, "content": "末句"}]}

    return str(cookies), Opener, http_json


OWN_AI = {"lan": "ai-zh", "subtitle_url": "//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/1117abcdef?auth_key=1"}
FOREIGN_AI = {"lan": "ai-zh", "subtitle_url": "//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/2228abcdef?auth_key=1"}
CC_FULL = {"lan": "zh-Hans", "subtitle_url": "//aisubtitle.hdslb.com/bfs/subtitle/full.json"}
CC_SHORT = {"lan": "zh-Hans", "subtitle_url": "//aisubtitle.hdslb.com/bfs/subtitle/short.json"}


def bilibili_subtitles(tmp_path, responses):
    cookies, opener, http_json = fake_bilibili(tmp_path, responses)
    with mock.patch.object(scraper.urllib.request, "build_opener", return_value=opener()), \
         mock.patch.object(scraper, "_http_json", side_effect=http_json), \
         mock.patch.object(scraper.time, "sleep"):
        return scraper.fetch_bilibili_subtitles("https://www.bilibili.com/video/BV1xx411c7mD/", cookies)


def test_own_ai_subtitle_survives_empty_and_foreign_responses(tmp_path):
    segs = bilibili_subtitles(tmp_path, [[], [FOREIGN_AI], [], [OWN_AI]])
    assert segs[0] == {"start": "00:00:01", "end": "00:00:04", "text": "第一句"}


def test_foreign_subtitles_are_never_returned(tmp_path):
    attempts = scraper.BILIBILI_SUBTITLE_ATTEMPTS
    assert bilibili_subtitles(tmp_path, [[FOREIGN_AI], [CC_SHORT]] * attempts) == []


def test_cc_subtitle_needs_a_matching_duration(tmp_path):
    assert bilibili_subtitles(tmp_path, [[CC_SHORT], [CC_FULL]])[-1]["end"] == "00:01:39"


def test_no_subtitle_after_every_empty_attempt(tmp_path):
    assert bilibili_subtitles(tmp_path, [[]] * scraper.BILIBILI_SUBTITLE_ATTEMPTS) == []


def test_ytdlp_subtitle_of_the_wrong_length_is_discarded():
    info = NS(returncode=0, stdout=json.dumps({"id": "BV1xx411c7mD", "duration": 4000}), stderr="")
    wrong = [{"start": "00:00:01", "end": "00:26:29", "text": "别的视频"}]
    with mock.patch.object(scraper.subprocess, "run", return_value=info), \
         mock.patch.object(scraper, "fetch_via_ytdlp", return_value=wrong), \
         mock.patch.object(scraper, "DEFAULT_PROFILE_DIR", "/nonexistent"):
        assert scraper.get_transcript("https://www.bilibili.com/video/BV1xx411c7mD/") is None


def test_every_ytdlp_call_targets_one_video():
    with mock.patch.object(scraper.subprocess, "run",
                           return_value=NS(returncode=1, stdout="", stderr="")) as run:
        with pytest.raises(ValueError):
            scraper.fetch_via_ytdlp("https://www.youtube.com/watch?v=abc&list=PL1")
    assert all("--no-playlist" in call.args[0] for call in run.call_args_list)


def test_rechunk_keeps_spaces_between_latin_words():
    words = ("The quick brown fox jumps over the lazy dog and then runs into "
             "Claude Code again today").split()
    tokens = [NS(word=" " + w, start=i * .4, end=(i + 1) * .4) for i, w in enumerate(words)]
    chunks = asr.rechunk(NS(text=" ".join(words), start=0, end=8), tokens)
    assert " ".join(c["text"] for c in chunks) == " ".join(words)


def test_rechunk_keeps_chinese_contiguous():
    tokens = [NS(word=ch, start=i, end=i + 1) for i, ch in enumerate("这是一段没有空格的中文" * 8)]
    chunks = asr.rechunk(NS(text="这是一段没有空格的中文" * 8, start=0, end=88), tokens)
    assert all(" " not in c["text"] for c in chunks)


def test_asr_ids_and_urls_keep_the_part():
    assert asr.norm_id("https://www.bilibili.com/video/BV1xx411c7mD/?p=2") == "BV1xx411c7mD_p2"
    assert asr.video_url_of("BV1xx411c7mD_p2") == "https://www.bilibili.com/video/BV1xx411c7mD?p=2"
    assert asr.video_url_of("dQw4w9WgXcQ") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_failed_metadata_fetch_is_not_cached(tmp_path):
    (tmp_path / "_info.json").write_text("", encoding="utf-8")
    fetched = NS(stdout=json.dumps({"title": "T", "duration": 60}))
    with mock.patch.object(asr, "session_cookies") as cookies, \
         mock.patch.object(asr.subprocess, "run", return_value=fetched) as run:
        cookies.return_value.__enter__.return_value = None
        assert asr.fetch_meta(str(tmp_path), "u")["title"] == "T"
        assert asr.fetch_meta(str(tmp_path), "u")["title"] == "T"
    assert run.call_count == 1


def test_session_cookies_are_deleted_after_use(tmp_path):
    cookie = tmp_path / "c.txt"
    cookie.write_text("x\tSESSDATA\ty\n", encoding="utf-8")
    with mock.patch("login_utils.export_cookies", return_value=str(cookie)):
        with asr.session_cookies() as path:
            assert path == str(cookie) and cookie.exists()
    assert not cookie.exists()


def test_multi_part_capture_urls():
    shot = cf.shots_spec(["00:00:10"], "bilibili", "BV1xx411c7mD_p2")[0]
    assert "bvid=BV1xx411c7mD&page=2&t=10" in shot[2]
    assert shot[3] == "https://www.bilibili.com/video/BV1xx411c7mD/?p=2&t=10"
    assert "page=" not in cf.build_url("bilibili", "BV1xx411c7mD", 10)


class FakeShotPage:
    """Stands in for a playwright page; writes a screenshot of the given byte sizes."""

    def __init__(self, sizes, failing=False):
        self.sizes, self.failing = list(sizes), failing

    def goto(self, *a, **k): pass
    def wait_for_selector(self, *a, **k): pass
    def wait_for_timeout(self, *a): pass
    def add_style_tag(self, **k): pass

    def evaluate(self, *a):
        if self.failing:
            raise RuntimeError("loadeddata timeout")
        return [1920, 1080]

    def locator(self, _selector):
        return NS(screenshot=lambda path: Path(path).write_bytes(b"x" * self.sizes.pop(0)))


def test_blank_frame_is_discarded_after_retry(tmp_path):
    assert cf._shoot(FakeShotPage([10, 10]), 5, "shot", str(tmp_path), ["u"]) is False
    assert not (tmp_path / "shot.png").exists()


def test_retry_keeps_a_good_second_frame(tmp_path):
    assert cf._shoot(FakeShotPage([10, 50000]), 5, "shot", str(tmp_path), ["u"]) is True
    assert (tmp_path / "shot.png").stat().st_size == 50000


def test_seek_failure_skips_only_that_frame(tmp_path):
    assert cf._shoot(FakeShotPage([], failing=True), 5, "shot", str(tmp_path), ["u"]) is False


def test_slide_audit_rejects_an_unparsed_deck(tmp_path):
    book = tmp_path / "book.md"
    book.write_text("# t\n", encoding="utf-8")
    assert ca.audit(str(book), str(tmp_path)) == 1
    (tmp_path / "slides.json").write_text("[]", encoding="utf-8")
    assert ca.audit(str(book), str(tmp_path)) == 1


def test_pdf_page_range_becomes_auditable_slides(tmp_path):
    import pypdfium2 as pdfium
    deck = tmp_path / "deck.pdf"
    pdf = pdfium.PdfDocument.new()
    for _ in range(4):
        pdf.new_page(842, 595)
    pdf.save(str(deck))
    pdf.close()
    assert ca.import_pdf_deck(str(deck), "2-3", str(tmp_path), 1, False) == 2
    assert [p.name for p in sorted((tmp_path / "slides").iterdir())] == ["slide_001.png", "slide_002.png"]
    book = tmp_path / "book.md"
    book.write_text("![a](images/slide_001.png)\n\n![b](images/slide_002.png)\n", encoding="utf-8")
    assert ca.audit(str(book), str(tmp_path)) == 0


def test_pdf_page_range_is_checked(tmp_path):
    import pypdfium2 as pdfium
    deck = tmp_path / "deck.pdf"
    pdf = pdfium.PdfDocument.new()
    pdf.new_page(842, 595)
    pdf.save(str(deck))
    pdf.close()
    with pytest.raises(SystemExit):
        ca.import_pdf_deck(str(deck), "2-3", str(tmp_path), 1, False)


def test_pdf_text_folds_kangxi_radicals_and_escapes_markup():
    fragment = ca.pdf_page_fragment("为什么要用 GPU？\n⼀胜 <⼤量> 计算\n\n")
    assert ca.slide_title(fragment) == "为什么要用 GPU？"
    assert "一胜 &lt;大量&gt; 计算" in fragment


@pytest.mark.parametrize("text", [
    "这个价格上涨了", "外部接口要稳定", "地铁一号线", "这次流感很严重",
    "delegate and navigate", "use sqrt here", "cloud computing", "INSERT INTO t", "LIMIT 10",
])
def test_no_dictionary_leaves_ordinary_text_alone(text):
    assert mc.correct(text) == text


@pytest.mark.parametrize("text", ["INSERT INTO t", "LIMIT 10", "STATIC method", "use sqrt here",
                                  "excellent reaction", "securing the server"])
def test_dictionary_keys_do_not_match_inside_words(text):
    assert mc.correct(text, GSE) == text


def test_dictionary_still_matches_next_to_chinese():
    assert mc.correct("用GBT写代码", GSE) == "用ChatGPT写代码"


def test_replacement_output_is_not_rewritten():
    rules = mc.compile_rules({"foo": "bar", "bar": "baz"})
    assert mc.correct("foo bar", rules) == "bar baz"


def test_committed_dictionary_is_the_original_term_set():
    assert len(mc.load_dictionaries(["gse-course"])) == 839


@pytest.mark.parametrize("text,expected", [
    ("我们来看看这个例子", "我们来看看这个例子"), ("大家想想", "大家想想"),
    ("我我我觉得", "我觉得"), ("看看看这里", "看这里"), ("他太太来了", "他太太来了"),
])
def test_stutter_keeps_normal_reduplication(text, expected):
    assert mc.correct(text) == expected


def run_corrected(base, *argv):
    with mock.patch.object(mc, "BASE", str(base)), mock.patch.object(sys, "argv", ["mc", *argv]):
        mc.main()


def test_refused_overwrite_writes_no_audit_report(tmp_path):
    video = tmp_path / "output" / "vid"
    video.mkdir(parents=True)
    segs = [{"start": "00:00:01", "end": "00:00:02", "text": "hello world"}]
    (video / "transcript.json").write_text(json.dumps({"segments": segs}), encoding="utf-8")
    (video / "transcript.corrected.txt").write_text("[00:00:01] human edit\n", encoding="utf-8")
    proposal = tmp_path / "p.json"
    proposal.write_text(json.dumps({"source_sha256": mc.source_hash(segs), "edits": []}), encoding="utf-8")
    with pytest.raises(SystemExit):
        run_corrected(tmp_path, "vid", "--edits", str(proposal))
    assert (video / "transcript.corrected.txt").read_text(encoding="utf-8") == "[00:00:01] human edit\n"
    assert not (video / "transcript.corrections.json").exists()


def test_corrected_requires_explicit_targets(tmp_path):
    with pytest.raises(SystemExit):
        run_corrected(tmp_path)


def lecture(minutes=60, chapters=()):
    segs = [{"start": common.format_hms(m * 60), "end": common.format_hms(m * 60 + 50),
             "text": "讲解内容" * 10} for m in range(minutes)]
    return {"duration": minutes * 60, "chapters": list(chapters), "segments": segs}


def test_chunks_cover_the_whole_transcript_once(tmp_path):
    plan = pc.write_plan(str(tmp_path), lecture(), 15)
    assert len(plan) == 4 and sum(p["segments"] for p in plan) == 60
    assert plan[0]["start"] == "00:00:00" and plan[-1]["end"] == "01:00:00"
    assert (tmp_path / "chunks" / "chunk_04.txt").exists()


def test_chunks_prefer_chapter_starts(tmp_path):
    chapters = [{"start": "00:00:00", "title": "A"}, {"start": "00:20:00", "title": "B"},
                {"start": "00:21:00", "title": "too close"}, {"start": "00:40:00", "title": "C"}]
    plan = pc.write_plan(str(tmp_path), lecture(chapters=chapters), 15)
    assert [p["start"] for p in plan] == ["00:00:00", "00:20:00", "00:40:00"]
    assert plan[1]["chapters"] == ["B", "too close"]


def test_merge_requires_every_planned_draft(tmp_path):
    pc.write_plan(str(tmp_path), lecture(30), 15)
    with pytest.raises(SystemExit):
        pc.merge_drafts(str(tmp_path), force=False)
    for name in ("chunk_01", "chunk_02"):
        (tmp_path / "drafts" / f"{name}.md").write_text(f"## {name}\n", encoding="utf-8")
    assert pc.merge_drafts(str(tmp_path), force=False) == 2
    assert (tmp_path / "book.md").read_text(encoding="utf-8") == "## chunk_01\n\n## chunk_02\n"
    with pytest.raises(SystemExit):
        pc.merge_drafts(str(tmp_path), force=False)


def write_frame(path, color="#336699", label="frame"):
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1280, 720), color)
    ImageDraw.Draw(image).text((40, 40), label, fill="white")
    image.save(path)


def book_with(body):
    return f"# 书名\n\n<!--TOC-->\n\n{body}\n"


def test_fidelity_accepts_a_full_book():
    source = lecture()
    body = "\n\n".join(f"*(参考时间: {m:02d}:00)*\n\n" + "讲解内容" * 30 for m in range(0, 60, 5))
    assert vb.check_fidelity(book_with(body), source) == ([], [])


def test_fidelity_flags_a_summary():
    _, warnings = vb.check_fidelity(book_with("*(参考时间: 00:00)*\n\n很短的摘要。"), lecture())
    assert any("summary" in w for w in warnings)
    assert any("second half" in w for w in warnings)
    assert any("no time reference covers" in w for w in warnings)


def test_fidelity_flags_a_compressed_second_half():
    first = "\n\n".join(f"*(参考时间: {m:02d}:00)*\n\n" + "讲解内容" * 10 for m in range(0, 30, 5))
    second = "\n\n".join(f"*(参考时间: {m:02d}:00)*\n\n很短。" for m in range(30, 60, 5))
    _, warnings = vb.check_fidelity(book_with(first + "\n\n" + second), lecture())
    assert any("compression" in w for w in warnings)


def test_fidelity_rejects_timestamps_past_the_end():
    errors, _ = vb.check_fidelity(book_with("![x](SCREENSHOT:02:00:00)"), lecture())
    assert any("past the video end" in e for e in errors)


def test_time_anchors_read_every_reference_form():
    book = ("*(参考时间：01:15)*\n\n![a](SCREENSHOT:00:00:10)\n\n"
            "![b](SLIDE:3@00:00:20)\n\n![c](images/shot_00_00_30.png)\n")
    assert [sec for _, sec in vb.time_anchors(book)] == [75, 10, 20, 30]


def test_structure_reports_markers_images_and_toc(tmp_path):
    book = "# 书名\n\n## 目录\n\n1. [旧](#old)\n\n## 第一章\n\n![a](SCREENSHOT:00:00:01)\n\n![b](images/no.png)\n"
    (tmp_path / "book.md").write_text(book, encoding="utf-8")
    errors, _ = vb.check_structure(book, str(tmp_path))
    joined = " ".join(errors)
    for expected in ("unresolved marker", "missing image", "table of contents", "book.html"):
        assert expected in joined


def test_style_flags_lists_and_stock_phrases():
    bullets = "\n".join(f"- 要点 {i}" for i in range(10))
    assert any("list items" in w for w in vb.check_style(bullets + "\n\n一段话。\n"))
    assert any("值得注意的是" in w for w in vb.check_style("值得注意的是，" * 3))
    assert vb.check_style("这是一段连贯的正文。\n\n下一段继续展开。\n") == []


def test_images_flag_duplicates_and_black_frames(tmp_path):
    write_frame(tmp_path / "a.png", label="one")
    write_frame(tmp_path / "b.png", label="one")
    write_frame(tmp_path / "c.png", color="#000000", label="")
    images = [("", str(tmp_path / n)) for n in ("a.png", "b.png", "c.png")]
    warnings = vb.check_images(images)
    assert any("b.png looks the same as a.png" in w for w in warnings)
    assert any("c.png is nearly black" in w for w in warnings)


def test_contact_sheet_numbers_every_image(tmp_path):
    book = ""
    for index in range(25):
        name = f"images/shot_00_00_{index:02d}.png"
        write_frame(tmp_path / name, label=str(index))
        book += f"![图 {index}]({name})\n\n"
    images = vb.book_images(book, str(tmp_path))
    assert len(vb.write_contact_sheets(images, str(tmp_path))) == 2
    key = (tmp_path / "review" / "sheets.txt").read_text(encoding="utf-8").splitlines()
    assert len(key) == 25 and key[24].startswith("#25\t")


@pytest.mark.parametrize("prompt,copy", [("stitcher_system.md", "stitcher-prompt.md"),
                                         ("book_style.md", "book-style.md")])
def test_prompt_copies_are_synchronized(prompt, copy):
    canonical = (ROOT / "prompts" / prompt).read_text(encoding="utf-8")
    reference = ROOT / ".agents" / "skills" / "videobook" / "references" / copy
    assert canonical.strip() in reference.read_text(encoding="utf-8")


def test_verify_command_can_skip_the_transcript(tmp_path, capsys):
    video = write_finished_book(tmp_path, FULL_BODY)
    (video / "transcript.json").unlink()
    with pytest.raises(SystemExit):
        run_verify(tmp_path)
    run_verify(tmp_path, "--no-transcript")
    assert "0 error(s)" in capsys.readouterr().out


def run_asr(tmp_path, *argv):
    """Run the ASR command with a stub engine; return the audio lengths it was given."""
    clips = []

    def transcribe(clip, **_kwargs):
        clips.append(len(clip) // asr.SR)
        return iter([NS(text="正文", start=0.0, end=float(len(clip) // asr.SR), words=None)]), NS()

    engine = NS(WhisperModel=lambda *a, **k: NS(transcribe=transcribe),
                decode_audio=lambda *a, **k: bytes(600 * asr.SR))
    meta = {"title": "t", "duration": 600.0, "chapters": []}
    with mock.patch.dict(sys.modules, {"faster_whisper": engine,
                                       "ctranslate2": NS(get_cuda_device_count=lambda: 0)}), \
         mock.patch.object(asr, "get_video_dir", return_value=str(tmp_path)), \
         mock.patch.object(asr, "ensure_audio", return_value="audio"), \
         mock.patch.object(asr, "fetch_meta", return_value=meta), \
         mock.patch.object(asr, "setup_cuda_dlls"), \
         mock.patch.object(sys, "argv", ["asr", "BV1xx411c7mD", *argv]):
        asr.main()
    return clips


def test_full_run_after_a_sample_starts_from_the_beginning(tmp_path):
    assert run_asr(tmp_path, "--sample-start", "60", "--sample-dur", "120") == [120]
    assert (tmp_path / "_asr_sample.jsonl").exists()
    assert not (tmp_path / "_asr_progress.jsonl").exists()
    assert run_asr(tmp_path) == [600]
    assert json.loads((tmp_path / "transcript.json").read_text(encoding="utf-8"))["coverage"]["tail"] == 1.0


def test_sample_keeps_existing_progress_for_resume(tmp_path):
    progress = tmp_path / "_asr_progress.jsonl"
    progress.write_text(json.dumps({"start": 0, "end": 300, "text": "已转写"}) + "\n", encoding="utf-8")
    before = progress.read_text(encoding="utf-8")
    run_asr(tmp_path, "--sample-start", "60", "--sample-dur", "120")
    assert progress.read_text(encoding="utf-8") == before
    assert run_asr(tmp_path) == [300]


def write_finished_book(root, body):
    video = root / "vid"
    video.mkdir()
    (video / "transcript.json").write_text(json.dumps(lecture(), ensure_ascii=False), encoding="utf-8")
    write_frame(video / "images" / "shot_00_30_00.png")
    book = video / "book.md"
    book.write_text(book_with(body), encoding="utf-8")
    pp.process_markdown("https://www.bilibili.com/video/BV1xx411c7mD/", str(book))
    return video


def run_verify(root, *argv):
    with mock.patch.object(vb, "OUTPUT_DIR", str(root)), \
         mock.patch.object(sys, "argv", ["verify", "vid", *argv]):
        vb.main()


FULL_BODY = "\n\n".join(f"## 第 {m} 章\n\n*(参考时间: {m:02d}:00)*\n\n" + "讲解内容" * 30 for m in range(0, 60, 5))


def test_verify_command_passes_a_finished_book(tmp_path, capsys):
    video = write_finished_book(tmp_path, FULL_BODY + "\n\n![图](images/shot_00_30_00.png)")
    run_verify(tmp_path, "--strict", "--contact-sheet")
    assert "0 error(s), 0 warning(s), 1 image(s)" in capsys.readouterr().out
    assert (video / "review" / "sheet_01.png").exists()


def test_verify_command_fails_on_an_unresolved_marker(tmp_path):
    write_finished_book(tmp_path, FULL_BODY + "\n\n![图](SCREENSHOT:00:30:00)")
    with pytest.raises(SystemExit) as exit_info:
        run_verify(tmp_path)
    assert exit_info.value.code == 1


def test_plan_command_writes_chunks_and_merges(tmp_path, capsys):
    video = tmp_path / "vid"
    video.mkdir()
    (video / "transcript.json").write_text(json.dumps(lecture(30)), encoding="utf-8")
    with mock.patch.object(pc, "OUTPUT_DIR", str(tmp_path)), \
         mock.patch.object(sys, "argv", ["plan", "vid"]):
        pc.main()
    assert "2 chunk(s)" in capsys.readouterr().out
    assert (video / "chunks" / "plan.json").exists()


def test_audio_decoding_works_with_the_installed_libraries(tmp_path):
    import wave
    import faster_whisper
    path = tmp_path / "tone.wav"
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(asr.SR)
        f.writeframes(b"\x00\x10" * asr.SR)
    assert len(faster_whisper.decode_audio(str(path), sampling_rate=asr.SR)) == asr.SR


def make_book(root, book_id, title="第一讲"):
    folder = root / book_id
    folder.mkdir(parents=True)
    (folder / "book.md").write_text(f"# {title}\n", encoding="utf-8")
    (folder / "book.html").write_text("<html></html>", encoding="utf-8")
    (folder / "transcript.json").write_text(json.dumps(
        {"video_url": "https://www.bilibili.com/video/BV1/", "duration": 3725, "title": "原标题"}), encoding="utf-8")
    return folder


def test_filing_moves_the_book_and_it_can_still_be_found_by_id(tmp_path):
    make_book(tmp_path, "BV1")
    target = lib.file_book("BV1", "demo-course", "01-intro", root=str(tmp_path),
                           course_title="演示课程", topic="系统", order="1", speaker="讲者")
    assert not (tmp_path / "BV1").exists()
    assert config.book_dir("BV1", str(tmp_path)) == target
    assert list(config.all_books(str(tmp_path))) == [("BV1", target)]
    lecture = json.loads((Path(target) / "lecture.json").read_text(encoding="utf-8"))
    assert lecture["title"] == "第一讲" and lecture["duration"] == 3725 and lecture["order"] == "1"


def test_a_new_book_starts_at_the_top_level(tmp_path):
    assert config.book_dir("BVnew", str(tmp_path)) == str(tmp_path / "BVnew")


def test_later_lectures_reuse_the_course_details(tmp_path):
    make_book(tmp_path, "BV1")
    make_book(tmp_path, "BV2")
    lib.file_book("BV1", "demo", "01", root=str(tmp_path), course_title="演示", topic="系统")
    lib.file_book("BV2", "demo", "02", root=str(tmp_path))
    meta = json.loads((tmp_path / "demo" / "course.json").read_text(encoding="utf-8"))
    assert meta == {"title": "演示", "topic": "系统"}


def test_new_course_needs_a_title(tmp_path):
    make_book(tmp_path, "BV1")
    with pytest.raises(SystemExit):
        lib.file_book("BV1", "demo", "01", root=str(tmp_path))
    assert (tmp_path / "BV1").exists()


@pytest.mark.parametrize("course,slug", [("演示", "01"), ("demo", "Intro Lecture"), ("../up", "01"), ("demo", "a/b")])
def test_folder_names_are_validated(tmp_path, course, slug):
    make_book(tmp_path, "BV1")
    with pytest.raises(SystemExit):
        lib.file_book("BV1", course, slug, root=str(tmp_path), course_title="t")
    assert (tmp_path / "BV1").exists()


def test_filing_never_overwrites_another_lecture(tmp_path):
    make_book(tmp_path, "BV1")
    make_book(tmp_path, "BV2")
    lib.file_book("BV1", "demo", "01", root=str(tmp_path), course_title="演示")
    with pytest.raises(SystemExit):
        lib.file_book("BV2", "demo", "01", root=str(tmp_path))
    assert (tmp_path / "BV2").exists()


def test_refiling_updates_details_in_place(tmp_path):
    make_book(tmp_path, "BV1")
    target = lib.file_book("BV1", "demo", "01", root=str(tmp_path), course_title="演示")
    assert lib.file_book("BV1", "demo", "01", root=str(tmp_path), speaker="讲者") == target
    assert json.loads((Path(target) / "lecture.json").read_text(encoding="utf-8"))["speaker"] == "讲者"


def test_lectures_sort_naturally():
    orders = ["G.1", "10", "1.10", "2.1", "1.2", "W.1"]
    assert sorted(orders, key=lib.natural_key) == ["1.2", "1.10", "2.1", "10", "G.1", "W.1"]


def test_bookshelf_groups_by_topic_and_escapes_titles(tmp_path):
    make_book(tmp_path, "BV1", title="a <b> & c")
    make_book(tmp_path, "BV2", title="未整理")
    lib.file_book("BV1", "demo", "01", root=str(tmp_path), course_title="演示", topic="系统", order="1")
    html = Path(lib.build_index(str(tmp_path))).read_text(encoding="utf-8")
    assert "a &lt;b&gt; &amp; c" in html and "<b>" not in html
    assert 'href="demo/01/book.html"' in html and 'href="BV2/book.html"' in html
    assert html.index("系统") < html.index(lib.UNSORTED)
    assert "01:02:05" in html


def test_corrected_transcript_finds_a_filed_book(tmp_path):
    root = tmp_path / "output"
    folder = make_book(root, "BV1")
    segs = [{"start": "00:00:01", "end": "00:00:02", "text": "你好世界"}]
    (folder / "transcript.json").write_text(json.dumps({"segments": segs}, ensure_ascii=False), encoding="utf-8")
    target = lib.file_book("BV1", "demo", "01", root=str(root), course_title="演示")
    run_corrected(tmp_path, "BV1")
    assert (Path(target) / "transcript.corrected.txt").exists()
    assert not (root / "BV1").exists()
