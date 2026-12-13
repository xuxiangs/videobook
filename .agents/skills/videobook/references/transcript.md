<!-- Modified: English adaptation, 2026-10-30. -->
# Transcript Acquisition and Local ASR

## Platform subtitles

```bash
python src/dump_transcript.py "<VIDEO_URL>"
```

The script identifies the platform and writes
`output/<video_id>/transcript.json` and `transcript.txt`. The text format is
`[HH:MM:SS] Original words`, one segment per line. JSON fields are `video_url`,
`title`, `video_id`, `duration`, `chapters`, and `segments`. Use the duration and
chapter metadata during writing; official chapters may be empty.

A multi-part Bilibili video gets an id such as `BV1xx411c7mD_p2`. Link the part
you want with `?p=N`. Keep the suffix: capture, ASR, and every later command use
it to select that part. Only one part is processed per run. Multi-part handling
is covered by offline tests and has not been run against live Bilibili.

For Bilibili, an authenticated `.capture-profile/` can supply cookies through
headless Chrome. Temporary exports are deleted after use. If the profile lacks
login state, initialize it with `python src/capture_frames.py --setup-profile`
and let the user sign in. Use the execution environment's actual permissions.

Cookie-source options:

- `--cookies-from-profile <dir>`: export from a dedicated profile.
- `--cookies-file <path>`: use a Netscape-format cookie file.
- `--cookies-from <browser>`: legacy extraction; do not default to the primary
  Chrome profile on Windows, where App-Bound encryption can prevent access.

Keep temporary login data outside the repository. Never include it in logs or
bug reports.

The coverage guard compares the last segment's end with `duration`. Below 50%,
or when the duration is unknown because metadata failed, it exits with code 3
and writes nothing. Do not continue to writing from a partial transcript. It
also warns about five-minute or longer stretches without subtitles and records
them under `coverage` in `transcript.json`. Check whether each one is a real
pause or missing text.

## Distinguish acquisition failures

| Evidence | Likely issue | Next action |
|---|---|---|
| Low coverage, timeout, region restriction, login requirement | Environment or access | Repair the actual network/login issue and retry |
| Twenty logged-in Bilibili requests return no subtitles, or only danmaku exists | No platform subtitles | Continue with local ASR |

Do not trust a single response from Bilibili's player endpoint in either
direction. It returns an empty list intermittently, and it also returns AI
subtitles that belong to other videos, even when logged in. On one lecture with no
subtitles of its own, 80 requests produced dozens of tracks from unrelated videos.
`dump_transcript.py` keeps only an AI track whose URL embeds this video's `aid` and
`cid`, or a track with no embedded id whose length matches the video. AI subtitles
are not visible anonymously, so sign in before concluding that none exist. Never
use a track from a browser's network log without checking its owner.

If neither acquisition route works, explain the concrete failure and what is
needed. Check terminal connectivity when the platform needs a proxy.

## Local ASR

```bash
python src/asr_transcript.py <video_id> --sample-start 900 --sample-dur 180
python src/asr_transcript.py <video_id>
```

The fallback downloads only audio to `output/<id>/audio.m4a`, transcribes with
faster-whisper `large-v3`, rechunks by punctuation/duration, and writes the same
JSON/text schema. Later pipeline steps do not need a separate ASR format.

- Test a representative three-minute interval first. Samples are stored in
  `_asr_sample.jsonl` and never touch the full run's progress.
- Write a concise English domain prompt to `output/<id>/_asr_prompt.txt`, or
  use `--initial-prompt-file`. Preserve actual term spellings. File input avoids
  PowerShell quoting/Unicode problems. Keep within a short prompt budget (the
  upstream recommendation is about 224 tokens).
- The script defaults to `--language zh`. Set the actual source language for
  other videos; English instructions do not imply English source audio.
- CUDA is used when available; CPU uses int8. On GPUs with limited memory use
  `--compute-type int8_float16`. A missing `cublas64_12.dll` means the optional
  NVIDIA libraries are absent: run `uv sync --locked --extra gpu` (about 2 GB).
  The script registers their DLL paths.
- Progress is written to `_asr_progress.jsonl`. A normal rerun resumes from the
  end; `--restart` starts again. Recheck coverage after completion.
- Runtime depends on hardware and source length. A 67-minute lecture took about
  5 minutes with `large-v3` on an 8 GB RTX 5060 Laptop GPU. Model weights are
  downloaded on first use. If that download stalls at 0 bytes, fetch the files of
  `Systran/faster-whisper-large-v3` by HTTP range requests, verify the SHA-256 of
  `model.bin`, and pass the local directory with `--model <dir>`.
- Follow the user's cleanup instructions for large audio files; otherwise ask
  before deleting them.

## After ASR

Treat ASR output as raw transcript evidence: build a glossary, review proper
nouns, and use `correction.md` when a corrected transcript is requested.
Neither a model name nor a passing coverage guard proves transcription accuracy.
