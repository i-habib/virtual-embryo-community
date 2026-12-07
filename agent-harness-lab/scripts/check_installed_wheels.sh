#!/usr/bin/env bash
# Build both wheels from a copy of this repository, install them into one fresh
# virtualenv, and run the quick path the READMEs give to an installed reader:
#   vec-agent-bench self-test  ->  trace-explorer build  ->  trace-explorer summary
# The commands run from an empty directory, so nothing is imported from the checkout.
#
# Usage: scripts/check_installed_wheels.sh [PARENT_DIR]
# Needs uv and network access (uv fetches setuptools to build each wheel).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="$(mktemp -d "${1:-${TMPDIR:-/tmp}}/vec-wheel-check.XXXXXX")"
command -v uv >/dev/null || { echo "check_installed_wheels: needs uv on PATH" >&2; exit 2; }

mkdir -p "$WORK/src" "$WORK/dist"
for pkg in agent-harness-lab agent-trace-explorer; do
  cp -r "$HERE/$pkg" "$WORK/src/"
  uv build --wheel -q --out-dir "$WORK/dist" "$WORK/src/$pkg"
done

uv venv -q "$WORK/venv"
uv pip install -q --python "$WORK/venv/bin/python" "$WORK"/dist/*.whl

RUN="$WORK/run"
mkdir "$RUN"
cd "$RUN"

# Imports must come from site-packages, not from the checkout.
"$WORK/venv/bin/python" -c '
import sys, agent_trace_explorer, vec_agent_bench
for mod in (agent_trace_explorer, vec_agent_bench):
    assert sys.argv[1] not in mod.__file__, mod.__file__
    print("import ok:", mod.__file__)
' "$HERE"

"$WORK/venv/bin/vec-agent-bench" self-test --out runs/reference | tee "$WORK/self_test.log"
grep -q '^9 / 9 tasks passed$' "$WORK/self_test.log"

"$WORK/venv/bin/trace-explorer" build runs/reference/trace.jsonl -o report.html
grep -qi '^<!doctype html>' report.html

"$WORK/venv/bin/trace-explorer" summary runs/reference/trace.jsonl | tee "$WORK/summary.log"
grep -q '^tasks: 9/9$' "$WORK/summary.log"

"$WORK/venv/bin/trace-explorer" demo -o bundled-demo
for report in reference incomplete comparison; do
  grep -qi '^<!doctype html>' "bundled-demo/$report.html"
done

echo "OK: installed quick path works (work dir: $WORK)"
