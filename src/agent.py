# Modified for this project on 2026-10-30: English workflow handoff.
import argparse
import os
import subprocess
import sys

def main():
    parser = argparse.ArgumentParser(description="VideoBook Agent workflow guide")
    parser.add_argument("url", help="Video URL (YouTube or Bilibili)")
    parser.add_argument("--cookies-from", default=None, help="Read cookies from a supported browser")
    args = parser.parse_args()

    print(f"\n==========================================")
    print("VideoBook Agent - Start workflow")
    print(f"==========================================\n")

    print("[Step 1] Extracting the transcript...")
    cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dump_transcript.py"), args.url]
    if args.cookies_from:
        cmd.extend(["--cookies-from", args.cookies_from])

    result = subprocess.run(cmd)
    if result.returncode != 0:
        print("\nTranscript extraction failed; stopping the workflow.")
        sys.exit(result.returncode)

    print(f"\n==========================================")
    print("[Step 2] Ready for the AI assistant to write the book")
    print(f"==========================================")
    print("1. Read the generated transcript.json.")
    print("2. Follow prompts/stitcher_system.md to reconstruct the lecture as a Markdown technical guide.")
    print("3. Save the result to output/<video_id>/book.md.")
    print("\nAsk your AI assistant to complete the writing step in this project.")
    print("Then capture the required frames and render the book:")
    print(f'  python src/capture_frames.py <video_id> "{args.url}"')
    print(f'  python src/post_process.py "{args.url}" output/<video_id>/book.md')
    print('  python src/verify_book.py <video_id> --contact-sheet')

if __name__ == "__main__":
    main()
