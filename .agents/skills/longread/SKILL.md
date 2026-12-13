---
name: longread
description: Turn long non-video material, such as a conversation, article, transcript, or notes, into a comfortable HTML reading page using this repository's book style and renderer. Use when the user wants long material digested and presented for reading. For a YouTube or Bilibili URL use the videobook skill instead.
---

# Longread

Produce `output/<slug>/book.md` and `book.html` from long material. The assistant
writes the content; the renderer owns every visual decision, so a book needs no
hand-written HTML or CSS. Work from the project root and run commands through the
project interpreter (`uv run python`). Keep the output local unless the user
requests otherwise.

## Workflow

1. Choose a short ASCII slug and work in `output/<slug>/`. Keep the original
   material there as `source.md` or similar, so the book can be checked against it.
2. Read `prompts/book_style.md`, then write `book.md`. Long material is easier to
   keep complete in parts: draft section by section rather than in one pass.
3. Build the contents, render, and verify:

   ```bash
   python src/build_toc.py output/<slug>/book.md
   python src/post_process.py output/<slug>/book.md
   python src/verify_book.py <slug> --no-transcript
   ```

4. If the material belongs to a course or topic, file it with
   `python src/library.py file <slug> --course <course-slug> --slug <name>`, as
   described in the `videobook` skill. The folder moves to
   `output/<course-slug>/<name>/`.
5. Preview with
   `python -m http.server 8080 --bind 127.0.0.1 --directory output/<slug>` and open
   `http://localhost:8080/book.html`.

Images are ordinary Markdown, `![Caption](images/name.png)`. The renderer turns
each one into a numbered figure with a lightbox. Keep `book.html`, `_assets/`, and
`images/` together when moving a book.

## Conversations

A conversation is organized by topic, not by turn order. Keep the decisions and
the reasons for them, the options that were rejected and why, corrections made
along the way, and the questions left open. Attribute positions to participants.
Give code and commands that the participants actually settled on, rather than
every attempt. State the outcome in the orientation paragraph, so a reader who
stops there still knows what was decided.

## Delivery

Provide the book's path, the preview address, and the Ctrl+C shutdown
instruction. Report `verify_book.py` results, including any warning you accepted
and why. `--no-transcript` skips the fidelity comparison, so say that coverage of
the source was checked by reading rather than measured.
