#!/usr/bin/env python3
"""Measure one offline post-contest workshop: rebuild and verify the public archive views.

Each repetition starts from a fresh copy of the selected commit,
then runs seven stages in order. Each stage runs under GNU time -v, which gives
wall-clock time, user/system CPU time and peak resident set size (RSS). Outputs are
hashed, and rebuilt files are compared with the copies committed in the tree.

Usage:
    python3 measure_workshop.py --out-dir PATH [--reps 5] [--repo PATH]

Needs git, GNU time (/usr/bin/time) and python3. Makes no network requests:
the release audit runs with --no-fetch-boards, and no fetch.py is called.
Writes raw.csv, system.json and summary.json to a new output directory.
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_REPO = HERE.parent
GNU_TIME = "/usr/bin/time"
PY = sys.executable  # the interpreter running this script; recorded in system.json
REFERENCE = "cf9b64944fcf769d88797c480dbc77cf65bbfcf8"

# (name, working dir inside the tree, argv, committed dir to compare same-named outputs with, skip reason)
# Output dirs are placeholders {out} (per-rep scratch) and {tree} (this rep's copy of the repo).
STAGES = [
    ("wrapped_build", "vec-wrapped",
     [PY, "build_wrapped.py", "--out", "{out}/wrapped_dist"],
     "{tree}/vec-wrapped/dist", None),
    ("wrapped_tests", "vec-wrapped",
     [PY, "-m", "unittest", "discover", "-s", "tests"],
     None, None),
    ("anatomy_build", "leaderboard-anatomy",
     [PY, "build.py"],
     "{committed_anatomy}", None),  # build.py overwrites index.html in place; compare with a pre-run copy
    ("coverage_audit", "board-coverage-score-audit",
     [PY, "board_coverage_audit.py", "--out-dir", "{out}/coverage"],
     "{tree}/board-coverage-score-audit", None),
    ("coverage_tests", "board-coverage-score-audit",
     [PY, "-m", "unittest", "test_board_coverage_audit"],
     None, None),
    ("release_audit", "public-board-release-audit",
     [PY, "audit_overall_captures.py", "--out-dir", "{out}/release", "--no-fetch-boards"],
     "{tree}/public-board-release-audit", None),
    ("release_tests", "public-board-release-audit",
     [PY, "-m", "unittest", "test_audit_overall_captures"],
     None, None),
]
# leaderboard-anatomy's test_build.py imports pytest, which is not installed here.
# It is listed as skipped so the table shows the gap instead of hiding it.
SKIPPED = [("anatomy_tests", "leaderboard-anatomy", "pytest not installed; test_build.py imports it")]

TIME_FIELDS = {
    "wall_s": re.compile(r"Elapsed \(wall clock\) time .*: (\S+)"),
    "user_s": re.compile(r"User time \(seconds\): (\S+)"),
    "sys_s": re.compile(r"System time \(seconds\): (\S+)"),
    "maxrss_kb": re.compile(r"Maximum resident set size \(kbytes\): (\S+)"),
    "exit": re.compile(r"Exit status: (\S+)"),
}


def to_seconds(text):
    parts = text.split(":")
    total = 0.0
    for p in parts:
        total = total * 60 + float(p)
    return total


def parse_time_file(path):
    body = path.read_text(encoding="utf-8", errors="replace")
    out = {}
    for key, rx in TIME_FIELDS.items():
        m = rx.search(body)
        if not m:
            raise RuntimeError(f"could not parse {key} from {path}")
        raw = m.group(1)
        if key == "wall_s":
            out[key] = round(to_seconds(raw), 3)
        elif key in ("user_s", "sys_s"):
            out[key] = float(raw)
        else:
            out[key] = int(float(raw))
    return out


def digest_dir(root):
    """Return (file count, total bytes, sha256 over sorted relative names and file hashes)."""
    if root is None or not root.exists():
        return 0, 0, ""
    h = hashlib.sha256()
    count, total = 0, 0
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel.startswith("__pycache__/") or "/__pycache__/" in rel:
            continue
        data_hash = hashlib.sha256(p.read_bytes()).hexdigest()
        size = p.stat().st_size
        h.update(f"{rel}\0{size}\0{data_hash}\n".encode())
        count += 1
        total += size
    return count, total, h.hexdigest()


# leaderboard-anatomy/build.py writes the wall-clock build time into the page; that is the only
# difference from the committed copy, so it is masked before comparing.
CLOCK_RX = re.compile(rb"Built \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC")


def normalise(data):
    return CLOCK_RX.sub(b"Built <clock> UTC", data)


def compare_with_committed(out_dir, committed_dir):
    """True/False if every rebuilt file that has a committed namesake is byte-identical; None if no pairs."""
    if out_dir is None or committed_dir is None or not out_dir.exists() or not committed_dir.exists():
        return None
    pairs = 0
    for p in out_dir.rglob("*"):
        if not p.is_file():
            continue
        c = committed_dir / p.relative_to(out_dir)
        if c.is_file():
            pairs += 1
            if normalise(p.read_bytes()) != normalise(c.read_bytes()):
                return False
    return True if pairs else None


def system_context(repo, revision):
    def run(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception as exc:  # record, do not fail the measurement
            return f"unavailable: {exc}"

    meminfo = Path("/proc/meminfo").read_text().splitlines()
    mem_total_kb = next(int(l.split()[1]) for l in meminfo if l.startswith("MemTotal"))
    cpu_model = run(["bash", "-c", "lscpu | grep 'Model name' | head -1"])
    return {
        "kernel": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "python_executable": PY,
        "git": run(["git", "--version"]),
        "gnu_time": run([GNU_TIME, "--version"]).splitlines()[0] if os.path.exists(GNU_TIME) else "missing",
        "cpu": cpu_model,
        "logical_cpus": os.cpu_count(),
        "mem_total_mb": round(mem_total_kb / 1024),
        "loadavg_at_start": Path("/proc/loadavg").read_text().split()[:3],
        "disk_free_gb_at_start": round(shutil.disk_usage(HERE).free / 1e9, 1),
        "repo_commit": revision,
        "repo_tracked_files": len(run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", revision]).splitlines()),
        "network": "none used by any measured command",
        "virtualization": run(["bash", "-c", "systemd-detect-virt 2>/dev/null || echo unknown"]),
    }


def extract_tree(repo, work, revision):
    tar_path = work / "head.tar"
    tree = work / "tree_src"
    tree.mkdir(parents=True)
    subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tar_path), revision], check=True)
    subprocess.run(["tar", "-xf", str(tar_path), "-C", str(tree)], check=True)
    tar_path.unlink()
    return tree


def run_stage(name, cwd, argv, env_subs, time_file):
    cmd = [GNU_TIME, "-v", "-o", str(time_file)] + [a.format(**env_subs) for a in argv]
    loadavg = Path("/proc/loadavg").read_text().split()[0]
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    metrics = parse_time_file(time_file)
    metrics["loadavg_before"] = float(loadavg)
    metrics["stdout_lines"] = len(proc.stdout.splitlines())
    metrics["stderr_tail"] = " | ".join(proc.stderr.strip().splitlines()[-2:])[:300]
    if metrics["exit"] != 0:
        metrics["stderr_tail"] = f"exit {metrics['exit']}: " + metrics["stderr_tail"]
    return metrics


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    ap.add_argument("--revision", default=REFERENCE)
    ap.add_argument("--out-dir", type=Path, required=True, help="a new output directory")
    ap.add_argument("--keep-work", action="store_true", help="keep scratch files (about 45 MB per repetition)")
    args = ap.parse_args()
    if args.reps < 1:
        ap.error("--reps must be positive")

    repo = args.repo.resolve()
    rev = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--end-of-options",
                          args.revision + "^{commit}"], capture_output=True, text=True)
    if rev.returncode:
        ap.error("The selected revision is unavailable in the repository.")
    revision = rev.stdout.strip()
    results = args.out_dir.resolve()
    try:
        results.mkdir()
    except OSError as error:
        ap.error(str(error))
    work = results / "work"
    work.mkdir()

    system = system_context(repo, revision)
    (results / "system.json").write_text(json.dumps(system, indent=2) + "\n", encoding="utf-8")
    tree_src = extract_tree(repo, work, revision)

    rows = []
    for rep in range(1, args.reps + 1):
        rep_dir = work / f"rep{rep}"
        tree = rep_dir / "tree"
        out = rep_dir / "out"
        shutil.copytree(tree_src, tree, symlinks=True)
        out.mkdir(parents=True)
        # coverage and release audits write their CSVs into --out-dir but do not create it.
        (out / "coverage").mkdir()
        (out / "release").mkdir()
        committed_anatomy = rep_dir / "committed_anatomy"
        committed_anatomy.mkdir()
        shutil.copy2(tree / "leaderboard-anatomy" / "index.html", committed_anatomy / "index.html")
        subs = {"tree": str(tree), "out": str(out), "committed_anatomy": str(committed_anatomy)}

        for name, sub, argv, committed_tpl, _ in STAGES:
            cwd = tree / sub
            time_file = rep_dir / f"{name}.time"
            m = run_stage(name, cwd, argv, subs, time_file)

            # Outputs produced by this stage (or copied out by anatomy below) are under out/ or the tree.
            if name == "anatomy_build":
                src = tree / "leaderboard-anatomy" / "index.html"
                dst = out / "anatomy"
                dst.mkdir(parents=True, exist_ok=True)
                if src.exists():
                    shutil.copy2(src, dst / "index.html")
                out_dir = dst
            elif name == "wrapped_build":
                out_dir = out / "wrapped_dist"
            elif name == "coverage_audit":
                out_dir = out / "coverage"
            elif name == "release_audit":
                out_dir = out / "release"
            else:
                out_dir = None

            files, nbytes, dig = digest_dir(out_dir)
            committed = Path(committed_tpl.format(**subs)) if committed_tpl else None
            match = compare_with_committed(out_dir, committed)
            m.update({"stage": name, "rep": rep, "status": "ok" if m["exit"] == 0 else "fail",
                      "out_files": files, "out_bytes": nbytes, "out_digest": dig,
                      "match_committed": "" if match is None else str(match).lower()})
            rows.append(m)
            print(f"rep {rep} {name:15s} exit={m['exit']} wall={m['wall_s']:7.3f}s "
                  f"rss={m['maxrss_kb']/1024:7.1f}MB files={files} match={m['match_committed'] or '-'}",
                  flush=True)

        # Tests in anatomy are not run; record the skip once per repetition for the table.
        for name, sub, reason in SKIPPED:
            rows.append({"stage": name, "rep": rep, "status": "skipped", "exit": "", "wall_s": "",
                         "user_s": "", "sys_s": "", "maxrss_kb": "", "loadavg_before": "",
                         "stdout_lines": "", "stderr_tail": reason, "out_files": "", "out_bytes": "",
                         "out_digest": "", "match_committed": ""})

        # Each repetition's tree and outputs are removed after measuring, unless --keep-work.
        if not args.keep_work and rep < args.reps:
            shutil.rmtree(rep_dir)

    fields = ["stage", "rep", "status", "exit", "wall_s", "user_s", "sys_s", "maxrss_kb",
              "loadavg_before", "stdout_lines", "out_files", "out_bytes", "out_digest",
              "match_committed", "stderr_tail"]
    with (results / "raw.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # Summary: per stage across repetitions, and the whole workshop pipeline per repetition.
    summary = {"stages": {}, "pipeline": {}}
    order = [s[0] for s in STAGES]
    for name in order:
        rs = [r for r in rows if r["stage"] == name]
        walls = [r["wall_s"] for r in rs]
        rss = [r["maxrss_kb"] / 1024 for r in rs]
        digests = {r["out_digest"] for r in rs if r["out_digest"]}
        sd = statistics.stdev(walls) if len(walls) > 1 else 0.0
        med = statistics.median(walls)
        summary["stages"][name] = {
            "wall_s_min": min(walls), "wall_s_median": med, "wall_s_max": max(walls),
            "wall_s_stdev": round(sd, 3), "wall_cv_pct": round(100 * sd / med, 1) if med else 0.0,
            "peak_rss_mb_min": round(min(rss), 1), "peak_rss_mb_max": round(max(rss), 1),
            "out_bytes": rs[0]["out_bytes"], "out_files": rs[0]["out_files"],
            "distinct_output_digests": len(digests),
            "all_exit_zero": all(r["exit"] == 0 for r in rs),
            "match_committed": rs[0]["match_committed"],
        }
    pipe = []
    for rep in range(1, args.reps + 1):
        rs = [r for r in rows if r["rep"] == rep and r["status"] in ("ok", "fail")]
        pipe.append({"rep": rep, "wall_s_sum": round(sum(r["wall_s"] for r in rs), 3),
                     "peak_rss_mb_max": round(max(r["maxrss_kb"] for r in rs) / 1024, 1)})
    pw = [p["wall_s_sum"] for p in pipe]
    summary["pipeline"] = {"per_rep": pipe, "wall_s_min": min(pw), "wall_s_median": statistics.median(pw),
                           "wall_s_max": max(pw),
                           "wall_s_stdev": round(statistics.stdev(pw), 3) if len(pw) > 1 else 0.0}
    (results / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if not args.keep_work:
        shutil.rmtree(work)
    print(json.dumps(summary["pipeline"], indent=2))
    return int(any(row["status"] == "fail" or row["match_committed"] == "false" for row in rows))


if __name__ == "__main__":
    sys.exit(main())
