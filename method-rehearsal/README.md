# Method rehearsal: a 12-minute talk on one public tool

A practice session for turning a public, non-biological community tool into a short workshop talk. The example tool is [result-diff](../result-diff/). The talk is about one idea: a green "match" is only as strong as the tolerance behind it.

The exercise pairs a short talk with questions the audience can check at a terminal.

## Files

| File | What it is |
|---|---|
| [talk.md](talk.md) | The 12-minute script: slide-by-slide timings, the words to say, and the demo cue |
| [questions.md](questions.md) | Four questions (baseline choice, metric interpretation, a tempting wrong explanation, scope), each with a checked answer and the command that shows it |
| [demo/run_demo.py](demo/run_demo.py) | The repeatable demo: the wrong claim ("exit 0 means six decimal places") fails on a toy pair |
| [demo/toy/](demo/toy/) | Two synthetic JSON files with values 45 times apart |
| [check_answers.py](check_answers.py) | Reruns every piece of evidence in a fresh process and asserts the exit codes and output lines the answers rely on |

## Run it

From this folder (the scripts also work from any directory):

```bash
python3 check_answers.py     # 9 checks, expect "9/9 checks passed", exit 0
python3 demo/run_demo.py     # the live demo, expect exit 0
```

Standard library only. Python 3.8 or newer. No network access, no files written.

## What the checker pins

- The `result_diff.py` it reads is pinned by SHA-256, `c272fe5ce377bd486246a84265a881c31088e80a54c80045cbd091070142f69d`. That is the committed version from `70881c0`, the last commit that touched `result-diff/`. If the tool changes, the pin check fails and the answers need to be rechecked by hand before the talk.
- The unit tests of `result-diff` must still pass (73 tests).

## Scope and limits

- **Synthetic inputs only.** Every toy file here is invented. The CSV rows in `result-diff/fixtures/csv/` use made-up item names.
- **The formula check is textual.** `check_answers.py` confirms that the formula appears in the source. It does not test the formula on new inputs. The unit tests of `result-diff` do that.
- **Timings are estimates.** The spoken lines in `talk.md` come to about 600 words, roughly 4.6 minutes at 130 words per minute. The rest of the 12 minutes is slide transitions, the demo and terminal commands (about 1.5 minutes), pauses and questions. The timings have not been run aloud. Rehearse it once with a timer and move the slide boundaries in `talk.md` if a section runs long.
