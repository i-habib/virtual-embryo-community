#!/usr/bin/env python3
"""Measure the score arithmetic of the archived public overall captures.

Reads ``../leaderboard-anatomy/snapshots/*/overall.json`` (and, where present,
the same-day board files) and writes dated CSVs by track to this folder.

Rule tested (reconstructed from the saved numbers, not from published text):
  task score  = (sum of the team's scores on the task's boards that have a
                score) / (number of boards in that task on that capture)
  total       = sum of the three task scores, with a missing task counted as 0.
A missing board is an absent key in ``boards``; a missing task is ``null``.

Team names are used only to match rows. Output uses an 8-character hash.
Standard library only (Python 3.8+). Never calls the live service.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
DEFAULT_ARCHIVE = HERE.parent / "leaderboard-anatomy" / "snapshots"
TASKS = ("T1", "T2", "T3")
TOL = 1e-9          # exact arithmetic in the saved files; any larger gap is a finding
SCALE_MAX = 100.0   # board scores are 0-100 (leaderboard-anatomy README: "the 0 to 100 value")
BOARD_TOL = 1e-4    # board-file headline vs overall board value (both 4 dp)

Capture = Dict[str, Any]


def anon(name: str) -> str:
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]


def load_archive(archive: Path) -> List[Tuple[str, Capture]]:
    out = []
    for path in sorted(archive.glob("*/overall.json")):
        date = path.parent.name
        dt.date.fromisoformat(date)
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or not isinstance(obj.get("rows"), list):
            raise ValueError(f"{path}: no rows list")
        out.append((date, obj))
    if not out:
        raise ValueError(f"no overall.json under {archive}")
    return out


def board_task_map(cap: Capture) -> Dict[str, str]:
    return {b["key"]: b["task"] for b in cap["boards"]}


def score_of(row: Capture, key: str) -> Optional[float]:
    v = (row.get("boards") or {}).get(key)
    return None if v is None else float(v)


def expected_task(row: Capture, cap: Capture, task: str) -> Optional[float]:
    """Zero-filled mean over the task's boards; None when no board of the task has a score."""
    keys = [k for k, t in board_task_map(cap).items() if t == task]
    present = [score_of(row, k) for k in keys if score_of(row, k) is not None]
    if not present:
        return None
    return sum(present) / len(keys)


def verify_rule(cap: Capture) -> Dict[str, int]:
    """Count rows where the saved task or total differs from the rule. Rows and partners/reference."""
    res = {"rows": 0, "task_mismatch": 0, "total_mismatch": 0, "keys_outside_list": 0}
    for group in ("rows", "partners", "reference"):
        for row in cap.get(group, []):
            res[f"{group}_checked"] = res.get(f"{group}_checked", 0) + 1
            if group == "rows":
                res["rows"] += 1
            allowed = set(board_task_map(cap))
            res["keys_outside_list"] += sum(1 for k in (row.get("boards") or {}) if k not in allowed)
            tasks = row.get("tasks") or {}
            total = 0.0
            for t in TASKS:
                exp = expected_task(row, cap, t)
                got = tasks.get(t)
                if (exp is None) != (got is None) or (exp is not None and abs(exp - got) > TOL):
                    res["task_mismatch"] += 1
                total += got or 0.0
            if abs(total - float(row["total"])) > TOL:
                res["total_mismatch"] += 1
    return res


def miss_any(row: Capture, keys: Sequence[str]) -> bool:
    return any(score_of(row, k) is None for k in keys)


def coverage(cap: Capture, track: str) -> Dict[str, Any]:
    keys = list(board_task_map(cap))
    n_keys = len(keys)
    rows = [r for r in cap["rows"] if r["track"] == track]
    complete = partial = 0
    task_partial = {t: 0 for t in TASKS}
    task_missing = {t: 0 for t in TASKS}
    missing_boards = 0
    bounds: List[float] = []
    for r in rows:
        have = [k for k in keys if score_of(r, k) is not None]
        miss = [k for k in keys if score_of(r, k) is None]
        missing_boards += len(miss)
        if not miss:
            complete += 1
        elif have:
            partial += 1
        # magnitude bound: a missing board k costs s_k / n_task(k) in the total, with s_k in [0, 100]
        ub = 0.0
        bt = board_task_map(cap)
        for t in TASKS:
            tk = [k for k in keys if bt[k] == t]
            miss_t = [k for k in tk if score_of(r, k) is None]
            if miss_t and len(miss_t) < len(tk):
                task_partial[t] += 1
            if len(miss_t) == len(tk):
                task_missing[t] += 1
            ub += len(miss_t) * SCALE_MAX / len(tk)
        if miss_any(r, keys):
            bounds.append(ub)
    out = {"rows": len(rows), "complete_rows": complete, "partial_rows": partial,
           "missing_board_slots": missing_boards}
    for t in TASKS:
        out[f"{t}_partial_rows"] = task_partial[t]
        out[f"{t}_no_board_rows"] = task_missing[t]
    out["loss_bound_median"] = round(statistics.median(bounds), 4) if bounds else ""
    out["loss_bound_max"] = round(max(bounds), 4) if bounds else ""
    out["_bounds"] = bounds
    return out


