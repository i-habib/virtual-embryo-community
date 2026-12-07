# Trace share preview

A tool that writes a summary of counts, timings and task outcomes of one Harness Lab run to a new JSON file (and optionally a CSV table), so a team can share how its run went without pasting the original trace.

It is a preview. It is not a privacy, safety or compliance certification, and the output should still be read before it is posted.

## Why this exists

[Agent Trace Explorer](../agent-trace-explorer/) turns a `trace.jsonl` into an HTML report. That report copies the agent's stdout and stderr, file paths and artifact hashes, and its README says to check a report before sharing it. Its `PROTECT_INPUTS` patch keeps the source trace from being overwritten, which is a different concern. The viewer has no export that leaves out the free text.

This tool fills that gap. It produces a table of per-task verdicts, return codes, timings, memory and counters, with no text from the run. The output is small enough to paste into a discussion thread or attach to an issue.

## How it avoids leaking text

The tool uses an **allowlist of structure**, not pattern matching. It never searches the trace for secrets or other sensitive strings. Instead:

- Each output value is copied from one named field, and only if that field has the expected type (`bool`, `int`, or a finite `float`). A string in a numeric field is dropped.
- Free-text fields (`text`, `title`, `argv`, `checks`, `command_template`), paths, hashes, timestamps, `benchmark_version` and the input file name are never read into the output.
- Task ids are replaced by numbered labels (`task-01`, `task-02`) in order of first appearance. The raw ids stay in memory only.
- Event names outside a fixed list are counted under `other`.
- Lines that are not JSON objects are counted as `unusable_lines` and never echoed.

## Run it offline

Standard library only; Python 3.10 or newer.

```bash
cd trace-share-preview
python3 trace_share.py --demo out/
```

This reads the two bundled fictional examples from `../agent-trace-explorer/examples/` and writes `out/reference.{json,csv}` and `out/incomplete.{json,csv}`.

For a run of your own:

```bash
python3 trace_share.py runs/my-harness/trace.jsonl -o summary.json --csv summary.csv
```

The input is opened read-only. The tool refuses (exit code 2) an output path that is the input itself, a hard-linked alias of it, or the same path used twice.

## Output

```json
{
  "schema": "trace-share-preview/0.1",
  "notice": "...",
  "run": {"tasks_total": 2, "tasks_passed": 1},
  "totals": {"events": 12, "unusable_lines": 0, "tasks_seen": 2, "tool_calls": 0,
             "stderr_lines": 1, "artifacts": 1, "duration_seconds_total": 2.1, "peak_rss_mb_max": 99.0},
  "event_counts": {"agent_exit": 2, "agent_stderr": 1, "...": "..."},
  "tasks": [
    {"label": "task-01", "passed": true, "grader_passed": true, "returncode": 0, "timed_out": false,
     "duration_seconds": 1.1, "peak_rss_mb": 94.2, "artifacts": 1, "stderr_lines": 0}
  ]
}
```

The CSV has one row per task with the same numeric and boolean columns.

## Tests

```bash
python3 -m unittest -v test_trace_share
```

The tests (15, all offline) cover:

- **Forbidden text.** A synthetic trace contains made-up tokens in every field the tool could copy: stdout, stderr, titles, argv, checks, task ids, the file name, a sha256 value, a timestamp, an unknown event name and a string in a numeric field. The tests assert that none of them appear in the JSON or CSV output, and that every output key is on the allowlist.
- **Type rules.** Strings in numeric fields, booleans in integer fields and NaN values are dropped.
- **Formulaic traces.** Generated traces with known pass and fail patterns give exact counts, labels and totals.
- **Bundled examples.** The reference and incomplete examples give the expected counts, and their checksums are unchanged after reading.
- **Output safety.** Output equal to an input, a hard-linked alias, a CSV path equal to the input, and duplicate output paths are all refused, and the input bytes are unchanged.
- **Determinism.** Running twice gives identical output.

## Limits

- It is built for the Harness Lab `trace.jsonl` format. Claude Code stream JSON and generic JSONL are not supported.
- Per-task numbers are the values the harness wrote. The tool does not check them.
- The output still shows how many tasks ran, how many failed and how long they took, so a small team can be identified by the pattern of its numbers. Review the output before sharing.
- Event counts and per-task counters reveal the shape of a run. Anything that needs the content of a run still needs the original trace.
