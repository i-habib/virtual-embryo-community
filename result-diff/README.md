# result-diff

A small offline command-line tool that compares a published JSON results file
with a JSON result that someone reproduced independently. It uses only the Python
standard library, makes no network calls and writes no files.

It is meant for post-contest reproducibility checks: you have the published
numbers, you rerun the method, and you want a precise, auditable answer to
"do these agree, and if not, where do they differ?"

The fixtures are synthetic and generic. They contain no real data.

## Quickstart

Requires Python 3.8 or newer. Run from this directory:

```bash
# 1. Exact comparison of two identical files: exit 0.
python3 result_diff.py fixtures/published.json fixtures/published.json

# 2. A reproduction that differs by 1e-9 in one number.
#    Exact mode reports it (exit 1) ...
python3 result_diff.py fixtures/published.json fixtures/reproduced_match.json
# ... and an absolute tolerance accepts it (exit 0).
python3 result_diff.py fixtures/published.json fixtures/reproduced_match.json --abs-tol 1e-6

# 3. A reproduction with real disagreements: exit 1, each difference listed with its path.
python3 result_diff.py fixtures/published.json fixtures/reproduced_diff.json

# 4. Machine-readable output.
python3 result_diff.py fixtures/published.json fixtures/reproduced_diff.json --json

# 5. Bad input (missing file, truncated JSON, NaN): exit 2, message on stderr.
python3 result_diff.py fixtures/published.json fixtures/invalid_nonfinite.json
```

