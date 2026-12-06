"""The one place that decides where things are.

TOOLS: this folder (scripts, title.html, book.css, tight.json).
REPO:  the folder above it (fonts/, pdf/).
WORK:  the OCR work folder (img/, alto/, lines/, tess/, logs/, src-b*/). Set
       CICF9_WORK; without it, WORK is REPO (the layout of the original run,
       where tools/ sat inside the work folder).
Scripts: `from paths import WORK`. Shell drivers: `. "$(dirname "$0")/config.sh"`.
"""
import os
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
WORK = Path(os.environ.get("CICF9_WORK") or REPO)
