"""Build index.html from saved numeric output in this repository.

Reads only files that are already public in the repo:
  - ensemble-lab/atlas_results/comparison_grid.csv
  - ensemble-lab/atlas_results/diagnostic_associations.csv
  - the fictional trace summaries printed in agent-trace-explorer/examples/EXPECTED_OUTPUT.md

Run from this folder:  python3 build_index.py
Standard library only. Writes index.html next to this script.
"""

import csv
import html
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
GRID = REPO / "ensemble-lab" / "atlas_results" / "comparison_grid.csv"
ASSOC = REPO / "ensemble-lab" / "atlas_results" / "diagnostic_associations.csv"
OUT = HERE / "index.html"

LEVEL_WORDS = {"0.1": "low (0.1)", "0.3": "medium (0.3)", "0.6": "high (0.6)"}


def esc(value):
    return html.escape(str(value), quote=True)


def load_grid():
    with GRID.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    groups = OrderedDict()
    for row in rows:
        groups.setdefault(row["experiment"], []).append(row)
    for name, group in groups.items():
        counts = {int(r["primary_best_preserved"]) + int(r["primary_worse_than_best"]) for r in group}
        if len(counts) != 1:
            raise SystemExit(f"{name}: inconsistent number of primary metrics {counts}")
    return groups


def grid_table(experiment, rows, idx):
    n = int(rows[0]["primary_best_preserved"]) + int(rows[0]["primary_worse_than_best"])
    cap_id = f"cap-{idx}"
    body = []
    for r in rows:
        body.append(
            "<tr>"
            f"<th scope=\"row\">{esc(LEVEL_WORDS[r['level_A']])}</th>"
            f"<td>{esc(LEVEL_WORDS[r['level_B']])}</td>"
            f"<td>{esc(r['method'])}</td>"
            f"<td>{esc(r['primary_wins_vs_both'])}</td>"
            f"<td>{esc(r['primary_best_preserved'])}</td>"
            f"<td>{esc(r['primary_losses_vs_both'])}</td>"
            "</tr>"
        )
    return f"""
<div class="table-wrap" role="region" aria-labelledby="{cap_id}" tabindex="0">
<table>
<caption id="{cap_id}">{esc(experiment)}: {len(rows)} rows, one per method and error pair. Each count is out of {n} primary metrics.</caption>
<thead>
<tr>
<th scope="col">Error in parent A</th>
<th scope="col">Error in parent B</th>
<th scope="col">Method</th>
<th scope="col">Metrics beating both parents (of {n})</th>
<th scope="col">Metrics matching or beating the better parent (of {n})</th>
<th scope="col">Metrics worse than both parents (of {n})</th>
</tr>
</thead>
<tbody>
{chr(10).join(body)}
</tbody>
</table>
</div>"""


def association_table():
    with ASSOC.open(newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["method"] == "mean graft"]
    body = "".join(
        f"<tr><th scope=\"row\">{esc(r['diagnostic'].replace('_', ' '))}</th>"
        f"<td>{float(r['spearman_rho']):.2f}</td></tr>"
        for r in rows
    )
    return f"""
<div class="table-wrap" role="region" aria-labelledby="cap-assoc" tabindex="0">
<table>
<caption id="cap-assoc">Mean graft: Spearman correlation between each parent-file diagnostic and the fraction of primary metrics that match the better parent. Based on 25 grid points.</caption>
<thead><tr><th scope="col">Diagnostic</th><th scope="col">Spearman correlation (rho)</th></tr></thead>
<tbody>{body}</tbody>
</table>
</div>"""


TRACE_ROWS = [
    ("Format", "vec-bench", "vec-bench"),
    ("Events", "14", "12"),
    ("Tasks passed", "2 of 2", "1 of 2"),
    ("Tool calls", "0", "0"),
    ("Stderr lines", "0", "1"),
    ("Artifacts", "2", "1"),
    ("Peak memory", "124.0 MiB", "99.0 MiB"),
]


