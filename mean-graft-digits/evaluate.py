"""Evaluate mean graft with an independent, possibly mismatched image donor."""

import argparse
import csv
from pathlib import Path

import anndata as ad
import numpy as np
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from vec_blender.methods import mean_graft


def splits(labels, seed):
    development, test = train_test_split(
        np.arange(len(labels)), test_size=0.30, stratify=labels, random_state=seed
    )
    training, donor = train_test_split(
        development, test_size=0.43, stratify=labels[development], random_state=seed
    )
    return training, donor, test


def carriers(images):
    rows = images.reshape(-1, 8, 8)
    padded = np.pad(rows, ((0, 0), (0, 0), (1, 0)), mode="edge")
    blur = 0.6 * rows + 0.4 * padded[:, :, :-1]
    yield "contrast_loss", 0.55 * images + 2.5
    yield "horizontal_blur", blur.reshape(-1, 64)


def errors(clean, restored, y, classifier):
    mean_error = np.linalg.norm(clean.mean(axis=0) - restored.mean(axis=0, dtype=np.float64))
    covariance_error = np.linalg.norm(np.cov(clean, rowvar=False) - np.cov(restored, rowvar=False))
    return {
        "pixel_mean_rmse": mean_error / np.sqrt(clean.shape[1]),
        "relative_covariance_error": covariance_error / np.linalg.norm(np.cov(clean, rowvar=False)),
        "paired_pixel_rmse": np.sqrt(np.mean((clean - restored) ** 2)),
        "accuracy": classifier.score(restored, y),
    }


def evaluate(seed, images, labels):
    train, donor, test = splits(labels, seed)
    classifier = LogisticRegression(max_iter=2000).fit(images[train], labels[train])
    clean = images[test]
    y = labels[test]
    for corruption, carrier in carriers(clean):
        carrier_data = ad.AnnData(carrier)
        base = {"seed": seed, "corruption": corruption, "test_count": len(test)}
        yield {**base, "donor": "none", "donor_count": 0, "method": "clean", **errors(clean, clean, y, classifier)}
        yield {**base, "donor": "none", "donor_count": 0, "method": "carrier", **errors(clean, carrier, y, classifier)}
        for donor_name, indices in (("all_digits", donor), ("zero_only", donor[labels[donor] == 0])):
            donor_pixels = images[indices]
            donor_data = ad.AnnData(donor_pixels)
            scalar = carrier + (donor_pixels.mean() - carrier.mean())
            grafted = np.asarray(mean_graft(donor_data, carrier_data).adata.X)
            clipped = np.asarray(mean_graft(donor_data, carrier_data, clip_min=0).adata.X)
            np.testing.assert_allclose(grafted.mean(axis=0, dtype=np.float64), donor_pixels.mean(axis=0), atol=2e-5)
            np.testing.assert_allclose(np.cov(grafted, rowvar=False), np.cov(carrier, rowvar=False), atol=2e-5)
            for name, output in (("scalar_offset", scalar), ("mean_graft", grafted), ("graft_clip_zero", clipped)):
                yield {
                    **base, "donor": donor_name, "donor_count": len(indices), "method": name,
                    **errors(clean, output, y, classifier),
                }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="a new path for the results CSV")
    args = parser.parse_args()
    x, y = load_digits(return_X_y=True)
    rows = [row for seed in range(5) for row in evaluate(seed, x, y)]
    with args.output.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} evaluations to {args.output}")


if __name__ == "__main__":
    main()
