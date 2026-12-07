"""Check a paper-figure SVG, caption and summary for inconsistent claims."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

NS = "{http://www.w3.org/2000/svg}"
STATUSES = ("improved", "tied", "worsened")


def check(folder):
    summary = json.loads((folder / "paired-figure-summary.json").read_text(encoding="utf-8"))
    root = ET.parse(folder / "paired-figure.svg").getroot()
    caption = (folder / "paired-figure-caption.txt").read_text(encoding="utf-8")
    groups = [group for group in root.iter(NS + "g") if group.get("class") == "unit"]
    counts = Counter(group.get("data-status") for group in groups)
    units = [group.get("data-unit") for group in groups]
    problems = []
    if not units or any(not unit for unit in units) or len(set(units)) != len(units):
        problems.append("SVG unit identifiers are empty or repeated")
    if set(counts) - set(STATUSES):
        problems.append("SVG contains an unknown outcome")
    if summary.get("independent_units") != len(units):
        problems.append("SVG unit count differs from summary")
    for status in STATUSES:
        if summary.get(status) != counts[status]:
            problems.append(f"SVG {status} count differs from summary")

    numbers = re.search(r"Of the (\d+) [^,]+, (\d+) improved, (\d+) tied and (\d+) worsened\.", caption)
    header = re.search(r"\bn\s*=\s*(\d+)\s+independent\b", caption)
    if not numbers or tuple(map(int, numbers.groups())) != (len(units), *(counts[s] for s in STATUSES)):
        problems.append("caption outcome counts differ from SVG")
    if not header or int(header[1]) != len(units):
        problems.append("caption sample size differs from SVG")

    direction = summary.get("direction")
    label = root.find(f".//{NS}text[@id='y-label']")
    if (direction not in {"higher", "lower"} or label is None
            or not (label.text or "").endswith(f"({direction} is better)")
            or f"where {direction} is better" not in caption):
        problems.append("metric direction is inconsistent")

    gains = re.search(r"Mean paired difference \(positive means improvement\): "
                      r"(-?\d+(?:\.\d+)?); median: (-?\d+(?:\.\d+)?)\.", caption)
    if not gains:
        problems.append("caption's generated mean and median clause is missing")
    else:
        for field, shown in zip(("mean_gain", "median_gain"), gains.groups()):
            value = summary.get(field)
            places = len(shown.partition(".")[2])
            if (not isinstance(value, (int, float)) or isinstance(value, bool)
                    or not math.isfinite(value) or f"{value:.{places}f}" != shown):
                problems.append(f"caption {field} differs from the rounded summary")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        problems = check(args.folder)
    except (OSError, ValueError, AttributeError, ET.ParseError) as exc:
        parser.error(str(exc))
    print("\n".join(problems) if problems else "Figure, caption and summary agree.")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
