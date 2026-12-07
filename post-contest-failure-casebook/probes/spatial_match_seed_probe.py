"""Run the spatial_transplant check from submission-blender's tests over seeds 5 to 34.

Argument 1 is a blender tree. The data construction matches
tests/test_methods.py::test_spatial_transplant_recovers_permuted_geometry_under_gene_shift,
with the seed used for the random draws instead of the fixed 5. Prints JSON.
"""
import json
import sys
from pathlib import Path

import anndata as ad
import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
from vec_blender.methods import spatial_transplant  # noqa: E402


def make_ad(X, coords=None):
    X = np.asarray(X, dtype=np.float32)
    a = ad.AnnData(X=X)
    a.var_names = [f"g{i}" for i in range(X.shape[1])]
    if coords is not None:
        a.obsm["spatial_3D"] = np.asarray(coords, dtype=np.float32)
    return a


def mean_match_distance(seed):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(12, 7)).astype(np.float32)
    coords = rng.normal(size=(12, 3)).astype(np.float32)
    perm = rng.permutation(len(X))
    shift = np.linspace(-3, 4, X.shape[1], dtype=np.float32)
    result = spatial_transplant(make_ad(X), make_ad(X[perm] + shift, coords=coords[perm]),
                                seed=0, n_components=6, assignment="hungarian")
    return float(result.report["mean_match_distance"])


values = {str(s): mean_match_distance(s) for s in range(5, 35)}
vals = np.array(list(values.values()))
print(json.dumps({
    "tree": tree.name,
    "seed_5": values["5"],
    "seeds": len(vals),
    "count_above_1e-4": int((vals > 1e-4).sum()),
    "count_above_1e-3": int((vals > 1e-3).sum()),
    "median": float(np.median(vals)),
    "max": float(vals.max()),
}, indent=2))
