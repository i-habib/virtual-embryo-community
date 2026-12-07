#!/usr/bin/env python3
"""Export a counts-only summary of an agent run for sharing.

The tool reads a Harness Lab ``trace.jsonl`` and writes a new JSON file (and
optionally a CSV table). It is built on an explicit allowlist of output fields:
each output value is copied from one named source field, and only if that field
has the expected type. Everything else in the trace is never copied, so free
text, paths, commands, titles, grader check strings, hashes, timestamps and
the input file name cannot reach the output. No text is scanned or matched.

The input file is opened read-only. The tool refuses an output path that is the
same file as an input (including hard-linked aliases).

This is a convenience for sharing run summaries. It is not a privacy, safety or
compliance certification, and the output should still be reviewed before it is
shared.

Standard library only. Run offline:

    python3 trace_share.py trace.jsonl -o summary.json --csv summary.csv
    python3 trace_share.py --demo out_dir/
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "trace-share-preview/0.1"

NOTICE = (
    "Counts-only export built from an allowlist of fields. It omits free text, "
    "stdout and stderr contents, paths, commands, titles, grader check strings, "
    "hashes, timestamps, role names and the input file name. Tasks are numbered "
    "in order of first appearance. This is not a privacy, safety or compliance "
    "certification. Review the output before sharing it."
)

# Event names that are counted by name. Any other event name is counted under
# "other", so an unexpected name in a trace is never copied out.
KNOWN_EVENTS = frozenset(
    {
        "run_start",
        "run_end",
        "task_start",
        "task_end",
        "agent_stdout",
        "agent_stderr",
        "stderr",
        "error",
        "agent_exit",
        "artifact",
        "grade",
        "tool_use",
        "tool_call",
    }
)
STDERR_EVENTS = frozenset({"agent_stderr", "stderr", "error"})
TOOL_EVENTS = frozenset({"tool_use", "tool_call"})

TASK_COLUMNS = (
    "label",
    "passed",
    "grader_passed",
    "returncode",
    "timed_out",
    "duration_seconds",
    "peak_rss_mb",
    "artifacts",
    "stderr_lines",
)

BUNDLED_EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "agent-trace-explorer" / "examples"
BUNDLED_EXAMPLES = ("reference.jsonl", "incomplete.jsonl")


class UsageError(Exception):
    """Raised for bad arguments or an unsafe output path."""


# --- typed field readers: a value is kept only if it has the expected type ---

def _as_bool(value: Any) -> bool | None:
    # type() check so that ints are not accepted as bools and bools are not ints.
    return value if type(value) is bool else None


def _as_int(value: Any) -> int | None:
    return value if type(value) is int else None


def _as_float(value: Any) -> float | None:
    if type(value) in (int, float) and math.isfinite(value):
        return float(value)
    return None


# --- reading ---------------------------------------------------------------

def read_events(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Return parsed JSON objects and the number of lines that were not usable.

    The file is opened read-only. Line contents are never echoed.
    """
    events: list[dict[str, Any]] = []
    unusable = 0
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                unusable += 1
                continue
            if isinstance(obj, dict):
                events.append(obj)
            else:
                unusable += 1
    return events, unusable


# --- summarising -----------------------------------------------------------

def _blank_task() -> dict[str, Any]:
    return {
        "passed": None,
        "grader_passed": None,
        "returncode": None,
        "timed_out": None,
        "duration_seconds": None,
        "peak_rss_mb": None,
        "artifacts": 0,
        "stderr_lines": 0,
    }


def _apply_task_event(rec: dict[str, Any], event: str, obj: dict[str, Any]) -> None:
    if event == "grade":
        passed = _as_bool(obj.get("passed"))
        if passed is not None:
            rec["grader_passed"] = passed
    elif event == "artifact":
        rec["artifacts"] += 1
    elif event in STDERR_EVENTS:
        rec["stderr_lines"] += 1
    elif event == "agent_exit":
        returncode = _as_int(obj.get("returncode"))
        if returncode is not None:
            rec["returncode"] = returncode
        timed_out = _as_bool(obj.get("timed_out"))
        if timed_out is not None:
            rec["timed_out"] = timed_out
    elif event == "task_end":
        for key in ("passed", "grader_passed", "timed_out"):
            value = _as_bool(obj.get(key))
            if value is not None:
                rec[key] = value
        returncode = _as_int(obj.get("returncode"))
        if returncode is not None:
            rec["returncode"] = returncode
        duration = _as_float(obj.get("duration_seconds"))
        if duration is not None:
            rec["duration_seconds"] = duration
        rss = _as_float(obj.get("peak_rss_mb"))
        if rss is not None:
            rec["peak_rss_mb"] = rss


