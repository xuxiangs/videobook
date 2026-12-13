<!-- Modified: English instructions for local publishing, 2026-10-30. -->
# Optional Publishing

Books stay on the local machine by default. Pushing the `pages` branch to a
public repository makes its contents public even if website hosting is off.
Use this workflow when the user requests publishing and the destination and
intended visibility are established.

```bash
python src/publish.py <video_id>
git push origin pages
```

`--all` selects all completed local books with `book.html`.

## Published artifacts

- `book.html`, `book.md`, and PNG images under `images/`.
- `_assets/`, including the reader, pinned Mermaid/KaTeX distributions, math
  fonts, and their licenses, so diagrams and formulas remain available offline.
- `transcript.corrected.txt` when present; the landing-page card gets a link.
- A title-based folder for each book and a generated catalog page.

Raw transcripts, `transcript.json`, tagged drafts, and other intermediate files
are not selected. The publisher works through Git plumbing and a temporary
index/worktree; it does not switch the current branch or modify `output/`.
Identical content is skipped. The local branch preparation and remote push are
separate operations.

## Branch and hosting

`pages` is an orphan branch with independent history: `main` contains code and
`pages` contains selected books. Preserve the user's current remotes and branch
rules; never assume upstream protection rules exist here or disable them.
Do not force-push merely to publish a new book.

Website hosting is optional. Verify the host’s access controls before enabling it.
If the user chooses GitHub Pages, check the account, site visibility, and branch
configuration. Confirm the deployment URL before sharing it.

## Before publishing

Regenerate HTML after modifying the book, applying slide mappings, or updating
artifacts that need rerendering. Pass slide coverage checks when applicable.
Retain course-source links, author names, and the actual source licenses. The
software's Apache-2.0 license does not relicense third-party course materials.
Do not include cookies, browser state, environment secrets, or working media.
