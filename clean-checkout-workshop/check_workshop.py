#!/usr/bin/env python3
"""Check a clean clone of vec-evidence-check against the workshop record.

Standard library only. The script never fetches anything, never touches the
Challenge, and never writes outside the work directory it creates.

Usage:
    python3 check_workshop.py --upstream PATH_TO_CLONE [--work DIR] [--demo-python PATH]

--upstream   a clone of bestdeeplearning-star/vec-evidence-check checked out at
             the pinned commit (see README.md)
--work       directory for temporary copies; created if missing, default is a
             new temporary directory
--demo-python  optional interpreter with requirements-demo.txt installed; if
             given, the synthetic demo is run and its outcomes are compared
             with the committed summary
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PINNED_SHA = "76b18d3fce1203b90c8a193a77f1152106bfbfd3"
COMPLETE = Path("examples/synthetic-walkthrough/complete")
RESULTS = []


def record(name, ok, detail):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def audit(upstream, manifest, *extra):
    cmd = [sys.executable, "-I", str(upstream / "vec_evidence.py"), "audit",
           str(manifest), "--phase", "final", *extra]
    proc = run(cmd, cwd=upstream)
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = {"result": "unparsed", "errors": [proc.stdout[-300:] + proc.stderr[-300:]]}
    return proc.returncode, report


def check_pin(upstream):
    proc = run(["git", "-C", str(upstream), "rev-parse", "HEAD"])
    head = proc.stdout.strip()
    record("pinned commit", head == PINNED_SHA,
           f"HEAD {head[:12]} (expected {PINNED_SHA[:12]})")
    return head == PINNED_SHA


def check_pass_example(upstream):
    code, rep = audit(upstream, COMPLETE / "manifest.json", "--already-used-bytes", "0")
    ok = code == 0 and rep.get("result") == "pass" and not rep.get("errors")
    record("complete example audit", ok,
           f"exit {code}, result {rep.get('result')}, files {len(rep.get('files', []))}")


def check_unit_tests(upstream):
    # Tests import vec_evidence from their own folder, so -I (which drops the script
    # folder from sys.path) cannot be used here. -B avoids writing __pycache__ into the clone.
    proc = run([sys.executable, "-B", "-m", "unittest", "test_vec_evidence.py"], cwd=upstream)
    text = proc.stderr + proc.stdout
    ok = proc.returncode == 0 and "Ran 29 tests" in text and text.rstrip().endswith("OK")
    record("unit tests", ok, "29 tests OK" if ok else text[-200:])


def check_tamper_then_reseal(upstream, work):
    # 1. Same-size byte change after sealing must fail.
    src = (upstream / COMPLETE).resolve()
    copy = work / "tamper"
    shutil.copytree(src, copy)
    target = copy / "prediction.h5ad"
    data = bytearray(target.read_bytes())
    data[len(data) // 2] ^= 0x01
    target.write_bytes(bytes(data))
    code, rep = audit(upstream, copy / "manifest.json", "--already-used-bytes", "0")
    errs = " ".join(rep.get("errors", []))
    ok = code == 1 and "SHA-256 changed since sealing" in errs
    record("one-byte tamper is caught", ok, f"exit {code}, result {rep.get('result')}")

    # 2. Resealing the tampered copy gives a new matching pair. This is the
    #    documented limit: digests show change relative to a preserved snapshot.
    proc = run([sys.executable, "-I", str(upstream / "vec_evidence.py"), "seal",
                str(copy / "capture.json"), "--out", str(copy / "manifest-resealed.json")],
               cwd=upstream)
    code2, rep2 = audit(upstream, copy / "manifest-resealed.json", "--already-used-bytes", "0")
    ok2 = proc.returncode == 0 and code2 == 0 and rep2.get("result") == "pass"
    record("resealed tamper passes (known limit)", ok2,
           f"seal exit {proc.returncode}, audit exit {code2}")


def check_demo(upstream, work, demo_python):
    out = work / "demo-out"
    try:
        proc = run([str(demo_python), "-B", str(upstream / "demo_synthetic.py"), "--out", str(out)],
                   cwd=upstream)
    except OSError as exc:
        record("synthetic demo runs", False, f"cannot start {demo_python}: {exc}")
        return
    if proc.returncode != 0:
        record("synthetic demo runs", False, proc.stderr[-300:])
        return
    got = json.loads((out / "summary.json").read_text())
    want = json.loads((upstream / "examples/synthetic-walkthrough/summary.json").read_text())
    same = [(c["case"], c["expected"], c["actual"]) for c in got["cases"]] == \
           [(c["case"], c["expected"], c["actual"]) for c in want["cases"]]
    record("synthetic demo outcomes match committed summary",
           same and got.get("all_expected_outcomes_observed") is True,
           f"{len(got['cases'])} cases")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--upstream", required=True, type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--demo-python", type=Path)
    args = ap.parse_args()

    upstream = args.upstream.resolve()
    if not (upstream / "vec_evidence.py").exists():
        print(f"error: {upstream} does not contain vec_evidence.py", file=sys.stderr)
        return 3
    work = args.work or Path(tempfile.mkdtemp(prefix="vec-evidence-workshop-"))
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()  # subprocesses run from the clone, so paths must be absolute

    if check_pin(upstream):
        check_pass_example(upstream)
        check_unit_tests(upstream)
        check_tamper_then_reseal(upstream, work)
    if args.demo_python:
        check_demo(upstream, work, Path(os.path.abspath(args.demo_python)))  # abspath, not resolve: venv pythons are symlinks

    failed = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed; work dir: {work}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
