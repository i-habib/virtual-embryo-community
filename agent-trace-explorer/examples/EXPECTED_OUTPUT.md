# Expected output of the bundled demo

Run from `agent-trace-explorer/`. Both example traces are fictional: two made-up tasks, invented timings and a made-up
`answer.json` hash. Nothing here comes from a real run.

## 1. Text summaries (no files written)

```bash
trace-explorer summary agent_trace_explorer/fixtures/reference.jsonl
```

```text
source: agent_trace_explorer/fixtures/reference.jsonl
format: vec-bench
events: 14
tasks: 2/2
tool calls: 0
stderr lines: 0
artifacts: 2
peak RSS: 124.0 MiB
```

```bash
trace-explorer summary agent_trace_explorer/fixtures/incomplete.jsonl
```

```text
source: agent_trace_explorer/fixtures/incomplete.jsonl
format: vec-bench
events: 12
tasks: 1/2
tool calls: 0
stderr lines: 1
artifacts: 1
peak RSS: 99.0 MiB
```

What to look for: `reference` passes both tasks. `incomplete` passes one, because `repair_gene_order` exits with
return code 1, prints a `KeyError`, and has no `fixed.h5ad` artifact.

## 2. HTML reports (written to the directory you name)

```bash
trace-explorer demo -o demo-reports
```

```text
demo-reports/reference.html
demo-reports/incomplete.html
demo-reports/comparison.html
```

This creates the three files in `demo-reports/` and nothing else. Open them in a browser.
They need no server and load no external JavaScript.

## 3. Tests

```bash
pytest -q
```

Expected: all tests pass, including `tests/test_demo_expected.py`, which checks the two summaries above line by line.
