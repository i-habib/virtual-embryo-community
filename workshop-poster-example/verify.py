#!/usr/bin/env python3
"""Check the poster's numbers, figure data, companion links and PDF (standard library only).

Run from anywhere:  python3 workshop-poster-example/verify.py
Exit status 0 means every check passed. The script reads the saved archive and never
uses the network.
"""
from __future__ import annotations

import csv
import json
import re
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMUNITY = HERE.parent
ARCHIVE = COMMUNITY / "leaderboard-anatomy" / "snapshots"
CSV_PATH = COMMUNITY / "snapshot-coverage" / "coverage-through-2026-12-06.csv"
POSTER_TEX = HERE / "poster.tex"
COMPANION = HERE / "poster-companion.md"
PDF = HERE / "poster.pdf"
FIGURES = HERE / "figures.tex"

sys.path.insert(0, str(HERE))
import build_poster  # noqa: E402  (same figure code that writes figures.tex)

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def load(day: str, name: str):
    path = ARCHIVE / day / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def scored(day: str, board: str):
    capture = load(day, "overall.json")
    rows = capture["rows"]
    return sum(row["boards"].get(board) is not None for row in rows), len(rows), capture["split"], capture.get("phase")


def check_archive_numbers():
    s, n, split, phase = scored("2026-10-27", "T1:val")
    check("27 Oct: 377 of 436 rows scored on T1:val", (s, n) == (377, 436), f"{s} of {n}, split={split}, phase={phase}")
    check("27 Oct: validation split, phase p2", (split, phase) == ("val", "p2"))

    s2, n2, split2, phase2 = scored("2026-10-28", "T1:test")
    check("28 Oct: 17 of 23 rows scored on T1:test", (s2, n2) == (17, 23), f"{s2} of {n2}")
    check("28 Oct: test split, phase p3", (split2, phase2) == ("test", "p3"))

    page = (ARCHIVE.parent / "index.html").read_text(encoding="utf-8")
    section = re.search(r'<section id="T1-val".*?</section>', page, re.DOTALL)
    sentence = f"The validation overall file from 2026-10-27 lists {s} teams with a score on this board."
    check("chart page prints the same 377", bool(section) and sentence in section.group(),
          "archive-result-walkthrough sentence found" if section else "T1-val section missing")

    # Row counts used in Figure 2 and in the text.
    counts = {}
    day = date(2026, 10, 15)
    while day <= date(2026, 12, 6):
        cap = load(day.isoformat(), "overall.json")
        if cap is not None:
            counts[day.isoformat()] = len(cap["rows"])
        day += timedelta(days=1)
    check("Oct 15 overall file has 367 rows", counts.get("2026-10-15") == 367)
    check("overall file exists on 52 of 53 days", len(counts) == 52, f"{len(counts)} captures")
    check("1 Dec 2026 has no overall capture", "2026-12-01" not in counts)
    closed = [d for d in counts if d >= "2026-11-26"]
    check("26 Nov to 6 Dec: 585 rows, phase closed",
          all(counts[d] == 585 and load(d, "overall.json")["phase"] == "closed" for d in closed),
          f"{len(closed)} days")


def check_coverage():
    module = build_poster.load_coverage_module()
    observed = list(module.audit(ARCHIVE, build_poster.START, build_poster.END))
    with CSV_PATH.open(encoding="utf-8") as handle:
        saved = [list(r.values()) for r in csv.DictReader(handle)]
    check("coverage audit reproduces the saved CSV exactly", observed == saved,
          f"{len(observed)} days")
    by_day = {row[0]: row[1:] for row in observed}
    keys = module.BOARD_KEYS
    all_five_oct15_26 = all(by_day[f"2026-10-{d:02d}"][:5] == ["observed"] * 5 for d in range(15, 27))
    check("five board files observed 15 to 26 Oct", all_five_oct15_26)
    check("T1 val observed on 27 Oct, others missing",
          by_day["2026-10-27"] == ["observed", "missing", "missing", "missing", "missing", "observed"])
    check("1 Dec: every source missing", all(state == "missing" for state in by_day["2026-12-01"]))
    check("column order matches BOARD_KEYS", list(keys) == ["T1:val", "T2:heart:val_interp", "T2:heart:val_extrap",
                                                             "T2:embryo:val_interp", "T3:gata4", "overall"])


