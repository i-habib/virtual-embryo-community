# Reproduction report: VEC Wrapped at commit 4f8f15d

Date of run: 2026-12-07 (UTC, about 04:45).
Scope: independent rebuild of `vec-wrapped/` from the public commit `4f8f15d4c842c2548cb591f43014a4f7d971c5d1` ("Publish VEC Wrapped post-contest recap"). The input was the public leaderboard archive.

## Result

**Reproduced.** The documented build regenerates both pinned files byte for byte, and the documented tests pass (26 of 26, including the JS/Python recap parity test).

| File | Pinned (git blob at 4f8f15d) | Regenerated | Match |
|---|---|---|---|
| `vec-wrapped/dist/index.html` | 1,314,077 bytes, sha256 `5ab2288691a6a19d626122c15901f5067ea4964b98bd557c0849470c4ae7ad99` | 1,314,077 bytes, same sha256 | byte-identical |
| `vec-wrapped/dist/build-manifest.json` | 7,832 bytes, sha256 `ddde9bb1dd291fc98df8d45c7226bf276dee161deb5e1592731fce9be2bb294a` | 7,832 bytes, same sha256 | byte-identical |

## What was run

1. Fresh clone of the public remote `https://github.com/i-habib/virtual-embryo-community.git` into a scratch directory, then `git checkout --detach 4f8f15d`. Confirmed `4f8f15d` is an ancestor of the remote `main` (`7eb0283`). Clean tree before the build.
2. Documented build, run from `vec-wrapped/` with `python3 -I build_wrapped.py`. Exit 0. Output: 52 captures, 969 searchable teams, missing day 2026-12-01.
3. Documented tests: `python3 -I -m unittest discover -s tests -v`. Ran 26, OK, 2.0 s.
4. Second build to a separate directory (`--snapshots ../leaderboard-anatomy/snapshots --out DIR`). Identical to run 1.
5. Plain `python3 build_wrapped.py --out DIR` (no `-I`, as documented). Identical to run 1.
6. Checked all 52 input hashes in `build-manifest.json` against the snapshot files in the clone. All match.

`-I` was used for the isolated runs because the scratch-directory rules call for it. The plain-`python3` run shows it does not change the output.

## Environment

- Host: Linux 7.0.0-1013-oracle, aarch64.
- Python 3.12.3. Git 2.43.0. Node v22.23.5 (needed for the JS parity test; the test ran and passed, it was not skipped).
- No packages installed; the build and tests use only the standard library.

## Timing

Wall clock, measured with GNU `time -v`: build 0.37 s (max RSS about 52 MB). Tests 2.0 s. Second build 0.38 s. Times are from this one machine and are not a benchmark.

## Limits

- **One platform.** Byte identity was checked on aarch64 Linux with Python 3.12.3 only. I did not test macOS, Windows, x86-64, or other Python versions, so cross-platform identity is not shown.
- **Reproduces the pipeline, not the data.** The inputs are the 52 snapshot files checked in at the same commit. This shows the build is deterministic and matches its pinned outputs. It does not check that the snapshots match the live leaderboard or the organisers' results.
- **Manifest digest not recomputed.** I checked each input file's sha256 against the manifest. I did not re-derive the manifest's `input_digest` formula.
- **Browser behaviour not tested.** The page's search, sparkline, recap copy and layout were not opened or exercised. Only the bytes and the Python/JS recap parity test were checked.

## Reproduce

```
git clone https://github.com/i-habib/virtual-embryo-community.git
cd virtual-embryo-community && git checkout 4f8f15d4c842c2548cb591f43014a4f7d971c5d1
cd vec-wrapped
python3 build_wrapped.py                       # documented build
python3 -m unittest discover -s tests -v       # documented tests
git status --short dist                        # empty: dist matches the pinned files
```
