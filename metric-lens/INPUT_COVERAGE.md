# Identify partial inputs in a score explanation

A Metric Lens report used to print the same score heading when every metric
was present and when a file was missing most of the metrics. Both calculations
used zero for unavailable values. This made a partial score easy to copy into
a comparison as if it came from a complete result.

The report now states how many ranked metrics have numerical values and lists
the unavailable fields. The JSON report exposes the same information under
`coverage`. Keep the default when diagnosing partial files, or add
`--require-complete` in a batch workflow to stop before writing a report for
incomplete input. The scoring formula and treatment of unavailable metrics
are unchanged.

From this directory, try a synthetic file containing just one ranked metric:

```bash
python -c "from pathlib import Path; Path('partial-example.json').write_text('{\"de_score\": 0.2}', encoding='utf-8')"
python vec_metric_lens.py partial-example.json --board T1:val
python vec_metric_lens.py partial-example.json --board T1:val --require-complete
```

The first invocation prints an explicit partial-input notice. The second exits
with status 2 and names the missing fields.
