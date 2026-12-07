"""Check the two saved responses used in the worked rebuttal."""
import json
from pathlib import Path

SNAPSHOTS = Path(__file__).resolve().parents[1] / "leaderboard-anatomy" / "snapshots"


def measure(day, board):
    capture = json.loads((SNAPSHOTS / day / "overall.json").read_text(encoding="utf-8"))
    rows = capture["rows"]
    return capture["split"], len(rows), sum(row["boards"].get(board) is not None for row in rows)


if __name__ == "__main__":
    checks = [("2026-10-27", "T1:val", ("val", 436, 377)),
              ("2026-10-28", "T1:test", ("test", 23, 17))]
    for day, board, expected in checks:
        observed = measure(day, board)
        if observed != expected:
            raise SystemExit(f"{day}: expected {expected}, found {observed}")
        print(f"{day}: {observed[0]}, {observed[1]} overall rows, {observed[2]} scored on {board}")
