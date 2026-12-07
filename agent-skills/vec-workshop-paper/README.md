# Turn a challenge entry into a workshop paper

Start with [SKILL.md](SKILL.md) for the paper workflow and fill in the
[independent evaluation plan](references/independent-evaluation.md) before
looking at external outcomes. Use the skill from a checkout, or copy this
directory into your agent's skills folder.

## Try the paired comparison

From this directory, run:

```bash
python3 scripts/paired_results.py examples/device-errors.csv --direction lower --minimum-gain 2
```

The example is fictional. The method improves on two devices, ties on one,
and gets worse on one. The average reduction in error is 1.5, below the
chosen minimum of 2. This is a descriptive comparison. The script does not
establish independence, calculate uncertainty, or validate a transfer claim.
Use one paired row per independent unit. Define the metric, direction, unit,
and threshold before looking at the external results.
