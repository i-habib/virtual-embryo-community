# Score format in submissions.csv

`rescore.py` reads the `board_score` column as a plain number, with a dot as the decimal point.

- `71.25` and `1,234.5` are read as 71.25 and 1234.5. A comma is accepted only as a thousands separator.
- `70,50` (a decimal comma, as a spreadsheet in some locales writes it) is **not** read as 7050. It is treated as missing, and the run prints a warning that names the line and the file.
- Any other non-blank text, such as `0x46` or `n/a`, is also treated as missing, with the same warning.

Why this matters: the comparison is `local headline - board score`. A decimal comma read as a thousands separator turns a board score of 70.50 into 7050. The difference then becomes about -6,980, and it dominates the mean and sd for that board. Nothing else in the report would flag it.

The browser export (`export_submissions.js`) already writes only values that JavaScript's `Number()` accepts, so a fresh export cannot produce a decimal comma. The risk comes from editing or re-saving `submissions.csv` by hand, for example in a spreadsheet set to a comma-decimal locale. Save the score column with a dot, or check the warnings after each run.

Fictional example (invented numbers, not a board result):

| file | board_score in the CSV | read as before the fix | read now |
|---|---|---|---|
| widget_a.h5ad | `71.25` | 71.25 | 71.25 |
| widget_b.h5ad | `"70,50"` | 7050.0 | missing, with a warning |
| widget_c.h5ad | `0x46` | missing, no warning | missing, with a warning |
