<!-- Modified: English instructions and parser scope, 2026-10-30. -->
# Official Course Notes and Slide Renders

For a course lecture, check whether the instructor publishes an official home
page, notes, or slides. Use an existing user-provided source or search the
course name. If none can be found, record that limitation and continue without
official assets. The bundled parser expects `lectN.md` and `slidesN.html` links;
other site layouts may require an adapter. A parse failure does not mean the
course has no materials. Slides published as a PDF need no site parser; see
"PDF decks" below.

This reusable capability is retained. No generated course site or course
content from the upstream `pages` branch is bundled with this project.

## Order

Fetch notes and slides before drafting so they can guide terminology and
structure. After drafting, rerun the asset command with `--no-render` to
materialize new `SLIDE:` markers. Then audit coverage and capture the remaining
`SCREENSHOT:` frames.

## Fetch and render

```bash
python src/course_assets.py <video_id> --course-url "<COURSE_URL>" --lecture N
```

The script can match the lecture by video title. Use `--list` to inspect the
available lectures and `--lecture N` if automatic matching fails.

Outputs under `output/<video_id>/course/` include:

- `*.notes.md`: readable instructor notes;
- `slides_text.md`: titles and key points for every slide;
- `slides/slide_NNN.png`: rendered slide images;
- metadata, original HTML, and provenance files used by later steps.

Rendering defaults are `--width 1920 --height 1080 --scale 2` (4K PNG output).
`--force` rerenders existing images; `--no-render` skips browser rendering.
Browser steps use headless Chrome and the environment's actual permissions.

When `book.md` exists, the tool materializes
`![Description](SLIDE:n@HH:MM:SS)` markers into image references.

## PDF decks

Use a PDF deck directly, with a page range when several lectures share one file:

```bash
python src/course_assets.py <video_id> --slides-pdf "<PATH_OR_URL>" --pages 42-82 --scale 3
```

This writes the same `slides_text.md`, `slides.json`, and `slides/slide_NNN.png`,
so `--audit`, `--weave`, and `--match-shots` work unchanged. Slide numbers count
from the start of the range. Rerun the same command after drafting to materialize
`SLIDE:` markers. Find the range by listing the deck's page titles, and check that
it stops where the next lecture's title page begins. A PDF has no notes, so save
any official notes you find as `course/*.notes.md`.

## Use of notes in writing

1. Prefer the instructor's spelling of terminology, people, tools, and course
   names when resolving ASR errors.
2. Align the book's structure with the notes' sections when consistent with
   the lecture's teaching sequence, or make the relationship explicit.
3. Use the notes to clarify fragmented transcription and supported factual
   statements. Do not copy entire passages or silently replace a speaker's view.
4. Preserve external references in a final "Official References and Further
   Reading" section localized to the book language, with chapter context.
5. Include course/notes/slides links, actual author attribution, and the stated
   source licenses in the opening information and references. Do not assume
   that all courses use the same Creative Commons license.

## Exactly-once slide coverage

Every official slide must appear exactly once. Discussed slides belong near the
matching explanation, with a real video timestamp. Backup or unshown slides
belong in an appendix without a fabricated timestamp.

```bash
python src/course_assets.py <video_id> --audit
python src/course_assets.py <video_id> --locate-slides
python src/course_assets.py <video_id> --weave
```

`--audit` exits with code 1 for duplicates or omissions, and also when
`slides.json` is missing or empty, which means the deck was not parsed. A deck
with no recognizable slide data stops the fetch step. `--locate-slides`
samples video frames and writes `course/slide_timeline.json`, including each
located slide's `first_ts` and source. Use verified timeline values for markers
instead of estimating from topic names alone. The default sample step is
20 seconds; a briefly displayed slide can be missed. Recheck with `--step 10`
or direct inspection before concluding that a slide was not shown.

`--weave` keeps the first duplicate, inserts missing slides near their located
times, places unshown slides in an appendix, and audits again. Review the
resulting narrative placement; passing a count audit does not prove relevance.

Probe images are stored in `course/_probe_frames/probe_<seconds>.png` and can be
large. They are not needed to read a materialized book. Follow the user's
cleanup authorization; otherwise ask before deleting them. Removing them does
not invalidate the saved timeline, but a new probing run may capture them again.

An unshown-slide marker is `![Slide n: title](SLIDE:n)`, without `@time`.
It becomes `images/slide_NNN.png`. A timestamped slide becomes
`images/shot_HH_MM_SS.png`. Both are independent of `course/` after materializing.

## Upgrade screenshot frames to official slides

```bash
python src/course_assets.py <video_id> --course-url "<COURSE_URL>" --match-shots --no-render
python src/course_assets.py <video_id> --apply-map "<MAPPING_JSON>"
```

The tool compares screenshot and official-slide dHashes. Lower distance is more
similar. The upstream heuristic treats distances up to 55 as candidate matches
and distances above 60 as likely demonstrations/whiteboards. These are
candidates, not semantic verification. Inspect before accepting.

The mapping format is `{"shot_00_00_55": 1}`, where the value is a slide number.
Confirmed replacements use official renders and preserve original frames in
`images/video_frames/`. For a sequential presentation, nondecreasing slide
numbers provide a useful consistency check; a lecturer can also revisit slides.
`--step` controls sampling and `--threshold` controls the dHash threshold.
Rerun `post_process.py` after applying a mapping.

Image matching depends on Pillow, included in the environment. Once all images
are materialized under `images/`, the `course/` working folder is not needed
for reading. Preserve source ownership and license information in the book.
