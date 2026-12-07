#!/usr/bin/env python3
"""Check the paired-figure walkthrough against the files it cites.

From the repository root:

    python3 figure-to-code-map/check_walkthrough.py

The script reads the fictional CSV, recomputes every number the walkthrough
quotes, checks the SVG geometry, reruns the exporter into a temporary folder
and compares the bytes, runs the figure-consistency check, and compares the
blob hashes in the README with the pinned commit. It exits 0 when all checks
pass, 1 when any check fails and 2 when a file cannot be read.
"""
import csv
import re
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = "ecb4fe3"
FIG = ROOT / "paper-figure"
CSV = FIG / "examples" / "fictional-paired.csv"
OUT = FIG / "examples" / "output"
SVG_NS = "{http://www.w3.org/2000/svg}"
COLOURS = {"improved": "#0072B2", "worsened": "#D55E00", "tied": "#7F7F7F"}
PLOT_TOP, PLOT_H = 60.0, 340.0  # from build_svg: TOP and HEIGHT - TOP - BOTTOM
TOL = 0.01
failures = []


def check(ok, message):
    print(("PASS " if ok else "FAIL ") + message)
    if not ok:
        failures.append(message)


def load_rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return [(r["unit"], float(r["baseline"]), float(r["method"])) for r in csv.DictReader(handle)]


def expected_numbers(rows):
    gains = [b - m for _, b, m in rows]  # lower is better: a drop is a gain
    return {
        "n": len(rows),
        "improved": sum(g > 0 for g in gains),
        "tied": sum(g == 0 for g in gains),
        "worsened": sum(g < 0 for g in gains),
        "mean_gain": statistics.mean(gains),
        "median_gain": statistics.median(gains),
        "mean_baseline": statistics.mean(b for _, b, _ in rows),
        "mean_method": statistics.mean(m for _, _, m in rows),
        "gains": gains,
    }


def check_summary(exp):
    import json
    summary = json.loads((OUT / "paired-figure-summary.json").read_text(encoding="utf-8"))
    pairs = [
        ("independent_units", exp["n"]), ("improved", exp["improved"]),
        ("tied", exp["tied"]), ("worsened", exp["worsened"]),
        ("mean_gain", exp["mean_gain"]), ("median_gain", exp["median_gain"]),
        ("mean_baseline", exp["mean_baseline"]), ("mean_method", exp["mean_method"]),
    ]
    for key, value in pairs:
        ok = abs(float(summary[key]) - float(value)) < 1e-9
        check(ok, f"summary.json {key} = {summary[key]} (recomputed {value})")


def check_caption(exp):
    caption = (OUT / "paired-figure-caption.txt").read_text(encoding="utf-8")
    wanted = [
        f"n = {exp['n']} independent sites",
        f"{exp['improved']} improved, {exp['tied']} tied and {exp['worsened']} worsened",
        f"positive means improvement): {exp['mean_gain']:.2f}",
        f"median: {exp['median_gain']:.2f}",
    ]
    for text in wanted:
        check(text in caption, f"caption contains '{text}'")


def check_readme_numbers(exp):
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    quoted = {
        "mean gain": f"{exp['mean_gain']:.2f}",
        "median gain": f"{exp['median_gain']:.2f}",
        "baseline mean": f"{exp['mean_baseline']:.2f}",
        "method mean": f"{exp['mean_method']:.2f}",
    }
    for label, text in quoted.items():
        check(text in readme, f"walkthrough quotes {label} {text}")


