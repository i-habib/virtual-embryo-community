# Independent evaluation results card

Use this after a frozen comparison on independent data. A mean above the
minimum gain can depend on one unit. The card shows whether dropping any
single unit changes that conclusion, alongside how many units improve,
tie, or worsen.

From the repository root, run this fictional example:

```bash
python3 transfer-results-card/card.py paper-figure/examples/fictional-paired.csv --direction lower --minimum-gain 1
```

The six paired sites have an average improvement of about 1.17, above the
fictional minimum of 1. The decision flips when either of the two largest
improvements is omitted. [Saved example](example-card.md)

The CSV format is shared with the [Workshop Paper skill](../agent-skills/vec-workshop-paper/)
and [paper figure exporter](../paper-figure/). Use one paired row per
independent unit, with a threshold and metric direction chosen before seeing
the results. Report missing units and exclusions alongside the card.
The omission range is descriptive. It cannot establish uncertainty,
independence, or transfer to a broader population.
