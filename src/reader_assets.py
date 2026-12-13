"""Copy the pinned reader resources next to each generated HTML book."""
from pathlib import Path
import shutil

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def copy_reader_assets(book_directory):
    target = Path(book_directory) / "_assets"
    shutil.copytree(ASSETS, target, dirs_exist_ok=True)
    return target
