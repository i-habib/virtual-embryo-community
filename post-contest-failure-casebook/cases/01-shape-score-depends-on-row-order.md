# Case 1: a perfect copy scored below 1 (veckit before issue #7)

**Tool:** veckit, `common/shape_metrics.py`
**Pinned revisions:** before `46d41e63f42a9aab815db20b742feeccd249cb17` (`46d41e6`); after `cc3859ab2a2305efc4544815d3f44f660efa77d4` (`cc3859a`, main, merge of PR #9 on 2026-10-02, fix commit `a905603`).

## Evidence

Reproduced on both pinned trees with a synthetic 150-point cloud (`probes/veckit_shape_probe.py`, seed 7):

| check | before `46d41e6` | after `cc3859a` |
|---|---|---|
| occupancy_dice of a cloud against itself | 0.568 | 1.0 |
| sliced_wasserstein of a cloud against itself | 0.0365 | 1.5e-16 |
| canonical frames that are left-handed (200 row orders) | 105 | 0 |
| row-shuffled copies with occupancy_dice below 1 (50 shuffles) | 20 | 0 |
| proper z-rotations with occupancy_dice below 1 (24 angles) | 24 | 0 |

Upstream, the issue is veckit #7. The community's `scorer-versions/README.md` describes it: some proper rotations of a perfect prediction lower `occupancy_dice`, and on 3,000 cells of the released E9.5 file the value fell from 1.0 to as low as 0.83. This case relies on that description. The issue text and the real-file measurement were not rerun here.

Identification: `scorer-versions/which_veckit.py` reports the before tree as ambiguous between `pypi-0.1.0`, `pypi-0.1.1` and `git-46d41e6`, because their scoring modules are byte-identical. It reports the after tree as `git-main-cc3859a`.

## Failed assumption

1. **A perfect copy scores as a perfect match.** Before the fix, `_canonicalise` took the sign of each PCA axis from the SVD. Whether the resulting frame is left-handed depends on the row order of the file. The sign search in `occupancy_dice` and `sliced_wasserstein` covers only proper rotations (determinant +1). A left-handed frame in one cloud therefore cannot be matched to a right-handed frame in the other, and the score falls even when the two clouds are the same.
2. **A version name identifies the code.** Three PyPI releases and one git commit contain the same scoring modules. Only a hash of the modules tells them apart, and this pre-fix tree is ambiguous even to that check.

## Decision

- **Upstream:** the fix makes the basis right-handed inside `_canonicalise` and adds `tests/test_shape_rotation_invariance.py`.
- **In this community history:** the blender's requirements pin veckit at `46d41e6` as of its last pin change (`351ad77`, 2026-09-30). That pin predates the fix. The `scorer-versions` package then records the variants by hash and asks people to quote the `which_veckit` variant name whenever they compare numbers. The history we checked has no later change to that pin.

## Repeatable check

```bash
python check_casebook.py --veckit-repo /path/to/veckit --out results
```

Case 1 is the first 11 rows of the output table. The table in `results/results.md` shows the values.

## Limits

- The probe uses 150 generated points and 50 shuffles. It shows that the code path changes the score. It does not give the size of the effect on real submissions; for that, see `scorer-versions/RESULTS.md`.
- Every z-rotation in the probe gives the same 0.568 as the identity. That points to the frame handedness, not the rotation angle, as the cause. The probe does not separate the two causes in the issue.
- The scorer behind the leaderboard is not published, so this case says nothing about which version produced any board number.
