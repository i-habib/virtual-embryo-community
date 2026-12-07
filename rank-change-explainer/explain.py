"""Account for rank changes between two public captures of the same board."""

import argparse
from datetime import date
import json
from pathlib import Path


DEFAULT_ARCHIVE = Path(__file__).resolve().parents[1] / "leaderboard-anatomy" / "snapshots"


def compare(first, second, track):
    def signature(capture):
        return capture["phase"], capture["split"], tuple(board["key"] for board in capture["boards"])

    if signature(first) != signature(second):
        raise ValueError("Choose two captures with the same phase, split and board keys.")

    def by_name(capture):
        ordered = [row for row in capture["rows"] if row["track"] == track]
        ranks = {row["rank"] for row in ordered}
        if len(ranks) != len(ordered) or any(type(rank) is not int or rank < 1 for rank in ranks):
            raise ValueError("The selected track has invalid or repeated ranks.")
        named = [row for row in ordered if row["team"] and row["team"].casefold() != "anonymous"]
        data = {row["team"]: row for row in named}
        if len(data) != len(named):
            raise ValueError("The selected track has repeated names.")
        return data

    before, after = by_name(first), by_name(second)
    common = before.keys() & after.keys()
    for name in sorted(common, key=lambda key: after[key]["rank"]):
        old, new = before[name], after[name]
        old_ahead = {key for key, row in before.items() if row["rank"] < old["rank"]}
        new_ahead = {key for key, row in after.items() if row["rank"] < new["rank"]}
        passed = len((old_ahead - new_ahead) & common)
        passed_by = len((new_ahead - old_ahead) & common)
        appeared_ahead = len(new_ahead - before.keys())
        disappeared_ahead = len(old_ahead - after.keys())
        old_unmatched = old["rank"] - 1 - len(old_ahead)
        new_unmatched = new["rank"] - 1 - len(new_ahead)
        yield {
            "team": name, "old_rank": old["rank"], "new_rank": new["rank"],
            "old_total": old["total"], "new_total": new["total"],
            "passed": passed, "passed_by": passed_by,
            "appeared_ahead": appeared_ahead, "disappeared_ahead": disappeared_ahead,
            "unmatched_slots_gain": old_unmatched - new_unmatched,
        }


def render(rows, first_date, second_date, track, selected):
    if selected is not None:
        row = next((row for row in rows if row["team"] == selected), None)
        if row is None:
            raise ValueError("This exact team name must appear in both captures on the selected track.")
        return "\n".join([
            f"{selected} ({track}, {first_date} → {second_date})",
            f"Archived rank: {row['old_rank']} → {row['new_rank']}",
            f"Archived total: {row['old_total']:.4f} → {row['new_total']:.4f}",
            f"Passed {row['passed']} retained teams and passed by {row['passed_by']}.",
            f"Appeared ahead: {row['appeared_ahead']}; disappeared from ahead: {row['disappeared_ahead']}.",
            f"Positions gained from unnamed or unobserved slots: {row['unmatched_slots_gain']:+d}.",
        ])
    lost_without_score_drop = sum(
        row["new_rank"] > row["old_rank"] and row["new_total"] >= row["old_total"] for row in rows
    )
    lost_only_to_new_names = sum(
        row["new_rank"] > row["old_rank"] and row["new_total"] >= row["old_total"]
        and row["appeared_ahead"] > row["disappeared_ahead"]
        and row["passed"] == row["passed_by"] and row["unmatched_slots_gain"] == 0 for row in rows
    )
    return "\n".join([
        f"{track} ({first_date} → {second_date})",
        f"Named teams observed in both captures: {len(rows)}",
        f"Rank fell despite a stable or higher total: {lost_without_score_drop}",
        f"Of those, all net rank loss came from names added or removed: {lost_only_to_new_names}",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=date.fromisoformat)
    parser.add_argument("second", type=date.fromisoformat)
    parser.add_argument("--track", choices=("human", "agent"), required=True)
    parser.add_argument("--team", help="exact archived display name")
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()
    try:
        if args.first >= args.second:
            raise ValueError("Provide capture dates in chronological order.")
        first, second = (
            json.loads((args.archive / day.isoformat() / "overall.json").read_text(encoding="utf-8"))
            for day in (args.first, args.second)
        )
        rows = list(compare(first, second, args.track))
        print(render(rows, args.first, args.second, args.track, args.team))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Cannot compare captures: {error}\n")


if __name__ == "__main__":
    main()
