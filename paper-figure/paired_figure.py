#!/usr/bin/env python3
"""Draw a paired baseline-vs-method plot and a caption from precomputed numbers.

Input: a CSV with the columns unit,baseline,method (one row per independent
unit). This is the same schema as agent-skills/vec-workshop-paper/scripts/
paired_results.py, so one file can feed both tools.

Output (in --out-dir): an editable SVG plot, a plain-text caption, and a JSON
summary. Everything is computed from the CSV. The tool is stdlib-only and
offline: it reads one file, writes three files, and runs no other program.
"""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path
from xml.sax.saxutils import escape

COLUMNS = ["unit", "baseline", "method"]
WIDTH, HEIGHT = 640, 480
LEFT, RIGHT, TOP, BOTTOM = 90, 170, 60, 80
# Okabe-Ito colours: readable for common forms of colour-vision deficiency.
COLORS = {"improved": "#0072B2", "worsened": "#D55E00", "tied": "#7F7F7F"}
OUTPUT_NAMES = ("paired-figure.svg", "paired-figure-caption.txt", "paired-figure-summary.json")


def read_pairs(path):
    """Return a list of (unit, baseline, method) tuples, validating every row."""
    pairs, seen = [], set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != COLUMNS:
            raise ValueError("expected columns: unit,baseline,method")
        for row in reader:
            unit = (row["unit"] or "").strip()
            if None in row or not unit or unit in seen:
                raise ValueError(f"line {reader.line_num}: expected a unique unit and two scores")
            seen.add(unit)
            try:
                baseline, method = float(row["baseline"]), float(row["method"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"line {reader.line_num}: both scores are required") from exc
            if not (math.isfinite(baseline) and math.isfinite(method)):
                raise ValueError(f"line {reader.line_num}: scores must be finite")
            pairs.append((unit, baseline, method))
    if not pairs:
        raise ValueError("expected at least one pair")
    return pairs


def signed_gain(baseline, method, direction):
    """Positive means the method is better than baseline for the given direction."""
    return method - baseline if direction == "higher" else baseline - method


def summarize(pairs, direction):
    gains = [signed_gain(b, m, direction) for _, b, m in pairs]
    return {
        "independent_units": len(pairs),
        "direction": direction,
        "mean_baseline": statistics.mean(b for _, b, _ in pairs),
        "mean_method": statistics.mean(m for _, _, m in pairs),
        "mean_gain": statistics.mean(gains),
        "median_gain": statistics.median(gains),
        "improved": sum(g > 0 for g in gains),
        "tied": sum(g == 0 for g in gains),
        "worsened": sum(g < 0 for g in gains),
    }


def nice_axis(lo, hi, target_ticks=5):
    """Return (lo, hi, step) with round tick values that cover [lo, hi]."""
    if hi == lo:
        lo, hi = lo - 1.0, hi + 1.0
    raw = (hi - lo) / (target_ticks - 1)
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    return math.floor(lo / step) * step, math.ceil(hi / step) * step, step


def fmt(value, decimals):
    return f"{value:.{decimals}f}"


def caption_text(measurement, unit, unit_plural, baseline_label, method_label,
                 direction, summary, decimals, note):
    better = "lower" if direction == "lower" else "higher"
    n = summary["independent_units"]
    sentences = [
        f"Paired {measurement} for n = {n} independent {unit_plural}, "
        f"measured under {baseline_label} and {method_label}.",
        f"Each line joins one independent {unit}'s value under {baseline_label} (left) "
        f"to its value under {method_label} (right). Blue lines are improvements, "
        f"orange lines are worsening and grey lines are ties, where {better} is better "
        f"for {measurement}.",
        f"Of the {n} {unit_plural}, {summary['improved']} improved, "
        f"{summary['tied']} tied and {summary['worsened']} worsened.",
        f"Mean paired difference (positive means improvement): "
        f"{fmt(summary['mean_gain'], decimals)}; median: {fmt(summary['median_gain'], decimals)}. "
        f"Black bars mark the mean of each column.",
        "The figure shows the observed pairs only. It reports no uncertainty interval "
        "and no significance test.",
    ]
    if note:
        sentences.append(note)
    return " ".join(sentences) + "\n"


def build_svg(pairs, summary, measurement, unit_plural, baseline_label, method_label,
              direction, decimals, title, caption):
    values = [v for _, b, m in pairs for v in (b, m)]
    lo, hi, step = nice_axis(min(values), max(values))
    plot_w = WIDTH - LEFT - RIGHT
    plot_h = HEIGHT - TOP - BOTTOM

    def y(v):
        return TOP + (hi - v) / (hi - lo) * plot_h

    xs = [LEFT + plot_w * 0.25, LEFT + plot_w * 0.75]
    better = "lower is better" if direction == "lower" else "higher is better"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" font-family="sans-serif" font-size="13">',
        f"<title>{escape(title)}</title>",
        f"<desc>{escape(caption.strip())}</desc>",
        f'<text id="title" x="{LEFT}" y="28" font-size="16" font-weight="bold">{escape(title)}</text>',
    ]

    axis = ['<g id="axes" stroke="#333" fill="#333">']
    axis.append(f'<line x1="{LEFT}" y1="{TOP}" x2="{LEFT}" y2="{TOP + plot_h}"/>')
    for i in range(round((hi - lo) / step) + 1):
        tick = lo + i * step
        ty = y(tick)
        axis.append(f'<line x1="{LEFT - 5}" y1="{ty:.2f}" x2="{LEFT}" y2="{ty:.2f}"/>')
        axis.append(f'<text x="{LEFT - 8}" y="{ty + 4:.2f}" text-anchor="end" stroke="none">'
                    f'{escape(fmt(tick, decimals))}</text>')
    axis.append(f'<text id="y-label" transform="translate(22 {TOP + plot_h / 2:.2f}) rotate(-90)" '
                f'text-anchor="middle" stroke="none">{escape(measurement)} ({better})</text>')
    axis.append("</g>")
    out.extend(axis)

    lines = ['<g id="paired-lines">']
    for name, b, m in pairs:
        g = signed_gain(b, m, direction)
        kind = "improved" if g > 0 else "worsened" if g < 0 else "tied"
        color = COLORS[kind]
        lines.append(f'<g class="unit" data-unit="{escape(name)}" data-status="{kind}">')
        lines.append(f"<title>{escape(name)}: {escape(fmt(b, decimals))} to "
                     f"{escape(fmt(m, decimals))} ({kind})</title>")
        lines.append(f'<line x1="{xs[0]:.2f}" y1="{y(b):.2f}" x2="{xs[1]:.2f}" '
                     f'y2="{y(m):.2f}" stroke="{color}" stroke-width="1.6" opacity="0.85"/>')
        lines.append(f'<circle cx="{xs[0]:.2f}" cy="{y(b):.2f}" r="4" fill="{color}"/>')
        lines.append(f'<circle cx="{xs[1]:.2f}" cy="{y(m):.2f}" r="4" fill="{color}"/>')
        lines.append("</g>")
    lines.append("</g>")
    out.extend(lines)

    means = ['<g id="condition-means" stroke="#000" stroke-width="3">']
    for x_pos, key in zip(xs, ("mean_baseline", "mean_method")):
        mean = summary[key]
        means.append(f'<line x1="{x_pos - 40:.2f}" y1="{y(mean):.2f}" x2="{x_pos + 40:.2f}" '
                     f'y2="{y(mean):.2f}"/>')
    means.append("</g>")
    out.extend(means)

    labels = ['<g id="column-labels" text-anchor="middle">']
    for x_pos, text in zip(xs, (baseline_label, method_label)):
        labels.append(f'<text x="{x_pos:.2f}" y="{TOP + plot_h + 24}" font-size="14">'
                      f'{escape(text)}</text>')
    labels.append(f'<text x="{(xs[0] + xs[1]) / 2:.2f}" y="{TOP + plot_h + 46}" fill="#555">'
                  f'n = {summary["independent_units"]} independent {escape(unit_plural)}</text>')
    labels.append("</g>")
    out.extend(labels)

    legend_x = WIDTH - RIGHT + 16
    legend = ['<g id="legend">']
    rows = [
        (f"improved ({summary['improved']})", COLORS["improved"]),
        (f"worsened ({summary['worsened']})", COLORS["worsened"]),
        (f"tied ({summary['tied']})", COLORS["tied"]),
    ]
    for i, (text, color) in enumerate(rows):
        ly = TOP + 20 + i * 22
        legend.append(f'<circle cx="{legend_x + 6}" cy="{ly}" r="5" fill="{color}"/>')
        legend.append(f'<text x="{legend_x + 18}" y="{ly + 4}">{escape(text)}</text>')
    legend.append(f'<line x1="{legend_x}" y1="{TOP + 98}" x2="{legend_x + 12}" y2="{TOP + 98}" '
                  f'stroke="#000" stroke-width="3"/>')
    legend.append(f'<text x="{legend_x + 18}" y="{TOP + 102}">mean per column</text>')
    legend.append("</g>")
    out.extend(legend)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def write_outputs(args):
    pairs = read_pairs(args.csv)
    summary = summarize(pairs, args.direction)
    unit_plural = args.unit_plural or f"{args.unit}s"
    caption = caption_text(args.measurement, args.unit, unit_plural, args.baseline_label,
                           args.method_label, args.direction, summary, args.decimals, args.note)
    svg = build_svg(pairs, summary, args.measurement, unit_plural, args.baseline_label,
                    args.method_label, args.direction, args.decimals,
                    args.title or args.measurement, caption)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    targets = [args.out_dir / name for name in OUTPUT_NAMES]
    if not args.force:
        existing = [t.name for t in targets if t.exists()]
        if existing:
            raise ValueError(f"refusing to overwrite {', '.join(existing)}; use --force")
    targets[0].write_text(svg, encoding="utf-8")
    targets[1].write_text(caption, encoding="utf-8")
    targets[2].write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n",
                          encoding="utf-8")
    return targets


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path, help="CSV with columns unit,baseline,method")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--measurement", required=True,
                        help="what is measured, e.g. 'absolute error'")
    parser.add_argument("--unit", required=True,
                        help="the independent unit, e.g. 'site' (one CSV row each)")
    parser.add_argument("--unit-plural", help="plural of --unit (default: unit + 's')")
    parser.add_argument("--direction", choices=("higher", "lower"), required=True)
    parser.add_argument("--baseline-label", default="baseline")
    parser.add_argument("--method-label", default="method")
    parser.add_argument("--title")
    parser.add_argument("--note", default="", help="optional extra sentence for the caption")
    parser.add_argument("--decimals", type=int, default=2)
    parser.add_argument("--force", action="store_true", help="overwrite existing outputs")
    args = parser.parse_args(argv)
    if not 0 <= args.decimals <= 6:
        parser.error("--decimals must be between 0 and 6")
    for name in ("measurement", "unit", "baseline_label", "method_label"):
        if not getattr(args, name).strip():
            parser.error(f"--{name.replace('_', '-')} must not be empty")
    try:
        targets = write_outputs(args)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    for target in targets:
        print(target)


if __name__ == "__main__":
    main()
