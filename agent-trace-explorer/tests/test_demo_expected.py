from pathlib import Path

from agent_trace_explorer.cli import main

EXAMPLES = Path(__file__).parents[1] / "examples"

REFERENCE_SUMMARY = """\
source: agent_trace_explorer/fixtures/reference.jsonl
format: vec-bench
events: 14
tasks: 2/2
tool calls: 0
stderr lines: 0
artifacts: 2
peak RSS: 124.0 MiB
"""

INCOMPLETE_SUMMARY = """\
source: agent_trace_explorer/fixtures/incomplete.jsonl
format: vec-bench
events: 12
tasks: 1/2
tool calls: 0
stderr lines: 1
artifacts: 1
peak RSS: 99.0 MiB
"""


def _summary(name, capsys, monkeypatch):
    monkeypatch.chdir(Path(__file__).parents[1])
    main(["summary", f"agent_trace_explorer/fixtures/{name}"])
    return capsys.readouterr().out


def test_reference_summary_matches_expected(capsys, monkeypatch):
    assert _summary("reference.jsonl", capsys, monkeypatch) == REFERENCE_SUMMARY


def test_incomplete_summary_matches_expected(capsys, monkeypatch):
    assert _summary("incomplete.jsonl", capsys, monkeypatch) == INCOMPLETE_SUMMARY
