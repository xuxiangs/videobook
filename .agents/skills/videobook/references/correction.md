<!-- Modified: English instructions and clarified CLI behavior, 2026-10-30. -->
# Corrected Transcript

Create `transcript.corrected.txt` for segment-by-segment comparison with the
video. Preserve the speaker's original words and order, fixing recognition
errors and limited fillers. The rewritten technical prose belongs in `book.md`.
The optional publisher includes the corrected transcript and links it from
the book's landing-page card.

## Commands

```bash
python src/make_corrected.py <video_id>
python src/make_corrected.py <video_id> --dict gse-course
python src/make_corrected.py <video_id> --edits corrections.json --force
```

Pass one or more video IDs, or `--all`, for the baseline pass. AI proposals
apply to one video at a time. Output format is `[HH:MM:SS] Original words`, one
segment per line.

The script refuses to overwrite an existing file without `--force`. Back up
valuable manual corrections before rebuilding. `--edits` does not bypass this
guard. It applies a proposal to a freshly rebuilt baseline, not to the
existing corrected file. Preserve earlier accepted edits in the combined
proposal when doing a subsequent pass.

## Permitted changes

1. **Recognition corrections:** No dictionary is applied by default. Pass
   `--dict <name>` to load `data/corrections/<name>.json`, or `--dict <path>`
   for another JSON file. Use a dictionary only for the subject it came from:
   `gse-course` rewrites ordinary words such as `价格` and `外部`. Do not copy
   dictionaries into this skill. `data/corrections/README.md` describes the
   format and matching rules. Before adding a key, search available transcripts
   for every occurrence and prefer context-bearing keys.
2. **Filler cleanup:** The baseline removes filler-only segments, strips certain
   trailing fillers, and collapses selected single-character stutters. Common
   reduplication such as `看看` is kept unless repeated three or more times.
   Review the result for overcorrection. Deliberate emphasis is not an
   accidental stutter and must retain its meaning.

## AI line-edit pass

Read the complete baseline and propose only supported missing-word, truncated
word, proper-name, technical-term, punctuation, or segmentation corrections.
Do not rewrite the lecturer's opinions, insert external facts, or summarize.

`corrections.json` has this schema:

```json
{
  "source_sha256": "<hash returned by make_corrected.source_hash(segments)>",
  "edits": [
    {
      "segment_index": 123,
      "original": "The exact full baseline text",
      "replacement": "The corrected text on one line",
      "category": "transcription",
      "reason": "Restore a word omitted by speech recognition."
    }
  ]
}
```

The example text is explanatory. Actual `original` and `replacement` values
must use the source transcript's language, and `original` must match exactly.
Compute the source hash with the provided function, not by hashing the raw
file bytes. Apply with `--edits corrections.json --force` when the corrected
file already exists. The report is `transcript.corrections.json`, including
each changed edit's `change_ratio`. Inspect representative output lines before
delivering or publishing.

## Validation

| Rejection | Requirement |
|---|---|
| Stale `source_sha256` | Regenerate against the current transcript segments |
| Invalid or repeated index | Unique integer with `0 <= index < len(segments)` |
| Baseline segment was dropped | Do not edit a segment removed by filler cleanup |
| Original text mismatch | Match the complete baseline text exactly |
| Empty or multiline replacement | Keep a nonempty single-line segment |
| Missing reason or invalid category | Use a reason and an allowed category |
| Large edit | Review explicitly before using `--allow-large-edits` |

Allowed categories are `proper_noun`, `technical_term`, `transcription`,
`punctuation`, and `segmentation`. The large-edit guard applies to baseline
segments of at least 40 characters with a change ratio above 40%.

Preserve intentional repeated words and rhetorical emphasis. Correct clear
recognition errors, but do not treat unusual phrasing as automatic permission
to change the source. The raw transcript remains the reference.
