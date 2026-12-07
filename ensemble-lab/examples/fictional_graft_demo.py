#!/usr/bin/env python3
"""Offline demo of the two composition rules studied in this lab, on invented numbers.

Everything is fictional: 40 "items" with 5 "features", drawn from a seeded random generator. There is no
release data, no veckit, no AnnData and no network. Only numpy is needed.

The two rules, in plain words:

- mean graft: keep parent A's column means, and keep parent B's deviations from its own column means.
  The result has A's average profile and B's spread.
- quantile graft: for each feature, give the sorted values of parent A to the items in the order that
  parent B ranks them. The result has A's values for every feature and B's ranking of items within each feature.

This file re-implements the two rules in about twenty lines so that it runs with numpy alone. The
production versions live in submission-blender (vec_blender.methods), and they take AnnData objects.

Run from any folder:  python3 examples/fictional_graft_demo.py
"""
from __future__ import annotations

import numpy as np

SEED = 3
N_ITEMS, N_FEATURES = 40, 5


def fictional_parents(seed: int = SEED):
    rng = np.random.default_rng(seed)
    a = rng.normal(loc=[2.0, 5.0, 1.0, 3.0, 4.0], scale=[0.5, 1.5, 0.2, 0.8, 1.0], size=(N_ITEMS, N_FEATURES))
    b = rng.normal(loc=[0.0, 0.0, 0.0, 0.0, 0.0], scale=[2.0, 1.0, 0.5, 3.0, 1.5], size=(N_ITEMS, N_FEATURES))
    return a, b


def mean_graft(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return a.mean(axis=0) + (b - b.mean(axis=0))


def quantile_graft(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    out = np.empty_like(b)
    for j in range(b.shape[1]):
        sorted_a = np.sort(a[:, j])
        ranks_b = np.argsort(np.argsort(b[:, j]))  # rank of each item in parent B, 0 = smallest
        out[:, j] = sorted_a[ranks_b]
    return out


def rank_agreement(x: np.ndarray, y: np.ndarray) -> float:
    """Mean over features of the Spearman correlation between two columns (no ties in these data)."""
    rhos = []
    for j in range(x.shape[1]):
        rx = np.argsort(np.argsort(x[:, j]))
        ry = np.argsort(np.argsort(y[:, j]))
        rhos.append(np.corrcoef(rx, ry)[0, 1])
    return float(np.mean(rhos))


def main() -> int:
    a, b = fictional_parents()
    mg = mean_graft(a, b)
    qg = quantile_graft(a, b)

    print("# Fictional graft demo (invented numbers, not a Virtual Embryo result)\n")
    print("| rule | max abs error in column means vs A | mean within-feature rank agreement with B | sorted values equal A's? |")
    print("|---|---:|---:|:---:|")
    for name, out in [("mean graft", mg), ("quantile graft", qg)]:
        mean_err = np.max(np.abs(out.mean(axis=0) - a.mean(axis=0)))
        same_sorted = all(np.allclose(np.sort(out[:, j]), np.sort(a[:, j])) for j in range(N_FEATURES))
        print(f"| {name} | {mean_err:.2e} | {rank_agreement(out, b):.3f} | {'yes' if same_sorted else 'no'} |")

    # Self-checks: the rules must do what the description says.
    assert np.allclose(mg.mean(axis=0), a.mean(axis=0))
    assert np.allclose(mg - mg.mean(axis=0), b - b.mean(axis=0))
    for j in range(N_FEATURES):
        assert np.allclose(np.sort(qg[:, j]), np.sort(a[:, j]))
        assert np.array_equal(np.argsort(qg[:, j]), np.argsort(b[:, j]))  # continuous data, no ties
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
