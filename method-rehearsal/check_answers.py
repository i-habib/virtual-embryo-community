#!/usr/bin/env python3
"""Re-run every piece of evidence behind the answers in questions.md.

Each check starts a fresh process, reads the output of result-diff, and asserts
the exit code and the exact lines the answer relies on. Nothing is copied into
a temporary folder, and nothing is written. Standard library only.

Exit 0 when every check passes, 1 when any fails.
"""

import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RD = HERE.parent / "result-diff"
FIX = RD / "fixtures"
DEMO = HERE / "demo"
TOOL = RD / "result_diff.py"


def run(args, cwd):
    return subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True)


def tool(*args):
    return run([str(TOOL), *args], cwd=RD)


CHECKS = []

# result-diff/result_diff.py as committed in 70881c0 (last commit touching that folder).
PINNED_SHA256 = "c272fe5ce377bd486246a84265a881c31088e80a54c80045cbd091070142f69d"


def check(name):
    def wrap(fn):
        CHECKS.append((name, fn))
        return fn
    return wrap


@check("Pin: result_diff.py matches the hash the answers were written against")
def pin():
    digest = hashlib.sha256(TOOL.read_bytes()).hexdigest()
    assert digest == PINNED_SHA256, digest


@check("Q1 reference order: swapping files flips the labels, not the exit code")
def q1():
    forward = tool(str(FIX / "published.json"), str(FIX / "reproduced_diff.json"))
    swapped = tool(str(FIX / "reproduced_diff.json"), str(FIX / "published.json"))
    assert forward.returncode == 1, forward.returncode
    assert swapped.returncode == 1, swapped.returncode
    assert "extra_in_reproduced at $.metrics.extra_metric" in forward.stdout
    assert "missing_in_reproduced at $.metrics.extra_metric" in swapped.stdout


@check("Q2 metric interpretation: --abs-tol 1e-6 passes, relative tolerance fails")
def q2():
    loose = tool(str(DEMO / "toy" / "published.json"), str(DEMO / "toy" / "reproduced.json"),
                 "--abs-tol", "1e-6")
    strict = tool(str(DEMO / "toy" / "published.json"), str(DEMO / "toy" / "reproduced.json"),
                  "--rel-tol", "1e-6")
    assert loose.returncode == 0, loose.returncode
    assert strict.returncode == 1, strict.returncode
    assert "loss_small" in strict.stdout


@check("Q2 metric interpretation: the formula is abs_tol + rel_tol * max(|a|, |b|)")
def q2_formula():
    src = TOOL.read_text()
    assert "abs_tol + rel_tol * max(|a|, |b|)" in src.replace("``", "")


@check("Q3 tempting wrong explanation: duplicate key A-001 is not compared")
def q3():
    res = tool(str(FIX / "csv" / "published.csv"), str(FIX / "csv" / "reproduced_diff.csv"),
               "--csv", "--id-column", "item_id", "--numeric-column", "weight",
               "--abs-tol", "1e-6")
    assert res.returncode == 1, res.returncode
    a001 = [line for line in res.stdout.splitlines() if 'A-001' in line]
    assert len(a001) == 1 and "duplicate_key_in_reproduced" in a001[0], a001
    assert "its rows are not compared" in a001[0], a001
    # The only A-001 line is the duplicate notice. No value or column line mentions it.
    assert "A-001" not in "\n".join(l for l in res.stdout.splitlines() if "duplicate" not in l)


@check("Q3 row order is never a difference (reordered rows pass)")
def q3_order():
    res = tool(str(FIX / "csv" / "published.csv"), str(FIX / "csv" / "reproduced_match.csv"),
               "--csv", "--id-column", "item_id", "--numeric-column", "weight",
               "--abs-tol", "1e-6")
    assert res.returncode == 0, res.returncode
    assert "row order differs and is ignored" in res.stdout


@check("Q4 scope: the tool checks two files, not the method (README 'Scope')")
def q4():
    readme = (RD / "README.md").read_text()
    assert "does not interpret the numbers" in readme
    assert "or check how a result was produced" in readme


@check("Demo: the wrong claim fails and the script exits 0")
def demo():
    res = run([str(DEMO / "run_demo.py")], cwd=DEMO)
    assert res.returncode == 0, res.stdout + res.stderr
    assert "45 times the reference loss" in res.stdout


@check("result-diff unit tests still pass (73 tests)")
def unit():
    res = run(["-m", "unittest", "discover", "-s", "tests"], cwd=RD)
    assert res.returncode == 0, res.stderr[-400:]
    assert "Ran 73 tests" in res.stderr


def main() -> int:
    failed = 0
    for name, fn in CHECKS:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL  {name}: {exc!r}")
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
