#!/usr/bin/env python3
"""Compare a published JSON result with an independently reproduced JSON result.

Standard library only. No network access, no file writes.

Comparison rules
----------------
* Numbers (JSON ints and floats, not booleans) match when
  ``|a - b| <= abs_tol + rel_tol * max(|a|, |b|)``. Both tolerances default to 0,
  so the default is an exact comparison. ``1`` and ``1.0`` are the same number.
* Booleans, strings and nulls must match exactly and must have the same JSON type.
* A value whose JSON type differs (for example a number in one file and a string
  in the other) is a ``type`` difference, and its children are not compared.
* Objects are compared key by key. A key present in only one file is reported as
  ``missing_in_reproduced`` or ``extra_in_reproduced``.
* Arrays must have the same length. A length mismatch is reported, and the common
  prefix is still compared element by element.
* Non-finite numbers (``NaN``, ``Infinity``, or literals such as ``1e400`` that
  overflow to infinity) and duplicate object keys make an input invalid.

Exit codes
----------
* 0: the results match.
* 1: the results differ. Each difference is reported with its path.
* 2: input error. A file could not be read or parsed, or an argument is invalid.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, TextIO

EXIT_MATCH = 0
EXIT_DIFFERENCE = 1
EXIT_INPUT_ERROR = 2

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_ABSENT = object()  # Marks a side that has no value (a missing or extra key).
_MAX_SHOWN_CHARS = 80


class InputError(Exception):
    """An input file is unreadable, is not JSON, or contains non-finite data."""


class ToleranceError(ValueError):
    """A tolerance is negative or not a finite number."""


@dataclass(frozen=True)
class Difference:
    """One disagreement between the published and the reproduced result.

    ``kind`` is one of: ``value``, ``type``, ``missing_in_reproduced``,
    ``extra_in_reproduced``, ``length``.
    ``path`` is a JSON-path-like string such as ``$.metrics.scores[2]``.
    ``published`` and ``reproduced`` hold the leaf values where they apply. They
    stay ``_ABSENT`` when that side has no value.
    """

    kind: str
    path: str
    detail: str
    published: Any = _ABSENT
    reproduced: Any = _ABSENT
    abs_diff: Optional[float] = None

    def describe(self) -> str:
        return f"{self.kind} at {self.path}: {self.detail}"

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"kind": self.kind, "path": self.path, "detail": self.detail}
        if self.published is not _ABSENT:
            out["published"] = self.published
        if self.reproduced is not _ABSENT:
            out["reproduced"] = self.reproduced
        if self.abs_diff is not None:
            out["abs_diff"] = self.abs_diff
        return out


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _reject_constant(name: str) -> Any:
    raise InputError(f"non-finite literal {name!r} is not allowed")


def _reject_duplicate_keys(pairs: List[tuple]) -> Dict[str, Any]:
    obj: Dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise InputError(f"duplicate object key {key!r}")
        obj[key] = value
    return obj


def _reject_overflow(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise InputError(f"number literal {text!r} overflows to a non-finite value")
    return value


def find_nonfinite(value: Any) -> Optional[str]:
    """Return the path of the first non-finite float in ``value``, or None."""
    stack: List[tuple] = [("$", value)]
    while stack:
        path, node = stack.pop()
        if isinstance(node, float) and not math.isfinite(node):
            return path
        if isinstance(node, dict):
            for key, child in node.items():
                stack.append((_child_key(path, key), child))
        elif isinstance(node, list):
            for index, child in enumerate(node):
                stack.append((f"{path}[{index}]", child))
    return None


def loads_strict(text: str, source: str = "<string>") -> Any:
    """Parse JSON text, rejecting NaN/Infinity, overflowing numbers and duplicate keys."""
    try:
        value = json.loads(
            text,
            parse_constant=_reject_constant,
            parse_float=_reject_overflow,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except InputError as exc:
        raise InputError(f"{source}: {exc}") from None
    except json.JSONDecodeError as exc:
        raise InputError(f"{source}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from None
    except RecursionError:
        raise InputError(f"{source}: JSON nesting is too deep") from None
    nonfinite = find_nonfinite(value)
    if nonfinite is not None:
        raise InputError(f"{source}: non-finite number at {nonfinite}")
    return value


def load_json_file(path: str) -> Any:
    """Read and parse a JSON file with the strict rules of :func:`loads_strict`."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise InputError(f"{path}: cannot read file: {exc.strerror or exc}") from None
    except UnicodeDecodeError as exc:
        raise InputError(f"{path}: file is not valid UTF-8: {exc.reason}") from None
    return loads_strict(text, source=path)


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def validate_tolerance(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToleranceError(f"{name} must be a number")
    if not math.isfinite(value) or value < 0:
        raise ToleranceError(f"{name} must be a finite number >= 0, got {value!r}")
    return float(value)


def _child_key(path: str, key: str) -> str:
    if _IDENTIFIER.fullmatch(key):
        return f"{path}.{key}"
    return f"{path}[{json.dumps(key, ensure_ascii=False)}]"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if _is_number(value):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _render(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False)
    if len(text) > _MAX_SHOWN_CHARS:
        text = text[: _MAX_SHOWN_CHARS - 3] + "..."
    return text


def _compare_numbers(a: Any, b: Any, path: str, abs_tol: float, rel_tol: float, out: List[Difference]) -> None:
    if a == b:
        return
    try:
        diff = abs(a - b)
        scale = max(abs(a), abs(b))
        allowed = abs_tol + rel_tol * scale
        diff_f: Optional[float] = float(diff)
        if math.isinf(diff_f):
            within = abs(a / scale - b / scale) <= abs_tol / scale + rel_tol
            diff_f = None
        else:
            within = diff <= allowed
    except OverflowError:
        within = False
        diff_f = None
    if within:
        return
    detail = f"published {_render(a)}, reproduced {_render(b)}"
    if diff_f is not None:
        detail += f" (|difference| = {diff_f:.6g})"
    out.append(Difference("value", path, detail, published=a, reproduced=b, abs_diff=diff_f))


def _compare(a: Any, b: Any, path: str, abs_tol: float, rel_tol: float, out: List[Difference]) -> None:
    if _is_number(a) and _is_number(b):
        _compare_numbers(a, b, path, abs_tol, rel_tol, out)
        return

    type_a, type_b = _type_name(a), _type_name(b)
    if type_a != type_b:
        out.append(Difference(
            "type", path,
            f"published is {type_a} ({_render(a)}), reproduced is {type_b} ({_render(b)})",
            published=a, reproduced=b,
        ))
        return

    if isinstance(a, dict):
        for key in sorted(a):
            child = _child_key(path, key)
            if key not in b:
                out.append(Difference(
                    "missing_in_reproduced", child,
                    "field is in the published result but not in the reproduced result",
                    published=a[key],
                ))
            else:
                _compare(a[key], b[key], child, abs_tol, rel_tol, out)
        for key in sorted(b):
            if key not in a:
                child = _child_key(path, key)
                out.append(Difference(
                    "extra_in_reproduced", child,
                    "field is in the reproduced result but not in the published result",
                    reproduced=b[key],
                ))
        return

    if isinstance(a, list):
        if len(a) != len(b):
            out.append(Difference(
                "length", path,
                f"published has {len(a)} items, reproduced has {len(b)}",
            ))
        for index in range(min(len(a), len(b))):
            _compare(a[index], b[index], f"{path}[{index}]", abs_tol, rel_tol, out)
        return

    # Booleans, strings and nulls: exact match.
    if a != b:
        out.append(Difference(
            "value", path,
            f"published {_render(a)}, reproduced {_render(b)}",
            published=a, reproduced=b,
        ))


def compare_results(
    published: Any,
    reproduced: Any,
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
) -> List[Difference]:
    """Return every difference between two parsed JSON values. An empty list means a match."""
    abs_tol = validate_tolerance("abs_tol", abs_tol)
    rel_tol = validate_tolerance("rel_tol", rel_tol)
    out: List[Difference] = []
    try:
        _compare(published, reproduced, "$", abs_tol, rel_tol, out)
    except RecursionError:
        raise InputError("JSON nesting is too deep to compare") from None
    return out


# ---------------------------------------------------------------------------
# Reporting and CLI
# ---------------------------------------------------------------------------

def format_text_report(
    diffs: Sequence[Difference],
    published_name: str,
    reproduced_name: str,
    abs_tol: float,
    rel_tol: float,
) -> str:
    settings = f"abs_tol={abs_tol:g}, rel_tol={rel_tol:g}"
    if not diffs:
        return f"MATCH: {published_name} and {reproduced_name} agree ({settings})."
    lines = [
        f"DIFFERENCE: {len(diffs)} difference(s) between {published_name} and "
        f"{reproduced_name} ({settings})."
    ]
    lines.extend(f"  {diff.describe()}" for diff in diffs)
    return "\n".join(lines)


def format_json_report(
    diffs: Sequence[Difference],
    published_name: str,
    reproduced_name: str,
    abs_tol: float,
    rel_tol: float,
) -> str:
    report = {
        "status": "match" if not diffs else "difference",
        "published": published_name,
        "reproduced": reproduced_name,
        "abs_tol": abs_tol,
        "rel_tol": rel_tol,
        "difference_count": len(diffs),
        "differences": [diff.to_dict() for diff in diffs],
    }
    return json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)


