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
- It reads declared files to compute SHA-256 hashes. The JSON receipt includes the hashes and omits file contents.
- It does not scan for secrets, and it does not judge whether a file is allowed in the release. Check the rules and your own data-use notes separately.
- It does not look for undeclared files. Extra files are not a failure here, and the author's receipt does not cover them either: a file added to the folder after the author's check is not reported by the receiver comparison.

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

# Receiver check against the author's receipt
python3 release_smoke_check.py demo/bundle_complete --json receipts/author_receipt.json
python3 release_smoke_check.py demo/bundle_complete --compare-with receipts/author_receipt.json

# Tests
python3 -m unittest -v test_release_smoke_check.py
```

Receipts must be written outside the folder being checked. The tool refuses otherwise, so a receipt can never change what it checks.

## Receiver check against the author's receipt

The problem this solves: the receiver gets a folder and runs the check on it. A PASS only says the folder is complete now. It does not say the folder is the one the author checked. Before 0.2.0 only pinned fixtures had hashes, so a changed `expected/` file passed on both sides with nothing to compare.

Since 0.2.0 every readable declared file has a sha256 in the JSON receipt. The author saves the JSON receipt and sends it with the folder. The receiver checks the folder with the author's receipt:

```bash
# Author: check and keep the JSON receipt
python3 release_smoke_check.py release_folder --json author_receipt.json

# Receiver: check the downloaded copy against that receipt
python3 release_smoke_check.py received_folder --compare-with author_receipt.json --json receiver_receipt.json
```

The comparison reports a difference when any of these change: the manifest hash, the verdict, the set of declared paths, a kind or status, a size, or a sha256 the author recorded. Its output looks like this on the fictional demo after one line is appended to `expected/tiny_output.csv` (hashes shortened here):

```
release-smoke-check 0.2.0: PASS (5 of 5 declared items present and valid)
  MISMATCH against author receipt author_receipt.json:
    size_bytes expected/tiny_output.csv: author 42, receiver 51
    sha256 expected/tiny_output.csv: author 'd136e3...', receiver '54958c...'
```

The local verdict is still PASS in that case, which is why the comparison is needed. The comparison is recorded under `comparison` in the receiver's JSON receipt, and under a `Comparison with author receipt` section in the Markdown.

Limits:
- A receipt written by 0.1.0 has no hash for unpinned files. The comparison then checks only status and size for those files. The output says `PARTIAL MATCH` instead of `MATCH`, the Markdown says `PARTIAL`, and the JSON sets `content_fully_compared` to `false`; the count is in `entries_without_author_hash`. The exit code is still 0 in that case, so read the line, not only the code. Ask the author to re-run with 0.2.0 if you need the hashes.
- The receiver's `--json` and `--md` paths may not be the author's receipt file. The tool refuses that with exit 2 and writes nothing.
- The receiver must get the author's receipt by a channel the receiver trusts. A receipt sent with the folder can be swapped along with the folder. The comparison proves the folder matches the receipt, not who wrote the receipt.
- The comparison does not cover undeclared files (see above).
- If the author's receipt says FAIL, a matching folder still exits 1.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | PASS: every declared item is present and valid (and, with `--compare-with`, the folder matches the author's receipt) |
| 1 | FAIL: at least one declared item is missing or invalid, or the folder differs from the author's receipt |
| 2 | The check could not run: bad arguments, folder not found, archive given instead of a folder, manifest invalid, receipt not writable, or the author receipt has an unsupported format |

A saved example of the failing demo receipt is in [demo/example_receipt_incomplete.md](demo/example_receipt_incomplete.md).

## Files

- `release_smoke_check.py`: the tool.
- `test_release_smoke_check.py`: 41 narrow tests for manifest validation, every status, receipt rules, the receiver comparison, and the no-side-effects guarantee.
- `demo/bundle_complete/`: a fictional toy release that passes.
- `demo/bundle_incomplete/`: the same release with one expected output removed.
- `demo/example_receipt_incomplete.md`: the Markdown receipt from the incomplete demo.
