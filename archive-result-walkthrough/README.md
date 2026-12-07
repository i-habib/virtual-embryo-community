# Follow one leaderboard number back to its source

The public chart page says 377 teams had a T1 validation score in the
October 27 capture. Here is how to reproduce that sentence from the
saved response, and why it can't be read as a total entrant count.

1. Start at the [T1 validation section](../leaderboard-anatomy/index.html#T1-val).
   It shows 200 individual board rows and cites a separate validation
   overall capture for the total with a score.
2. Open the [October 27 response](../leaderboard-anatomy/snapshots/2026-10-27/overall.json).
   It has 436 overall rows. Count a row if its `boards` object contains a
   non-null `T1:val` score. This gives 377. A recorded score of zero counts.
3. In the [page builder](../leaderboard-anatomy/build.py), follow
   `load_overall` to see how it selects a validation capture and
   `render_board` to see where the count is written into the page.
4. From the repository root, run `python3 archive-result-walkthrough/verify.py`.
   It recomputes 377 and verifies that the T1 section reports the same number.

This reproduces one archived statistic. It cannot tell how many
teams registered or submitted files.
