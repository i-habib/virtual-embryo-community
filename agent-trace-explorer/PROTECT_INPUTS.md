# Keep source traces when generating HTML reports

Agent Trace Explorer reads a JSONL trace and writes an HTML report. In the
original command, picking the input file as the report destination replaced
the trace once parsing finished. That could erase the only copy of a run log.

The command now checks the destination against every input file before it
renders. It rejects the original path and aliases that point to the same
file, with exit code 2. An existing report at a separate path can still be
regenerated.

The [regression tests](tests/test_cli_output.py) use temporary copies of the
fictional example trace. They check both report commands, both sides of a
comparison, a hard-linked alias, and the normal report refresh. Each refusal
leaves the trace byte for byte intact.

From this directory, run:

```bash
python -m pip install -e '.[dev]'
python -m pytest -q tests/test_cli_output.py
```
