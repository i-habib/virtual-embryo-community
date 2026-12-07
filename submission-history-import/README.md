# Import a submission history into VEC Progress

Convert the five-column [History Rescore export](../history-rescore/) into
a [VEC Progress](../vec-progress/) timeline. The conversion carries each
scored row into a single event, keeps validation and test boards as separate
metrics, and records the original CSV line for every event.

From the repository root, run the fictional example:

```bash
python3 submission-history-import/convert.py submission-history-import/example.csv progress.csv
```

Open VEC Progress and load `progress.csv`. Expect three events across two
board keys. Leave the original CSV untouched and use a new output path.
Before converting an actual export, normalize the dates to ISO calendar
dates and verify every board key against the source. History Rescore may
guess validation keys. The converter checks the key format and cannot
confirm the phase of a submission. The export itself includes scored rows
only, and the converter cannot reconstruct experiments or decisions that
were absent from it.
