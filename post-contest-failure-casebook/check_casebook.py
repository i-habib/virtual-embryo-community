#!/usr/bin/env python3
"""Re-run the checks behind the three casebook cases on pinned git revisions.

    python check_casebook.py --veckit-repo /path/to/clone-of-aristoteleo-veckit [--out DIR]

The community repository is the parent of this folder. Each pinned revision is exported
with `git archive` into a temporary directory, so no checkout in the repository changes.
The script never fetches; --veckit-repo must be a clone that already contains the two
veckit commits below (`git clone https://github.com/aristoteleo/veckit`).

Needs, in the interpreter that runs this file: numpy, scipy, pandas, anndata, scikit-learn, pytest.

Exit status: 0 when every expectation holds, 1 when one does not, 2 for a setup problem.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMUNITY = HERE.parent
PROBES = HERE / "probes"

# Full commit hashes. "^" means the parent of the named fix commit.
PINS = {
    "blend_before_8da0ce2": "86f37e550290bbf741b5f8147aae23c4afcee915",  # 8da0ce2^
    "blend_after_8da0ce2": "8da0ce29e8c6548243d98585cdd45021594d97f6",
    "blend_before_ac3ec95": "a22d2aaaf482dd3038cebb22fe530098530ee806",  # ac3ec95^
    "blend_after_ac3ec95": "ac3ec95502ee918d35d8afd8186d0ce533cd64c2",
    "veckit_before": "46d41e63f42a9aab815db20b742feeccd249cb17",  # pinned by the blender before 2026-10-02
    "veckit_after": "cc3859ab2a2305efc4544815d3f44f660efa77d4",  # main after PR #9
}

BLEND_TEST = "tests/test_methods.py::test_spatial_transplant_recovers_permuted_geometry_under_gene_shift"


class SetupError(Exception):
    pass


def git_bytes(repo: Path, *args: str) -> bytes:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if proc.returncode:
        raise SetupError(f"git {' '.join(args)} failed in {repo}: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def export(repo: Path, rev: str, dest: Path) -> Path:
    """Unpack `rev` of `repo` into `dest` without touching the working tree of `repo`."""
    dest.mkdir(parents=True, exist_ok=True)
    data = git_bytes(repo, "archive", rev)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")
    return dest


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def probe_json(script: str, *args: str) -> dict:
    proc = run([sys.executable, str(PROBES / script), *args])
    if proc.returncode:
        raise SetupError(f"{script} {' '.join(args)} exited {proc.returncode}: {proc.stderr.strip()[-800:]}")
    return json.loads(proc.stdout)


def check(results: list[dict], case: str, name: str, expected: str, observed, passed: bool) -> None:
    results.append({"case": case, "check": name, "expected": expected, "observed": observed, "passed": bool(passed)})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--veckit-repo", type=Path, required=True, help="clone of aristoteleo/veckit")
    ap.add_argument("--out", type=Path, help="write results.json and results.md here")
    args = ap.parse_args()

    try:
        import anndata as ad
        import numpy as np
        import pytest  # noqa: F401
    except ImportError as exc:
        print(f"setup: missing dependency ({exc}). Install numpy, scipy, pandas, anndata, scikit-learn, pytest.", file=sys.stderr)
        return 2

    results: list[dict] = []
    try:
        for label, rev in PINS.items():
            repo = args.veckit_repo if label.startswith("veckit") else COMMUNITY
            git_bytes(repo, "cat-file", "-e", f"{rev}^{{commit}}")

        with tempfile.TemporaryDirectory(prefix="casebook-") as tmp:
            work = Path(tmp)
            trees = {
                label: export(args.veckit_repo if label.startswith("veckit") else COMMUNITY, rev, work / label)
                for label, rev in PINS.items()
            }
            # The blender trees live in the community repo under their original paths.
            vb, va = trees["veckit_before"], trees["veckit_after"]

            # ---- Case 1: the pinned scorer gives a perfect copy a low shape score.
            pb = probe_json("veckit_shape_probe.py", str(vb))
            pa = probe_json("veckit_shape_probe.py", str(va))
            check(results, "1", "before: identical cloud occupancy_dice below 1", "< 1",
                  pb["identical_occupancy_dice"], pb["identical_occupancy_dice"] < 1 - 1e-9)
            check(results, "1", "before: identical cloud sliced_wasserstein above 0", "> 1e-8",
                  pb["identical_sliced_wasserstein"], pb["identical_sliced_wasserstein"] > 1e-8)
            check(results, "1", "before: some canonical frames are left-handed", ">= 1 of 200",
                  pb["canonical_frames_left_handed_of_200"], pb["canonical_frames_left_handed_of_200"] >= 1)
            check(results, "1", "after: no canonical frame is left-handed", "0 of 200",
                  pa["canonical_frames_left_handed_of_200"], pa["canonical_frames_left_handed_of_200"] == 0)
            check(results, "1", "before: row-shuffled copies sometimes score below 1", ">= 1 of 50",
                  pb["row_shuffle_trials_below_1"], pb["row_shuffle_trials_below_1"] >= 1)
            check(results, "1", "after: identical cloud occupancy_dice is 1", "== 1",
                  pa["identical_occupancy_dice"], abs(pa["identical_occupancy_dice"] - 1.0) < 1e-12)
            check(results, "1", "after: identical cloud sliced_wasserstein is 0", "<= 1e-8",
                  pa["identical_sliced_wasserstein"], pa["identical_sliced_wasserstein"] <= 1e-8)
            check(results, "1", "after: no row-shuffled copy scores below 1", "0 of 50",
                  pa["row_shuffle_trials_below_1"], pa["row_shuffle_trials_below_1"] == 0)
            check(results, "1", "after: no proper z-rotation scores below 1", "0 of 24",
                  pa["rotation_trials_below_1"], pa["rotation_trials_below_1"] == 0)

            # Which version is it? scorer-versions/which_veckit.py matches the scoring modules by hash.
            for tag, tree, expect in (("before", vb, "git-46d41e6"), ("after", va, "git-main-cc3859a")):
                proc = run([sys.executable, str(COMMUNITY / "scorer-versions" / "which_veckit.py"), "--root", str(tree)])
                line = next((l for l in proc.stdout.splitlines() if l.startswith("result:")), proc.stdout.strip()[-200:])
                check(results, "1", f"{tag}: which_veckit names the tree", f"contains {expect}", line,
                      expect in line)

            # ---- Case 2: mean-graft output with negative values.
            fx = work / "fixture"
            fx.mkdir()
            A = ad.AnnData(X=np.array([[1, 1], [1, 1], [1, 1]], dtype="float32"))
            A.var_names = ["g1", "g2"]
            B = ad.AnnData(X=np.array([[0, 0], [0, 0], [9, 0]], dtype="float32"))
            B.var_names = ["g1", "g2"]
            A.write_h5ad(fx / "a.h5ad")
            B.write_h5ad(fx / "b.h5ad")

            def blend(tree: Path, out: Path, extra: list[str]) -> subprocess.CompletedProcess:
                code = "import sys; from vec_blender.cli import main; main(sys.argv[1:])"
                return run([sys.executable, "-c", code, "blend", str(fx / "a.h5ad"), str(fx / "b.h5ad"),
                            "--method", "mean-graft", "-o", str(out), *extra], cwd=tree)

            for tag, tree in (("before", trees["blend_before_8da0ce2"]), ("after", trees["blend_after_8da0ce2"])):
                out = fx / f"plain_{tag}.h5ad"
                proc = blend(tree, out, [])
                if tag == "before":
                    ok = proc.returncode == 0 and out.exists()
                    neg = int((np.asarray(ad.read_h5ad(out).X) < 0).sum()) if ok else -1
                    check(results, "2", "before: mean-graft exits 0 and writes the file", "exit 0, file written",
                          f"exit {proc.returncode}, written {out.exists()}", ok)
                    check(results, "2", "before: written file has negative entries", "> 0",
                          neg, neg > 0)
                    gate = probe_json("veckit_input_gate.py", str(vb), str(out))
                    check(results, "2", "pinned veckit refuses the before output", "accepted false",
                          gate["message"][:80], not gate["accepted"] and "negative" in gate["message"])
                else:
                    refused = proc.returncode != 0 and not out.exists() and "negative expression values" in proc.stderr
                    check(results, "2", "after: mean-graft refuses without --clip-min", "exit != 0, no file, message",
                          f"exit {proc.returncode}, written {out.exists()}", refused)
            clipped = fx / "clipped.h5ad"
            proc = blend(trees["blend_after_8da0ce2"], clipped, ["--clip-min", "0"])
            neg_clip = int((np.asarray(ad.read_h5ad(clipped).X) < 0).sum()) if proc.returncode == 0 else -1
            check(results, "2", "after: --clip-min 0 writes a nonnegative file", "exit 0, 0 negatives",
                  f"exit {proc.returncode}, negatives {neg_clip}", proc.returncode == 0 and neg_clip == 0)
            gate = probe_json("veckit_input_gate.py", str(vb), str(clipped))
            check(results, "2", "pinned veckit accepts the clipped output", "accepted true",
                  gate["accepted"], gate["accepted"])

            # ---- Case 3: a widened test threshold.
            for tag in ("before", "after"):
                tree = trees[f"blend_{tag}_ac3ec95"]
                proc = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", BLEND_TEST], cwd=tree)
                summary = (proc.stdout.strip().splitlines() or [""])[-1]
                want_pass = tag == "after"
                check(results, "3", f"{tag}: spatial transplant test at its pinned revision",
                      "passed" if want_pass else "failed (threshold 1e-4)", summary,
                      (proc.returncode == 0) == want_pass)
            sb = probe_json("spatial_match_seed_probe.py", str(trees["blend_before_ac3ec95"]))
            check(results, "3", "before: seed-5 mean_match_distance is above 1e-4", "> 1e-4 and < 1e-3",
                  sb["seed_5"], 1e-4 < sb["seed_5"] < 1e-3)
            check(results, "3", "before: most seeds exceed 1e-4", ">= 20 of 30",
                  sb["count_above_1e-4"], sb["count_above_1e-4"] >= 20)
            check(results, "3", "before: no seed exceeds 1e-3", "0 of 30",
                  sb["count_above_1e-3"], sb["count_above_1e-3"] == 0)
    except SetupError as exc:
        print(f"setup: {exc}", file=sys.stderr)
        return 2

    all_ok = all(r["passed"] for r in results)
    lines = ["| case | check | expected | observed | ok |", "|---|---|---|---|---|"]
    for r in results:
        obs = r["observed"] if isinstance(r["observed"], str) else json.dumps(r["observed"])
        lines.append(f"| {r['case']} | {r['check']} | {r['expected']} | `{obs}` | {'yes' if r['passed'] else '**NO**'} |")
    table = "\n".join(lines) + f"\n\nAll expectations hold: {all_ok}\n"
    print(table)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "results.json").write_text(json.dumps({"pins": PINS, "results": results, "all_ok": all_ok}, indent=2) + "\n")
        (args.out / "results.md").write_text(table)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
