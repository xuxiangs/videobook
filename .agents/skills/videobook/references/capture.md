<!-- Modified: English instructions and corrected cache guidance, 2026-10-30. -->
# Capture Frames and Materialize Images

Prefer frames captured directly from the logged-in platform player. Do not
download video or audio while using browser capture. Use the fallback download
route only after browser methods fail or are unavailable.

## Priority 0: connected Chrome extension

When the execution environment has a supported, connected Chrome extension,
use the user's authenticated browser. For every `SCREENSHOT:` timestamp in
`book.tagged.md` (or `book.md` when no tagged draft exists), seek to the source
frame, wait for the video to render, and capture the player surface. Save as
`output/<video_id>/images/shot_HH_MM_SS.png`.

Typical player addresses:

- Bilibili: `https://player.bilibili.com/player.html?bvid=<video_id>&t=<seconds>&autoplay=1&high_quality=1&danmaku=0`
- YouTube: `https://www.youtube.com/embed/<video_id>?start=<seconds>&autoplay=1&high_quality=1`

Preserve the selected Bilibili part when applicable. Confirm that the actual
player is at the intended timestamp; the URL alone is not visual evidence.
Use the connected browser's documented capabilities. If unavailable or failing,
use the dedicated-profile route.

After saving the images:

```bash
python src/capture_frames.py <video_id> --materialize-only
```

## Priority 1: dedicated Chrome profile

The script uses `.capture-profile/` instead of remotely debugging the user's
primary Chrome data directory. This avoids conflicts with the main browser
and modern Chrome restrictions on debugging the default profile.

Initialize when login is needed:

```bash
python src/capture_frames.py --setup-profile
```

The user signs in to the relevant platform in the dedicated window, then closes
it. Cookies persist locally. Account entitlements and the original source limit
the attainable image quality.

Capture:

```bash
python src/capture_frames.py <video_id> "<VIDEO_URL>"
```

The existing implementation:

- tries headless capture before a headed fallback;
- uses Bilibili-specific entitlement/stream probes to select the top available
  stream and a native-resolution viewport;
- intercepts Bilibili playurl responses to avoid the initial low-quality stream;
- hides player UI, prefers the embedded player, and falls back to the watch page;
- seeks, waits for the seek event, pauses, then captures the video element;
- retries a suspiciously small capture once at +2 seconds and discards a frame
  that is still blank, so a rerun tries it again instead of keeping a bad image;
- gives up on a stalled seek after 30 seconds and continues with the next frame;
- captures only missing images and reads placeholders from the preserved
  `book.tagged.md` when available.

Each saved frame prints the source size the player actually decoded, which is
the evidence for the image quality you report. YouTube has no stream lock: the
viewport is 1920x1080 and the player chooses the quality, so check those sizes.

Use `--profile-dir <path>` for another dedicated profile. Reinitialize login
when cookies expire. Follow the actual environment's browser permissions;
an old instruction to request an escalation is not evidence it is needed here.

Review every image, not a sample. Run
`python src/verify_book.py <video_id> --contact-sheet`, then view
`review/sheet_NN.png`; `review/sheets.txt` maps each number to its file and
caption. Check clarity, complete content, unobstructed framing, and that each
image shows what its caption claims. Account upgrades do not replace cached
images: back up and remove only the images that need recapture, then rerun.
Do not promise that simply signing in again refreshes all existing screenshots.

## Priority 2: source download and ffmpeg fallback

Use this when browser methods are unavailable or the capture command exits
with "All browser capture methods failed":

```bash
python src/extract_frames.py <video_id> "<VIDEO_URL>"
```

If `output/<video_id>/video_source.mp4` is absent, yt-dlp selects the best
unauthenticated avc1 source allowed by the script. Existing files are reused.
A legitimately acquired higher-quality source can be placed under that name
when needed. Do not treat this fallback as equivalent to authenticated playback
quality. Follow the user's cleanup authorization for large working media;
otherwise ask before deleting it.

## Avoid these capture routes

- A clean or built-in browser profile when the needed quality requires login.
- Remote debugging of the primary Chrome user-data directory.
- Desktop/Win32 screen capture that takes over the user's screen.
- Defaulting to `--cookies-from chrome` on Windows, where decryption may fail.

## Official slide upgrades

After capturing, use `course_assets.py --match-shots`, inspect proposed matches,
and apply only confirmed mappings with `--apply-map`. See `course-assets.md`.

## Completion criteria

Every requested timestamp has its image and no required screenshot placeholder
remains unresolved. Preserve `book.tagged.md` for reruns. Materialized official
slides may also use timestamped image names.

The normal HTML result contains static image cards with a lightbox and a link
back to the video timestamp. Click the image to enlarge it; click the backdrop
or press Escape to close. A book with all images present may contain no
iframes. Unmaterialized `SCREENSHOT:` markers can fall back to embedded-player
cards; those indicate that a screenshot has not been captured.
