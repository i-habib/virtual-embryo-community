#!/usr/bin/env python3
"""Audit whether archived overall captures are comparable across official phases.

Reads every ``leaderboard-anatomy/snapshots/<date>/overall.json`` (the raw
``/challenge/overall`` responses saved by ``leaderboard-anatomy/fetch.py``) and
writes two CSV files to ``--out-dir`` (default: this folder):

  phase_audit-through-<last date>.csv
      one row per capture: phase, split, board keys, row count, gap since the
      previous capture, and team carry-over (carried, new, gone) from it.

  board_presence-through-<last date>.csv
      one row per capture and board key: how many teams have a score on that
      board, next to the row count (teams with a score on any board).

The optional diagnostic shows the result of the old page builder's
newest-file lookup, which used test captures for validation counts.

Standard library only (Python 3.8+). It reads checked-in archive files and
never calls the live service. Only team names are read, to match teams across
captures. They are not written to the output.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

HERE = Path(__file__).resolve().parent
DEFAULT_ARCHIVE = HERE.parent / "leaderboard-anatomy" / "snapshots"
FETCH_PY = HERE.parent / "leaderboard-anatomy" / "fetch.py"

PHASE_COLUMNS = [
    "date_utc", "phase", "phase_label", "split", "shows_scores", "task", "updated_at",
    "gap_days_since_previous", "rows_teams", "board_keys",
    "phase_changed_from_previous", "carried_from_previous", "new_vs_previous", "gone_vs_previous",
]
PRESENCE_COLUMNS = ["date_utc", "phase", "split", "board_key", "teams_with_score", "rows_teams"]


def load_captures(archive: Path) -> List[Tuple[str, Dict[str, Any]]]:
    """Return ``(UTC date, parsed overall object)`` pairs in date order."""
    out: List[Tuple[str, Dict[str, Any]]] = []
    for path in sorted(archive.glob("*/overall.json")):
        date = path.parent.name
        dt.date.fromisoformat(date)  # reject folders that are not dates
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or not isinstance(obj.get("rows"), list):
            raise ValueError(f"{path}: no rows list")
        out.append((date, obj))
    if not out:
        raise ValueError(f"no overall.json captures under {archive}")
    return out


def team_names(obj: Dict[str, Any]) -> Set[str]:
    return {str(r["team"]) for r in obj["rows"]}


def board_scored(obj: Dict[str, Any], key: str) -> int:
    """Teams with a non-null score under ``key`` (a missing key counts as no score)."""
    return sum(1 for r in obj["rows"] if (r.get("boards") or {}).get(key) is not None)


def board_keys(obj: Dict[str, Any]) -> List[str]:
    keys: Set[str] = set()
    for r in obj["rows"]:
        for k, v in (r.get("boards") or {}).items():
            if v is not None:
                keys.add(k)
    return sorted(keys)


def phase_rows(captures: Sequence[Tuple[str, Dict[str, Any]]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    prev_date: Optional[str] = None
    prev_obj: Optional[Dict[str, Any]] = None
    for date, obj in captures:
        teams = team_names(obj)
        if prev_obj is None:
            gap = ""
            changed = ""
            carried = new = gone = ""
        else:
            gap = (dt.date.fromisoformat(date) - dt.date.fromisoformat(prev_date)).days  # type: ignore[arg-type]
            prev_teams = team_names(prev_obj)
            changed = "yes" if obj.get("phase") != prev_obj.get("phase") else "no"
            carried = len(teams & prev_teams)
            new = len(teams - prev_teams)
            gone = len(prev_teams - teams)
        out.append({
            "date_utc": date,
            "phase": obj.get("phase"),
            "phase_label": obj.get("phase_label"),
            "split": obj.get("split"),
            "shows_scores": obj.get("shows_scores"),
            "task": obj.get("task"),
            "updated_at": obj.get("updated_at"),
            "gap_days_since_previous": gap,
            "rows_teams": len(obj["rows"]),
            "board_keys": ";".join(board_keys(obj)),
            "phase_changed_from_previous": changed,
            "carried_from_previous": carried,
            "new_vs_previous": new,
            "gone_vs_previous": gone,
        })
        prev_date, prev_obj = date, obj
    return out


def presence_rows(captures: Sequence[Tuple[str, Dict[str, Any]]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for date, obj in captures:
        for key in board_keys(obj):
            out.append({
                "date_utc": date,
                "phase": obj.get("phase"),
                "split": obj.get("split"),
                "board_key": key,
                "teams_with_score": board_scored(obj, key),
                "rows_teams": len(obj["rows"]),
            })
    return out


def lookup_warnings(captures: Sequence[Tuple[str, Dict[str, Any]]], keys: Sequence[str]) -> List[str]:
    """What the old lookup would see, regardless of split."""
    date, latest = captures[-1]
    warnings = []
    for key in keys:
        n = board_scored(latest, key)
        if n == 0:
            warnings.append(
                f"legacy newest-file lookup on {date} (phase {latest.get('phase')}, split {latest.get('split')}): "
                f"0 teams with a score under {key!r}"
            )
    return warnings


def fetch_boards() -> List[str]:
    """Board keys from the archive's own fetcher (import has no side effects)."""
    spec = importlib.util.spec_from_file_location("archive_fetch", FETCH_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {FETCH_PY}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return list(mod.BOARDS)


def write_csv(path: Path, columns: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(columns), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE, help="snapshots folder")
    ap.add_argument("--out-dir", type=Path, default=HERE, help="where to write the two CSVs")
    ap.add_argument("--no-fetch-boards", action="store_true",
                    help="skip reading board keys from leaderboard-anatomy/fetch.py")
    args = ap.parse_args(argv)

    captures = load_captures(args.archive)
    last = captures[-1][0]
    phase_path = args.out_dir / f"phase_audit-through-{last}.csv"
    presence_path = args.out_dir / f"board_presence-through-{last}.csv"
    write_csv(phase_path, PHASE_COLUMNS, phase_rows(captures))
    write_csv(presence_path, PRESENCE_COLUMNS, presence_rows(captures))
    print(f"wrote {phase_path}")
    print(f"wrote {presence_path}")

    if not args.no_fetch_boards:
        for w in lookup_warnings(captures, fetch_boards()):
            print(f"warning: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
