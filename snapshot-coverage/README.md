# Leaderboard snapshot coverage

The public Leaderboard Anatomy archive has a date attached to each saved
response. A chart made from those responses can accidentally compare an
October board with a December overall table. This audit shows which inputs
are actually available on the same date.

The [saved coverage table](coverage-through-2026-12-06.csv) covers October 15
through December 6, 2026. All five board files are present through October 26.
On October 27 only the T1 board file and the overall file are present. From
October 28 through December 6 the archive has overall files only, with no
capture on December 1. This is a gap in this archive. It gives no information
about the official service or about whether standings changed on those days.

For a longitudinal analysis across individual boards, use the common
October 15–26 window. If you use the overall file for later dates, label it
as overall standings and keep the December 1 gap visible.

## Refresh the table

From the repository root, run:

```bash
python3 snapshot-coverage/snapshot_coverage.py --end 2026-12-06
```

The tool reads the checked-in archive, writes CSV to standard output, and
needs Python 3.8 or newer. Each cell is `observed`, `missing`, or `invalid`.
An observed board file has the expected board ID and a row list. An observed
overall file parses as a JSON object. Missing dates are shown explicitly.
`--archive`, `--start`, and `--end` can check another saved interval.

The [archive's fetcher](../leaderboard-anatomy/fetch.py) defines the expected
files. The audit does not use the live service or read scores to fill gaps.
