# Account for missing paired evaluations

Keep a row for every planned unit. Leave an unavailable score blank and
enter the reason. For a bounded metric, the script finds the smallest and
largest planned mean gains consistent with the observed values and the
metric bounds. It also prints the mean among complete pairs.

Run the fictional example from this directory:

```bash
python3 audit.py example.csv --low 0 --high 1 --minimum 0.1 --direction higher
```

Two of the four devices have complete pairs, with average gain 0.2. The
planned mean can range from −0.325 to 0.425, so it may fall on either side
of the chosen minimum. See [the saved report](example.txt).

Use bounds justified by the metric and chosen before reading outcomes.
The range uses every planned unit equally. It is an identification bound
under the stated limits, not an uncertainty interval or an imputation.