CSV tables (rows matched by an identity column; see [CSV mode](#csv-mode)):

```bash
# 6. Reordered rows and a 4e-7 change in one numeric column: exit 0 with a tolerance on that column only.
python3 result_diff.py fixtures/csv/published.csv fixtures/csv/reproduced_match.csv \
    --csv --id-column item_id --numeric-column weight --abs-tol 1e-6

# 7. Duplicate, missing, extra and changed rows and columns: exit 1, each one listed.
python3 result_diff.py fixtures/csv/published.csv fixtures/csv/reproduced_diff.csv \
    --csv --id-column item_id --numeric-column weight --abs-tol 1e-6
```

Run the tests from this directory:

```bash
python3 -m unittest discover -s tests -v
```

## Exit codes

| Code | Meaning |
|-----:|---------|
| 0 | The results match. |
| 1 | The results differ. The report lists every difference. |
| 2 | Input error: a file is unreadable or not valid UTF-8 JSON, it contains `NaN`/`Infinity` or a number that overflows to infinity, it has duplicate object keys, or an argument is invalid. |

argparse usage errors also exit with 2.

## Comparison rules

- **Numbers** (JSON integers and floats) match when
  `|a - b| <= abs_tol + rel_tol * max(|a|, |b|)`.
  Both tolerances default to 0, so the default is an exact comparison.
  Use `--abs-tol` for values near zero and `--rel-tol` for values of any scale.
  `1` and `1.0` are the same number. A pair too large to compare in floating point
  is reported as a difference.
- **Booleans, strings and nulls** must match exactly.
- **Types** must agree. For example, `true` in one file and `1` in the other is a
  difference, and so is a number versus a string. Children of a mismatched value
  are not compared.
- **Objects**: keys are compared one by one. A key found in only one file is
  reported as `missing_in_reproduced` or `extra_in_reproduced`.
- **Arrays** must have the same length. A length mismatch is reported, and the
  common prefix is still compared element by element.
- **Paths** use a JSON-path-like form: `$.metrics.per_class[2]`. Keys that are not
  plain identifiers are quoted: `$["a b"]["x-y"]`.

Tolerances must be finite numbers, zero or greater. Otherwise the tool exits with 2.

## CSV mode

For result tables saved as CSV. Add `--csv` and name the identity column with
`--id-column`. Rows are matched by that column, so row order does not matter.

```bash
python3 result_diff.py published.csv reproduced.csv --csv --id-column sample_id \
    --numeric-column score --numeric-column runtime_s --abs-tol 1e-6 --json
```

Rules:

- **Identity.** The identity column must exist in both files, and every cell in it must be
  non-empty. The value is compared exactly as text, so `007` and `7` are different rows.
  The identity column cannot have a tolerance.
- **Duplicates.** A key that appears more than once in one file is reported as
  `duplicate_key_in_published` or `duplicate_key_in_reproduced`. Its rows are not compared,
  because the match would be ambiguous.
- **Missing and extra rows.** `missing_in_reproduced` and `extra_in_reproduced`, with the row
  named by its key, for example `$.rows["A-010"]`.
- **Columns.** Columns are matched by name, not position. A column found in only one file is
  `missing_column_in_reproduced` or `extra_column_in_reproduced`.
- **Cells.** Every cell is compared as exact text, except the columns named with
  `--numeric-column`. Those cells are parsed as plain decimal numbers (no `nan`, `inf`,
  underscores or spaces) and compared with `--abs-tol` / `--rel-tol`, using the same formula as
  JSON numbers. A numeric column cell that is not a plain number is compared as text.
  In a numeric column, `1` and `1.0` are equal.
- **Tolerances need a column.** `--abs-tol` or `--rel-tol` without any `--numeric-column` is a
  usage error, so the tool never silently treats them as global.
- **Row order** is never a difference. The report says so when the shared rows are in a different
  order. The JSON report includes `row_order_differs` and `matched_rows`.
- **Parsing.** UTF-8 (a leading byte-order mark is ignored), a header row, and fully blank lines
  are skipped. Strict CSV quoting applies. Duplicate column names, ragged rows and an unterminated
  quote are input errors (exit 2). Cells are not trimmed.

Exit codes are the same as in JSON mode.

### Relevance to the public CSV report artifacts

Several public result files are CSV tables from this repository's analysis folders. Whether this
mode can compare one directly depends on whether a single column identifies each row:

- Single-column identity that works directly with `--id-column`: `prediction` in
  `intuition-lab/results/task2_scores.csv`, `task1_scores.csv` and `task3_scores.csv`;
  `candidate` in the `ensemble-lab/results/t*.csv` tables; `date_utc` in
  `snapshot-coverage/coverage-through-2026-12-06.csv`. These were checked by counting distinct values
  per column. The comparator was not run on the real files.
- No single identity column, so a key column must be built first. `comparison_grid.csv` is keyed
  by `experiment`, `level_A`, `level_B` and `method`; `scorer-versions/results/grid.csv` by
  `variant`, `case` and `metric`; `public-board-release-audit/board_presence-through-2026-12-06.csv`
  by date, phase, split and board key. This tool does not join on composite keys. Add one
  combined key column first. Without it, repeated keys are reported as duplicates and not compared.
- Numeric columns that depend on the machine, such as `runtime_s` and `peak_rss_mb` in
  `scorer-versions/results/grid.csv`, should not be compared exactly. Name only the columns
  where a tolerance is scientifically meaningful, and leave the rest as exact text.

The tool does not decide which columns or tolerances are meaningful. That choice belongs to the
person running the check.

## Library use

```python
import result_diff as rd

published = rd.load_json_file("fixtures/published.json")
reproduced = rd.load_json_file("fixtures/reproduced_diff.json")
for diff in rd.compare_results(published, reproduced, abs_tol=1e-6):
    print(diff.describe())
```

## Files

- `result_diff.py`: the library and the command-line entry point.
- `fixtures/`: synthetic inputs. `published.json` is the reference. `reproduced_match.json`
  differs only by a tiny numeric amount. `reproduced_diff.json` has several real
  differences. `invalid_*.json` are malformed.
- `tests/test_result_diff.py`: unit tests and CLI tests.
- `fixtures/csv/`: toy CSV tables with invented item names. `published.csv` is the reference.
  `reproduced_match.csv` has reordered rows, CRLF endings and tiny numeric changes.
  `reproduced_diff.csv` has real disagreements. `invalid_*.csv` are malformed.
- `tests/test_csv_mode.py`: tests for CSV mode.

## Scope

This tool compares two JSON documents. It does not interpret the numbers, decide
which tolerance is scientifically appropriate, or check how a result was produced.
Choosing tolerances, and deciding what counts as a successful reproduction, is up to
the person running the check.
