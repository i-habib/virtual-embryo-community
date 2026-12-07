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

CSV mode (``--csv --id-column NAME``)
-------------------------------------
For result tables saved as CSV. Rows are matched by the value in one explicit
identity column, so the order of rows does not matter.

* Each file's identity column must be non-empty and unique to be compared. A key
  that occurs more than once in one file is reported as ``duplicate_key_in_*``
  and its rows are not compared.
* A key found in only one file is reported as ``missing_in_reproduced`` or
  ``extra_in_reproduced``.
* A column found in only one file is reported as ``missing_column_in_reproduced``
  or ``extra_column_in_reproduced``. Columns are matched by name, not position.
* Every cell is compared exactly as text, except the columns named with
  ``--numeric-column``. Those cells are parsed as finite decimal numbers and
  compared with ``--abs-tol`` / ``--rel-tol``. A cell that is not a plain decimal
  number (for example ``nan``, ``1e999`` or ``NA``) is compared as text.
  The identity column can never be numeric, so IDs such as ``007`` and ``7`` stay different.
* Tolerances are rejected unless at least one ``--numeric-column`` is named.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, TextIO, Tuple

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


# ---------------------------------------------------------------------------
# CSV tables: rows matched by an explicit identity column
# ---------------------------------------------------------------------------

# A plain decimal number. Deliberately narrower than float(): no "nan", "inf",
# underscores or surrounding spaces, so only clean numeric cells get a tolerance.
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


@dataclass(frozen=True)
class CsvTable:
    """A parsed CSV file: its column names in file order and its rows as dicts."""

    source: str
    columns: Tuple[str, ...]
    rows: Tuple[Dict[str, str], ...]


@dataclass(frozen=True)
class CsvComparison:
    """The result of comparing two CSV tables.

    ``matched_rows`` counts keys present exactly once in both files whose cells were
    compared. ``row_order_differs`` is informational only: it is never a difference.
    """

    differences: List[Difference]
    matched_rows: int
    row_order_differs: bool


def _quote(key: str) -> str:
    return json.dumps(key, ensure_ascii=False)


def _csv_row_path(key: str) -> str:
    return f"$.rows[{_quote(key)}]"


def parse_csv_text(text: str, id_column: str, source: str = "<string>") -> CsvTable:
    """Parse CSV text with a header row. Fully blank lines are skipped.

    Rejects: no header, duplicate column names, a missing identity column, a row whose
    field count differs from the header, and an empty identity cell. Cell text is kept
    exactly as written (no trimming, no type conversion).
    """
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)  # strict: unterminated quotes are errors
    header: Optional[List[str]] = None
    body: List[Tuple[int, List[str]]] = []
    try:
        for row in reader:
            if not row:
                continue
            if header is None:
                header = row
                continue
            if len(row) != len(header):
                raise InputError(
                    f"{source}: line {reader.line_num}: row has {len(row)} fields, "
                    f"header has {len(header)}"
                )
            body.append((reader.line_num, row))
    except csv.Error as exc:
        raise InputError(f"{source}: invalid CSV: {exc}") from None

    if header is None:
        raise InputError(f"{source}: no header row")
    seen: set = set()
    for name in header:
        if name in seen:
            raise InputError(f"{source}: duplicate column name {_render(name)}")
        seen.add(name)
    if id_column not in seen:
        raise InputError(
            f"{source}: no column named {_render(id_column)} "
            f"(columns: {', '.join(_render(c) for c in header)})"
        )

    id_index = header.index(id_column)
    rows: List[Dict[str, str]] = []
    for line_no, cells in body:
        if cells[id_index] == "":
            raise InputError(f"{source}: line {line_no}: identity column {_render(id_column)} is empty")
        rows.append(dict(zip(header, cells)))
    return CsvTable(source=source, columns=tuple(header), rows=tuple(rows))


def load_csv_table(path: str, id_column: str) -> CsvTable:
    """Read a UTF-8 CSV file (a leading byte-order mark is ignored) and parse it."""
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            text = handle.read()
    except OSError as exc:
        raise InputError(f"{path}: cannot read file: {exc.strerror or exc}") from None
    except UnicodeDecodeError as exc:
        raise InputError(f"{path}: file is not valid UTF-8: {exc.reason}") from None
    return parse_csv_text(text, id_column, source=path)


def _parse_decimal(text: str) -> Optional[float]:
    if not _DECIMAL.fullmatch(text):
        return None
    value = float(text)
    return value if math.isfinite(value) else None


