# Why did my archived rank change?

Between the November 24 and 25 test captures, 266 of 323 matched human team names slipped in rank while their recorded totals held or improved. A rank is relative to who was listed and where. This tool accounts for changes using two dated captures.

```bash
python3 rank-change-explainer/explain.py 2026-11-24 2026-11-25 --track human
python3 rank-change-explainer/explain.py 2026-11-24 2026-11-25 --track agent
```

Add `--team 'Exact Display Name'` to see what changed for one team. Use two dates with the same phase, split and board keys. [VEC Wrapped](../vec-wrapped/) gives the timeline. The tool here takes two points in that timeline and explains the arithmetic behind the difference.

For a team present on both dates, count every retained team that goes above or below it. Count names that enter or leave the rows ahead of it separately. The four counts, plus the change in unnamed or unobserved slots above it, reconcile exactly with the reported rank change. “Appeared” refers to a name entering the saved table. It does not identify a submission or a registration.

| Track | Matched names | Rank fell while total held or improved | Of those, net loss fully accounted for by names added or removed |
| --- | ---: | ---: | ---: |
| Human | 323 | 266 | 2 |
| Agent | 71 | 59 | 9 |

The input is the saved `overall.json` from [November 24](../leaderboard-anatomy/snapshots/2026-11-24/overall.json) and [November 25](../leaderboard-anatomy/snapshots/2026-11-25/overall.json). Names are matched as displayed within a track. The captures lack stable team identifiers, so a renamed team could appear as a departure and an arrival. Anonymous rows are unmatched. The archive rank supplies the order even where totals round to the same value.

Run `python3 -m unittest discover -s rank-change-explainer` for the toy reconciliation, missing-slot, phase and stable-total checks.

I also checked the rank arithmetic on 14,387 matched rows across 49 successive capture pairs with identical phase, split and board keys.
