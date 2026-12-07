# release-smoke-check

Before you hand a release folder to another contestant, check that it contains every file you said it would. This small tool reads a manifest you write, looks at a folder you have already extracted, and reports which declared files are missing or unusable. It writes a JSON and/or Markdown receipt.

It answers one narrow question: **are all the declared required files present and valid in this folder?** It does not judge whether the README is good, whether the fixture is correct, or whether the expected output matches the model.

## What it checks

Each declared entry has one of five kinds:

| Kind | Typical file |
| --- | --- |
| `readme` | `README.md` with run instructions |
| `license` | the license text you are releasing under |
| `fixture` | a small input file someone needs to run the release |
| `expected_output` | the output the fixture should produce |
| `environment` | a file that pins the runtime, such as `requirements.txt` |

A manifest must declare at least one `readme` and one `license`. The other kinds are optional.

For every entry the tool reports one status:

| Status | Meaning |
| --- | --- |
| `ok` | present, a regular file, not zero bytes, and (if pinned) the sha256 matches |
| `missing` | not in the folder, or a broken symbolic link |
| `empty` | present but zero bytes |
| `not_a_file` | the declared path is a folder or special file |
| `hash_mismatch` | the sha256 in the manifest differs from the file |
| `outside_bundle` | the path, or a symbolic link on it, resolves outside the folder |
| `unreadable` | the OS refused a stat or read |

The verdict is `PASS` only when every declared item is `ok`.

## What it does not do

- It never runs anything from the folder, never extracts archives (give it an extracted folder), and never opens a network connection.
- It never reads or shows file contents. Declared files are only checked for existence, size and, if you pin one, a hash.
- It does not scan for secrets, and it does not judge whether a file is allowed in the release. Check the rules and your own data-use notes separately.
- It does not look for undeclared files. Extra files are not a failure here.

## Manifest

Save this as `release_manifest.json` at the top of the folder, or pass another path with `--manifest`:

```json
{
  "schema_version": 1,
  "release": "Toy Predictor demo 0.1 (fictional)",
  "entries": [
    {"path": "README.md", "kind": "readme"},
    {"path": "LICENSE.txt", "kind": "license"},
    {"path": "data/tiny_input.csv", "kind": "fixture", "sha256": "<64 hex characters>"},
    {"path": "expected/tiny_output.csv", "kind": "expected_output"},
    {"path": "environment.txt", "kind": "environment"}
  ]
}
```

Paths are relative to the folder, use `/` as the separator, and may not be absolute or contain `..`. `sha256` is optional. Unknown keys and duplicate paths are rejected.

## Run it

Stdlib only, Python 3.10 or newer. No install step.

```bash
# Synthetic demo that passes
python3 release_smoke_check.py demo/bundle_complete --json receipts/complete.json --md receipts/complete.md

# Synthetic demo with one file removed; exits 1
python3 release_smoke_check.py demo/bundle_incomplete --md receipts/incomplete.md

# Tests
python3 -m unittest -v test_release_smoke_check.py
```

Receipts must be written outside the folder being checked. The tool refuses otherwise, so a receipt can never change what it checks.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | PASS: every declared item is present and valid |
| 1 | FAIL: at least one declared item is missing or invalid |
| 2 | The check could not run: bad arguments, folder not found, archive given instead of a folder, manifest invalid, or receipt not writable |

A saved example of the failing demo receipt is in [demo/example_receipt_incomplete.md](demo/example_receipt_incomplete.md).

## Files

- `release_smoke_check.py`: the tool.
- `test_release_smoke_check.py`: 28 narrow tests for manifest validation, every status, receipt rules, and the no-side-effects guarantee.
- `demo/bundle_complete/`: a fictional toy release that passes.
- `demo/bundle_incomplete/`: the same release with one expected output removed.
- `demo/example_receipt_incomplete.md`: the Markdown receipt from the incomplete demo.
