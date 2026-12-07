# When can mean graft transfer across datasets?

Mean graft copies the average feature profile from a donor and keeps the carrier’s deviations around its mean. On handwritten digits, a representative donor improved classification after a contrast change or blur. A donor made entirely of zeros made the same correction much worse. This is a worked example of how to test whether the donor assumption transfers to a new dataset.

## Experiment

I used the 1,797 handwritten digits bundled with scikit-learn. Each image has 64 pixel intensities. I split the images into three disjoint sets to train a logistic regression classifier, form the donor, and evaluate the restoration. For each of five fixed splits, I evaluated 540 held-out images. I applied a contrast change or a one-pixel horizontal blur to the held-out images. The correction used only the corrupted images and unlabeled donor pixels. For the second donor condition, I selected only zeros from the donor set to simulate a change in class mix. [Dataset documentation](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html)

The script calls the existing [Submission Blender implementation](../submission-blender/vec_blender/methods.py). It compares mean graft, mean graft with a zero floor, and a scalar offset that matches the donor’s mean brightness across all pixels. A frozen classifier measures whether each corrected image is still recognizable.

## Results

Mean test accuracy across the five splits, in percent.

| Correction | Contrast change | Horizontal blur |
| --- | ---: | ---: |
| Clean test images | 95.70 | 95.70 |
| Corrupted images | 92.93 | 88.00 |
| Global brightness offset, all-digit donor | 93.48 | 87.93 |
| Mean graft, all-digit donor | 94.44 | 90.04 |
| Mean graft with zero floor, all-digit donor | 94.44 | 90.48 |
| Mean graft, zeros-only donor | 12.19 | 34.59 |

The all-digit donor also reduced pixel mean error. After contrast loss, mean graft reduced it from 1.91 to 0.21 intensity units. Covariance error stayed at 0.698 relative to the clean covariance norm. The unmodified operation adds a constant to each feature, so it cannot correct differences in how features vary together. The script checks both properties directly.

These are two chosen corruptions on one dataset. The five splits can share images, so their mean describes these runs and carries no confidence interval. The zeros-only donor also has fewer images. The large shift illustrates a failure case. It does not measure a general threshold for donor mismatch.

## Reproduce

From the repository root, with Python and the Submission Blender dependencies installed:

```bash
python -m pip install ./submission-blender
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python mean-graft-digits/evaluate.py digits-rerun.csv
```

The dataset comes with scikit-learn and the experiment needs no download after installation. [results.csv](results.csv) contains all 80 evaluations, including pixel errors, covariance errors, and the number of images used. This run used Python 3.13.18, NumPy 2.5.3, AnnData 0.13.4, SciPy 1.18.1 and scikit-learn 1.9.1 on aarch64 Linux.
