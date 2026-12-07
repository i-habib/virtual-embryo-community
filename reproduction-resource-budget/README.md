# Resource budget: rebuilding and checking the public archive views

This measures one offline workshop: rebuild and verify the public archive views from the saved leaderboard captures, then report what each step cost in time, memory and output. It does not repeat the single-page Wrapped report in [../reproduction-case-study/REPORT.md](../reproduction-case-study/REPORT.md). That report times one build. This one times seven stages and the whole chain, five times over.

Measured at commit `cf9b64944fcf769d88797c480dbc77cf65bbfcf8`. The measured commands ran offline.

## What the workshop runs

Each repetition starts from a fresh `git archive` copy of the tree, then runs these in order:

| Stage | Command (run inside the stage folder) | Reads |
|---|---|---|
| `wrapped_build` | `build_wrapped.py --out DIR` | all 52 saved captures |
| `wrapped_tests` | `python3 -m unittest discover -s tests` | none |
| `anatomy_build` | `build.py` (leaderboard-anatomy) | saved captures and `metric-lens` |
| `coverage_audit` | `board_coverage_audit.py --out-dir DIR` | all 52 captures |
| `coverage_tests` | `unittest test_board_coverage_audit` | none |
| `release_audit` | `audit_overall_captures.py --out-dir DIR --no-fetch-boards` | all 52 captures |
| `release_tests` | `unittest test_audit_overall_captures` | none |

The release audit runs with `--no-fetch-boards` so that it makes no network calls. `leaderboard-anatomy/test_build.py` was not run: it imports pytest, which is not installed here. The row is in `results/raw.csv` as `skipped`.

Each rebuilt output is compared with the copy committed in the tree. The committed `index.html` from the anatomy page contains a wall-clock build time. The comparison masks that line and nothing else.

## Results (5 repetitions, `results/summary.json`)

| Stage | Median wall (s) | Range (s) | CV | Peak RSS (MB) | Output | Matches committed |
|---|---|---|---|---|---|---|
| wrapped_build | 0.37 | 0.37–0.38 | 1.5% | 50.8 | 2 files, 1,325,496 B | yes, byte for byte |
| wrapped_tests | 2.05 | 2.04–2.10 | 1.2% | 65.2–65.4 | none | tests end `OK` |
| anatomy_build | 0.28 | 0.27–0.28 | 1.6% | 35.6 | 1 file, 502,616 B | yes, except the build-clock line |
| coverage_audit | 3.29 | 3.23–3.29 | 0.8% | 40.8 | 6 files, 32,455 B | yes, all 6 |
| coverage_tests | 0.08 | 0.07–0.08 | 6.8% | 19.7 | none | tests end `OK` |
| release_audit | 0.16 | 0.16 | 0.0% | 32.8 | 2 files, 17,886 B | yes, both |
| release_tests | 0.07 | 0.07–0.08 | 6.4% | 15.3 | none | tests end `OK` |
| **Whole chain** | **6.30** | **6.23–6.36** | **sd 0.05 s** | **65.4 (max stage)** | | |

Where the time goes: the coverage audit takes about 52% of the chain, the Wrapped test suite about 33%, and the Wrapped build itself about 6%. The Wrapped build alone is a small part of this workshop. Most of the time goes to checking.

Output digests (sha256 over sorted names and file hashes) were identical across all five repetitions for every stage that writes files.

## Variability

Five repetitions on one VM are not enough to estimate a true spread. What the data show: the chain varied by 0.13 s from fastest to slowest run (2%). The largest per-stage coefficient of variation is 6.8%, on a stage that runs in 0.08 s. Peak RSS moved by 0.2 MB at most within any stage. The machine had load average 1.06 at the start of the run and no other job was started by me during it.

## System context

From `results/system.json`: Linux 7.0.0 on aarch64 (Oracle VM, KVM, 4 logical CPUs, Neoverse-N1), 23,973 MB RAM, Python 3.12.3 at `/usr/bin/python3`, git 2.43.0, GNU time (the version string did not parse). The run used the disk and CPU of that VM alone.

## Reproduce

```
python3 measure_workshop.py --reps 5 --out-dir workshop-rerun
```

The script writes results to a new folder and uses the measured commit by default. It removes its temporary work data after the run. Use `--keep-work` to retain about 45 MB per repetition. It needs Git, GNU time at `/usr/bin/time` and Node for the JavaScript parity test.

## Limits

- One machine, one architecture, one Python version. Timing numbers do not transfer to another box.
- Five repetitions, all on the same VM in one session. The spread above is a lower bound on the real variation.
- Peak RSS is per process from GNU time. The chain's memory is the largest single process, not a sum.
- The timings cover the processes only. They do not include the `git archive` extract or the copy per repetition.
- Tests were run with the standard library only. `wrapped_tests` runs the whole suite, including the JS parity test when node is present. I did not time that test on its own.

## Observations found while building this

- `board_coverage_audit.py` and `audit_overall_captures.py` do not create their `--out-dir`. The first runs failed with `FileNotFoundError`. The runner now creates the folders first.
- `leaderboard-anatomy/build.py` puts the build time into the page, so the output is not byte-stable across days.
- The committed anatomy page's header reads "snapshots 2026-10-15 to 2026-10-27", while the archive now runs to 2026-12-06. I did not check why the page stops at 10-27.
- `build.py` reads `../metric-lens/`. Extracting only the anatomy folder fails; the page needs its sibling.
