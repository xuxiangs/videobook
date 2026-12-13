<!-- Modified: English adaptation, 2026-10-30. -->
# Writing book.md

## Order of work

1. Read `output/<video_id>/transcript.json`, including `duration`, `chapters`,
   and all `segments`.
2. If official course assets exist, read `course/*.notes.md` and
   `course/slides_text.md` before writing. See `course-assets.md`.
3. Read `prompts/stitcher_system.md` and `prompts/book_style.md`. They take
   precedence over the fallback copies `references/stitcher-prompt.md` and
   `references/book-style.md`; synchronize a copy if it has drifted.
4. Reconstruct the teaching content as `output/<video_id>/book.md`. For a video
   longer than about 30 minutes, write in parts; see "Long videos" below.
5. Put `<!--TOC-->` after the title and source-information block. Do not handwrite
   contents entries. Run `python src/build_toc.py output/<video_id>/book.md`;
   `--check` validates without modifying. Heading-derived labels remove
   duplicate chapter numbers and use anchors consistent with the renderer.
6. If official slides exist, rerun the asset tool after drafting:

   ```bash
   python src/course_assets.py <video_id> --course-url "<COURSE_URL>" --lecture N --no-render
   python src/course_assets.py <video_id> --audit
   ```

   The initial asset fetch cannot materialize placeholders in a book that does
   not yet exist. Require a passing audit before capture/rendering.

## Long videos

One continuous pass tends to compress the later part of a lecture. Split the
transcript first:

```bash
python src/plan_chunks.py <video_id> --minutes 15
```

This writes `chunks/chunk_NN.txt` and `chunks/plan.json`, cutting at official
chapters or natural pauses. Write each chunk to `drafts/chunk_NN.md` in order.
The first draft holds the title, information block, orientation, and
`<!--TOC-->`; the last holds the closing synthesis and references. Keep a running
glossary so terms stay consistent, and give later chunks the same depth as
earlier ones. When every draft exists, merge them:

```bash
python src/plan_chunks.py <video_id> --merge
```

Read the joins and remove repeated introductions, then continue with step 5.

## Writing requirements

- Use written technical prose organized under `##` and `###` headings, and
  follow the prompt's book-structure and prose-quality rules.
- Write idiomatic Chinese by default, or the user's explicitly requested
  language. Prompt language and book language are independent.
- Add `![Description](SCREENSHOT:HH:MM:SS)` at essential interfaces, operations,
  architecture views, and results. Describe the actual visual in the book's
  output language.
- Draw Mermaid diagrams for architecture, processes, and decisions. Keep the
  editable source in standard fenced `mermaid` blocks; `flowchart` and `graph`
  are both supported. The HTML reader retains the source and can copy either
  raw Mermaid or a complete Markdown code block. Ordinary code is never
  classified as a diagram just because it starts with a word such as `pie`.
  Explain the diagram's relationships and use concise labels that the reader
  can revise while making their own notes. Avoid external icons or fonts.
- Typeset mathematical notation with `$...$` and display equations with
  `$$...$$` on separate lines, surrounded by blank lines. The local KaTeX
  engine also supports `\(...\)` and `\[...\]`. Explain the formula's purpose
  and its symbols. Preserve TeX in Markdown and escape literal currency as
  `\$` when necessary. Keep code examples containing dollar signs as code.
- Put a source-time line at each major transition: `*(参考时间: 01:15)*` in a
  Chinese book, `*(Source time: 01:15)*` otherwise. The renderer links these
  lines to the video, and `verify_book.py` uses them to measure coverage.
- Show source-supported code in fenced blocks with language identifiers.
- Include only the lesson's content. Do not add a generated-book postscript,
  production narration, ASR coverage/error statistics, or an "About This Book"
  chapter. Finish with references and, if needed, the unshown-slides appendix.
  The renderer supplies the standard attribution footer; preserve source-specific
  attribution separately in the opening information block and references.

## Chapters and timestamps

Official chapters are navigation aids, not a mandatory outline. Organize the
book around the content's logic. Place screenshot timestamps within the
relevant explanation interval, considering slide changes and demonstrations.
Use `HH:MM:SS`, rounding milliseconds if needed.

For identified official slides use `![Description](SLIDE:n@HH:MM:SS)`, where
`n` is the slide number in `slides_text.md`. Use `SCREENSHOT:` for terminals,
browsers, whiteboards, and demonstrations. If uncertain, capture a frame and
review slide-match candidates before replacing it with an official render.

## ASR noise and fidelity

Build a terminology glossary from the title, chapters, and official notes.
Normalize supported transcription errors consistently, for example "chain of
salt" to "chain of thought". Preserve the meaning of humor and colloquial
expressions rather than inventing formal technical terms for them.

Correction dictionaries in `data/corrections/` are course-specific and are not
applied by default. See `correction.md` before using or extending one.

Fidelity takes precedence over smoothing the prose:

1. Preserve analogies, cases, setup, reasoning chains, derivations, and meaningful
   operational steps. Do not compress an important case into one conclusion.
2. Distinguish speaker judgments, objective statements, and editorial additions.
   Label necessary additions as "Editor's note" in the output language; do not
   silently replace the speaker's views or insert external knowledge.
3. Remove meaningless fillers, accidental stutters, and pure redundancy.
   Preserve deliberate repetition, humor, and teaching buildup.

After drafting, materialize official slides, pass their audit, then follow
`capture.md`. A requested corrected transcript is a separate artifact with
stricter source-wording preservation; follow `correction.md`.