def summarize(events: Iterable[dict[str, Any]], unusable_lines: int = 0) -> dict[str, Any]:
    """Build the allowlisted export. Raw task ids never leave this function."""
    label_for: dict[str, str] = {}
    records: dict[str, dict[str, Any]] = {}
    counts: Counter[str] = Counter()
    tool_calls = 0
    run_end: dict[str, Any] | None = None

    for obj in events:
        event = obj.get("event")
        event = event if isinstance(event, str) else ""
        counts[event if event in KNOWN_EVENTS else "other"] += 1
        if event in TOOL_EVENTS:
            tool_calls += 1
        if event == "run_end":
            run_end = obj

        task_id = obj.get("task_id")
        if not isinstance(task_id, str) or not task_id:
            continue
        if task_id not in label_for:
            label_for[task_id] = f"task-{len(label_for) + 1:02d}"
            records[task_id] = _blank_task()
        _apply_task_event(records[task_id], event, obj)

    tasks: list[dict[str, Any]] = []
    for task_id, label in label_for.items():
        rec = records[task_id]
        verdict = rec["passed"] if rec["passed"] is not None else rec["grader_passed"]
        tasks.append(
            {
                "label": label,
                "passed": verdict,
                "grader_passed": rec["grader_passed"],
                "returncode": rec["returncode"],
                "timed_out": rec["timed_out"],
                "duration_seconds": _round(rec["duration_seconds"], 3),
                "peak_rss_mb": _round(rec["peak_rss_mb"], 3),
                "artifacts": rec["artifacts"],
                "stderr_lines": rec["stderr_lines"],
            }
        )

    run_total = _as_int(run_end.get("tasks_total")) if run_end else None
    run_passed = _as_int(run_end.get("tasks_passed")) if run_end else None
    if run_end is None:
        known = [t["passed"] for t in tasks if t["passed"] is not None]
        run_total = len(known) if known else None
        run_passed = sum(1 for v in known if v) if known else None

    durations = [t["duration_seconds"] for t in tasks if t["duration_seconds"] is not None]
    rss = [t["peak_rss_mb"] for t in tasks if t["peak_rss_mb"] is not None]

    return {
        "schema": SCHEMA,
        "notice": NOTICE,
        "run": {"tasks_total": run_total, "tasks_passed": run_passed},
        "totals": {
            "events": sum(counts.values()),
            "unusable_lines": unusable_lines,
            "tasks_seen": len(tasks),
            "tool_calls": tool_calls,
            "stderr_lines": sum(t["stderr_lines"] for t in tasks),
            "artifacts": sum(t["artifacts"] for t in tasks),
            "duration_seconds_total": _round(sum(durations), 3) if durations else None,
            "peak_rss_mb_max": _round(max(rss), 3) if rss else None,
        },
        "event_counts": {name: counts[name] for name in sorted(counts)},
        "tasks": tasks,
    }


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def summarize_file(path: Path) -> dict[str, Any]:
    events, unusable = read_events(path)
    return summarize(events, unusable)


# --- writing ---------------------------------------------------------------

def check_output_paths(inputs: list[Path], outputs: list[Path]) -> None:
    """Refuse any output that is an input file (or a hard-linked alias of one)."""
    seen: list[Path] = []
    for out in outputs:
        resolved = out.resolve()
        if resolved in seen:
            raise UsageError(f"two outputs point to the same path: {out}")
        seen.append(resolved)
        for inp in inputs:
            if resolved == inp.resolve():
                raise UsageError(f"output would overwrite an input trace: {out}")
            if out.exists() and os.path.samefile(out, inp):
                raise UsageError(f"output is a hard-linked alias of an input trace: {out}")


def write_json(summary: dict[str, Any], path: Path) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, sort_keys=False)
        handle.write("\n")


def write_csv(summary: dict[str, Any], path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=TASK_COLUMNS)
        writer.writeheader()
        for task in summary["tasks"]:
            writer.writerow({key: "" if task[key] is None else task[key] for key in TASK_COLUMNS})


# --- command line ----------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trace_share.py",
        description="Write a counts-only, allowlisted summary of a Harness Lab trace.",
    )
    parser.add_argument("inputs", nargs="*", type=Path, help="trace.jsonl files to read (not modified)")
    parser.add_argument("-o", "--json-out", type=Path, help="path for the new JSON summary (one input only)")
    parser.add_argument("--csv", type=Path, dest="csv_out", help="optional path for a per-task CSV table")
    parser.add_argument(
        "--demo",
        type=Path,
        metavar="OUT_DIR",
        help="summarise the bundled fictional examples into OUT_DIR",
    )
    return parser


def run(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.demo is not None:
            if args.inputs or args.json_out or args.csv_out:
                raise UsageError("--demo takes no other inputs or output options")
            return _run_demo(args.demo)
        if len(args.inputs) != 1 or args.json_out is None:
            raise UsageError("give exactly one input trace and -o OUTPUT.json (or use --demo)")
        outputs = [args.json_out] + ([args.csv_out] if args.csv_out else [])
        check_output_paths(args.inputs, outputs)
        summary = summarize_file(args.inputs[0])
        write_json(summary, args.json_out)
        if args.csv_out:
            write_csv(summary, args.csv_out)
        print(f"wrote {args.json_out}" + (f" and {args.csv_out}" if args.csv_out else ""))
        return 0
    except (UsageError, OSError) as exc:
        print(f"trace_share: {exc}", file=sys.stderr)
        return 2


def _run_demo(out_dir: Path) -> int:
    inputs = [BUNDLED_EXAMPLES_DIR / name for name in BUNDLED_EXAMPLES]
    for path in inputs:
        if not path.is_file():
            raise UsageError(f"bundled example missing: {path}")
    out_dir.mkdir(parents=True, exist_ok=True)
    for path in inputs:
        stem = path.stem
        json_out = out_dir / f"{stem}.json"
        csv_out = out_dir / f"{stem}.csv"
        check_output_paths([path], [json_out, csv_out])
        summary = summarize_file(path)
        write_json(summary, json_out)
        write_csv(summary, csv_out)
        print(f"wrote {json_out} and {csv_out}")
    return 0


if __name__ == "__main__":
    sys.exit(run())
