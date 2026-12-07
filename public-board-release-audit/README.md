# Public board release audit: are overall captures comparable across phases?

The community archive saves the public `/challenge/overall` response once a
day. Each saved file carries a `phase`, a `split`, and a list of `rows`. The
question here: can you count or compare those rows across the official phase
changes? Short answer: no. Each phase changes what a row means, so the rows
from one phase cannot be read as a series with the next.

This is an archive-usage audit. It does not rank teams or analyse biology.
Team names are used only to match a team between two captures. They are not
written to the output.

## What the archive shows

Source: the 52 `overall.json` captures in
`leaderboard-anatomy/snapshots/` (2026-10-15 to 2026-12-06). Phase transition
dates come from the archive's own note in
`test-phase-switchover/README.md` (checked there on 7 Dec 2026). This audit
did not re-fetch any official page.

| Captures | `phase` / `split` | Board keys in the file | Rows (teams) |
|---|---|---|---|
| 2026-10-15 to 2026-10-27 (13) | `p2` / `val` | 5 validation keys | 367 to 436 |
| 2026-10-28 to 2026-11-25 (29) | `p3` / `test` | 4 test keys | 23 to 509 |
| 2026-11-26 to 2026-12-06 (10, no 12-01) | `closed` / `test` | same 4 test keys | 585 |

1. **The row count drops at the P2→P3 switch.** 436 teams on 2026-10-27 and
   23 on 2026-10-28. Only 21 teams appear on both days. The 2026-10-28 file
   has 17 teams with a `T1:test` score, so a row is a team with a score on
   at least one board. It is not an active-entrant count. Every 2026-10-28 row
   has a score on at least one test board. A chart of `rows_teams` over time
   would show a fall of about 95 percent at the same time the split changed.
   These files cannot establish a change in participation.
2. **Board keys change.** The validation keys (`T1:val`, `T2:heart:val_interp`,
   `T2:heart:val_extrap`, `T2:embryo:val_interp`, `T3:gata4`) are replaced by
   test keys (`T1:test`, `T2:embryo:test_interp`, `T2:heart:test_extrap`,
   `T3:bcatenin`). There is no heart interpolation test key, and the T3 board
   has a different name. Scope is not comparable across the switch.
3. **Team sets are not cumulative inside P3.** Between 2026-11-24 and
   2026-11-25, 23 teams present on 11-24 are absent on 11-25. Across the 29
   P3 captures, 562 distinct teams appear, and on 11 of the 28 day-to-day
   steps at least one team present the day before is absent. So "rows on day
   t" does not mean "teams that have entered by day t".
4. **Closed-phase team membership is stable.** The same 585 team identifiers appear from
   2026-11-26 to 2026-12-06 (`carried_from_previous` 585 on every capture after
   11-26, with 0 new and 0 gone). The 2026-11-26 capture is the first closed
   file. Against 11-25 it has 108 new teams and 32 missing teams. The archive
   does not say why teams drop out.
5. **Per-board counts are much smaller than rows.** On 2026-10-27, 436 rows and
   377 teams with a `T1:val` score. On 2026-11-26, 585 rows and 453 with a
   `T1:test` score. "Teams on this board" and "rows" answer different
   questions. The counts are in `board_presence-through-2026-12-06.csv`.

### Repair in the public archive page

The previous page builder used the latest overall file across all splits.
Once the latest file contained test boards, the validation-board participation
counts disappeared. The builder now selects the latest validation overall file
on or before each board's capture date and labels the date in the report.
The regression test exercises both the split and date cutoffs.

## What already exists, and what it does not cover

- `leaderboard-anatomy/README.md` says "Validation-phase boards only" and
  lists the overall counts for 2026-10-15 (316 teams on T1). It uses separate per-board validation data. It does not measure phase changes in the overall archive.
- `snapshot-coverage/README.md` audits which files exist on each date. It says
  the archive has overall files only from 2026-10-28. It does not check
  whether those files can be compared with the earlier overall files.
- `test-phase-switchover/README.md` gives the transition dates (last P2
  capture 10-27, first P3 capture 10-28, first closed capture 11-26). It does
  not measure rows, team carry-over, or board keys.

So the question "are the overall rows comparable across the transitions?" is
not answered by any of the three. The answer is no, and this folder shows the
counts.

## Files

- `audit_overall_captures.py`: stdlib only, Python 3.8 or newer. Reads
  `../leaderboard-anatomy/snapshots/*/overall.json`. Writes
  `phase_audit-through-<last>.csv` and `board_presence-through-<last>.csv` to
  this folder and can diagnose how the old newest-file lookup behaved.
- `phase_audit-through-2026-12-06.csv`: one row per capture, with phase, split,
  board keys, `gap_days_since_previous`, `phase_changed_from_previous`, and
  carried, new, and gone teams against the previous capture.
- `board_presence-through-2026-12-06.csv`: one row per capture and board key,
  with `teams_with_score` and `rows_teams` side by side.
- `test_audit_overall_captures.py`: `unittest` tests on synthetic captures.

## Usage

```bash
cd public-board-release-audit
python3 audit_overall_captures.py                 # rewrite both CSVs and show the legacy lookup diagnostic
python3 audit_overall_captures.py --no-fetch-boards   # skip the legacy lookup diagnostic
python3 -m unittest -q test_audit_overall_captures    # tests (no pytest needed)
```

Use `--archive` and `--out-dir` to point at another snapshot folder or output.
The script does not read the live service.

Rules for citing these numbers:

- Compare rows only within one `phase`. Across a phase change, use the
  `teams_with_score` column for the board you care about, and check
  `board_keys` first.
- Call `rows_teams` "teams with a score on any board". Do not call it entrants
  or active teams. The archive does not record submissions.
- Keep the 2026-12-01 gap visible. The 2026-12-02 capture is 2 days after the
  previous one (`gap_days_since_previous` = 2).

## Limits

- The archive holds only daily capture files. It has no submission history and
  no reason codes, so it cannot say why a team left a capture.
- The workflow is scheduled daily. A successful capture is required for a date to appear. The times in
  `updated_at` are the service's own. Changes between captures are not visible.
- The phase dates are from the archive's own note, not from a re-read of the
  official timeline.
