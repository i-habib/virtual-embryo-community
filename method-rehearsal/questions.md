# Questions for the rehearsal, with checked answers

Every answer below was checked by `check_answers.py` in a fresh process. The checker also confirms that `result_diff.py` still has the hash it was written against. Run `python3 check_answers.py` from this folder before you rehearse. All inputs are synthetic: the `result-diff` fixtures and the two toy files in `demo/toy/`.

Two terms used below:

- **Tolerance**: how far apart two numbers may be and still count as equal.
- **Identity column**: the CSV column that names each row, such as `item_id`.

---

## Q1. Baseline choice: which file is the reference, and does the order matter?

**Question from the room:** "Why is your published file the first argument? Couldn't I just compare my two runs?"

**Answer.** The first file is the reference. The tool labels it `published` and the second `reproduced`. Swapping the two files keeps the verdict but flips the labels. On the JSON fixtures, `published.json` against `reproduced_diff.json` gives `extra_in_reproduced at $.metrics.extra_metric`. Swapping them gives `missing_in_reproduced at $.metrics.extra_metric`. The exit code is 1 both ways.

Use the author's published file as the reference. Comparing two of your own runs answers a different question: whether the method is deterministic on your machine. That is a useful check, but the tool's verdict then says nothing about the published numbers.

**Evidence**

```bash
cd ../result-diff
python3 result_diff.py fixtures/published.json fixtures/reproduced_diff.json        # exit 1
python3 result_diff.py fixtures/reproduced_diff.json fixtures/published.json        # exit 1, labels flipped
```

Source: the comparison rules in `result-diff/README.md` ("Comparison rules") and the module docstring in `result_diff.py`.

---

## Q2. Metric interpretation: what does `--abs-tol 1e-6` promise?

**Question from the room:** "So `--abs-tol 1e-6` means the values agree to six decimal places?"

**Answer.** No. It means the absolute difference may be up to 1e-6, whatever the size of the values. That is a tight check for numbers near 1 and no check at all for numbers near 1e-8.

The toy pair in `demo/toy/` shows this. `loss_small` is 2e-08 in the published file and 9e-07 in the reproduced file. The absolute difference is 8.8e-07, below 1e-6, so the tool exits 0. But the reproduced value is 45 times the published one. The gap is 97.8% of the larger value.

For values of any scale, use `--rel-tol`. The rule the tool applies is:

`|a - b| <= abs_tol + rel_tol * max(|a|, |b|)`

Both tolerances default to 0, so the default is an exact comparison. With `--rel-tol 1e-6` the same pair exits 1.

**Evidence**

```bash
cd ../result-diff
python3 result_diff.py ../method-rehearsal/demo/toy/published.json ../method-rehearsal/demo/toy/reproduced.json --abs-tol 1e-6   # exit 0
python3 result_diff.py ../method-rehearsal/demo/toy/published.json ../method-rehearsal/demo/toy/reproduced.json --rel-tol 1e-6   # exit 1
```

Or run `python3 demo/run_demo.py` from this folder, which does all three steps and checks the numbers.

Source: `result-diff/README.md` ("Comparison rules") and `result_diff.py` line 232, where `allowed = abs_tol + rel_tol * scale`.

---

## Q3. A tempting wrong explanation: "A-001 reproduced"

**Question to rehearse:** The CSV report lists only differences in `A-002`, `007` and a few others. The tempting story is: "The only lines that fail are about those rows, so `A-001` reproduced."

**Answer. This is wrong.** `A-001` appears twice in the reproduced file. The tool reports `duplicate_key_in_reproduced` for it and does not compare its rows at all. The report says so in the line itself: "its rows are not compared". Nothing was checked for `A-001`, so it is unverified. The overall verdict is exit 1, but a reader who scans only for value lines will miss that `A-001` was skipped.

The correct sentence for a slide is: "`A-001` was not compared, because its key is duplicated."

Also avoid the mirror-image mistake. Reordered rows are not a failure. The tool counts row order as never a difference. With `reproduced_match.csv` it exits 0 and says "row order differs and is ignored".

**Evidence**

```bash
cd ../result-diff
python3 result_diff.py fixtures/csv/published.csv fixtures/csv/reproduced_diff.csv \
  --csv --id-column item_id --numeric-column weight --abs-tol 1e-6                 # exit 1
# The line for A-001 is the duplicate notice only:
#   duplicate_key_in_reproduced at $.rows["A-001"]: key occurs 2 times ...; its rows are not compared
python3 result_diff.py fixtures/csv/published.csv fixtures/csv/reproduced_match.csv \
  --csv --id-column item_id --numeric-column weight --abs-tol 1e-6                 # exit 0, row order ignored
```

Source: `result-diff/README.md` ("CSV mode", rules for identity, duplicates and row order), `result_diff.py` lines 385 and 556–562, and `tests/test_csv_mode.py` line 136 onward ("duplicate keys are reported and not compared").

---

## Q4. Does exit 0 mean the method reproduced?

**Question from the room:** "So if it exits 0, the method is reproduced?"

**Answer.** No. The tool compares two files. It does not interpret the numbers, choose the tolerance for you, or check how a result was produced. Whether a tolerance is scientifically sensible is for the person running the check to decide, and the tool's output says the values agree only under the tolerances that were set.

**Evidence:** `result-diff/README.md`, section "Scope".

---

## Likely follow-ups

- **"Why not compare every column with a tolerance?"** Some columns, such as `runtime_s`, depend on the machine and should stay exact text or get their own tolerance. The tool does not choose for you. Tolerances need at least one named `--numeric-column`.
- **"Is the relative formula symmetric?"** Yes. It uses `max(|a|, |b|)`, so swapping the two files does not change whether a pair passes.
- **"What if the file is not valid JSON?"** Exit 2, with the reason on stderr. This is a different failure from exit 1, and the talk should not mix them up.
