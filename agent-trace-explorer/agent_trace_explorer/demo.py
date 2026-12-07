"""Bundled fictional demo traces, read through importlib.resources.

The two traces are the only copy of the demo inputs. They ship inside the
package, so an installed wheel can build the same reports as a checkout.
Both are invented for documentation and tests; they contain no real run data.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from importlib.resources import as_file, files
from pathlib import Path
from typing import Iterator

from .html import render_comparison, render_trace
from .model import Trace
from .parsers import load_trace

FIXTURE_NAMES = ("reference.jsonl", "incomplete.jsonl")


@contextmanager
def fixture(name: str) -> Iterator[Path]:
    """Yield a filesystem path to one bundled fictional trace."""
    if name not in FIXTURE_NAMES:
        raise KeyError(f"unknown bundled trace: {name}")
    with as_file(files("agent_trace_explorer") / "fixtures" / name) as path:
        yield path


def load_fixture(name: str) -> Trace:
    """Parse a bundled trace and label it by its bundled name, not its install path."""
    with fixture(name) as path:
        trace = load_trace(path)
    return replace(trace, source=f"bundled:{name}")


def write_demo_reports(output_dir: str | Path) -> list[Path]:
    """Write the three demo reports into ``output_dir``, which the caller must name explicitly.

    Nothing is written anywhere else. The directory is created if it is missing.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    reference = load_fixture("reference.jsonl")
    incomplete = load_fixture("incomplete.jsonl")
    outputs = [out / "reference.html", out / "incomplete.html", out / "comparison.html"]
    render_trace(reference, outputs[0])
    render_trace(incomplete, outputs[1])
    render_comparison(reference, incomplete, outputs[2])
    return outputs
