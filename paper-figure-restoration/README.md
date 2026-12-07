# Restore the paper-figure example from a Git archive

I exported `paper-figure/` from commit [1888369](https://github.com/i-habib/virtual-embryo-community/tree/1888369559e6257b080449f73b27ca28d384b9ce/paper-figure) into an empty directory. Using Python 3.12.3 on Linux aarch64, I ran the 20 tests and followed the README command. All tests passed. The new SVG, caption and summary matched the saved files byte for byte.

| Restored artifact | SHA-256 |
| --- | --- |
| Caption | `9f4a70ba15144f1e6ac166248a0b13c1a1cfafbb7bbe5e637c9d8eaa4dc3c971` |
| Summary | `2fc2d990025c5048ffd362cf94e09658059859c3fb5b3aad69298a50740ea21b` |
| Figure SVG | `7d0ec65236f73dae4d5d4e31517be0f03ad0a961f54bb8ec667fa680458cf104` |

To repeat, export that directory with `git archive 1888369559e6257b080449f73b27ca28d384b9ce paper-figure`, extract it into an empty directory, and run the commands in the archived README. Compare the resulting `demo-output/` against `examples/output/` with `diff -r examples/output demo-output`.

The check covers the fictional example on this platform. It does not assess rendering or scientific results.

## Python version check

I reran the 20-test suite and the documented export with CPython 3.12.3
and 3.13.18 on the same Linux host. All tests passed on both. The SVG,
caption, and JSON were byte-identical across the two versions and matched
the published example. This checks the example across interpreters on
one host. Other operating systems and other inputs were outside this run.
