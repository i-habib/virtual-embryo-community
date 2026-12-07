# Portable demo walkthrough

Two community demos run offline with the Python standard library only. You need no `pip install`, no virtual environment, no network and no bash. The commands are written for PowerShell on Windows and for a terminal on macOS or Linux. The commands were checked on Linux and macOS (see [Tested](#tested)).

| Demo | What you run | Data |
| --- | --- | --- |
| History Rescore | `history-rescore/examples/fictional_rank_check.py` | invented numbers |
| Agent Trace Explorer | `agent-trace-explorer/examples/*.jsonl` (summaries and HTML reports) | two invented traces |

Not covered here:

- **Submission Blender** (`submission-blender/examples/toy_blend.py`) needs `numpy`, `anndata`, `scipy` and `scikit-learn`. Its [README](../submission-blender/README.md) has the install steps.
- **History Rescore full demo** (`history-rescore/demo/run_demo.sh`) is a bash script that downloads data from GitHub and needs `veckit`. It is not offline.

Everything in this walkthrough is fictional. Nothing reads release data or leaderboard data.

## 0. Setup

1. Get the checkout: `git clone https://github.com/i-habib/virtual-embryo-community` (or download the ZIP and unzip it).
2. Open a terminal in the checkout root, the folder that contains this `portable-demo-workshop` folder.
   - PowerShell: `cd C:\path\to\virtual-embryo-community`
   - macOS or Linux: `cd ~/path/to/virtual-embryo-community`
3. Check your Python. Use `python`, or on Windows `py -3`, or on macOS and Linux `python3`. Whichever works is the one to use in every command below.

```text
python --version
```

Python 3.10 or newer is needed for the trace explorer, which declares `>=3.10` in its `pyproject.toml`. The commands were tested with Python 3.12, 3.13 and 3.14.

Run commands one line at a time. Do not join them with `&&`, which Windows PowerShell 5.1 does not accept.

## 1. Rank check (History Rescore)

From the checkout root:

```text
cd history-rescore
python examples/fictional_rank_check.py
cd ..
```

Expected output:

```text
# Fictional rank check (invented numbers, not a board result)

| file | local | board | local minus board |
|---|---:|---:|---:|
| widget_run_01 | 29.71 | 26.54 | 3.17 |
| widget_run_02 | 29.79 | 28.54 | 1.25 |
| widget_run_03 | 30.05 | 29.23 | 0.82 |
| widget_run_04 | 30.07 | 29.57 | 0.50 |
| widget_run_05 | 30.78 | 30.96 | -0.18 |
| widget_run_06 | 28.82 | 28.18 | 0.64 |

- Local minus board: mean 1.03, sd 1.15 (n=6)
- Spearman rho, local vs board: 0.943 (n=6)
- With 2 files only: rho = n/a (n=2)
```

What to look for:

- **The board is made up.** The script sets each "board" value to the local value plus invented noise (standard deviation 1.5). The two columns agree because of how the numbers were built. This shows the arithmetic, not how any real board behaves.
- **Local minus board** is the summary the real History Rescore report prints for each board. A mean near zero means the local score reproduces the board on average. The sd says how much it varies from file to file.
- **Spearman rho** measures whether the two columns rank the files the same way. Six files is too few to trust it.
- **`n/a` with two files.** History Rescore reports `n/a` below three matched files.
- The script ends with `assert` checks. If it prints the table and exits without an error, they passed.

## 2. Trace summaries (Agent Trace Explorer)

Change into the trace explorer folder and print a text summary of each trace:

```text
cd agent-trace-explorer
python -m agent_trace_explorer.cli summary examples/reference.jsonl
python -m agent_trace_explorer.cli summary examples/incomplete.jsonl
```

`python -m agent_trace_explorer.cli` runs the tool from this folder. You do not need to install the package. Run these commands from `agent-trace-explorer`, or Python will say `No module named agent_trace_explorer`.

Expected output of the first command:

```text
source: examples/reference.jsonl
format: vec-bench
events: 14
tasks: 2/2
tool calls: 0
stderr lines: 0
artifacts: 2
peak RSS: 124.0 MiB
```

Expected output of the second command:

```text
source: examples/incomplete.jsonl
format: vec-bench
events: 12
tasks: 1/2
tool calls: 0
stderr lines: 1
artifacts: 1
peak RSS: 99.0 MiB
```

What to look for:

- `reference` passes both tasks. It is a clean run.
- `incomplete` passes one task. In `repair_gene_order` the agent wrote `KeyError: gene names not found` to stderr and exited with code 1, and no `fixed.h5ad` was written. The grader then failed the task.
- A task is marked PASS only when three things hold: the grader passed, the agent exited with code 0, and the task did not time out. A crash after a file was written still counts as a failure.

## 3. HTML reports

Still in `agent-trace-explorer`, create an output folder inside this workshop. The reports are written there, not into the tool's `examples` folder.

PowerShell:

```text
New-Item -ItemType Directory -Force -Path ..\portable-demo-workshop\out | Out-Null
```

macOS or Linux:

```text
mkdir -p ../portable-demo-workshop/out
```

Then build the three reports:

```text
python -m agent_trace_explorer.cli build examples/reference.jsonl -o ../portable-demo-workshop/out/reference.html
python -m agent_trace_explorer.cli build examples/incomplete.jsonl -o ../portable-demo-workshop/out/incomplete.html
python -m agent_trace_explorer.cli compare examples/reference.jsonl examples/incomplete.jsonl -o ../portable-demo-workshop/out/comparison.html
cd ..
```

Expected output (each command prints the path it wrote):

```text
../portable-demo-workshop/out/reference.html
../portable-demo-workshop/out/incomplete.html
../portable-demo-workshop/out/comparison.html
```

Open the three files in `portable-demo-workshop/out/` by double-clicking them. Each one is a single HTML file that needs no server and loads no external scripts.

- `reference.html`: a summary card, a per-task table with both tasks marked PASS, and a timeline of every event.
- `incomplete.html`: `repair_gene_order` is marked FAIL, and its `KeyError` line appears in the timeline as stderr.
- `comparison.html`: the two runs side by side, with each task's verdict in both columns. It records what happened in each run. It does not decide which run is scientifically better.

The reports copy agent stdout and stderr unchanged. Check them before you share one.

## Troubleshooting

- **`python` is not found, or Windows opens the Microsoft Store.** Use `py -3` in place of `python`. If that also fails, install Python from python.org and tick "Add python.exe to PATH".
- **`No module named agent_trace_explorer`.** You are not in the `agent-trace-explorer` folder. Run `cd agent-trace-explorer` first. Do not run `python examples/build_demo.py` on a plain checkout: that file imports the package and fails unless you run `pip install -e .` first, which these steps avoid.
- **`FileNotFoundError` when writing a report.** The output folder does not exist yet. Run the folder-creation command in section 3.
- **The rank-check numbers differ from the expected output.** Check that you ran `python examples/fictional_rank_check.py` from inside `history-rescore`, and that you have not edited the script. The seed is fixed, so the numbers should match exactly.

## Limits

- Every input is invented: the rank-check numbers, the board values and the two traces.
- The rank check does not evaluate any real submission or board.
- The trace viewer reports what the logs record. It does not check that a run was autonomous, does not redact secrets, and does not validate the timings it reads.

## Tested

| Environment | Result |
| --- | --- |
| Linux (Ubuntu, kernel 7.0.0-1013-oracle), Python 3.12.3 | Commands run in this walkthrough and outputs compared with the expected blocks above |
| Python 3.13.18 and 3.14.9 | Same commands, same outputs |
| Windows (PowerShell) | **Not tested.** The PowerShell lines in section 3 are unverified. |
| macOS, Homebrew Python 3.14.7 | Rank check, both trace summaries and all three HTML reports from a clean checkout |
| Python 3.10 and 3.11 | Not tested |
