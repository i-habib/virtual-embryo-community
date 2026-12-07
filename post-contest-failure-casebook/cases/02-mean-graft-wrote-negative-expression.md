# Case 2: a mean graft wrote output that the scorer rejects (submission-blender)

**Tool:** submission-blender, `vec_blender` (`vec-blend --method mean-graft`)
**Pinned revisions:** before `86f37e550290bbf741b5f8147aae23c4afcee915` (parent of `8da0ce2`); after `8da0ce29e8c6548243d98585cdd45021594d97f6` (`8da0ce2`, "Reject invalid negative mean grafts").
**Scorer used for the gate:** veckit `46d41e6`, the pin the blender used at the time (see case 1).

## Evidence

Fixture (`check_casebook.py` writes it): A is a 3 × 2 matrix of ones. B is zero except for a 9 in its third row, first column. A mean graft gives B the column means of A.

- **Before:** the command exits 0 and writes the output and its `.blend.json` sidecar. Two of six entries are negative (−2 in column 1 of rows 1 and 2).
- **Pinned veckit gate:** `score_h5ad._prediction` refuses that file with "prediction.X contains negative values; metrics expect log-normalized nonnegative data" (`probes/veckit_input_gate.py`).
- **After:** the command exits 1, writes no file, and says "mean-graft produced negative expression values (33.3% of entries)". With `--clip-min 0` it writes a file with no negative entries, which the pinned veckit accepts.
- **In the repository:** the commit message, and the root README at `3ff03d2`, which says the CLI "refuses to write the result unless a nonnegative floor is supplied".

## Failed assumption

A mean graft of nonnegative inputs gives a nonnegative output. The graft moves each column to the donor's mean, so a column with a large spread around a small mean can go below zero. The blender assumed that a later stage would catch this, and it reported success while writing the file.

## Decision

Refuse by default. Clipping is opt-in through `--clip-min 0`, and the error text states the cost: clipping gives up the exact-mean guarantee. The README gives the same trade-off. The failure now names the rule that broke and the flag that changes the outcome, and it writes no file.

## Repeatable check

```bash
python check_casebook.py --veckit-repo /path/to/veckit --out results
```

Case 2 is rows 12 to 17 of the output table.

## Limits

- Evidence level: reproduced on the pinned revisions, with the rule itself checked in the pinned scorer. The repository holds no field report of a rejected upload, and the upstream channels were not searched.
- The gate is the 46d41e6 scorer. The current official validator may differ, and the rules page was not checked.
- A two-matrix fixture shows the mechanism. It says nothing about how often real grafts go negative.
