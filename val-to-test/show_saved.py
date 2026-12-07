"""Print the saved heart_now results without scoring anything.

Reads results/analysis.json (written by analyse.py) and prints the headline tables from the README.
Standard library only, and it never reads stage files or calls veckit.

    python show_saved.py                       # default results file
    python show_saved.py --json path/to.json   # another analysis file
"""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def top(candidates, key, n=3):
    return sorted(candidates, key=lambda c: -c[key])[:n]


def fmt_ci(value, ci):
    return f"{value:.3f} ({ci[0]:.3f} to {ci[1]:.3f})"


def render(data):
    lines = []
    lines.append(f"config: {data['config']}   board: {data['board']}   veckit: {data['veckit']}   seeds: {data['seeds']}")
    lines.append(
        f"pairs: validation {data['pairs'][data['val_pair']]['inputs']} -> {data['pairs'][data['val_pair']]['target']}, "
        f"test {data['pairs'][data['test_pair']]['inputs']} -> {data['pairs'][data['test_pair']]['target']}"
    )
    lines.append("")
    cands = data["candidates"]
    for split, key in (("Validation", "val_mean"), ("Test", "test_mean")):
        lines.append(f"{split} top 3 by headline (mean over seeds; rank 1 = best):")
        for c in top(cands, key):
            rank_key = "val_rank" if key == "val_mean" else "test_rank"
            lines.append(f"  {c['name']:<40} {c[key]:6.2f}   rank {int(c[rank_key])} of {len(cands)}")
        lines.append("")
    corr = data["correlation"]
    lines.append("Rank agreement, validation vs test (95% seed-bootstrap interval):")
    lines.append(f"  Spearman  {fmt_ci(corr['spearman'], corr['spearman_ci'])}")
    lines.append(f"  Kendall   {fmt_ci(corr['kendall'], corr['kendall_ci'])}")
    lines.append("")
    lines.append("Two-slot regret in headline points (full set; perturbed = seeds resampled, 20% of candidates dropped):")
    lines.append(f"  {'rule':<4} {'full':>6} {'perturbed mean':>15} {'perturbed 5-95%':>20}")
    for rule in ("R1", "R2", "R3"):
        r = data["rules"][rule]
        p = r["perturbed"]
        lines.append(
            f"  {rule:<4} {r['full_set']['mean']:6.2f} {p['mean']:15.2f} {p['p5']:9.2f} to {p['p95']:.2f}"
            f"   {r['label']}"
        )
    lines.append("")
    lines.append("Limits: one pseudo pair per side, heart only, 3 seeds. See README.md, section Limits.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", default=str(HERE / "results" / "analysis.json"))
    args = parser.parse_args()
    data = json.loads(Path(args.json).read_text())
    print(render(data))
    report = HERE / "report.html"
    if report.exists() and Path(args.json) == HERE / "results" / "analysis.json":
        print(f"\nFull tables and figures: {report}")


if __name__ == "__main__":
    main()