def _tolerance_arg(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError(f"must be a finite number >= 0, got {text!r}")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="result_diff.py",
        description=(
            "Compare a published JSON result with an independently reproduced JSON result. "
            "Exit 0 = match, 1 = differences, 2 = input error."
        ),
    )
    parser.add_argument("published", help="path to the published JSON results file")
    parser.add_argument("reproduced", help="path to the independently reproduced JSON file")
    parser.add_argument("--abs-tol", type=_tolerance_arg, default=0.0,
                        help="absolute tolerance for numbers (default: 0)")
    parser.add_argument("--rel-tol", type=_tolerance_arg, default=0.0,
                        help="relative tolerance for numbers, scaled by the larger magnitude (default: 0)")
    parser.add_argument("--json", action="store_true",
                        help="print the report as JSON instead of text")
    return parser


def main(argv: Optional[Sequence[str]] = None, stdout: Optional[TextIO] = None, stderr: Optional[TextIO] = None) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    args = build_parser().parse_args(argv)
    try:
        published = load_json_file(args.published)
        reproduced = load_json_file(args.reproduced)
        diffs = compare_results(published, reproduced, args.abs_tol, args.rel_tol)
    except (InputError, ToleranceError) as exc:
        print(f"error: {exc}", file=err)
        return EXIT_INPUT_ERROR

    formatter = format_json_report if args.json else format_text_report
    print(formatter(diffs, args.published, args.reproduced, args.abs_tol, args.rel_tol), file=out)
    return EXIT_MATCH if not diffs else EXIT_DIFFERENCE


if __name__ == "__main__":
    sys.exit(main())
