# Project guidance

Use UTF-8 for repository text and preserve an existing BOM. On Windows prefer
PowerShell 7, `rg -n`, and explicit UTF-8 file reads.

This is the source repository for VideoBook. Preserve `LICENSE` and `NOTICE`.
Its source was imported without the upstream Git history or generated course site.
Keep generated books, login data, and working media local. Do not enable
website hosting as part of routine development.

Project-specific workflows live under `.agents/skills/`:

- `videobook/SKILL.md`: video-to-book operation and domain guidance.
- `longread/SKILL.md`: long non-video material to a formatted reading page.
- `videobook-verify/SKILL.md`: environment setup and local verification.

All maintained agent instructions and prompts are in English. Books default to
Chinese unless the user specifies otherwise; original-language subtitle data,
correction dictionaries, and reader-facing labels are not prompt translations.
Keep the canonical `prompts/stitcher_system.md` and `prompts/book_style.md`
synchronized with their copies under `.agents/skills/videobook/references/`.
