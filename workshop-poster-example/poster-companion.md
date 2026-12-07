# Companion to the one-page poster: one number, one capture

The printable poster is [`poster.pdf`](poster.pdf). Its source is [`poster.tex`](poster.tex), and the figure data are drawn by [`build_poster.py`](build_poster.py) into [`figures.tex`](figures.tex). This page lists every number on the poster, where it comes from, and how it is checked.

## The claim, in plain words

A row count from one saved leaderboard capture reproduces exactly from its file. When comparing captures, check the split, the set of boards in scope, and whether there are missing days.

## Why it matters to an optimization researcher

Public leaderboard numbers are often plotted as curves over time. If the archive changes the split or has no capture on a day, a plotted curve can move while the competition itself has not, so the reader needs the date, the split and the coverage before reading a trend.

## What is new here, and what is not

- The 377-of-436 reproduction is not new. It is the worked example in [archive-result-walkthrough](../archive-result-walkthrough/README.md), and the rebuttal example checks the same two counts in [workshop-rebuttal-example](../workshop-rebuttal-example/REBUTTAL.md).
- The coverage table is not new. It comes from [snapshot-coverage](../snapshot-coverage/README.md).
- New here: the coverage grid and the row-count bars share one date axis on one page, so the split change on 28 October and the 1 December gap can be seen in the same view. Figure 2 also shows the 585-row closed phase.
- Format: a single static page for printing, not slides. The figures are drawn in LaTeX from the archive by a short script, not made with the generic figure exporter.

## Terms, as they appear on the poster

| Term | Meaning on the poster |
| --- | --- |
| Capture | One saved response for one board, or for the overall table, on one date. |
| Overall file | The saved table of all entries for one day. |
| Entry | One line of the overall file. The file does not say whether an entry is a team or a submission. |
| Board | One scored column, for example T1 validation (`T1:val`). |
| Split | The validation or the test part of the competition. |
| Phase | The archive's own stage label: `p2`, `p3`, or `closed`. Its meaning is taken from the file, not checked outside it. |

## Numbers and where they come from

Paths are relative to this folder.

| Value on the poster | Where it appears | Source file | Check |
| --- | --- | --- | --- |
| 377 of 436 | Result 1 | [overall.json, 2026-10-27](../leaderboard-anatomy/snapshots/2026-10-27/overall.json) | `verify.py`; `archive-result-walkthrough/verify.py`; the sentence on the [chart page](../leaderboard-anatomy/index.html) |
| 436 rows, validation split, phase p2 | Result 1, Figure 2 | same file | `verify.py` |
| 17 of 23 | Result 2 | [overall.json, 2026-10-28](../leaderboard-anatomy/snapshots/2026-10-28/overall.json) | `verify.py`; `workshop-rebuttal-example/verify.py` |
| 23 rows, test split, phase p3 | Result 2, Figure 2 | same file | `verify.py` |
| 367 rows on 15 October | Figure 2 | [overall.json, 2026-10-15](../leaderboard-anatomy/snapshots/2026-10-15/overall.json) | `verify.py` |
| 585 rows, phase closed, 26 November to 6 December | Figure 2 caption | overall.json files for those dates | `verify.py` |
| 52 of 53 days with an overall file; none on 1 December | Result 3, Figure 2 | [coverage table](../snapshot-coverage/coverage-through-2026-12-06.csv) | `verify.py` (recomputes the table and compares it with the saved CSV) |
| Five board files present 15 to 26 October; T1 validation also on 27 October | Result 3, Figure 1 | same coverage table | `verify.py` |

The row count for a board is the number of overall entries whose `boards` object holds a non-empty value for that board. A recorded score of zero counts as a score. The script reads only whether the value is empty, not its size.

## How the figures are drawn

- `build_poster.py` reads the saved snapshots directly and uses the audit function from `snapshot-coverage` for Figure 1. It writes `figures.tex` with base LaTeX `picture` commands. No TikZ, no plotting library, and no image files are needed.
- Figure 1 cells are dark for an observed capture and pale for a missing one. A red line marks 28 October, the first test-split day.
- Figure 2 bars are gray for the validation split and blue for the test split. The 1 December column is left empty.
- `verify.py` regenerates the figure code in memory and compares it with `figures.tex`.

## Checks run

These are the checks in `verify.py`. Run it from the repository root with `python3 workshop-poster-example/verify.py`. It needs Python 3.8 or newer and reads only the saved archive.

- Recomputes 377 of 436, 17 of 23, the row counts used in Figure 2, and the 52-day overall coverage from the saved files.
- Confirms that the chart page prints the same 377 sentence.
- Recomputes the coverage table and compares it with the saved CSV, cell by cell.
- Checks that `poster.tex` and this companion state each key number.
- Checks that every relative link in this companion resolves to a file in the repository.
- Checks the PDF for one page, a 792 by 1224 point page size (11 by 17 inches), and embedded font files.

Last run on 2026-12-07: 35 checks passed, and the PDF has one page. The rendered page was also checked by eye at 60 and 150 dpi with Ghostscript.

Build with `python3 workshop-poster-example/build_poster.py`. It needs `pdflatex` with the `geometry`, `helvet`, `xcolor`, `graphicx` and `array` packages, which is what the installed TeX Live provides here.

## Limits

- Entries are not teams or submissions, and the poster does not count either. The archive does not say what an entry is.
- Counts are archive counts. Gaps are gaps in this archive, not in the official service, and the archive was not checked against the platform.
- Phase labels (`p2`, `p3`, `closed`) and the split names are used as the files state them.
- The poster uses only the T1 validation and test counts and the coverage table. It contains no biological analysis and no score comparisons for T2 or T3.
- Only one print size is produced, US tabloid, 11 by 17 inches. Conference boards are often larger. The PDF is vector, but the layout is fixed to this page size, so a different size needs a rebuild with another paper size. That rebuild was not tested.
- The PDF was checked by rasterizing it with Ghostscript at 150 dpi and reading the image. It has not been printed on a physical printer.
- The poster was not sent through a cold-read review by a separate reader, and no venue's LLM-use policy was checked, because no venue is named. Both are needed before a poster is submitted to a venue.
- This poster is a workshop-format example based on archived captures.
