"""Summarize paired scores from an independent evaluation."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics


def summarize(path, direction, threshold):
    seen = set()
    gains = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != ["unit", "baseline", "method"]:
            raise ValueError("expected columns: unit,baseline,method")
        for row in reader:
            unit = (row["unit"] or "").strip()
            if None in row or not unit or unit in seen:
                raise ValueError(f"line {reader.line_num}: expected a unique unit and two scores")
            seen.add(unit)
            try:
                baseline, method = float(row["baseline"]), float(row["method"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"line {reader.line_num}: both scores are required") from exc
            gain = method - baseline if direction == "higher" else baseline - method
            if not math.isfinite(gain):
                raise ValueError(f"line {reader.line_num}: expected finite scores and difference")
            gains.append(gain)
    if not gains:
        raise ValueError("expected at least one pair")
    mean_gain = statistics.mean(gains)
    return {
        "independent_pairs": len(gains),
        "direction": direction,
        "mean_gain": mean_gain,
        "median_gain": statistics.median(gains),
        "wins": sum(gain > 0 for gain in gains),
        "ties": gains.count(0),
        "losses": sum(gain < 0 for gain in gains),
        "minimum_mean_gain": threshold,
        "observed_mean_meets_threshold": mean_gain >= threshold,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--direction", choices=("higher", "lower"), required=True)
    parser.add_argument("--minimum-gain", type=float, required=True)
    args = parser.parse_args()
    if not math.isfinite(args.minimum_gain) or args.minimum_gain < 0:
        parser.error("--minimum-gain must be finite and nonnegative")
    try:
        report = summarize(args.csv, args.direction, args.minimum_gain)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
