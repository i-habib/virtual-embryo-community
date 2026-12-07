"""Score a synthetic 3D point cloud with one veckit tree (argument 1).

Only generated numbers are used: 150 points from an anisotropic Gaussian, seed 7.
Prints JSON. A perfect copy should score occupancy_dice 1.0 and sliced_wasserstein 0.
"""
import json
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
from common.shape_metrics import _canonicalise, occupancy_dice, sliced_wasserstein  # noqa: E402

rng = np.random.default_rng(7)
cloud = rng.normal(size=(150, 3)) * np.array([3.0, 2.0, 1.0])

dice_identical, _ = occupancy_dice(cloud, cloud)
sw_identical, _ = sliced_wasserstein(cloud, cloud)

# Same points, rows shuffled. The shape of the cloud is unchanged, so the score should not move.
perm_rng = np.random.default_rng(0)
perm_dice = []
for _ in range(50):
    order = perm_rng.permutation(len(cloud))
    d, _ = occupancy_dice(cloud[order], cloud)
    perm_dice.append(d)

# Handedness of the canonical frame, as in veckit's tests/test_shape_rotation_invariance.py:
# a basis that maps the centred cloud onto its canonical coordinates should have det > 0.
frame_rng = np.random.default_rng(0)
left_handed = 0
for _ in range(200):
    order = frame_rng.permutation(len(cloud))
    C = cloud[order]
    X = C - C.mean(0)
    Z, rms = _canonicalise(C)
    basis = np.linalg.lstsq(X, Z * rms, rcond=None)[0]
    left_handed += int(np.linalg.det(basis) < 0)

# Proper rotations about z, every 15 degrees, rows in the original order.
rot_dice = []
for deg in range(0, 360, 15):
    t = np.deg2rad(deg)
    R = np.array([[np.cos(t), -np.sin(t), 0.0], [np.sin(t), np.cos(t), 0.0], [0.0, 0.0, 1.0]])
    d, _ = occupancy_dice(cloud @ R.T, cloud)
    rot_dice.append(d)

print(json.dumps({
    "tree": tree.name,
    "identical_occupancy_dice": dice_identical,
    "identical_sliced_wasserstein": sw_identical,
    "row_shuffle_trials": len(perm_dice),
    "row_shuffle_trials_below_1": int(sum(d < 1 - 1e-9 for d in perm_dice)),
    "row_shuffle_min_occupancy_dice": min(perm_dice),
    "canonical_frames_left_handed_of_200": left_handed,
    "rotation_trials": len(rot_dice),
    "rotation_trials_below_1": int(sum(d < 1 - 1e-9 for d in rot_dice)),
    "rotation_min_occupancy_dice": min(rot_dice),
}, indent=2))
