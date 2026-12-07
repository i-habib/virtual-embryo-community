"""README links must work outside a repository checkout.

The wheel ships only the package, so a relative link such as ``examples/x.md``
or ``../agent-harness-lab/`` points at nothing for an installed reader. Links
in the README must be absolute URLs (or in-page anchors).
"""

import re
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
LINK = re.compile(r"\]\(([^)\s]+)\)")


def test_readme_has_no_relative_links():
    targets = LINK.findall(README.read_text(encoding="utf-8"))
    relative = [t for t in targets if not t.startswith(("https://", "http://", "#", "mailto:"))]
    assert relative == [], f"relative README links break in an installed wheel: {relative}"
