"""Bound the planned mean gain when some paired results are missing."""
import argparse
import csv
from decimal import Decimal, DecimalException
from pathlib import Path


def audit(stream, low, high, minimum, direction):
    if not all(x.is_finite() for x in (low, high, minimum)) or low >= high:
        raise ValueError("require finite bounds with low < high and a finite minimum")
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != ["unit", "baseline", "method", "missing_reason"]:
        raise ValueError("expected unit,baseline,method,missing_reason")
    seen, reasons = set(), []
    lower = upper = observed = Decimal(0)
    complete = 0
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"line {reader.line_num}: wrong number of fields")
        unit, baseline, method, reason = (value.strip() for value in row.values())
        if not unit or unit in seen:
            raise ValueError(f"line {reader.line_num}: missing or repeated unit")
        seen.add(unit)
        a, b = (Decimal(x) if x else None for x in (baseline, method))
        if any(x is not None and (not x.is_finite() or not low <= x <= high) for x in (a, b)):
            raise ValueError(f"line {reader.line_num}: score outside metric bounds")
        if a is None or b is None:
            if not reason:
                raise ValueError(f"line {reader.line_num}: missing score needs a reason")
            reasons.append((unit, reason))
        else:
            if reason:
                raise ValueError(f"line {reader.line_num}: complete pair has a missing reason")
            complete += 1
            observed += b - a if direction == "higher" else a - b
        if direction == "lower":
            a, b = b, a
        lower += (b if b is not None else low) - (a if a is not None else high)
        upper += (b if b is not None else high) - (a if a is not None else low)
    if not seen:
        raise ValueError("no planned units")
    count = len(seen)
    decision = ("meets minimum under all allowed values" if lower >= minimum * count
                else "falls short under all allowed values" if upper < minimum * count
                else "depends on the missing scores")
    return count, complete, observed / complete if complete else None, lower / count, upper / count, decision, reasons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--low", type=Decimal, required=True)
    parser.add_argument("--high", type=Decimal, required=True)
    parser.add_argument("--minimum", type=Decimal, required=True)
    parser.add_argument("--direction", choices=("higher", "lower"), required=True)
    args = parser.parse_args()
    try:
        with args.ledger.open(encoding="utf-8-sig", newline="") as stream:
            n, paired, mean, low, high, decision, reasons = audit(
                stream, args.low, args.high, args.minimum, args.direction)
    except (OSError, ValueError, DecimalException, csv.Error) as exc:
        parser.error(str(exc))
    print(f"Complete pairs: {paired}/{n}")
    print("Complete-case mean gain:", f"{mean:.6g}" if mean is not None else "unavailable")
    print(f"Planned mean gain bounds: [{low:.6g}, {high:.6g}]")
    print(f"Threshold ({args.minimum}): {decision}")
    for unit, reason in reasons:
        print(f"Missing: {unit!r} ({reason!r})")


if __name__ == "__main__":
    main()
