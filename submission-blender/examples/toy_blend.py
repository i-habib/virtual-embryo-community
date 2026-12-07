"""Run mean graft on two tiny invented numeric matrices."""
from pathlib import Path
from tempfile import TemporaryDirectory

import anndata as ad
import numpy as np

from vec_blender.cli import main


def run():
    first = ad.AnnData(np.array([[5, 10], [7, 14], [9, 18]], dtype=np.float32))
    second = ad.AnnData(np.array([[1, 2], [4, 3], [9, 8]], dtype=np.float32))

    with TemporaryDirectory(prefix="vec-blend-demo-") as directory:
        a = Path(directory, "first.h5ad")
        b = Path(directory, "second.h5ad")
        output = Path(directory, "blend.h5ad")
        first.write_h5ad(a)
        second.write_h5ad(b)
        main(["blend", str(a), str(b), "--method", "mean-graft", "-o", str(output)])
        result = ad.read_h5ad(output)

    means = np.asarray(result.X).mean(axis=0)
    np.testing.assert_allclose(means, np.asarray(first.X).mean(axis=0))
    print("Output column means:", means.tolist())


if __name__ == "__main__":
    run()
