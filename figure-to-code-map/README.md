# Follow one paired figure back to its rows and code

This walkthrough traces the plotted results and caption statistics in one paired figure to six fictional CSV rows. It shows how the exporter decides which results improved, where it draws the lines, and how it rounds the caption.

## The figure

- Plot: [paired-figure.svg](../paper-figure/examples/output/paired-figure.svg)
- Caption: [paired-figure-caption.txt](../paper-figure/examples/output/paired-figure-caption.txt)
- Summary numbers: [paired-figure-summary.json](../paper-figure/examples/output/paired-figure-summary.json)

The plot is titled "Fictional paired example". Its vertical axis is "absolute error (lower is better)". Two columns, "baseline model" and "new model", each hold one dot per site, and a line joins each site's two dots. Blue lines are improvements, orange lines are worsening and grey lines are ties. Every value is made up for the demo.

## Step 1: the source rows

The source is [fictional-paired.csv](../paper-figure/examples/fictional-paired.csv), with the columns `unit,baseline,method`. Each row is one independent site.

| unit | baseline | method | gain (baseline minus method) | status |
|---|---:|---:|---:|---|
| fictional-site-a | 12.0 | 9.5 | 2.5 | improved |
| fictional-site-b | 10.0 | 10.0 | 0.0 | tied |
| fictional-site-c | 11.0 | 12.5 | -1.5 | worsened |
| fictional-site-d | 14.0 | 10.5 | 3.5 | improved |
| fictional-site-e | 9.0 | 7.0 | 2.0 | improved |
| fictional-site-f | 13.5 | 13.0 | 0.5 | improved |

"Gain" is the term this walkthrough uses for how much better the new model is at one site. The measure is an error, and lower is better, so a gain is the baseline value minus the method value. A positive gain is an improvement.

## Step 2: the transformation

The direction is applied in `signed_gain` ([paired_figure.py:52](../paper-figure/paired_figure.py#L52)). For `--direction lower`, it returns baseline minus method. `summarize` ([paired_figure.py:57](../paper-figure/paired_figure.py#L57)) then computes the summary from the six gains:

- **Improved, tied, worsened.** Count the gains above zero (4), equal to zero (1) and below zero (1).
- **Mean gain.** (2.5 + 0.0 − 1.5 + 3.5 + 2.0 + 0.5) / 6 = 7.0 / 6 = **1.17**.
- **Median gain.** The sorted gains are −1.5, 0.0, 0.5, 2.0, 2.5, 3.5. The median is the mean of the middle two, (0.5 + 2.0) / 2 = **1.25**.
- **Column means.** The baseline mean is 69.5 / 6 = **11.58**, and the method mean is 62.5 / 6 = **10.42**.

Because each gain is a baseline value minus a method value, the mean gain must equal the difference of the column means. Subtract the unrounded means, (69.5 − 62.5) / 6, to recover the mean gain of 1.17 to two decimal places. Subtracting the rounded means gives 1.16.

The tool reports no uncertainty interval and no significance test. The caption says so.

## Step 3: the caption

`caption_text` ([paired_figure.py:86](../paper-figure/paired_figure.py#L86)) fills a fixed set of sentences with the numbers from Step 2. The colour words in the caption come from the `COLORS` table ([paired_figure.py:24](../paper-figure/paired_figure.py#L24)). The mean and median are printed with two decimal places, which is the default `--decimals 2`.

## Step 4: the drawn lines

`build_svg` ([paired_figure.py:110](../paper-figure/paired_figure.py#L110)) draws the plot.

- **Vertical scale.** The axis runs from the lowest to the highest plotted value, rounded to tidy ticks by `nice_axis` ([paired_figure.py:72](../paper-figure/paired_figure.py#L72)). Here the values run from 7.0 to 14.0, so the ticks are 6, 8, 10, 12 and 14. A value v sits at y = 60 + (14 − v) / 8 × 340 pixels from the top.
- **Horizontal position.** The baseline column is at x = 185 pixels and the method column at x = 375 pixels.
- **Lines and colours.** Each site is a line between its two dots. Its colour is blue (`#0072B2`) for improved, orange (`#D55E00`) for worsened and grey (`#7F7F7F`) for tied.
- **Means.** Each column has a short black horizontal line at its mean, 80 pixels wide. The README and the caption call these "bars", but in the SVG they are lines.

## Pinned revision

Everything above was checked at community repository commit `ecb4fe3`, which is on `origin/main`. The paper-figure folder has not changed since `1888369` ("Publish paired-results figure exporter"). Each file is pinned by its git blob hash at `ecb4fe3`:

| blob | path |
|---|---|
| `92109d68ee81` | `paper-figure/paired_figure.py` |
| `e2a59237f4fc` | `paper-figure/examples/fictional-paired.csv` |
| `f7a4fb101c06` | `paper-figure/examples/output/paired-figure.svg` |
| `8aebb7f1450f` | `paper-figure/examples/output/paired-figure-caption.txt` |
| `f60fa7c2377b` | `paper-figure/examples/output/paired-figure-summary.json` |
| `95d63c216d11` | `figure-consistency/check.py` |
| `8e621d3782da` | `agent-skills/vec-workshop-paper/scripts/paired_results.py` |

Permalinks have this form: `https://github.com/i-habib/virtual-embryo-community/blob/ecb4fe3/paper-figure/paired_figure.py`. The `agent-skills` script uses the same CSV schema and gain formula, so one CSV can feed both tools. The check below confirms the blob hashes.

## Check it yourself

From the repository root:

```bash
python3 figure-to-code-map/check_walkthrough.py
```

The script exits 0 when every check passes, 1 when a check fails and 2 when a file cannot be read. It:

1. recomputes the counts, means and median from the CSV and compares them with the summary JSON, the caption and the numbers quoted in this file;
2. parses the SVG and checks each line's colour, its endpoints against the scale, and the two mean lines;
3. reruns the exporter in a temporary folder with the same arguments and compares the three output files byte for byte;
4. runs the figure-consistency check on the bundle;
5. compares the blob hashes above with the pinned commit.

It needs only Python 3 and git.

## What this does not show

- I did not render the SVG to an image and look at it. The checks read its XML, so a visual problem such as overlapping labels would not be caught.
- The caption calls the means "bars" and the SVG draws lines. I count this as a wording issue with no effect on any number.
- The example is the tool's own demo. It shows how a plot and caption are built from rows. It is not a result from a challenge entrant.
