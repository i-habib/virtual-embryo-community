"""Show which dates and boards are present in the saved leaderboard archive."""
import argparse
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

BOARD_KEYS = (
    "T1:val",
    "T2:heart:val_interp",
    "T2:heart:val_extrap",
    "T2:embryo:val_interp",
    "T3:gata4",
    "overall",
)
DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "leaderboard-anatomy" / "snapshots"


def dates_in(root):
    result = set()
    for path in root.iterdir():
        if not path.is_dir():
            continue
        try:
            day = date.fromisoformat(path.name)
        except ValueError:
            continue
        if path.name == day.isoformat():
            result.add(day)
    return result


def snapshot_state(directory, board):
    path = directory / (board.replace(":", "_") + ".json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError):
        return "invalid"

    if not isinstance(data, dict):
        return "invalid"
    if board != "overall" and (
        data.get("board") != board or not isinstance(data.get("rows"), list)
    ):
        return "invalid"
    return "observed"


def audit(root, start=None, end=None):
    days = dates_in(root)
    if not days and (start is None or end is None):
        raise ValueError("no dated folders found; supply both --start and --end")
    start = start or min(days)
    end = end or max(days)
    if start > end:
        raise ValueError("--start must be on or before --end")
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        directory = root / day.isoformat()
        yield [day.isoformat(), *(snapshot_state(directory, board) for board in BOARD_KEYS)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    try:
        rows = list(audit(args.archive, args.start, args.end))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"coverage: {exc}\n")
    writer.writerow(("date_utc", *BOARD_KEYS))
    writer.writerows(rows)


if __name__ == "__main__":
    main()
