#!/usr/bin/env python3
"""Show the wrong claim failing, using the toy pair in ``toy/``.

Wrong claim (said in the talk): "The tool passed with --abs-tol 1e-6, so the
reproduced loss agrees with the published loss to six decimal places."

The script runs result-diff three times and checks that:
  1. with --abs-tol 1e-6 the tool exits 0 (the claim looks true),
  2. the relative difference of loss_small is about 98 percent (the claim is false),
  3. with --rel-tol 1e-6 the tool exits 1 (the honest verdict).

Standard library only. Reads the toy files, writes nothing. Exit 0 when all
three checks hold, 1 when any fails, 2 when result-diff cannot be found.
"""

import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent.parent / "result-diff" / "result_diff.py"
PUBLISHED = HERE / "toy" / "published.json"
REPRODUCED = HERE / "toy" / "reproduced.json"


def run_tool(*extra: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(TOOL), str(PUBLISHED), str(REPRODUCED), *extra]
    return subprocess.run(cmd, capture_output=True, text=True)


def main() -> int:
    if not TOOL.is_file():
        print(f"result-diff not found at {TOOL}", file=sys.stderr)
        return 2

    failures = []

    loose = run_tool("--abs-tol", "1e-6")
    print("1. --abs-tol 1e-6")
    print("   " + loose.stdout.strip().replace("\n", "\n   "))
    print(f"   exit code: {loose.returncode}")
    if loose.returncode != 0:
        failures.append("expected exit 0 with --abs-tol 1e-6")

    pub = json.loads(PUBLISHED.read_text())["metrics"]["loss_small"]
    rep = json.loads(REPRODUCED.read_text())["metrics"]["loss_small"]
    abs_diff = abs(pub - rep)
    rel_diff = abs_diff / max(abs(pub), abs(rep))
    print("2. size of the disagreement for loss_small")
    print(f"   published {pub!r}, reproduced {rep!r}")
    print(f"   absolute difference {abs_diff:.3g}")
    print(f"   relative difference {rel_diff:.1%} of the larger value")
    if not (math.isclose(rel_diff, 0.9778, abs_tol=1e-3)):
        failures.append("relative difference is not about 98 percent")

    strict = run_tool("--rel-tol", "1e-6")
    print("3. --rel-tol 1e-6")
    print("   " + strict.stdout.strip().replace("\n", "\n   "))
    print(f"   exit code: {strict.returncode}")
    if strict.returncode != 1:
        failures.append("expected exit 1 with --rel-tol 1e-6")

    print()
    if failures:
        print("WRONG CLAIM DID NOT FAIL AS EXPECTED:")
        for item in failures:
            print(f"  - {item}")
        return 1
    print("Exit 0 accepted a reproduced loss 45 times the reference loss.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
