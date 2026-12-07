# Case 3: a test bound raised after the test failed (submission-blender)

**Tool:** submission-blender, `vec_blender.methods.spatial_transplant` and its test
**Pinned revisions:** before `a22d2aaaf482dd3038cebb22fe530098530ee806` (parent of `ac3ec95`); after `ac3ec95502ee918d35d8afd8186d0ce533cd64c2` (`ac3ec95`, "Fix spatial diagnostic tolerance").

## Evidence

- **Before:** `tests/test_methods.py::test_spatial_transplant_recovers_permuted_geometry_under_gene_shift` fails on its last line. `mean_match_distance` is 1.15e-4 against a bound of 1e-4. The two assertions before it pass: the recovered expression matches the original to 1e-6, and the recovered coordinates match to 1e-5.
- **Across seeds 5 to 34 at the before revision:** 25 of 30 exceed 1e-4. The median is 2.05e-4, the maximum is 5.18e-4, and none exceeds 1e-3 (`probes/spatial_match_seed_probe.py`).
- **After:** the bound is 1e-3 and the test passes.
- **In the repository:** the commit is a one-line change with no message body. Searching the tree at `ac3ec95` finds `mean_match_distance` only in the report and in the test. No comment or note gives a reason for the new bound.

## Failed assumption

A fixed bound of 1e-4 on `mean_match_distance` is a safe pass line for correct pairing. The pairing was correct at the failing revision: the assertions that check the pairing directly passed. Only the diagnostic bound failed, and it failed on most seeds.

## Decision

The bound was raised tenfold, to 1e-3. The measured spread supports 1e-3 for this test: the largest of 30 seeds is 5.2e-4. The commit does not say why the bound was chosen or what the residual is. This case does not establish the cause of the residual. In particular, it does not test whether float32 arithmetic is responsible.

## Repeatable check

```bash
python check_casebook.py --veckit-repo /path/to/veckit --out results
```

Case 3 is rows 18 to 22 of the output table. The seed sweep is `probes/spatial_match_seed_probe.py`, which runs against any blender tree.

## Limits

- One test shape: 12 cells, 7 genes and 3-D coordinates, from generated data. Thirty seeds.
- The check shows that the commit changed a bound the test was failing on. It does not show that the new bound is wrong. A threshold change can be correct when the residual is noise, and the cause was not measured here.
