from pathlib import Path
import shutil

import pytest

from agent_trace_explorer.cli import main

EXAMPLE = Path(__file__).parents[1] / "examples/reference.jsonl"


@pytest.mark.parametrize("mode", ["build", "compare-a", "compare-b"])
def test_report_cannot_replace_an_input(tmp_path, mode, capsys):
    original = EXAMPLE.read_bytes()
    a = tmp_path / "a.jsonl"
    b = tmp_path / "b.jsonl"
    shutil.copyfile(EXAMPLE, a)
    shutil.copyfile(EXAMPLE, b)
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
    shutil.copyfile(EXAMPLE, trace)
    try:
        alias.hardlink_to(trace)
    except OSError:
        pytest.skip("hard links are unavailable on this filesystem")

    with pytest.raises(SystemExit) as exc:
        main(["build", str(trace), "-o", str(alias)])

    assert exc.value.code == 2
    assert "output points to an input trace" in capsys.readouterr().err
    assert trace.read_bytes() == EXAMPLE.read_bytes()


def test_report_can_replace_an_existing_report(tmp_path):
    report = tmp_path / "report.html"
    report.write_text("previous version", encoding="utf-8")

    main(["build", str(EXAMPLE), "-o", str(report)])

    assert "Agent Trace Explorer" in report.read_text(encoding="utf-8")
