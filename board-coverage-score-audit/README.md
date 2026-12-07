# Board coverage and score arithmetic in the public overall captures

The public overall table gives each team one `total`. That number is built from per-board scores, and a team with no score on a board is treated in a specific way. This folder measures that arithmetic on the 52 daily captures in [`leaderboard-anatomy/snapshots`](../leaderboard-anatomy/snapshots/) (2026-10-15 to 2026-12-06, no capture on 2026-12-01). It does not rank teams, decompose rank changes ([rank-change-explainer](../rank-change-explainer/) does that), or check which files exist ([snapshot-coverage](../snapshot-coverage/) does that).

Pinned input: the 52 `overall.json` files, with SHA-256 hashes in [`manifest-through-2026-12-06.json`](manifest-through-2026-12-06.json). The last commit that touched the snapshot folder is `3b11d9ad`. Run `git log -1 -- leaderboard-anatomy/snapshots` to confirm the pin.

## Short answers

1. **The archive matches the published rule.** Section 13 says the overall score sums the mean board score for each task, with zero for a board never attempted. The audit reproduces all 16,033 saved team rows. [Official rules](https://virtualembryo.ai/challenge/rules)
2. **Missing board coverage is counted as zero.** A missing board enters the task mean as 0, and a task with no boards counts as 0 in the total. In the last capture of each phase and track, 16% to 58% of team rows are partial (table below).
3. **The size of a missing board's contribution cannot be recovered from the archive.** Each missing slot can move a total by at most 100 divided by the number of boards in its task. Board files never list a team that lacks that board, so they cannot supply the missing value.
4. **Totals alone cannot support claims about shared-board performance.** Between teams with different board sets, the total ordering reverses a shared-board dominance in 5.6% to 41.8% of comparable pairs in the last capture of each phase and track. Among complete rows the reversal count is zero.

## Reconstructing the published calculation

For a team on a capture, with `n_T` boards in task `T` on that capture:

- task score `T` = (sum of the team's scores on task `T`'s boards that have a score) / `n_T`
- if no board of task `T` has a score, the task value is `null`
- total = sum over `T1`, `T2`, `T3` of the task value, with `null` counted as 0

The capture stores the scores and the resulting totals. A missing board is an absent key in `boards`. A zero score is a value of 0.0 and never appears in the 52 captures, so a missing board and a real zero cannot be told apart in the total arithmetic.

Checks (all in [`rule_check-through-2026-12-06.csv`](rule_check-through-2026-12-06.csv)):

- 16,033 team rows, 0 task mismatches and 0 total mismatches, tolerance 1e-9.
- Also checked: 46 partner lines and 78 reference lines, with 0 mismatches.
- Board values are at most 4 decimals in all 50,722 cases. The largest board value is 89.0479.
- Task values and totals are not rounded. Every capture has totals with more than 6 decimals.
- No board key falls outside the capture's own board list.

Published display rounding was not checked, because no saved display output is in the repo.

## Coverage: how many rows are partial

A **partial row** has a score on some boards of the split but not all. A **task-partial** row has some but not all boards of a task. A **no-board** task has none. Full counts for each capture and track are in [`coverage_by_track-through-2026-12-06.csv`](coverage_by_track-through-2026-12-06.csv).

| Phase, split, track | Captures | Rows (range) | Partial rows (range) | Last capture: rows, partial | No T1 score (last) | T2 task-partial (last) |
|---|---:|---|---|---|---|---|
| P2, val, human | 13 | 296 to 349 | 45.7% to 49.0% | 2026-10-27: 349, 161 (46.1%) | 49 | 26 |
| P2, val, agent | 13 | 71 to 87 | 23.0% to 29.3% | 2026-10-27: 87, 20 (23.0%) | 10 | 6 |
| P3, test, human | 29 | 20 to 432 | 37.1% to 61.6% | 2026-11-25: 432, 250 (57.9%) | 137 | 122 |
| P3, test, agent | 29 | 3 to 77 | 0.0% to 40.0% | 2026-11-25: 77, 18 (23.4%) | 7 | 5 |
| Closed, test, human | 10 | 488 | 50.2% (every capture) | 2026-12-06: 488, 245 | 126 | 117 |
| Closed, test, agent | 10 | 97 | 16.5% (every capture) | 2026-12-06: 97, 16 | 6 | 3 |

The row counts in P3 rise during the first weeks of the phase. Read the ranges as a time series of partial shares, not as a stable population. The archive does not record entrants or submissions, so a row is a team with a saved entry.

## Magnitudes: what a missing board can cost

Each missing slot changes the total by `s / n_T`, where `s` is the board score the team would have had. The archive does not contain `s` for a team without the board. Two things follow.

- **Bounds only.** The score lies between 0 and 100 (the scale stated in [leaderboard-anatomy](../leaderboard-anatomy/README.md)). A missing slot therefore costs at most 100 / `n_T` points. That is 100 for a missing T1 or T3 board, 50 for one of two test T2 boards, and 33.3 for one of three validation T2 boards. The per-capture median and maximum of these bounds, over partial rows only, are in [`missing_board_magnitude-through-2026-12-06.csv`](missing_board_magnitude-through-2026-12-06.csv).
- **Board files do not identify them.** The same-day board files list only the top 200 teams with a score on that board. Across the 52 captures, 12,200 present slots match a board file with no disagreement, which confirms the check is working. Zero missing slots have an entry in a board file. A team that lacks a board never appears in that board's file, so the file cannot give its value.

This is an arithmetic bound on a term in the total. It is not an estimate of any team's score, and it does not say what the team would have ranked.

## Shared boards: can totals compare two teams?

For each pair of teams in one capture and track with at least two boards in common, the script checks whether one team scores at least as high on every shared board and higher on one (**dominance**), and whether the other team has the higher total (**reversal**). The files are [`shared_board_reversals-through-2026-12-06.csv`](shared_board_reversals-through-2026-12-06.csv).

- **Complete rows: 0 reversals.** Across all captures, 317,897 dominated pairs have both rows complete. No such pair reverses, as expected, since each board has a positive weight in the total.
- **Partial rows: reversals are common.** Last captures:

| Phase, track | Date | Dominated pairs | Reversed | Share |
|---|---|---:|---:|---:|
| P2 val, human | 2026-10-27 | 16,859 | 2,518 | 14.9% |
| P2 val, agent | 2026-10-27 | 1,808 | 101 | 5.6% |
| P3 test, human | 2026-11-25 | 27,813 | 11,635 | 41.8% |
| P3 test, agent | 2026-11-25 | 857 | 186 | 21.7% |
| Closed test, human | 2026-12-06 | 38,825 | 12,959 | 33.4% |
| Closed test, agent | 2026-12-06 | 2,108 | 159 | 7.5% |

So a higher total does not show better performance on the boards two teams share, whenever their board sets differ. Claims of that kind need the per-board values for the shared boards.

## Board changes within a phase

[`board_changes-through-2026-12-06.csv`](board_changes-through-2026-12-06.csv) compares consecutive captures. It counts board values that changed, dropped (present, then absent for the same team name), or were added. Matching is by team name within track, and a renamed team looks like a drop plus an add.

- 98 steps are compared. The two phase boundaries (2026-10-27 to 10-28, and 2026-11-25 to 11-26) are excluded because the board keys and phase change there.
- Changed values: 1,406 human and 426 agent.
- Dropped values: 52, all in the human track, on 4 days. On 2026-11-25, 48 values were dropped and 26 teams' totals fell as a result. The same day added 45 values. The archive does not say whether these are removals, renames, or capture errors.
- The drop on 2026-11-25 happened inside a phase, so it is not a phase change.

## Limits

- Section 13 defines the arithmetic. The archive additionally shows how missing task values are represented.
- Team names are the only identity in the archive. Renames and duplicate names are not separated.
- The archive keeps one capture per day, with no capture on 2026-12-01, so day-to-day changes may hide intraday moves.
- Board files end on 2026-10-26 (2026-10-27 has T1 only), and each lists only the top 200 teams. The test-phase board files are not in the archive.
- Display rounding and the live page were not checked.
- Only the arithmetic is measured here. Nothing says why a team lacks a board.

## Files

- `board_coverage_audit.py`: stdlib only, Python 3.8 or newer. Reads `../leaderboard-anatomy/snapshots/*/overall.json` and same-day board files. Writes the five CSVs and the manifest above. It never calls the live service.
- `test_board_coverage_audit.py`: seven `unittest` tests on synthetic captures for the rule, bounds, dominance, and board changes.
- Outputs, all dated through 2026-12-06: `rule_check`, `coverage_by_track`, `missing_board_magnitude`, `shared_board_reversals`, `board_changes`, and `manifest`.

## Usage

```bash
python3 board-coverage-score-audit/board_coverage_audit.py            # rewrite the outputs (exit 1 if the rule fails)
python3 -m unittest -q board-coverage-score-audit/test_board_coverage_audit.py
```

Use `--archive` and `--out-dir` to point at another snapshot folder or output folder.

## Rules for citing these numbers

- Compare rows only within one phase and split, and only within one track.
- Quote the bound as "at most 100 divided by the number of boards in the task". Do not quote a point loss for any team.
- Do not describe a reversal as a team being better or worse. It describes the total arithmetic for two rows.
- Call `rows` "team rows with a score on any board". The archive does not record entrants or submissions.
- Keep the 2026-12-01 gap visible.