def exact_missing_from_board_files(date: str, cap: Capture, archive: Path, track: str,
                                   rows: List[Capture]) -> Dict[str, int]:
    """Can a same-day board file identify a missing board's value? And do the files agree with
    the overall table where both have a score?

    Board files hold only the top 200 teams with a score on that board.
    """
    day = archive / date
    keys = list(board_task_map(cap))
    files = {k: day / (k.replace(":", "_") + ".json") for k in keys}
    files = {k: p for k, p in files.items() if p.exists()}
    zero = {"missing_slots": 0, "missing_slots_with_board_file_entry": 0,
            "present_slots": 0, "present_slots_matched_in_board_file": 0, "present_slots_disagree": 0,
            "board_files_read": 0}
    if not files:
        return zero
    lookup: Dict[str, Dict[str, float]] = {}
    for k, p in files.items():
        bf = json.loads(p.read_text(encoding="utf-8"))
        lookup[k] = {f"{r.get('track')}|{r.get('team')}": float(r["headline"]) for r in bf.get("rows", [])}
    out = dict(zero, board_files_read=len(files))
    for r in rows:
        if r["track"] != track:
            continue
        ident = f"{track}|{r['team']}"
        for k in keys:
            if k not in lookup:
                continue
            v = score_of(r, k)
            bv = lookup[k].get(ident)
            if v is None:
                out["missing_slots"] += 1
                if bv is not None:
                    out["missing_slots_with_board_file_entry"] += 1
            else:
                out["present_slots"] += 1
                if bv is not None:
                    out["present_slots_matched_in_board_file"] += 1
                    if abs(bv - v) > BOARD_TOL:
                        out["present_slots_disagree"] += 1
    return out


def dominance_reversals(rows: List[Capture], cap: Capture) -> Tuple[int, int, int, int, int]:
    """Pairs with >= 2 shared boards where A is >= B on every shared board and > on one,
    yet B has the higher total. Returns (pairs compared, dominated pairs, reversed pairs,
    dominated pairs where both rows are complete, reversed among those)."""
    keys = list(board_task_map(cap))
    data = []
    for r in rows:
        sc = {k: score_of(r, k) for k in keys}
        data.append((sc, float(r["total"]), all(v is not None for v in sc.values())))
    compared = dominated = reversed_ = cdom = crev = 0
    for i in range(len(data)):
        si, ti, ci = data[i]
        for j in range(i + 1, len(data)):
            sj, tj, cj = data[j]
            shared = [k for k in keys if si[k] is not None and sj[k] is not None]
            if len(shared) < 2:
                continue
            compared += 1
            diffs = [si[k] - sj[k] for k in shared]
            for a_better, (hi_total, lo_total) in ((all(d >= 0 for d in diffs) and any(d > 0 for d in diffs), (ti, tj)),
                                                   (all(d <= 0 for d in diffs) and any(d < 0 for d in diffs), (tj, ti))):
                if a_better:
                    dominated += 1
                    both_complete = ci and cj
                    cdom += both_complete
                    if lo_total > hi_total:
                        reversed_ += 1
                        crev += both_complete
                    break
    return compared, dominated, reversed_, cdom, crev


def board_changes(prev: Tuple[str, Capture], cur: Tuple[str, Capture], track: str) -> Dict[str, Any]:
    d0, c0 = prev
    d1, c1 = cur
    keys = list(board_task_map(c1))
    a = {f"{r['track']}|{r['team']}": r for r in c0["rows"] if r["track"] == track}
    b = {f"{r['track']}|{r['team']}": r for r in c1["rows"] if r["track"] == track}
    both = a.keys() & b.keys()
    changed = dropped = added = 0
    total_fell_with_drop = 0
    for ident in both:
        ra, rb = a[ident], b[ident]
        dropped_here = 0
        for k in keys:
            va, vb = score_of(ra, k), score_of(rb, k)
            if va is not None and vb is not None and abs(va - vb) > TOL:
                changed += 1
            elif va is not None and vb is None:
                dropped += 1
                dropped_here += 1
            elif va is None and vb is not None:
                added += 1
        if dropped_here and float(rb["total"]) < float(ra["total"]):
            total_fell_with_drop += 1
    gap = (dt.date.fromisoformat(d1) - dt.date.fromisoformat(d0)).days
    return {"date_from": d0, "date_to": d1, "gap_days": gap,
            "phase_same": c0.get("phase") == c1.get("phase"),
            "teams_in_both": len(both), "board_values_changed": changed,
            "board_values_dropped": dropped, "board_values_added": added,
            "teams_total_fell_with_drop": total_fell_with_drop}


