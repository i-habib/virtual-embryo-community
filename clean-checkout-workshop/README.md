# Clean-checkout workshop: VEC evidence check

A hands-on session for checking one public community tool from a clean clone, with the commands pinned, one setup problem recorded, and a short exercise with known outcomes.

The tool is [VEC Evidence Check](https://github.com/bestdeeplearning-star/vec-evidence-check) by bestdeeplearning-star (MIT). It checks that the files you upload to a Virtual Embryo Challenge entry are still the files you sealed, and that an evidence package has the parts the Rules ask for at a given stage. It does not score predictions and does not talk to the Challenge.

We pin the tool to one commit so the results below can be reproduced:

- Repository: `https://github.com/bestdeeplearning-star/vec-evidence-check`
- Commit: `76b18d3fce1203b90c8a193a77f1152106bfbfd3` (committed 2026-09-14)
- Licence: MIT (kept in the upstream clone; nothing from it is copied into this folder)

This folder holds only original text and one script. The fixtures are the upstream `examples/synthetic-walkthrough/` files, linked here at the pinned commit. They are invented data, not Challenge data.

## Before you start

- Python 3.10 or newer for the stdlib checker. We ran the checker and the unit tests on 3.12.3, and the unit tests on 3.13 (uv-managed).
- `git`.
- The demo step also needs a virtual environment (see the friction note below). Skip it if you only want the stdlib checks.

No account, API key, GPU or network access to the Challenge is needed.

## Commands

Run from an empty working folder. Each line is exact.

```bash
git clone https://github.com/bestdeeplearning-star/vec-evidence-check.git vec-evidence-check
git -C vec-evidence-check checkout 76b18d3fce1203b90c8a193a77f1152106bfbfd3
git -C vec-evidence-check rev-parse HEAD    # must print 76b18d3fce1203b90c8a193a77f1152106bfbfd3

cd vec-evidence-check
python3 vec_evidence.py audit examples/synthetic-walkthrough/complete/manifest.json --phase final --already-used-bytes 0
python3 -B -m unittest test_vec_evidence.py
```

Then run the checking script, which repeats the steps above and the tamper exercise and prints one line per check. Point `--upstream` at the clone and run the script from any folder:

```bash
python3 /path/to/clean-checkout-workshop/check_workshop.py --upstream /path/to/vec-evidence-check
```

Add `--demo-python /path/to/vec-evidence-check/.venv/bin/python` (the interpreter from the venv step below) to also run the synthetic demo and compare its outcomes with the committed summary.

### Optional: synthetic demo

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements-demo.txt
.venv/bin/python -B demo_synthetic.py --out ../demo-out-$(date +%Y%m%d%H%M%S)
```

The output folder must not exist yet. The demo refuses to overwrite it.

## Timed exercise (about 10 minutes)

The budget is a target. We did not time a participant.

1. **Clone and pin (2 min).** `rev-parse HEAD` prints the pinned hash.
2. **Pass case (1 min).** Run the first `audit` command. Expected: exit code `0`, and the JSON has `"result": "pass"` with four files listed.
3. **Tests (1 min).** Expected last lines: `Ran 29 tests` and `OK`.
4. **Tamper (3 min).** Copy `examples/synthetic-walkthrough/complete/` to a new folder. Flip one byte in the middle of `prediction.h5ad`, keeping its size. Run `audit` on the copy's `manifest.json` with `--phase final --already-used-bytes 0`. Expected: exit code `1`, and an error reading `prediction.h5ad: SHA-256 changed since sealing`.
5. **Reseal the tampered copy (3 min).** Run `seal capture.json --out manifest-resealed.json` in the copy, then `audit` on `manifest-resealed.json`. Expected: `"result": "pass"`, exit `0`.

Step 5 is the point of the exercise. The digests show that a file changed after sealing. They do not show who made the change. Anyone who can rewrite a file and its manifest gets a new, matching pair. The upstream README says the same thing in its limits section.

## Setup friction we hit

**`python3 -m venv .venv` fails on this machine.** The upstream README tells you to create `.venv` with `python3 -m venv`, then install `requirements-demo.txt`. On this Ubuntu machine (Python 3.12.3) the command stops with:

```text
The virtual environment was not created successfully because ensurepip is not
available. On Debian/Ubuntu systems, you need to install the python3-venv
package using the following command.
    apt install python3.12-venv
```

The package `python3.12-venv` is not installed here. We did not install system packages during the check, because doing so would hide the problem for the next reader.

Workaround that worked: use `uv` to create the environment, as in the optional demo commands above. `uv` 0.13.9 created a Python 3.12 environment and installed `anndata` 0.13.5, `numpy` 2.5.5 and `h5py` 3.16.0 from `requirements-demo.txt`.

Two other options, not tested here: install `python3.12-venv` with `apt` (needs sudo), or use `python3 -m venv --without-pip` and install pip yourself.

The stdlib checker needs no venv, so the friction only blocks the demo.

## What was reproduced

| Check | Result on this machine | Exit or count |
| --- | --- | --- |
| Clone at the pinned commit | `HEAD` matches `76b18d3f…` | — |
| Pass case with stdlib only (Python 3.12.3) | `"result": "pass"` | exit 0 |
| Unit tests on Python 3.12.3 | `Ran 29 tests`, `OK` | 29 tests |
| Unit tests on Python 3.13 (uv-managed interpreter) | `Ran 29 tests`, `OK` | 29 tests |
| One-byte tamper, size unchanged | `SHA-256 changed since sealing` | exit 1 |
| Reseal the tampered copy | `"result": "pass"` | exit 0 |
| Missing `--already-used-bytes` | `"result": "incomplete"` | exit 2 |
| Synthetic demo in a uv venv (anndata 0.13.5, numpy 2.5.5, h5py 3.16.0) | Case outcomes match the committed `summary.json` | 7 cases |

## What was not reproduced

- **Python 3.10 and 3.14.** The upstream README says the checker runs on 3.10 and that both parts were run on 3.14.7. No 3.10 or 3.14 interpreter was available here, so those claims are untested by us.
- **Windows paths and commands.** Not tested.
- **The Spanish tutorial** (`TUTORIAL.es.md`). We read its file list but did not check its steps.
- **Challenge rules.** The tool records the rules as of 2026-09-14 and tells users to recheck the live rules. We did not open the Challenge website or the rules page for this workshop.

## How it differs from the other tools here

- [Release Smoke Check](../release-smoke-check/) hashes the files of an unpacked public release against its declared list. VEC Evidence Check works on one run's evidence package and enforces phase and storage rules. Both hash files, so the overlap is real.
- The scorer that defines what a prediction is worth is `veckit`. This tool does not replace it, and it does not read `.h5ad` contents.

## Limits of this workshop

- Only the pinned commit was checked. Later commits may change behaviour.
- The fixtures are invented. Nothing here is a submission, and the commands must not be used to prepare a real entry without the official portal checks.
- The timed exercise has not been run by a participant.

## Files

- `README.md`: this page.
- `check_workshop.py`: standard-library script. Checks the pinned commit, the pass case, the unit tests, the tamper and reseal exercise and, optionally, the demo outcomes. Exit `0` only if every check passes.
- `.gitignore`: keeps the clone and virtual environments out of this folder.
