"""Report an observed paired gain and its sensitivity to individual units."""

import argparse
import csv
import math
from pathlib import Path
from statistics import mean


def load_gains(path, direction):
    gains = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["unit", "baseline", "method"]:
            raise ValueError("expected columns unit,baseline,method")
        for row in reader:
            unit = (row["unit"] or "").strip()
            if None in row or not unit or unit in gains:
                raise ValueError(f"line {reader.line_num}: invalid or repeated unit")
            try:
                baseline, method = float(row["baseline"]), float(row["method"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"line {reader.line_num}: both scores must be numeric") from exc
            gain = method - baseline if direction == "higher" else baseline - method
            if not math.isfinite(gain):
                raise ValueError(f"line {reader.line_num}: gain must be finite")
            gains[unit] = gain
    if len(gains) < 2:
        raise ValueError("at least two paired units are needed")
    return gains


def render(gains, minimum):
    full = mean(gains.values())
    omitted = {unit: mean(value for key, value in gains.items() if key != unit) for unit in gains}
    lines = [
        "# Independent evaluation results",
        "",
        f"- Paired units: {len(gains)}",
        f"- Observed mean gain: {full:.6g}",
        f"- Prespecified minimum mean gain: {minimum:.6g}",
        f"- Observed mean meets the minimum: {'yes' if full >= minimum else 'no'}",
        f"- Improved / tied / worsened: {sum(x > 0 for x in gains.values())} / "
        f"{sum(x == 0 for x in gains.values())} / {sum(x < 0 for x in gains.values())}",
        f"- Leave-one-unit-out means: {min(omitted.values()):.6g} to {max(omitted.values()):.6g}",
        f"- Omissions that change the threshold decision: "
        f"{sum((value >= minimum) != (full >= minimum) for value in omitted.values())}",
        "",
        "The omission range measures sensitivity to single units. It is not a confidence interval.",
        "Interpret the result alongside the evaluation plan and the exclusions it records.",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--direction", choices=("higher", "lower"), required=True)
    parser.add_argument("--minimum-gain", type=float, required=True)
    args = parser.parse_args()
    if not math.isfinite(args.minimum_gain) or args.minimum_gain < 0:
        parser.error("--minimum-gain must be finite and nonnegative")
    try:
        print(render(load_gains(args.csv, args.direction), args.minimum_gain))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