def _numbers_within(a: float, b: float, abs_tol: float, rel_tol: float) -> Tuple[bool, Optional[float]]:
    if a == b:
        return True, 0.0
    diff = abs(a - b)
    if not math.isfinite(diff):
        return False, None  # Fail closed when the difference cannot be represented.
    scale = max(abs(a), abs(b))
    return diff <= abs_tol + rel_tol * scale, diff


def _group_by_key(rows: Sequence[Dict[str, str]], id_column: str) -> Dict[str, List[Dict[str, str]]]:
    groups: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        groups.setdefault(row[id_column], []).append(row)
    return groups


def _compare_cell(
    path: str, a: str, b: str, numeric: bool, abs_tol: float, rel_tol: float, out: List[Difference]
) -> None:
    if a == b:
        return
    if numeric:
        na, nb = _parse_decimal(a), _parse_decimal(b)
        if na is not None and nb is not None:
            within, diff = _numbers_within(na, nb, abs_tol, rel_tol)
            if within:
                return
            detail = f"published {_render(a)}, reproduced {_render(b)}"
            if diff is not None:
                detail += f" (|difference| = {diff:.6g})"
            out.append(Difference("value", path, detail, published=a, reproduced=b, abs_diff=diff))
            return
    out.append(Difference(
        "value", path, f"published {_render(a)}, reproduced {_render(b)}",
        published=a, reproduced=b,
    ))


def compare_csv_tables(
    published: CsvTable,
    reproduced: CsvTable,
    id_column: str,
    numeric_columns: Sequence[str] = (),
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
) -> CsvComparison:
    """Compare two CSV tables row by row, matching rows on ``id_column``.

    Only the columns in ``numeric_columns`` use the tolerances. Every other cell, and
    every identity value, must match exactly.
    """
    abs_tol = validate_tolerance("abs_tol", abs_tol)
    rel_tol = validate_tolerance("rel_tol", rel_tol)

    numeric: List[str] = []
    for name in numeric_columns:
        if name == id_column:
            raise InputError(f"column {_render(name)} is the identity column and cannot have a tolerance")
        if name not in published.columns:
            raise InputError(f"numeric column {_render(name)} is not in {published.source}")
        if name not in numeric:
            numeric.append(name)
    for table in (published, reproduced):
        if id_column not in table.columns:
            raise InputError(f"{table.source}: no column named {_render(id_column)}")

    out: List[Difference] = []
    pub_columns, rep_columns = set(published.columns), set(reproduced.columns)
    for name in published.columns:
        if name not in rep_columns:
            out.append(Difference(
                "missing_column_in_reproduced", f"$.columns[{_quote(name)}]",
                "column is in the published table but not in the reproduced table",
            ))
    for name in reproduced.columns:
        if name not in pub_columns:
            out.append(Difference(
                "extra_column_in_reproduced", f"$.columns[{_quote(name)}]",
                "column is in the reproduced table but not in the published table",
            ))
    common = [name for name in published.columns if name in rep_columns and name != id_column]

    pub_groups = _group_by_key(published.rows, id_column)
    rep_groups = _group_by_key(reproduced.rows, id_column)
    for key, group in pub_groups.items():
        if len(group) > 1:
            out.append(Difference(
                "duplicate_key_in_published", _csv_row_path(key),
                f"key occurs {len(group)} times in the published table; its rows are not compared",
            ))
    for key, group in rep_groups.items():
        if len(group) > 1:
            out.append(Difference(
                "duplicate_key_in_reproduced", _csv_row_path(key),
                f"key occurs {len(group)} times in the reproduced table; its rows are not compared",
            ))
    for key, group in pub_groups.items():
        if key not in rep_groups:
            out.append(Difference(
                "missing_in_reproduced", _csv_row_path(key),
                f"row is in the published table but not in the reproduced table ({id_column} = {_render(key)})",
                published=dict(group[0]) if len(group) == 1 else _ABSENT,
            ))
    for key, group in rep_groups.items():
        if key not in pub_groups:
            out.append(Difference(
                "extra_in_reproduced", _csv_row_path(key),
                f"row is in the reproduced table but not in the published table ({id_column} = {_render(key)})",
                reproduced=dict(group[0]) if len(group) == 1 else _ABSENT,
            ))

    matched = 0
    for key, group in pub_groups.items():
        rep_group = rep_groups.get(key)
        if rep_group is None or len(group) > 1 or len(rep_group) > 1:
            continue
        matched += 1
        pub_row, rep_row = group[0], rep_group[0]
        row_path = _csv_row_path(key)
        for name in common:
            _compare_cell(
                _child_key(row_path, name), pub_row[name], rep_row[name],
                name in numeric, abs_tol, rel_tol, out,
            )

    shared_published = [key for key in pub_groups if key in rep_groups]
    shared_reproduced = [key for key in rep_groups if key in pub_groups]
    return CsvComparison(
        differences=out,
        matched_rows=matched,
        row_order_differs=shared_published != shared_reproduced,
    )


