# Check the numbers in a paired figure and caption

Run this after moving or editing a bundle from the VEC paper-figure
exporter. It compares the unit and outcome counts in the SVG against the
caption and summary, checks the direction of improvement, and accepts
the caption's displayed precision for the mean and median.

From the repository root:

```bash
python3 figure-consistency/check.py paper-figure/examples/output
```

The bundled figure passes. To see a failure, copy that folder to a scratch
directory, change `n = 6` to `n = 7` in its caption, and check the copy.
A mismatch exits 1. A read or parse error exits 2.

The check recognizes the exporter's caption format. It does not inspect
arbitrary prose, verify plot geometry, or compare the bundle with the
original measurements.
