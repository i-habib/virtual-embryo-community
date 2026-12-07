"""Check what changes when ScoreLens's fictional T1 inputs are re-encoded."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys

import anndata as ad
import numpy as np
import pandas as pd
from vec_scorelens.cli import run_task
from vec_scorelens.synthetic import write_case


ROLES = ("prediction", "target", "reference")


def repack(original, destination):
    destination.mkdir()
    for role in ROLES:
        filename = f"{role}.h5ad"
        data = ad.read_h5ad(original / filename)
        if any((data.layers, data.obsm, data.obsp, data.varm, data.varp)) or data.raw is not None:
            raise RuntimeError("Unexpected additional data in the bundled T1 fixture.")
        data.write_h5ad(destination / filename, compression="gzip")
        restored = ad.read_h5ad(destination / filename)
        np.testing.assert_array_equal(data.X, restored.X)
        pd.testing.assert_frame_equal(data.obs, restored.obs)
        pd.testing.assert_frame_equal(data.var, restored.var)
        if data.uns != restored.uns:
            raise RuntimeError(f"Unstructured annotations changed for {role}.")


def score(inputs, destination):
    report = run_task(
        task="T1",
        prediction=inputs / "prediction.h5ad",
        target=inputs / "target.h5ad",
        reference=inputs / "reference.h5ad",
        out=destination,
        seed=0,
        max_cells=256,
    )
    metrics = json.loads((report / "diagnostics.json").read_text())["official_metrics"]
    bundle = json.loads((report / "provenance.json").read_text())["bundle"]
    return metrics, bundle


def compare(original, rewritten):
    original_metrics, original_bundle = original
    rewritten_metrics, rewritten_bundle = rewritten
    inputs = {}
    for role in ROLES:
        before = original_bundle["inputs"][role]
        after = rewritten_bundle["inputs"][role]
        original_positions = {row["position"] for row in original_bundle["selection"]["rows"][role]}
        rewritten_positions = {row["position"] for row in rewritten_bundle["selection"]["rows"][role]}
        inputs[role] = {
            "shape": before["original_shape"],
            "original_sha256": before["fingerprint"]["sha256"],
            "rewritten_sha256": after["fingerprint"]["sha256"],
            "original_rows_selected": len(original_positions),
            "rewritten_rows_selected": len(rewritten_positions),
            "shared_rows_selected": len(original_positions & rewritten_positions),
        }
    return {
        "inputs": inputs,
        "original_metrics": original_metrics,
        "rewritten_metrics": rewritten_metrics,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="a new output directory")
    args = parser.parse_args()
    try:
        args.output.mkdir()
    except FileExistsError:
        parser.error("Choose a new output directory.")

    inputs = write_case(args.output / "original", case="direction", seed=0)
    rewritten = args.output / "compressed"
    repack(inputs, rewritten)
    original = score(inputs, args.output / "report-original")
    repeat = score(inputs, args.output / "report-repeat")
    recompressed = score(rewritten, args.output / "report-compressed")
    summary = compare(original, recompressed)
    summary["same_file_metrics_equal"] = original[0] == repeat[0]
    summary["same_file_rows_equal"] = original[1]["selection"] == repeat[1]["selection"]
    summary["seed"] = 0
    summary["environment"] = {
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "packages": {
            package: version(package)
            for package in ("vec-scorelens", "veckit", "numpy", "scipy", "h5py", "anndata", "pandas", "scikit-learn")
        },
    }
    output = args.output / "comparison.json"
    output.write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(output)
    if not (summary["same_file_metrics_equal"] and summary["same_file_rows_equal"]):
        print("Identical-file control differed on this run.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