def _csv_settings_text(id_column: str, numeric_columns: Sequence[str], abs_tol: float, rel_tol: float) -> str:
    numeric_text = ", ".join(_render(name) for name in numeric_columns) or "none"
    return (
        f"csv, id column {_render(id_column)}, numeric columns: {numeric_text}, "
        f"abs_tol={abs_tol:g}, rel_tol={rel_tol:g}"
    )


def format_csv_text_report(
    comparison: CsvComparison,
    published_name: str,
    reproduced_name: str,
    id_column: str,
    numeric_columns: Sequence[str],
    abs_tol: float,
    rel_tol: float,
) -> str:
    settings = _csv_settings_text(id_column, numeric_columns, abs_tol, rel_tol)
    summary = f"{comparison.matched_rows} row(s) matched"
    if comparison.row_order_differs:
        summary += "; row order differs and is ignored"
    diffs = comparison.differences
    if not diffs:
        return f"MATCH: {published_name} and {reproduced_name} agree ({settings}; {summary})."
    lines = [
        f"DIFFERENCE: {len(diffs)} difference(s) between {published_name} and "
        f"{reproduced_name} ({settings}; {summary})."
    ]
    lines.extend(f"  {diff.describe()}" for diff in diffs)
    return "\n".join(lines)


def format_csv_json_report(
    comparison: CsvComparison,
    published_name: str,
    reproduced_name: str,
    id_column: str,
    numeric_columns: Sequence[str],
    abs_tol: float,
    rel_tol: float,
) -> str:
    report = {
        "status": "match" if not comparison.differences else "difference",
        "mode": "csv",
        "published": published_name,
        "reproduced": reproduced_name,
        "id_column": id_column,
        "numeric_columns": list(numeric_columns),
        "abs_tol": abs_tol,
        "rel_tol": rel_tol,
        "matched_rows": comparison.matched_rows,
        "row_order_differs": comparison.row_order_differs,
        "difference_count": len(comparison.differences),
        "differences": [diff.to_dict() for diff in comparison.differences],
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
    parser.add_argument("--csv", action="store_true",
                        help="compare CSV tables; rows are matched by --id-column (see CSV mode in the README)")
    parser.add_argument("--id-column", metavar="NAME", default=None,
                        help="CSV mode: the column whose value uniquely identifies each row (required with --csv)")
    parser.add_argument("--numeric-column", metavar="NAME", action="append", default=None,
                        help="CSV mode: a column compared with --abs-tol/--rel-tol; repeat for several. "
                             "All other columns, and the identity column, are compared exactly.")
    return parser


def _run_csv(args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    numeric = list(dict.fromkeys(args.numeric_column or []))
    try:
        published = load_csv_table(args.published, args.id_column)
        reproduced = load_csv_table(args.reproduced, args.id_column)
        comparison = compare_csv_tables(
            published, reproduced, args.id_column, numeric, args.abs_tol, args.rel_tol
        )
    except (InputError, ToleranceError) as exc:
        print(f"error: {exc}", file=err)
        return EXIT_INPUT_ERROR

    formatter = format_csv_json_report if args.json else format_csv_text_report
    print(formatter(comparison, args.published, args.reproduced, args.id_column, numeric,
                    args.abs_tol, args.rel_tol), file=out)
    return EXIT_MATCH if not comparison.differences else EXIT_DIFFERENCE


def main(argv: Optional[Sequence[str]] = None, stdout: Optional[TextIO] = None, stderr: Optional[TextIO] = None) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    parser = build_parser()
    args = parser.parse_args(argv)
    csv_only = args.id_column is not None or bool(args.numeric_column)
    if args.csv:
        if args.id_column is None:
            parser.error("--csv requires --id-column NAME")
        if args.id_column == "":
            parser.error("--id-column must not be empty")
        if (args.abs_tol > 0 or args.rel_tol > 0) and not args.numeric_column:
            parser.error("--abs-tol/--rel-tol in CSV mode need at least one --numeric-column")
        return _run_csv(args, out, err)
    if csv_only:
        parser.error("--id-column and --numeric-column are only valid with --csv")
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
