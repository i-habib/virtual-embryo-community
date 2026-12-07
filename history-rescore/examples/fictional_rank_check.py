#!/usr/bin/env python3
"""Offline example of the summary that results/RESCORE.md reports, on invented numbers.

Everything here is fictional: six made-up files named widget_run_01 to widget_run_06, a made-up local
headline and a made-up board score for each. No release data, no veckit, no AnnData, no network.
It reuses the summary helpers in rescore.py (mean_or_none, sd_or_none, spearman), so the numbers it
prints follow the same definitions as the real report:

- "local minus board": the mean and sd of (local headline - board score) over the files;
- "Spearman rho": the rank correlation between local and board headlines, undefined below 3 files.

Run from any folder:  python3 examples/fictional_rank_check.py
Standard library only (rescore.py imports nothing outside it at module level).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rescore as rs  # noqa: E402

SEED = 11
N_FILES = 6


def fictional_history(seed: int = SEED, n: int = N_FILES) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        local = round(30.0 + rng.uniform(-3.0, 3.0), 2)
        # The "board" is the local headline plus invented noise, so the two mostly agree.
        board = round(local + rng.gauss(0.0, 1.5), 2)
        rows.append({"file": f"widget_run_{i:02d}", "local": local, "board": board})
    return rows


def summarise(rows: list[dict]) -> dict:
    diffs = [r["local"] - r["board"] for r in rows]
    rho, n = rs.spearman([r["local"] for r in rows], [r["board"] for r in rows])
    return {
        "n": n,
        "mean_diff": rs.mean_or_none(diffs),
        "sd_diff": rs.sd_or_none(diffs),
        "rho": rho,
    }


def fmt(x, nd=2):
    return "n/a" if x is None else f"{x:.{nd}f}"


def main() -> int:
    rows = fictional_history()
    s = summarise(rows)

    print("# Fictional rank check (invented numbers, not a board result)\n")
    print("| file | local | board | local minus board |")
    print("|---|---:|---:|---:|")
    for r in rows:
        print(f"| {r['file']} | {r['local']:.2f} | {r['board']:.2f} | {r['local'] - r['board']:.2f} |")
    print()
    print(f"- Local minus board: mean {fmt(s['mean_diff'])}, sd {fmt(s['sd_diff'])} (n={s['n']})")
    print(f"- Spearman rho, local vs board: {fmt(s['rho'], 3)} (n={s['n']})")

    # Two files: the same summary must report n/a for rho, as RESCORE.md does below 3 files.
    short = summarise(rows[:2])
    print(f"- With 2 files only: rho = {fmt(short['rho'], 3)} (n={short['n']})")

    # Self-checks so a broken helper fails loudly.
    assert s["n"] == N_FILES and s["rho"] is not None and -1.0 <= s["rho"] <= 1.0
    assert short["rho"] is None and short["n"] == 2
    assert abs(s["mean_diff"] - sum(r["local"] - r["board"] for r in rows) / N_FILES) < 1e-12
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