def trace_table():
    body = "".join(
        f"<tr><th scope=\"row\">{esc(a)}</th><td>{esc(b)}</td><td>{esc(c)}</td></tr>"
        for a, b, c in TRACE_ROWS
    )
    return f"""
<div class="table-wrap" role="region" aria-labelledby="cap-trace" tabindex="0">
<table>
<caption id="cap-trace">Fictional demo runs: summary fields for each trace, as printed by the demo.</caption>
<thead><tr><th scope="col">Field</th><th scope="col">reference.jsonl</th><th scope="col">incomplete.jsonl</th></tr></thead>
<tbody>{body}</tbody>
</table>
</div>"""


def page(groups):
    sections = []
    for i, (name, rows) in enumerate(groups.items()):
        open_attr = " open" if i == 0 else ""
        sections.append(
            f"<details{open_attr}><summary>{esc(name)} ({len(rows)} rows)</summary>"
            f"{grid_table(name, rows, i)}</details>"
        )
    grid_sections = "\n".join(sections)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Accessible results: ensemble comparison and agent trace summaries</title>
<style>
:root {{
  --bg: #ffffff; --fg: #1d1d1f; --muted: #4a4a52; --link: #0b5cad;
  --border: #c9c9d1; --head: #efeff4; --focus: #b04a00;
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    --bg: #17171c; --fg: #f1f1f4; --muted: #c4c4cc; --link: #8ec5ff;
    --border: #50505c; --head: #26262e; --focus: #ffb16b;
  }}
}}
:root[data-theme="dark"] {{
  --bg: #17171c; --fg: #f1f1f4; --muted: #c4c4cc; --link: #8ec5ff;
  --border: #50505c; --head: #26262e; --focus: #ffb16b;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; background: var(--bg); color: var(--fg);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
  font-size: 1rem; line-height: 1.55;
}}
main {{ max-width: 58rem; margin: 0 auto; padding: 1rem 16px 3rem; }}
h1 {{ font-size: 1.6rem; line-height: 1.25; }}
h2 {{ font-size: 1.25rem; margin-top: 2.2rem; }}
a {{ color: var(--link); }}
a:focus, summary:focus, .table-wrap:focus, .skip:focus {{ outline: 3px solid var(--focus); outline-offset: 2px; }}
.skip {{ position: absolute; left: 8px; top: -3rem; background: var(--bg); padding: .4rem .8rem; z-index: 2; }}
.skip:focus {{ top: 8px; }}
.lede {{ color: var(--muted); }}
.table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: 6px; margin: .75rem 0 1.25rem; }}
table {{ border-collapse: collapse; width: 100%; font-size: .95rem; }}
caption {{ text-align: left; padding: .6rem .7rem; color: var(--muted); caption-side: top; }}
th, td {{ border-top: 1px solid var(--border); padding: .45rem .6rem; text-align: left; vertical-align: top; }}
thead th {{ background: var(--head); }}
tbody th {{ font-weight: 600; }}
td {{ font-variant-numeric: tabular-nums; }}
details {{ margin: .6rem 0; }}
summary {{ cursor: pointer; font-weight: 600; padding: .3rem 0; }}
nav ul {{ padding-left: 1.2rem; }}
.note {{ border-left: 4px solid var(--border); padding: .1rem 0 .1rem .9rem; color: var(--muted); }}
.compare {{ display: grid; gap: 1rem; grid-template-columns: 1fr; }}
@media (min-width: 52rem) {{ .compare {{ grid-template-columns: 1fr 1fr; }} }}
.compare img {{ max-width: 100%; height: auto; border: 1px solid var(--border); }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<main id="main">
<h1>Accessible results: ensemble comparison and agent trace summaries</h1>
<p class="lede">This page shows numbers that already exist in this repository as readable text. It needs no JavaScript, every result is available as text, and it loads no external resources. Each table links to the raw CSV it was built from.</p>

<nav aria-label="On this page">
<ul>
<li><a href="#how">How to read the tables</a></li>
<li><a href="#grid">Ensemble comparison grids</a></li>
<li><a href="#compare">Comparison: chart image and its table</a></li>
<li><a href="#trace">Agent Trace Explorer demo summaries</a></li>
<li><a href="#try">Questions to check you can read the page</a></li>
<li><a href="#sources">Sources and rebuilding this page</a></li>
</ul>
</nav>

<h2 id="how">How to read the tables</h2>
<p>The ensemble tables come from a controlled experiment. Two parent predictions are made with a known amount of error, then combined by one method (for example, mean graft). Each parent's error is set to low (0.1), medium (0.3) or high (0.6). A combined prediction counts as <strong>good</strong> on a metric if it does at least as well as the better parent on that metric.</p>
<ul>
<li><strong>Metrics beating both parents</strong>: the combined prediction is strictly better than both parents.</li>
<li><strong>Metrics matching or beating the better parent</strong>: the combined prediction is at least as good as the better parent. This is the main column.</li>
<li><strong>Metrics worse than both parents</strong>: the combined prediction is worse than both parents.</li>
</ul>
<p class="note">The scorer is <code>veckit</code>. Its metric names are used as-is (for example <code>de_score</code>, <code>mmd_u</code>). The experiment uses public mini examples. These numbers are not challenge leaderboard results.</p>

<h2 id="grid">Ensemble comparison grids</h2>
<p>Each table lists every method at every pair of error levels. Open a section to read it. The first is open by default. Each section links to its raw CSV in the sources list.</p>
{grid_sections}

<h2 id="compare">Comparison: chart image and its table</h2>
<p>The chart below is the existing figure for mean graft. A reader who cannot see the image can use the table next to it. The table gives the same association in plain numbers.</p>
<div class="compare">
<figure>
<img src="../ensemble-lab/atlas_results/association_mean_graft.png" alt="Scatter plot titled mean graft. The horizontal axis is variance disagreement, from about 1.10 to 1.45. The vertical axis is the fraction of primary metrics matching the better parent, from 0 to 1. Most points sit at 1.0. One point at the largest variance disagreement sits near 0.75. The chart has no numeric labels on its points.">
<figcaption>Existing chart: <a href="../ensemble-lab/atlas_results/association_mean_graft.png">association_mean_graft.png</a>. The image holds the points only, so the values are not readable without seeing it.</figcaption>
</figure>
<div>
{association_table()}
<p>Read this table as a direction, not a threshold. The correlations are descriptive, and the 25 points reuse the same parent variants.</p>
</div>
</div>

<h2 id="trace">Agent Trace Explorer demo summaries</h2>
<p>These two runs are invented for the demo. Both have two tasks. In <code>reference.jsonl</code> both tasks pass. In <code>incomplete.jsonl</code> the second task, <code>repair_gene_order</code>, exits with return code 1, prints a <code>KeyError</code>, and writes no <code>fixed.h5ad</code> artifact, so it fails. A task passes only when the grader passes, the agent exits with code 0, and the task does not time out.</p>
{trace_table()}

<h2 id="try">Questions to check you can read the page</h2>
<ol>
<li>In the T1 mean/structure table, at error 0.6 in parent A and 0.6 in parent B, which method keeps the better parent's result on all four metrics? <details><summary>Show answer</summary><p>Mean graft: 4 of 4 metrics match or beat the better parent. The other three methods match on 0 of 4.</p></details></li>
<li>Which demo run passes both tasks? <details><summary>Show answer</summary><p><code>reference.jsonl</code>. The <code>incomplete.jsonl</code> run passes 1 of 2.</p></details></li>
</ol>

<h2 id="sources">Sources and rebuilding this page</h2>
<ul>
<li>Raw ensemble grid: <a href="../ensemble-lab/atlas_results/comparison_grid.csv">comparison_grid.csv</a></li>
<li>Raw association table: <a href="../ensemble-lab/atlas_results/diagnostic_associations.csv">diagnostic_associations.csv</a></li>
<li>Metric counting: <a href="../ensemble-lab/regime_map.py">compare_to_parents in regime_map.py</a></li>
<li>Trace demo files: <a href="../agent-trace-explorer/examples/reference.jsonl">reference.jsonl</a>, <a href="../agent-trace-explorer/examples/incomplete.jsonl">incomplete.jsonl</a>, expected summaries in <a href="../agent-trace-explorer/examples/EXPECTED_OUTPUT.md">EXPECTED_OUTPUT.md</a></li>
<li>Generator: <a href="build_index.py">build_index.py</a>. Run <code>python3 build_index.py</code> from this folder to regenerate this page.</li>
</ul>
</main>
</body>
</html>
"""


def main():
    groups = load_grid()
    OUT.write_text(page(groups), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
