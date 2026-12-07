import pytest

from agent_trace_explorer.cli import main
from agent_trace_explorer.demo import fixture


def _example_bytes() -> bytes:
    with fixture("reference.jsonl") as path:
        return path.read_bytes()


@pytest.mark.parametrize("mode", ["build", "compare-a", "compare-b"])
def test_report_cannot_replace_an_input(tmp_path, mode, capsys):
    original = _example_bytes()
    a = tmp_path / "a.jsonl"
    b = tmp_path / "b.jsonl"
    a.write_bytes(original)
    b.write_bytes(original)
    if mode == "build":
        args = ["build", str(a), "-o", str(a)]
    else:
        output = a if mode == "compare-a" else b
        args = ["compare", str(a), str(b), "-o", str(output)]

    with pytest.raises(SystemExit) as exc:
        main(args)

    assert exc.value.code == 2
    assert "output points to an input trace" in capsys.readouterr().err
    assert a.read_bytes() == b.read_bytes() == original


def test_hard_link_is_an_alias_for_the_input(tmp_path, capsys):
    trace = tmp_path / "trace.jsonl"
    alias = tmp_path / "alias.html"
    trace.write_bytes(_example_bytes())
    try:
        alias.hardlink_to(trace)
    except OSError:
        pytest.skip("hard links are unavailable on this filesystem")

    with pytest.raises(SystemExit) as exc:
        main(["build", str(trace), "-o", str(alias)])

    assert exc.value.code == 2
    assert "output points to an input trace" in capsys.readouterr().err
    assert trace.read_bytes() == _example_bytes()


def test_report_can_replace_an_existing_report(tmp_path):
    report = tmp_path / "report.html"
    report.write_text("previous version", encoding="utf-8")

    trace = tmp_path / "trace.jsonl"
    trace.write_bytes(_example_bytes())

    main(["build", str(trace), "-o", str(report)])

    assert "Agent Trace Explorer" in report.read_text(encoding="utf-8")
