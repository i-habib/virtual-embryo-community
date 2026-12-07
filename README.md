# Virtual Embryo community tools

Independent tools, experiments and guides for the [Virtual Embryo Challenge](https://virtualembryo.ai/challenge). Each folder is self-contained, with its own README, tests and install line. The official challenge rules and the `veckit` scorer are the source of truth.

## Try the tools

| Tool | Example | What to look for |
| --- | --- | --- |
| History Rescore | [Saved demo report](history-rescore/demo/results_board/RESCORE.md) and [offline example](history-rescore/#start-here) | Compare the local score of each example with its simulated board score. |
| Submission Blender | [Run the toy example](submission-blender/#run-a-toy-example) | Two tiny matrices show how mean graft changes the column means. |
| Ensemble Atlas | [Saved results](ensemble-lab/ATLAS_RESULTS.md) and [offline demo](ensemble-lab/#offline-demo-numpy-only-invented-numbers) | See which blend method wins under each controlled case. |
| Validation-to-test transfer | [Quick look](val-to-test/#quick-look-at-the-saved-results) and [saved report](val-to-test/report.html) | Compare candidate ranks across the paired proxy boards. |
| Agent Trace Explorer | [Build the demo reports](agent-trace-explorer/#demo) | Compare a complete run with one that has a failed task and missing output. |

Try the [offline walkthrough](portable-demo-workshop/) for shell commands that need only Python, or read the [accessible result tables](accessible-demo-results/) for text versions of the saved grids and trace summaries.

## Checking the public archive

- [Leaderboard snapshot coverage](snapshot-coverage/): see which leaderboard boards were actually captured on the same dates.

## Getting started

- [ml-guide](ml-guide/): what the data and prediction targets mean, for people who know ML but not single-cell biology. Includes a Colab data tour.
- [intuition-lab](intuition-lab/): notebooks that break one property of a prediction at a time and show which scorer terms move. The Task 2 controls found the rotation/handedness issue filed upstream as [`veckit#7`](https://github.com/aristoteleo/veckit/issues/7).
- [scorer-versions](scorer-versions/): which `veckit` you are running. `pip install veckit` gives the unmerged PR #6 code without the rotation fix; this maps every published version and open PR by code hash and measures what each changes.
- [history-rescore](history-rescore/): rescore your saved submissions against released validation answers, compare with the board, and see which local signals tracked it.
- [metric-lens](metric-lens/): turns a `veckit` metric vector into weighted score contributions and shows how many points each metric could still add.

## After the contest

- [VEC Wrapped](vec-wrapped/): a team-by-team recap of the public leaderboard archive, with dated highlights and a copyable recap.
- [Post-contest citations](post-contest-citations/): cite the exact archive capture used in a retrospective.
- [Maintainer handoff pack](post-contest-handoff/): record ownership, what was reproduced, and open questions.
- [VEC Progress](vec-progress/): turn an experiment history into a timeline and shareable recap.
- [Rank change explainer](rank-change-explainer/): account for changes in rank between two captures on the same split.
- [Printable archive poster](workshop-poster-example/): use a checked figure and its text companion in a workshop-format example.
- [Failure casebook](post-contest-failure-casebook/): rerun three checks on past scoring, export and test decisions.

## Reproducing published results

- [Result Diff](result-diff/): compare a saved JSON result with an independent rerun, with explicit numerical tolerances and a list of changed fields.
- [Release Smoke Check](release-smoke-check/): check that an unpacked public release contains its declared files and produce a receipt.
- [Portable MethodCard and RunLog records](portable-reproduction-records/): verify a copied release with paths relative to its folder.
- [ScoreLens rerun](scorelens-reproduction/): see how a lossless rewrite can change a sample when the sampler uses file hashes.
- [Mean graft on handwritten digits](mean-graft-digits/): compare a representative donor and a mismatched one on independent held-out images.

## Data

- [count-recovery](count-recovery/): recovers the exact integer UMI counts behind the log-normalised Task 1 RNA files, for count-based models such as scVI or pseudobulk DE.
- [panel-normalise](panel-normalise/): puts external raw counts on the release's normalisation (CP10k over the board panel, then log1p), with MGI alias and Ensembl rescue of gene names. [NORMALISATION.md](panel-normalise/NORMALISATION.md) documents how each released file was normalised.
- [external-data-catalog](external-data-catalog/): public external datasets with preprocessing adapters and records of real-release validation.
- [data-safety](data-safety/): checks the mechanically checkable external-data rules and renders a source disclosure.

## Combining predictions

- [submission-blender](submission-blender/): `vec-blend` combines two compatible prediction files (mixture, mean graft, quantile graft, spatial transplant).
- [ensemble-lab](ensemble-lab/): controlled experiments on when combining two predictions helps or hurts each scorer term.

## Agent track

- [agent-harness-lab](agent-harness-lab/): deterministic dry-run tasks for testing an agent harness before a locked run.
- [agent-trace-explorer](agent-trace-explorer/): turns an agent run log into a single static HTML report.

Each folder that used to be its own repository was imported with its history. MIT licensed.
