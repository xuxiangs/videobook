# Modified for this project on 2026-10-30: optional domain dictionaries, safer matching.
"""由 transcript.json 生成 AI 修正版字幕对照稿 transcript.corrected.txt。

原则（用户约定）：逐段保留讲师原始字词与顺序，不合并、不改写为书面语；
仅做两类修改——(1) ASR 错词替换（--dict 选择的领域词典，默认不替换）；
(2) 口癖清理（纯语气词整段删除、句尾语气词剥离、单字口吃叠词折叠）。

用法: python src/make_corrected.py <video_id> [<video_id> ...] | --all [--dict NAME]
可选 --edits <corrections.json>：AI 校订提案作为词典之后的第二遍叠加应用
（逐条校验段号/原文/类别/理由/变更比例，源哈希防错版），并产出审计报告
transcript.corrections.json；不传 --edits 时行为与旧版完全一致。
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import sys

from common import format_hms, to_seconds
from config import all_books, book_dir

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICT_DIR = os.path.join(BASE, "data", "corrections")


def load_dictionaries(names):
    """合并 data/corrections/ 下的领域词典（{分组: {错词: 正确词}}），后者覆盖前者。"""
    merged = {}
    for name in names:
        path = name if os.path.isfile(name) else os.path.join(DICT_DIR, name + ".json")
        with open(path, encoding="utf-8") as f:
            for terms in json.load(f).values():
                merged.update(terms)
    return merged


def compile_rules(mapping: dict):
    """把词典编译成单次替换规则：长词优先，替换结果不会被后面的词条再次改写。

    以字母或数字开头、结尾的词条加边界，避免改坏更长的单词（如 INSERT 里的 SERT）；
    紧贴中文的写法（如「用GBT写」）仍能匹配。空词典返回 None。
    """
    if not mapping:
        return None

    def pattern(key):
        left = r"(?<![A-Za-z0-9])" if key[0].isascii() and key[0].isalnum() else ""
        right = r"(?![A-Za-z0-9])" if key[-1].isascii() and key[-1].isalnum() else ""
        return left + re.escape(key) + right

    regex = re.compile("|".join(pattern(k) for k in sorted(mapping, key=len, reverse=True)))
    return regex, mapping


# 整段即为口癖 -> 删除该段
FILLER_ONLY = {"呃", "嗯", "啊", "哦", "啧", "哎", "哎呀", "哈哈", "哈哈哈", "嘿嘿",
               "对", "对吧", "对啊", "好啊", "好", "好的", "然后", "任何", "额",
               "anyway", "Anyway", "ANYWAY", "呃呃", "嗯嗯", "啊哈", "呜", "喂", "yes", "no"}

# 句尾口癖 -> 剥离
TAIL_FILLER = re.compile(r"(?:对吧|对不对|是吧|是不是|嘛|呀|哦|呃|嗯|哈哈|哈|啊|呢)+$")

# 单字口吃叠词折叠：我我我->我 等
STUTTER = re.compile(r"(我|你|他|它|就|是|有|啊|呃|嗯|对|但|那|这|也|都|还|又|再|很|会|要|把|被|使)\1+")
# 这些字的二叠是正常汉语（看看、想想、等等、太太），三叠以上才算口吃
REDUPLICABLE = re.compile(r"(去|来|太|想|说|看|做|搞|弄|写|读|问|答|学|教|玩|用|给|让|等)\1{2,}")


def correct(text: str, rules=None):
    if rules:
        regex, mapping = rules
        text = regex.sub(lambda m: mapping[m.group(0)], text)
    text = text.replace("呃", "").replace("嗯", "")
    text = STUTTER.sub(r"\1", text)
    text = REDUPLICABLE.sub(r"\1", text)
    text = TAIL_FILLER.sub("", text).strip()
    return text


# ─────────────────────────────────────────────
# AI 校订提案校验层（叠加在词典之后的第二遍，思想借鉴 PR#1，保持词典与口癖清理不变）
# AI 提交 corrections.json：每条含 segment_index / original / replacement /
# category / reason；脚本校验后应用并产出审计报告 transcript.corrections.json。
# ─────────────────────────────────────────────

CATEGORIES = {"proper_noun", "technical_term", "transcription", "punctuation", "segmentation"}


def source_hash(segments) -> str:
    """transcript.json segments 的指纹，防止校订提案基于错误版本。"""
    canonical = json.dumps(segments, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def apply_ai_edits(segments, baseline: dict, proposal: dict, allow_large: bool = False):
    """把 AI 提案应用到词典之后的基线文本上。baseline: {segment_index: text}。

    校验：源哈希一致、段号合法且不重复、段未被口癖清理删除、original 与基线逐字
   一致、replacement 非空单行、category/reason 必填、大幅修改默认拒绝。
    返回 (applied: {index: new_text}, report: [edit+change_ratio])。"""
    if proposal.get("source_sha256") != source_hash(segments):
        raise ValueError("source_sha256 不匹配：请基于当前 transcript.json 重新生成提案")
    applied, report, seen = {}, [], set()
    for edit in proposal.get("edits", []):
        idx = edit.get("segment_index")
        if type(idx) is not int or not 0 <= idx < len(segments) or idx in seen:
            raise ValueError(f"segment_index 非法或重复: {idx!r}")
        seen.add(idx)
        if idx not in baseline:
            raise ValueError(f"段 {idx} 已被口癖清理删除，不允许校订")
        cur = baseline[idx]
        if edit.get("original") != cur:
            raise ValueError(f"段 {idx} original 与词典处理后的基线文本不一致")
        rep = edit.get("replacement")
        if not isinstance(rep, str) or not rep.strip() or "\n" in rep or "\r" in rep:
            raise ValueError(f"段 {idx}: 禁止删除、空替换或多行替换")
        if edit.get("category") not in CATEGORIES or not str(edit.get("reason", "")).strip():
            raise ValueError(f"段 {idx}: 必须给出合法 category 与非空 reason")
        ratio = 1 - difflib.SequenceMatcher(None, cur, rep).ratio()
        if len(cur) >= 40 and ratio > 0.4 and not allow_large:
            raise ValueError(f"段 {idx}: 大幅修改({ratio:.0%})，人工确认后加 --allow-large-edits")
        applied[idx] = rep
        if rep != cur:
            report.append({**edit, "change_ratio": round(ratio, 4)})
    return applied, report


def main():
    ap = argparse.ArgumentParser(description="生成 AI 修正版字幕对照稿")
    ap.add_argument("video_id", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dict", action="append", default=[], metavar="NAME",
                    help="领域词典：data/corrections/<NAME>.json 或 JSON 路径，可重复；默认不做词典替换")
    ap.add_argument("--edits", metavar="JSON",
                    help="AI 校订提案 corrections.json（叠加在词典之后，仅限单个视频）")
    ap.add_argument("--allow-large-edits", action="store_true",
                    help="允许提案中逐条人工确认过的大幅修改")
    ap.add_argument("--force", action="store_true",
                    help="确认覆盖已存在的 transcript.corrected.txt（其中可能含人工/AI 行级订正）")
    args = ap.parse_args()
    if args.edits and len(args.video_id) != 1:
        ap.error("--edits 仅支持单个 video_id")
    if args.all == bool(args.video_id):
        ap.error("请指定 video_id 或 --all（二选一）")
    rules = compile_rules(load_dictionaries(args.dict))
    output = os.path.join(BASE, "output")
    ids = args.video_id or [book for book, folder in all_books(output)
                            if os.path.isfile(os.path.join(folder, "transcript.json"))]
    for vid in ids:
        # 先检查再动手：拒绝覆盖时不能留下声称已应用的审计报告
        vdir = book_dir(vid, output)
        dst = os.path.join(vdir, "transcript.corrected.txt")
        if os.path.exists(dst) and not args.force:
            sys.exit(f"{vid}: transcript.corrected.txt 已存在（可能含人工/AI 行级订正）；"
                     f"--edits 也基于重建的基线，确需覆盖请加 --force")
        src = os.path.join(vdir, "transcript.json")
        segs = json.load(open(src, encoding="utf-8"))["segments"]
        entries, dropped, fixed = [], 0, 0
        for i, seg in enumerate(segs):
            raw = seg["text"].strip()
            if raw in FILLER_ONLY:
                dropped += 1
                entries.append((seg, None))
                continue
            txt = correct(raw, rules)
            if txt != raw:
                fixed += 1
            if not txt:
                dropped += 1
                entries.append((seg, None))
                continue
            entries.append((seg, txt))
        baseline = {i: t for i, (seg, t) in enumerate(entries) if t is not None}
        ai_edits = 0
        if args.edits:
            proposal = json.load(open(args.edits, encoding="utf-8"))
            applied, report = apply_ai_edits(segs, baseline, proposal, args.allow_large_edits)
            baseline.update(applied)
            ai_edits = len(report)
            with open(os.path.join(vdir, "transcript.corrections.json"),
                      "w", encoding="utf-8", newline="\n") as f:
                json.dump({"source_sha256": source_hash(segs),
                           "segment_count": len(segs),
                           "status": "applied_ai_edits",
                           "edits": report}, f, ensure_ascii=False, indent=2)
        out_lines = []
        for i, (seg, txt) in enumerate(entries):
            if txt is None:
                continue
            out_lines.append(f"[{format_hms(to_seconds(seg['start']))}] {baseline[i]}")
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out_lines) + "\n")
        print(f"{vid}: {len(segs)} 段 -> {len(out_lines)} 行（基线修正 {fixed} 行，"
              f"AI 校订 {ai_edits} 行，删除口癖段 {dropped}）")


if __name__ == "__main__":
    main()
