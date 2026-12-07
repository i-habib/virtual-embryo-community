"""Make a stable citation for a capture in the public community archive."""

import argparse
from datetime import date
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/i-habib/virtual-embryo-community"
CAPTURES = "leaderboard-anatomy/snapshots"
BOARD = re.compile(r"(?:overall|T[1-3]:[A-Za-z0-9_:]+)\Z")
SHA = re.compile(r"[a-f0-9]{40}\Z")


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], encoding="utf-8", stderr=subprocess.DEVNULL
    ).strip()


def reference(day, board, revision, repo=ROOT):
    if not BOARD.fullmatch(board):
        raise ValueError("use overall or a board such as T1:val")
    if not SHA.fullmatch(revision):
        raise ValueError("use a full commit SHA")
    if git(repo, "merge-base", revision, "refs/remotes/origin/main") != revision:
        raise ValueError("commit must be on the local origin/main history")

    name = board.replace(":", "_") + ".json"
    path = f"{CAPTURES}/{day.isoformat()}/{name}"
    if git(repo, "cat-file", "-t", f"{revision}:{path}") != "blob":
        raise ValueError("the capture must be a file")

    url = f"{REPOSITORY}/blob/{revision}/{quote(path)}"
    title = f"Virtual Embryo Challenge leaderboard capture ({board}, {day.isoformat()} UTC)"
    return title, url


def render(title, url, day, board, fmt):
    if fmt == "markdown":
        return f"[{title}]({url})"
    if fmt == "bibtex":
        key = f"vec-capture-{day.isoformat()}-{board.replace(':', '-')}"
        return (
            f"@misc{{{key},\n"
            f"  title = {{{{{title}}}}},\n"
            f"  year = {{{day.year}}},\n"
            f"  url = {{{url}}},\n"
            "  note = {Community archive capture}\n"
            "}"
        )
    return f"{title}. Community archive. {url}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("date", type=date.fromisoformat)
    parser.add_argument("--board", default="overall")
    parser.add_argument("--commit", help="full public commit SHA (defaults to local origin/main)")
    parser.add_argument("--format", choices=("text", "markdown", "bibtex"), default="markdown")
    args = parser.parse_args(argv)
    try:
        revision = args.commit or git(ROOT, "rev-parse", "refs/remotes/origin/main")
        title, url = reference(args.date, args.board, revision)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        if isinstance(exc, subprocess.CalledProcessError):
            parser.error("capture or public branch history is unavailable; fetch origin/main and check the date and board")
        parser.error(str(exc))
    print(render(title, url, args.date, args.board, args.format))


if __name__ == "__main__":
    main()