def check_poster_text():
    tex = POSTER_TEX.read_text(encoding="utf-8")
    required = [
        "377 of 436", "of which 17 have a T1 test score", "436 and the 23", "52 of the 53 days", "585 entries",
        "15 to 26 October", "27 October", "28 October", "1 December",
    ]
    for phrase in required:
        check(f"poster states '{phrase}'", phrase in tex)
    check("Figure 2 labels the 367-row bar", "{\\footnotesize 367}" in FIGURES.read_text(encoding="utf-8"))
    check("figures.tex matches the current build code",
          FIGURES.read_text(encoding="utf-8") == _figures_text(),
          "regenerate with build_poster.py if this fails")


def _figures_text() -> str:
    rows, keys = build_poster.coverage_rows()
    captures = build_poster.overall_captures()
    header = (
        "% Generated by build_poster.py from the saved archive. Do not edit by hand.\n"
        "\\definecolor{dark}{RGB}{38,50,56}\n"
        "\\definecolor{pale}{gray}{0.88}\n"
        "\\definecolor{accent}{RGB}{200,60,40}\n"
        "\\definecolor{splitval}{gray}{0.6}\n"
        "\\definecolor{splittest}{RGB}{31,78,121}\n"
    )
    body = (
        "\\newcommand{\\coveragefigure}{%\n" + build_poster.coverage_picture(rows, keys) + "\n}\n"
        "\\newcommand{\\rowsfigure}{%\n" + build_poster.rows_picture(rows, captures) + "\n}\n"
    )
    return header + body


def check_companion():
    if not COMPANION.exists():
        check("companion text exists", False, "poster-companion.md not found")
        return
    text = COMPANION.read_text(encoding="utf-8")
    for phrase in ["377 of 436", "17 of 23", "585", "1 December", "52 of 53"]:
        check(f"companion states '{phrase}'", phrase in text)
    links = re.findall(r"\]\((?!https?:)([^)#\s]+)", text)
    missing = [link for link in links if not (HERE / link).resolve().exists()]
    check("every relative link in the companion resolves", not missing,
          f"{len(links)} links" + (f", missing: {missing}" if missing else ""))


def _pdf_streams(data: bytes):
    for match in re.finditer(rb"stream\r?\n", data):
        start = match.end()
        end = data.find(b"endstream", start)
        if end < 0:
            continue
        chunk = data[start:end]
        try:
            yield zlib.decompress(chunk)
        except zlib.error:
            yield chunk


def check_pdf():
    if not PDF.exists():
        check("poster.pdf exists", False)
        return
    data = PDF.read_bytes()
    check("poster.pdf starts with a PDF header", data.startswith(b"%PDF-"))
    expanded = b"\n".join([data] + list(_pdf_streams(data)))
    pages = len(re.findall(rb"/Type\s*/Page(?!s)\b", expanded))
    check("PDF has exactly one page", pages == 1, f"{pages} page object(s)")
    boxes = set(re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", expanded))
    check("page is 11 x 17 in (792 x 1224 pt)", (b"792", b"1224") in boxes or
          any(float(w) == 792 and float(h) == 1224 for w, h in boxes), str(boxes))
    embedded = len(re.findall(rb"/FontFile[23]?\b", expanded))
    check("fonts are embedded", embedded > 0, f"{embedded} font file object(s)")


def main() -> int:
    check_archive_numbers()
    check_coverage()
    check_poster_text()
    check_companion()
    check_pdf()
    if FAILURES:
        print(f"\n{len(FAILURES)} check(s) failed")
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
