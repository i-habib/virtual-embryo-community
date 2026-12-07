# Independent evaluation plan

Fill this in before reading the external outcomes.

| Decision | What to record |
| --- | --- |
| Claim | Which property should transfer, to what population, and why |
| External dataset | Version, license, permitted use, target definition, overlap with earlier work, and known population differences |
| Independent unit | The unit that entered independently, such as a site or a device. Keep units intact across splits. Repeated measurements on one unit get one prespecified aggregate. |
| Frozen method | Commit, model artifact, preprocessing, hyperparameters and selection record |
| Baseline | A simple baseline and any stronger comparator needed to interpret the result. Apply the same input and evaluation rules. |
| Test | One primary metric, direction, aggregation, smallest meaningful gain and failure criteria |
| Missing pairs | How failed or missing runs are reported and handled. Report counts and reasons. |
| Analysis | Compare the two scores on the same independent units. Specify any uncertainty analysis and report the number of independent units. |
| Reporting | Show the transfer result, baseline, one informative failure and limits of the external sample. |

If the method or metric changes after you see these outcomes, label those
results exploratory. A further untouched sample is needed to confirm a revised
claim. A result from one external dataset supports a claim about that dataset
and evaluation setting. Broader claims need broader evidence.

## Workshop outline

- **Question.** What uncertainty remains after the contest, and why does it matter?
- **Method.** What was frozen, what baseline did it face, and what is original?
- **Evidence.** Show the paired comparison and one failure or diagnostic.
- **Limits.** Explain the selection history, the evaluation unit, what shifted in the external setting, and which conclusions remain open.

For Challenge data, consult the [official publication guidance](https://virtualembryo.ai/challenge/publish)
before public use. For external data, check that source's own terms.
