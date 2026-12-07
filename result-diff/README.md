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

## Scope

This tool compares two JSON documents. It does not interpret the numbers, decide
which tolerance is scientifically appropriate, or check how a result was produced.
Choosing tolerances, and deciding what counts as a successful reproduction, is up to
the person running the check.
