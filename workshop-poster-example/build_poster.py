#!/usr/bin/env python3
"""Draw the two archive figures as LaTeX and compile poster.pdf.

Reads the saved Leaderboard Anatomy archive read-only (no network, no live service).
Writes figures.tex and poster.pdf, with LaTeX build files in build/.
Needs Python 3.8+ and pdflatex (TeX Live with geometry, booktabs, graphicx, helvet).
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMUNITY = HERE.parent
ARCHIVE = COMMUNITY / "leaderboard-anatomy" / "snapshots"
FIGURES = HERE / "figures.tex"
BUILD = HERE / "build"
OUT_PDF = HERE / "poster.pdf"

START, END = date(2026, 10, 15), date(2026, 12, 6)

# Column order follows snapshot_coverage.BOARD_KEYS; labels are short for the poster.
BOARD_LABELS = [
    "T1 val",
    "T2 heart interp",
    "T2 heart extrap",
    "T2 embryo interp",
    "T3 GATA4",
    "overall",
]
DATE_TICKS = {"2026-10-15": "Oct 15", "2026-10-28": "Oct 28", "2026-11-11": "Nov 11",
              "2026-11-26": "Nov 26", "2026-12-06": "Dec 6"}
VALUE_LABELS = {"2026-10-15": 367, "2026-10-27": 436, "2026-10-28": 23, "2026-11-26": 585}

CELL = 10.0       # pt per date column
LABEL_W = 125.0   # pt reserved for row labels
ROW_H = 15.0      # pt per board row
BAR_MAX_H = 120.0  # pt for the largest overall row count


def load_coverage_module():
    path = COMMUNITY / "snapshot-coverage" / "snapshot_coverage.py"
    spec = importlib.util.spec_from_file_location("snapshot_coverage", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def coverage_rows():
    module = load_coverage_module()
    return list(module.audit(ARCHIVE, START, END)), module.BOARD_KEYS


def overall_captures():
    """Return {date_iso: (row_count, split, phase)} for each overall.json that exists."""
    found = {}
    day = START
    while day <= END:
        path = ARCHIVE / day.isoformat() / "overall.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            found[day.isoformat()] = (len(data["rows"]), data["split"], data.get("phase"))
        day += timedelta(days=1)
    return found


def coverage_picture(rows, keys):
    n = len(rows)
    width = LABEL_W + n * CELL
    height = len(keys) * ROW_H + 26
    lines = [f"\\begin{{picture}}({width:.0f},{height:.0f})(0,0)"]
    for r, label in enumerate(BOARD_LABELS):
        yc = height - (r + 0.5) * ROW_H  # rows fill the top; 26 pt at the bottom for ticks
        lines.append(f"\\put(0,{yc:.1f}){{\\makebox(0,0)[l]{{\\small {label}}}}}")
        for i, row in enumerate(rows):
            state = row[1 + r]
            x = LABEL_W + i * CELL + 1
            fill = "dark" if state == "observed" else "pale"
            if state not in ("observed", "missing"):
                raise SystemExit(f"unexpected state {state!r} on {row[0]}")
            lines.append(
                f"\\put({x:.1f},{yc - ROW_H / 2 + 2:.1f}){{\\color{{{fill}}}\\rule{{{CELL - 2:.1f}pt}}{{{ROW_H - 4:.1f}pt}}}}"
            )
    # Date ticks and the split boundary between 27 and 28 Oct.
    dates = [row[0] for row in rows]
    for iso, text in DATE_TICKS.items():
        i = dates.index(iso)
        x = LABEL_W + i * CELL + CELL / 2
        lines.append(f"\\put({x:.1f},9){{\\makebox(0,0)[c]{{\\footnotesize {text}}}}}")
    j = dates.index("2026-10-28")  # first test-split day; marks the change of split
    xb = LABEL_W + j * CELL
    lines.append(f"\\put({xb:.1f},22){{\\color{{accent}}\\rule{{1pt}}{{{height - 22:.1f}pt}}}}")
    lines.append("\\end{picture}")
    return "\n".join(lines)


def rows_picture(rows, captures):
    n = len(rows)
    width = LABEL_W + n * CELL
    height = BAR_MAX_H + 60
    base = 18.0
    lines = [f"\\begin{{picture}}({width:.0f},{height:.0f})(0,0)"]
    lines.append(f"\\put(0,{base + BAR_MAX_H + 14:.1f}){{\\makebox(0,0)[l]{{\\small rows in overall file}}}}")
    for i, row in enumerate(rows):
        iso = row[0]
        x = LABEL_W + i * CELL + 1
        if iso not in captures:
            continue  # gap in the archive (2026-12-01), drawn as an empty column
        count, split, _phase = captures[iso]
        fill = "splitval" if split == "val" else "splittest"
        h = BAR_MAX_H * count / 585.0
        lines.append(f"\\put({x:.1f},{base:.1f}){{\\color{{{fill}}}\\rule{{{CELL - 2:.1f}pt}}{{{h:.1f}pt}}}}")
        if iso in VALUE_LABELS:
            lines.append(
                f"\\put({x + (CELL - 2) / 2:.1f},{base + h + 4:.1f}){{\\makebox(0,0)[b]{{\\footnotesize {count}}}}}"
            )
    dates = [row[0] for row in rows]
    for iso, text in DATE_TICKS.items():
        i = dates.index(iso)
        x = LABEL_W + i * CELL + CELL / 2
        lines.append(f"\\put({x:.1f},8){{\\makebox(0,0)[c]{{\\footnotesize {text}}}}}")
    # Legend, above the bars and clear of the y-axis label
    ly = height - 8
    lx = LABEL_W
    lines.append(f"\\put({lx:.1f},{ly:.1f}){{\\color{{splitval}}\\rule{{10pt}}{{8pt}}}}")
    lines.append(f"\\put({lx + 16:.1f},{ly:.1f}){{\\makebox(0,0)[l]{{\\footnotesize validation split (phase p2)}}}}")
    lines.append(f"\\put({lx + 200:.1f},{ly:.1f}){{\\color{{splittest}}\\rule{{10pt}}{{8pt}}}}")
    lines.append(f"\\put({lx + 216:.1f},{ly:.1f}){{\\makebox(0,0)[l]{{\\footnotesize test split (phase p3, then closed)}}}}")
    lines.append("\\end{picture}")
    return "\n".join(lines)


def build_figures():
    rows, keys = coverage_rows()
    captures = overall_captures()
    header = (
        "% Generated by build_poster.py from the saved archive. Do not edit by hand.\n"
        "\\definecolor{dark}{RGB}{38,50,56}\n"
        "\\definecolor{pale}{gray}{0.88}\n"
        "\\definecolor{accent}{RGB}{200,60,40}\n"
        "\\definecolor{splitval}{gray}{0.6}\n"
        "\\definecolor{splittest}{RGB}{31,78,121}\n"
    )
    body = (
        "\\newcommand{\\coveragefigure}{%\n" + coverage_picture(rows, keys) + "\n}\n"
        "\\newcommand{\\rowsfigure}{%\n" + rows_picture(rows, captures) + "\n}\n"
    )
    FIGURES.write_text(header + body, encoding="utf-8")
    return rows, captures


def compile_poster():
    BUILD.mkdir(exist_ok=True)
    tex = HERE / "poster.tex"
    for _ in range(2):  # second pass for \ref-free layout stability
        result = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error",
             f"-output-directory={BUILD}", f"-jobname=poster", str(tex)],
            cwd=HERE, capture_output=True, text=True,
        )
        if result.returncode != 0:
            sys.stderr.write(result.stdout[-3000:])
            raise SystemExit("pdflatex failed; see build/poster.log")
    shutil.copyfile(BUILD / "poster.pdf", OUT_PDF)
    return OUT_PDF


def main():
    rows, captures = build_figures()
    pdf = compile_poster()
    print(f"wrote {FIGURES.name} ({len(rows)} dates, {len(captures)} overall captures)")
    print(f"wrote {pdf.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
