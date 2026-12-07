"""Reconstruct the archived T1 validation count shown in the public report."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / "leaderboard-anatomy"
DATE = "2026-10-27"
BOARD = "T1:val"


def main():
    capture = json.loads((ROOT / "snapshots" / DATE / "overall.json").read_text(encoding="utf-8"))
    if capture["split"] != "val":
        sys.exit("expected the validation capture")
    rows = capture["rows"]
    scored = sum(row["boards"].get(BOARD) is not None for row in rows)
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<section id="T1-val".*?</section>', page, re.DOTALL)
    expected = f"The validation overall file from {DATE} lists {scored} teams with a score on this board."
    if not match or expected not in match.group():
        sys.exit("the reported T1 count does not match the saved capture")
    print(f"{DATE}, {BOARD}: {scored} of {len(rows)} overall rows have a score on this board.")


if __name__ == "__main__":
    main()
