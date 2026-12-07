"""Package a reviewed recap and a checked paired-figure bundle."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import runpy
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ("paired-figure.svg", "paired-figure-caption.txt", "paired-figure-summary.json")


def build(recap, figure, output):
    check = runpy.run_path(str(ROOT / "figure-consistency" / "check.py"))["check"]
    problems = check(figure)
    if problems:
        raise ValueError("; ".join(problems))
    text = recap.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("recap is empty")
    entries = {"recap.md": text.encode("utf-8")}
    for filename in FILES:
        entries[filename] = (figure / filename).read_bytes()
    entries["manifest.json"] = (json.dumps({
        name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        for name, data in entries.items()
    }, indent=2) + "\n").encode("utf-8")

    archive = BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        for filename, data in entries.items():
            bundle.writestr(zipfile.ZipInfo(filename), data)
    with output.open("xb") as stream:
        stream.write(archive.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recap", type=Path)
    parser.add_argument("figure_directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        build(args.recap, args.figure_directory, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
