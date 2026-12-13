# Modified for this project on 2026-10-30: books can be filed under a course folder.
import json
import os
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")

# A folder holding course.json is a course; its subfolders with lecture.json are filed books.
COURSE_FILE = "course.json"
LECTURE_FILE = "lecture.json"


def all_books(root: str = None):
    """Yield (id, directory) for every book, filed under a course or not."""
    root = root or OUTPUT_DIR
    if not os.path.isdir(root):
        return
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        if not os.path.exists(os.path.join(path, COURSE_FILE)):
            yield name, path
            continue
        for lecture in sorted(os.listdir(path)):
            meta = os.path.join(path, lecture, LECTURE_FILE)
            if os.path.exists(meta):
                with open(meta, encoding="utf-8") as f:
                    yield json.load(f)["id"], os.path.join(path, lecture)


def book_dir(video_id: str, root: str = None) -> str:
    """Return a book's folder wherever it is filed, or where a new one would start."""
    root = root or OUTPUT_DIR
    for book_id, path in all_books(root):
        if book_id == video_id:
            return path
    return os.path.join(root, video_id)


def get_video_dir(video_id: str) -> str:
    """Gets the output directory for a specific video."""
    video_dir = book_dir(video_id)
    os.makedirs(video_dir, exist_ok=True)
    return video_dir


def get_image_dir(video_id: str) -> str:
    """Gets the image output directory for a specific video."""
    video_dir = get_video_dir(video_id)
    image_dir = os.path.join(video_dir, "images")
    os.makedirs(image_dir, exist_ok=True)
    return image_dir
