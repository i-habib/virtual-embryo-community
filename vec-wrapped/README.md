# VEC Wrapped

A static, offline recap of the Virtual Embryo public leaderboard, built from the daily captures the community archive saved. It reflects the community archive through December 6, 2026. The page makes no network requests, sets no cookies and has no analytics.

## Open the recap

Download [dist/index.html](dist/index.html) and open it in a browser. Search for a team to see its dated highlights and copy its recap. The archive predates the official results.

Choose a period under **Card window** and download a 1200×630 PNG for a slide or recap. The card shows the last available value in that period, its date and track, and the archive source. A period in which the team was absent shows that no entry was listed. Use the dated table or copyable recap for the text version.

[Clean-checkout reproduction report](../reproduction-case-study/REPORT.md) records a byte-for-byte rebuild and the environment used.

## Build and check

```
python3 build_wrapped.py                  # reads ../leaderboard-anatomy/snapshots/*/overall.json, writes dist/
python3 -m unittest discover -s tests -v  # stdlib only; the JS parity test needs node and is skipped without it
```

`build_wrapped.py --snapshots DIR --out DIR` builds from another archive. The build refuses (exit 2, nothing written) on any unknown phase, board key, duplicate team, repeated rank, or `updated_at` that falls on another UTC day from its folder.

Published build files:

- `index.html`: one self-contained file, about 1.3 MB. Inline CSS and JS, data embedded as JSON.
- `build-manifest.json`: input file hashes (relative paths only), the output hash and size, the missing days, and the window dates.

The build is deterministic. The same inputs give the same bytes; no clock is read.

## Routes (anchors in `index.html`)

| Route | Content |
|---|---|
| `index.html#timeline` | One chip per calendar day; dashed chips are days with no capture |
| `index.html#validation` | P2 validation window: #1 changes and highest totals, by track |
| `index.html#test` | Test windows, shown separately: `#test-open` (P3 open) and `#test-closed` (after close) |
| `index.html#find` | Team search (JavaScript). Selecting a team writes `#team=<slug>` |
| `index.html#team=<slug>` | Deep link to one team: three windows, a sparkline, a dated table, and a copyable recap |
| `index.html#method` | Method and limits |

Without JavaScript the overview, timeline, window and method sections work; team search does not.

## Archive semantics

- Windows come from the archive's phase code: `p2` is validation (2026-10-15 to 2026-10-27), `p3` is test while P3 was open (2026-10-28 to 2026-11-25), and `closed` is test after close (from 2026-11-26). Each window is read on its own. No score is compared across windows, and no progress between windows is shown.
- Missing day: 2026-12-01 has no capture. It is shown as a gap. Nothing is carried forward or interpolated, and a leader change across a gap is dated to the gap, not to a day.
- Rank is the board's own rank, counted within each track. Human and agent ranks are not compared.
- Partner rows and reference (baseline) rows are not ranked and not searchable.
- "Anonymous" is not searchable, because it names different entrants. Its rows still count in highlights.
- Team identity is the exact name string. The archive has no team ids.
- Listed teams and captured rows are not submission counts. The page never states or infers submission counts.

## Files

- `build_wrapped.py`: the stdlib generator. `build_model` holds the highlight logic. `compose_recap` is the Python reference for the recap text.
- `assets/wrapped.css`: light and dark tokens, system fonts, reduced-motion rule.
- `assets/wrapped.js`: search, sparkline, dated table, recap copy. The recap text is composed here, and the tests check it against `compose_recap`.
- `tests/test_wrapped.py`: archive semantics on synthetic and real archives, escaping, offline output, CSP, manifest, reproducible build, contrast in both themes, and JS/Python recap parity.

## Limits

- Snapshots start 2026-10-15 and have one missing day. Coverage before the first capture is unknown.
- The archive keeps one overall capture per day, so intra-day changes are not visible.
- Team names are matched as text, so a renamed team looks like a new one.
- The recap text is copied as plain text; the page keeps no state and nothing is sent anywhere.
- Official results, winners and the organisers' own standings are not in this archive.
