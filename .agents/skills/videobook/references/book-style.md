<!-- Added for this project, 2026-10-30. -->
# Book Style Reference

Source: `prompts/book_style.md`. The repository prompt is canonical. This copy
keeps the skill usable when installed separately.

---

<!-- Added for this project, 2026-10-30: rules shared by every long-form book. -->
# Book Style

These rules apply to every book, whatever its source: a lecture, a long
conversation, an article, or a set of notes. "Speaker" means whoever holds the
views in the source, and "lecture" below applies equally to any other source.

## Output format

Produce the book in Markdown and follow these rules:

1. **Output language:** Write idiomatic, formal Chinese by default, regardless
   of the source language. Follow an explicit user request for another
   language. These instructions are in English; that does not change the
   default language of the book.
2. **Written exposition:** Remove meaningless fillers and accidental
   repetitions. Replace rambling delivery with mature technical prose without
   losing instructional substance.
3. **Chapter structure:** Reconstruct the speaker's logic into coherent topics
   using `##` and `###` headings and informative titles.
4. **Code:** Use fenced code blocks with language identifiers for code
   supported by the source, and explain what each example demonstrates. Never
   invent code that is not supported by the source.
5. **Diagrams (critical):** When the material introduces system architecture,
   execution sequences, workflows, or conditional decisions, proactively draw
   an appropriate Mermaid diagram in a standard fenced `mermaid` block. Both
   `flowchart TD` / `flowchart LR` and `graph` are supported. Diagram detection
   uses the fence language, not a guess based on its first line. Keep editable
   Mermaid source in `book.md`; do not replace a conceptual flowchart with a
   screenshot, rendered SVG, or custom HTML. The reader shows the diagram and
   offers raw-source and complete-Markdown copying. Use clear labels and explain
   what the relationships mean, so the reader can revise the diagram into their
   own summary. Skip a diagram that only repeats a list, and split an overloaded
   one into coherent parts. Use plain text labels without external icon or font
   dependencies for offline portability.
6. **Mathematics:** Use `$...$` for inline expressions and `$$...$$` on separate
   lines for display equations, with blank lines before and after a display
   block. Keep TeX source in Markdown; do not use screenshots for equations
   that can be typeset. Explain why a formula is introduced and define its
   symbols nearby. The local KaTeX renderer supports these delimiters as well
   as `\(...\)` and `\[...\]`. Escape currency dollar signs as `\$` when needed.
   Do not put formulas in code blocks unless the intent is to show their source.

## Table of contents

Do not handwrite table-of-contents entries or duplicate chapter numbers in link
labels. Put `<!--TOC-->` on its own line after the title and source-information
block, before the body. The pipeline derives entries and anchors from `##`
headings and removes duplicated numbering.

## Book structure

- **Opening:** After the title, write a source-information blockquote with one
  fact per line: lecture or course, speaker, duration, and links. End every line
  except the last with two spaces so its line break survives. Then write one
  orientation paragraph stating the question the lecture answers, its central
  argument, and what the reader should be able to explain afterward. Mention
  prerequisites only when the lecture assumes them.
- **Chapter titles:** Say what the chapter establishes rather than only naming
  its topic. Prefer `为什么进程需要虚拟出独立的状态机` to `进程`.
- **Within a chapter:** Keep the lecture's teaching order. Where the material
  supports it, move from the problem that motivates an idea to the intuition,
  the mechanism, a worked example, and the consequence. Never invent a step
  the lecture does not provide just to complete this pattern.
- **Chapter summary:** End each content chapter with a blockquote whose first
  line is exactly `> **本节要点**` in a Chinese book, or `> **Key takeaways**`
  otherwise, followed by two to four bullets. Restate only what that chapter
  established. Do not add new material here.
- **Closing synthesis:** The last content chapter connects the main ideas into
  the lecture's overall argument, using only the lecture's own reasoning. It is
  not a list of the chapter titles.

## Prose quality

Write as a careful technical author, not as a note-taker.

- Prefer connected paragraphs that show how one idea leads to the next. Use a
  list only for items that are truly parallel, such as steps or options. Do not
  break reasoning into bullets.
- Reserve bold for a term at its definition or the one sentence a passage
  depends on.
- Attribute judgments to the speaker, for example with `讲者认为`, so a reader
  can tell opinion from established fact.
- Define a term when it first appears, give the original-language term in
  parentheses at that point, and keep one translation throughout.
- Avoid stock phrasing that carries no information, including `值得注意的是`,
  `总而言之`, `综上所述`, `不难发现`, `众所周知`, `至关重要`, and `让我们`. Do not
  open a paragraph by restating its heading.
- Follow Chinese typography: full-width punctuation in Chinese text, `“”` for
  quotations, a space between Chinese and Latin text or numbers, and half-width
  characters inside code and formulas.
- When the source is unclear and nothing resolves it, say so in an editor's
  note instead of guessing.

## Fidelity requirements (critical)

Restructuring into written prose is not permission to reduce the lecture to a
summary. These rules take precedence over removing conversational language:

1. Preserve analogies, examples, setup, and chains of reasoning. Do not reduce
   an important example to one conclusion. Retain enough steps in code,
   derivations, and demonstrations to explain the result.
2. Distinguish the speaker's judgments, facts, and editorial additions. Label
   necessary additions with a blockquote beginning `> **编者注：**` in a Chinese
   book or `> **Editor's note:**` otherwise. Do not silently add external
   knowledge or correct the speaker's opinions.
3. Remove only meaningless fillers, accidental stutters, and purely redundant
   repetitions. Preserve deliberate emphasis, humor, and instructional buildup.

## Excluded content (critical)

The book contains the content of its source. Do not add accounts of how the
book was produced, including:

- a "Postscript", "How This Book Was Generated", "About This Book", "Generation
  Notes", "Editing Notes", or "From the Editor" chapter;
- pipeline narration about AI reconstruction, frame capture, transcript
  coverage, transcription error counts, or image statistics;
- acknowledgments unless the speaker actually gave them and they contribute to
  the content.

The renderer appends the standard attribution footer. Do not duplicate that
footer. Source-specific author and license information still belongs in the
source-information block and references.
