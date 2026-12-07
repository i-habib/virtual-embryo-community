# paper-figure

An offline tool that draws a paired baseline-vs-method plot and writes its
caption from one precomputed CSV. It is for a figure in a paper, not for
running models or scoring data.

## Input

A CSV with exactly the columns `unit,baseline,method`, one row per
independent unit. This is the same schema as
`agent-skills/vec-workshop-paper/scripts/paired_results.py`. The tool
rejects duplicate units, missing or non-finite scores, and extra fields.

## Run

```bash
python3 paired_figure.py examples/fictional-paired.csv \
  --out-dir demo-output \
  --measurement "absolute error" --unit site \
  --direction lower \
  --baseline-label "baseline model" --method-label "new model" \
  --title "Fictional paired example" \
  --note "All values are fictional and for demonstration only."
```

- `--measurement` (required) names what was measured.
- `--unit` (required) names the independent unit, one CSV row each. Use
  `--unit-plural` if the plural is not `unit` + `s`.
- `--direction` (required) is `lower` or `higher`. It sets which way counts
  as an improvement, and the colour of each line follows it.
- `--force` overwrites existing outputs. Without it, the tool refuses.

## Outputs (in `--out-dir`)

- `paired-figure.svg`: the plot. Text is plain `<text>` elements, and each
  unit is a `<g class="unit">` group with `data-status` and a hover title,
  so it can be edited in any SVG editor.
- `paired-figure-caption.txt`: the caption. It always names the measurement
  and the independent unit, gives the improved / tied / worsened counts and
  the mean and median paired difference, and states that no uncertainty
  interval or test is shown. `--note` adds one sentence.
- `paired-figure-summary.json`: the numbers behind the figure.

The plot draws one line per unit from its baseline value to its method value.
The line direction and colour show the change, and the spread of the lines
shows the variation. A black bar marks each column's mean.

## Scope and limits

- Descriptive only. The figure shows observed pairs. It does not estimate
  uncertainty, test significance, check independence of units, or validate
  a transfer claim. Those checks belong in the evaluation plan.
- Stdlib only. The tool reads one CSV and writes three files. It does not
  run subprocesses, make network calls, or load model code.
- `examples/fictional-paired.csv` is made-up data with generic unit labels.
  It contains no biological or study data.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover CSV validation, direction handling, caption content,
SVG well-formedness and escaping, deterministic output, overwrite
protection, and that the tool uses only allowed imports.
