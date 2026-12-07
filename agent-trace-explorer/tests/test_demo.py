from pathlib import Path

import pytest

from agent_trace_explorer.cli import main
from agent_trace_explorer.demo import FIXTURE_NAMES, fixture, write_demo_reports

DEMO_FILES = {"reference.html", "incomplete.html", "comparison.html"}


def test_fixtures_are_packaged_and_readable():
    for name in FIXTURE_NAMES:
        with fixture(name) as path:
            assert path.is_file()
            assert path.read_text(encoding="utf-8").strip()


def test_public_example_paths_match_packaged_fixtures():
    examples = Path(__file__).parents[1] / "examples"
    for name in FIXTURE_NAMES:
        with fixture(name) as path:
            assert path.read_bytes() == (examples / name).read_bytes()


def test_unknown_fixture_is_rejected():
    with pytest.raises(KeyError):
        with fixture("../../pyproject.toml"):
            pass


def test_demo_command_writes_three_reports_to_the_named_directory(tmp_path, monkeypatch, capsys):
    workdir = tmp_path / "empty"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    out = tmp_path / "reports"

    main(["demo", "-o", str(out)])

    assert {p.name for p in out.iterdir()} == DEMO_FILES
    assert list(workdir.iterdir()) == []  # nothing lands in the working directory
    printed = capsys.readouterr().out.split()
    assert printed == [str(out / n) for n in ["reference.html", "incomplete.html", "comparison.html"]]


def test_demo_reports_name_the_bundled_inputs_not_install_paths(tmp_path):
    write_demo_reports(tmp_path)
    for name in ("reference.html", "incomplete.html"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert "bundled:" in text
        assert str(Path(__file__).parents[1]) not in text
    assert "Agent Trace Comparison" in (tmp_path / "comparison.html").read_text(encoding="utf-8")


def test_demo_requires_an_explicit_output_directory(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["demo"])
    assert exc.value.code == 2
    assert "--output-dir" in capsys.readouterr().err


def test_demo_output_is_deterministic(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    write_demo_reports(first)
    write_demo_reports(second)
    for name in DEMO_FILES:
        assert (first / name).read_bytes() == (second / name).read_bytes()