def check_svg(rows, exp):
    root = ET.parse(OUT / "paired-figure.svg").getroot()
    ticks = []
    for el in root.iter(SVG_NS + "text"):
        if el.get("text-anchor") == "end" and el.get("stroke") == "none":
            ticks.append((float(el.text), float(el.get("y")) - 4.0))  # tick text sits 4 px below its line
    ticks.sort()
    lo, hi = ticks[0][0], ticks[-1][0]
    top_y, bottom_y = ticks[-1][1], ticks[0][1]
    check(abs(top_y - PLOT_TOP) < TOL and abs(bottom_y - (PLOT_TOP + PLOT_H)) < TOL,
          f"axis spans y {top_y:.2f} to {bottom_y:.2f} px (expected {PLOT_TOP} to {PLOT_TOP + PLOT_H})")
    check(lo <= min(min(b, m) for _, b, m in rows) and hi >= max(max(b, m) for _, b, m in rows),
          f"axis ticks {lo:g} to {hi:g} cover every plotted value")

    def y_of(v):
        return PLOT_TOP + (hi - v) / (hi - lo) * PLOT_H

    groups = {g.get("data-unit"): g for g in root.iter(SVG_NS + "g") if g.get("class") == "unit"}
    check(set(groups) == {u for u, _, _ in rows}, "SVG has one unit group per CSV row")
    status_count = {"improved": 0, "tied": 0, "worsened": 0}
    for unit, b, m in rows:
        g = groups[unit]
        gain = b - m
        status = "improved" if gain > 0 else "worsened" if gain < 0 else "tied"
        status_count[status] += 1
        line = g.find(SVG_NS + "line")
        ok = (g.get("data-status") == status and line.get("stroke") == COLOURS[status]
              and abs(float(line.get("y1")) - y_of(b)) < TOL and abs(float(line.get("y2")) - y_of(m)) < TOL)
        check(ok, f"unit {unit}: status {status}, colour and endpoints match its CSV row")
    check(status_count == {"improved": exp["improved"], "tied": exp["tied"], "worsened": exp["worsened"]},
          f"SVG status counts {status_count} match the caption")

    means = [el for el in root.iter(SVG_NS + "g") if el.get("id") == "condition-means"]
    mean_lines = means[0].findall(SVG_NS + "line")
    check(len(mean_lines) == 2, f"SVG draws {len(mean_lines)} mean lines (expected 2)")
    for line, key in zip(mean_lines, ("mean_baseline", "mean_method")):
        ok = abs(float(line.get("y1")) - y_of(exp[key])) < TOL
        check(ok, f"mean line for {key} sits at y = {y_of(exp[key]):.2f}")


def check_rerun(tmp):
    cmd = [sys.executable, "-I", str(FIG / "paired_figure.py"), str(CSV), "--out-dir", tmp,
           "--measurement", "absolute error", "--unit", "site", "--direction", "lower",
           "--baseline-label", "baseline model", "--method-label", "new model",
           "--title", "Fictional paired example",
           "--note", "All values are fictional and for demonstration only."]
    run = subprocess.run(cmd, capture_output=True, text=True)
    check(run.returncode == 0, "exporter reruns with the README command")
    for name in ("paired-figure.svg", "paired-figure-caption.txt", "paired-figure-summary.json"):
        same = (Path(tmp) / name).read_bytes() == (OUT / name).read_bytes()
        check(same, f"rerun output {name} is byte-identical to the committed file")


def check_consistency():
    run = subprocess.run([sys.executable, "-I", str(ROOT / "figure-consistency" / "check.py"), str(OUT)],
                         capture_output=True, text=True)
    check(run.returncode == 0, "figure-consistency check passes on the bundle")


def check_pins():
    table = (HERE / "README.md").read_text(encoding="utf-8")
    rows = re.findall(r"\|\s*`([0-9a-f]{12})`\s*\|\s*`([^`]+)`\s*\|", table)
    check(len(rows) >= 7, f"README pins {len(rows)} files by blob hash")
    for blob, path in rows:
        actual = subprocess.run(["git", "rev-parse", f"{PIN}:{path}"], cwd=ROOT, capture_output=True, text=True)
        ok = actual.returncode == 0 and actual.stdout.strip().startswith(blob)
        check(ok, f"blob {blob} is {path} at {PIN}")


def main():
    try:
        rows = load_rows(CSV)
        exp = expected_numbers(rows)
        check_summary(exp)
        check_caption(exp)
        check_readme_numbers(exp)
        check_svg(rows, exp)
    except (OSError, KeyError, ValueError, ET.ParseError) as exc:
        print(f"ERROR reading inputs: {exc}")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        check_rerun(tmp)
    check_consistency()
    check_pins()
    print(f"{'ALL CHECKS PASS' if not failures else str(len(failures)) + ' CHECK(S) FAILED'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
