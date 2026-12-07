"""Convert a History Rescore export into a VEC Progress event file."""
import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import io
from pathlib import Path
import re
import sys

INPUT = ["submitted", "task", "file", "board", "board_score"]
OUTPUT = ["id", "date", "type", "label", "metric", "direction", "value", "note"]


def convert(stream):
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != INPUT:
        raise ValueError("expected the five History Rescore export columns")
    rows = []
    for row in reader:
        line = reader.line_num
        try:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("wrong number of fields")
            fields = [row[key].strip() for key in INPUT]
            submitted, task, filename, board, score = fields
            if any(not field or any(ord(ch) < 32 or ord(ch) == 127 for ch in field)
                   for field in fields):
                raise ValueError("each field must contain single-line text")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", submitted):
                raise ValueError("enter the verified submission date as YYYY-MM-DD")
            date.fromisoformat(submitted)
            if not re.fullmatch(r"T[1-3]:[A-Za-z0-9_]+(?::[A-Za-z0-9_]+)*", board):
                raise ValueError("enter the verified board key")
            metric = board.replace("_", "_u").replace(":", "_c")
            if len(metric) > 64 or len(filename.encode("utf-16-le")) > 400:
                raise ValueError("board key or file label exceeds VEC Progress limits")
            note = f"Board {board}. History Rescore export line {line}. Task {task}."
            if len(note.encode("utf-16-le")) > 2000 or len(rows) >= 10000:
                raise ValueError("export exceeds VEC Progress limits")
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", score):
                raise ValueError("expected a decimal score from 0 to 100")
            if not 0 <= Decimal(score) <= 100:
                raise ValueError("expected a score from 0 to 100")
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(f"source line {line}: {exc}") from exc
        rows.append([f"submission-{len(rows) + 1}", submitted, "result", filename,
                     metric, "higher", score, note])
    if not rows:
        raise ValueError("export contains no scored rows")
    result = io.StringIO(newline="")
    writer = csv.writer(result, lineterminator="\n")
    writer.writerow(OUTPUT)
    writer.writerows(rows)
    data = result.getvalue()
    if len(data.encode("utf-8")) > 5 * 1024 * 1024:
        raise ValueError("output exceeds the VEC Progress size limit")
    return data, len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        with args.source.open(encoding="utf-8-sig", newline="") as stream:
            result, count = convert(stream)
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            stream.write(result)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"{count} scored rows in, {count} events out", file=sys.stderr)


if __name__ == "__main__":
    main()
