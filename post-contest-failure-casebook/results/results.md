| case | check | expected | observed | ok |
|---|---|---|---|---|
| 1 | before: identical cloud occupancy_dice below 1 | < 1 | `0.5681818181818182` | yes |
| 1 | before: identical cloud sliced_wasserstein above 0 | > 1e-8 | `0.036463858439800656` | yes |
| 1 | before: some canonical frames are left-handed | >= 1 of 200 | `105` | yes |
| 1 | after: no canonical frame is left-handed | 0 of 200 | `0` | yes |
| 1 | before: row-shuffled copies sometimes score below 1 | >= 1 of 50 | `20` | yes |
| 1 | after: identical cloud occupancy_dice is 1 | == 1 | `1.0` | yes |
| 1 | after: identical cloud sliced_wasserstein is 0 | <= 1e-8 | `1.4635241859642523e-16` | yes |
| 1 | after: no row-shuffled copy scores below 1 | 0 of 50 | `0` | yes |
| 1 | after: no proper z-rotation scores below 1 | 0 of 24 | `0` | yes |
| 1 | before: which_veckit names the tree | contains git-46d41e6 | `result: ambiguous; these variants have byte-identical scoring modules and cannot be told apart: pypi-0.1.0, pypi-0.1.1, git-46d41e6` | yes |
| 1 | after: which_veckit names the tree | contains git-main-cc3859a | `result: git-main-cc3859a` | yes |
| 2 | before: mean-graft exits 0 and writes the file | exit 0, file written | `exit 0, written True` | yes |
| 2 | before: written file has negative entries | > 0 | `2` | yes |
| 2 | pinned veckit refuses the before output | accepted false | `prediction.X contains negative values; metrics expect log-normalized nonnegative` | yes |
| 2 | after: mean-graft refuses without --clip-min | exit != 0, no file, message | `exit 1, written False` | yes |
| 2 | after: --clip-min 0 writes a nonnegative file | exit 0, 0 negatives | `exit 0, negatives 0` | yes |
| 2 | pinned veckit accepts the clipped output | accepted true | `true` | yes |
| 3 | before: spatial transplant test at its pinned revision | failed (threshold 1e-4) | `1 failed in 1.45s` | yes |
| 3 | after: spatial transplant test at its pinned revision | passed | `1 passed in 1.46s` | yes |
| 3 | before: seed-5 mean_match_distance is above 1e-4 | > 1e-4 and < 1e-3 | `0.00011508899478940293` | yes |
| 3 | before: most seeds exceed 1e-4 | >= 20 of 30 | `25` | yes |
| 3 | before: no seed exceeds 1e-3 | 0 of 30 | `0` | yes |

All expectations hold: True
