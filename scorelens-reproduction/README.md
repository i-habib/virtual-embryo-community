# Reproducing the ScoreLens T1 demo on Linux

On Linux, I reran [Caden Tan's ScoreLens T1 demo](https://github.com/cadentann/vec-scorelens/blob/c1c46d5141e718909561b1eb0b2ff5be1aa70030/README.md#five-minute-synthetic-walkthroughs). Repeating the score on the same files gave identical row selections and all 15 reported values. Rewriting those files with gzip compression preserved their matrices and labels, but ScoreLens selected different rows and nine reported values changed.

| Reported field | Original files | Gzip rewrite |
| --- | ---: | ---: |
| `de_direction` | 0.7101 | 0.2400 |
| `de_score` | 0.7241 | 0.7241 |
| `mmd_u` | 0.05925 | 0.02907 |

Only 73 prediction rows, 78 target rows, and 70 reference rows appeared in both samples. Each run used 256 of 960 rows per input. See [comparison.json](comparison.json) for all metrics and hashes.

The sampler combines the CLI seed with the file's SHA-256 hash. Gzip changes the bytes and therefore the hash, even though the ordered data are equal. If you want a teammate to reproduce a report, share the exact input files where permitted, their hashes, the row-selection record and the command. Keep the rows fixed if you want to measure the effect of a model change on the same sample. [Sampler implementation](https://github.com/cadentann/vec-scorelens/blob/c1c46d5141e718909561b1eb0b2ff5be1aa70030/src/vec_scorelens/io.py#L210-L212)

The upstream [display example](https://github.com/cadentann/vec-scorelens/blob/c1c46d5141e718909561b1eb0b2ff5be1aa70030/examples/generated/T1/summary.md) reports 0.6961 for `de_direction`. Its input file hashes and row selections are omitted from the display copy. The compression check demonstrates one source of variation. The cause of the difference from the display copy remains unverified.

## Reproduce the comparison

Run with Python 3.12 in a fresh environment from the community repository root. The run uses ScoreLens's fictional data generator. It creates the original and compressed inputs and generates three local reports.

```bash
python3.12 -m venv .scorelens-venv
.scorelens-venv/bin/python -m pip install 'git+https://github.com/cadentann/vec-scorelens.git@c1c46d5141e718909561b1eb0b2ff5be1aa70030'
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .scorelens-venv/bin/python \
  scorelens-reproduction/reproduce.py scorelens-check
```

Read `scorelens-check/comparison.json`. The script checks matrix values, row and column annotations and the metadata before scoring. This run used aarch64 Linux and Python 3.12.3. Dependency versions are in the saved result. Exact selections can vary across installations if the generated HDF5 bytes differ. The experiment covers one synthetic T1 fixture and its bounded sample.
