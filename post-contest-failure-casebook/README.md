# Post-contest failure casebook

Three checked cases from the history of this repository's community tools. Each case is a software or reporting decision that turned out wrong, or that was later changed, with the evidence for it.

Every case gives:

- the pinned revisions before and after the change, as full commit hashes;
- a generated toy input or a synthetic probe, with no challenge data and no network access;
- a repeatable check in `check_casebook.py` that re-runs the behaviour on both revisions.

Each case file has the same sections: evidence, failed assumption, decision, repeatable check, and limits.

## The cases

| # | Tool | Revisions (before → after) | Failed assumption | Decision | Evidence level |
|---|---|---|---|---|---|
| [1](cases/01-shape-score-depends-on-row-order.md) | veckit shape metrics | `46d41e6` → `cc3859a` | A perfect copy scores 1 whatever its row order; a version name identifies the code | Score identified by code hash; Shashwat Srivastav's fix merged upstream in [PR #9](https://github.com/aristoteleo/veckit/pull/9) | [Upstream issue #7](https://github.com/aristoteleo/veckit/issues/7) and reproduced here |
| [2](cases/02-mean-graft-wrote-negative-expression.md) | submission-blender | `86f37e5` → `8da0ce2` | A mean graft of nonnegative inputs is nonnegative | Refuse by default; clip only with `--clip-min 0` | Commit and README, reproduced, and the pinned scorer's own refusal |
| [3](cases/03-tolerance-widened-after-failing-test.md) | submission-blender tests | `a22d2aa` → `ac3ec95` | A fixed 1e-4 bound on a match diagnostic is a safe pass line | Bound raised to 1e-3 with no reason given | Reproduced; no explanation in the commit |

Cases 2 and 3 come from the same tool. They were chosen for different failure types: an output the scorer rejects, and a test bound that was changed.

Evidence levels:

- **Upstream:** a public issue or pull request outside this repository.
- **In repo:** a commit message, README or test in this repository's history.
- **Reproduced:** the behaviour was run on the pinned revisions by `check_casebook.py`.

## Run the check

The script never fetches. It needs a veckit clone that already has the two pinned commits.

```bash
python3 -m venv casebook-env && . casebook-env/bin/activate
pip install numpy scipy pandas anndata scikit-learn pytest
git clone https://github.com/aristoteleo/veckit /path/to/veckit
python post-contest-failure-casebook/check_casebook.py \
  --veckit-repo /path/to/veckit \
  --out post-contest-failure-casebook/results
```

The script exports each pinned revision with `git archive` into a temporary directory, so no working tree changes.

Exit status: `0` when all 22 expectations hold, `1` when one fails, `2` for a setup problem (a missing package, or a pinned commit missing from a clone).

The output table is also saved in [`results/results.md`](results/results.md) and [`results/results.json`](results/results.json).

## Last run

2026-12-07, Python 3.12.3, numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, anndata 0.13.5, scikit-learn 1.9.1, pytest 9.2.0. Result: 22 of 22 expectations hold, exit 0. Two other runs were also checked: a clone path that does not exist gives exit 2, and a changed `veckit_after` pin (set to the before commit) gives exit 1.

The probes can run alone:

```bash
python probes/veckit_shape_probe.py /path/to/veckit-tree
python probes/veckit_input_gate.py /path/to/veckit-tree prediction.h5ad
python probes/spatial_match_seed_probe.py /path/to/submission-blender-tree
```

## Scope and limits

- All inputs are generated arrays or a synthetic point cloud. No challenge data is used, and no biological result is claimed.
- Each case shows one behaviour at two revisions. Together they do not count bugs in the history.
- The check exercises individual metric functions and input checks. It does not run a full challenge evaluation or submit to any service.
- The casebook does not change code, does not propose fixes, and does not file issues.
- Case 1's real-scale numbers come from `scorer-versions/RESULTS.md`. This casebook did not rerun them.