def run(archive: Path, out_dir: Path) -> Dict[str, Any]:
    caps = load_archive(archive)
    last = caps[-1][0]
    tag = f"through-{last}"
    rule_rows, cov_rows, rev_rows, chg_rows, mag_rows = [], [], [], [], []
    summary: Dict[str, Any] = {"captures": len(caps), "tag": tag}
    for date, cap in caps:
        rc = verify_rule(cap)
        rule_rows.append({"date_utc": date, "phase": cap.get("phase"), "split": cap.get("split"),
                          "rows": rc["rows"], "task_mismatch": rc["task_mismatch"],
                          "total_mismatch": rc["total_mismatch"], "keys_outside_list": rc["keys_outside_list"],
                          "partners_checked": rc.get("partners_checked", 0),
                          "reference_checked": rc.get("reference_checked", 0),
                          "max_board_value": max((v for r in cap["rows"] for v in (r.get("boards") or {}).values() if v is not None), default=""),
                          "board_values_over_4dp": sum(1 for r in cap["rows"] for v in (r.get("boards") or {}).values()
                                                       if v is not None and round(v, 4) != v),
                          "totals_over_6dp": sum(1 for r in cap["rows"] if round(float(r["total"]), 6) != float(r["total"]))})
        for track in ("human", "agent"):
            cv = coverage(cap, track)
            bounds = cv.pop("_bounds")
            base = {"date_utc": date, "phase": cap.get("phase"), "split": cap.get("split"), "track": track}
            cov_rows.append({**base, **cv})
            fm = exact_missing_from_board_files(date, cap, archive, track, cap["rows"])
            mag_rows.append({**base, "partial_rows": cv["partial_rows"], "missing_board_slots": cv["missing_board_slots"],
                             **fm, "loss_bound_median_partial_rows": cv["loss_bound_median"],
                             "loss_bound_max": cv["loss_bound_max"]})
            tr = [r for r in cap["rows"] if r["track"] == track]
            pairs, dom, rev, cdom, crev = dominance_reversals(tr, cap)
            rev_rows.append({**base, "rows": cv["rows"], "pairs_2plus_shared_boards": pairs,
                             "pairs_dominated_on_shared": dom, "pairs_total_reverses_dominance": rev,
                             "reversal_share_of_dominated": round(rev / dom, 4) if dom else "",
                             "complete_pairs_dominated": cdom, "complete_pairs_reversed": crev})
    for prev, cur in zip(caps, caps[1:]):
        for track in ("human", "agent"):
            chg = board_changes(prev, cur, track)
            chg_rows.append({**chg, "track": track, "compared": "yes" if chg["phase_same"] else "no (phase changed)"})
    write(out_dir / f"rule_check-{tag}.csv", list(rule_rows[0]), rule_rows)
    write(out_dir / f"coverage_by_track-{tag}.csv", list(cov_rows[0]), cov_rows)
    write(out_dir / f"missing_board_magnitude-{tag}.csv", list(mag_rows[0]), mag_rows)
    write(out_dir / f"shared_board_reversals-{tag}.csv", list(rev_rows[0]), rev_rows)
    write(out_dir / f"board_changes-{tag}.csv", list(chg_rows[0]), chg_rows)
    write_manifest(out_dir / f"manifest-{tag}.json", archive, caps)
    summary.update({"rule_mismatches": sum(r["task_mismatch"] + r["total_mismatch"] for r in rule_rows)})
    return summary


def write(path: Path, columns: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(columns), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def write_manifest(path: Path, archive: Path, caps: List[Tuple[str, Capture]]) -> None:
    files = {}
    for date, _ in caps:
        p = archive / date / "overall.json"
        files[f"{date}/overall.json"] = hashlib.sha256(p.read_bytes()).hexdigest()
    path.write_text(json.dumps({"captures": len(caps), "sha256": files,
                                "note": "sha256 of each overall.json read; compare with git history of leaderboard-anatomy/snapshots"},
                               indent=1) + "\n", encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    ap.add_argument("--out-dir", type=Path, default=HERE)
    args = ap.parse_args(argv)
    s = run(args.archive, args.out_dir)
    print(f"captures={s['captures']} rule_mismatches={s['rule_mismatches']} output={s['tag']}")
    return 0 if s["rule_mismatches"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
