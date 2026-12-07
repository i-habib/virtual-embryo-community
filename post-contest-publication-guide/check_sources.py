#!/usr/bin/env python3
"""Check the quotes and absence claims in sources.json against saved page snapshots.

Usage:
  mkdir pages
  for p in publish rules faq terms timeline; do
    curl -sS -o pages/$p.html "https://virtualembryo.ai/challenge/$p"
  done
  python3 check_sources.py --pages pages

Exit 0 when every quote is found verbatim and every absence pattern is
absent. Exit 1 otherwise. Standard library only. Makes no network calls.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def page_text(raw):
    """Turn an HTML page into plain text, one block per line."""
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h[1-6]>|</div>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text)


def normalise(text):
    """Collapse whitespace, drop the space before punctuation, straighten quotes."""
    text = text.replace("’", "'").replace("‘", "'")
    text = text.replace("“", '"').replace("”", '"')
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r" ([.,;:)])", r"\1", text)
    return text.strip()


def load_pages(pages_dir, names):
    out = {}
    for name in names:
        path = Path(pages_dir) / f"{name}.html"
        if not path.exists():
            raise SystemExit(f"missing snapshot: {path}")
        out[name] = normalise(page_text(path.read_text(encoding="utf-8", errors="replace")))
    return out


def run(pages_dir, sources_path):
    sources = json.loads(Path(sources_path).read_text(encoding="utf-8"))
    needed = sorted({q["page"] for q in sources["quotes"]} |
                    {p for a in sources["absent"] for p in a["pages"]})
    texts = load_pages(pages_dir, needed)
    failures = 0

    for q in sources["quotes"]:
        ok = normalise(q["quote"]) in texts[q["page"]]
        status = "OK     " if ok else "MISSING"
        failures += 0 if ok else 1
        print(f"{status} {q['id']} [{q['page']}] {q['quote'][:70]}")

    for a in sources["absent"]:
        pattern = re.compile(a["pattern"], re.IGNORECASE)
        for name in a["pages"]:
            hit = pattern.search(texts[name])
            if hit:
                failures += 1
                ctx = texts[name][max(0, hit.start() - 60):hit.end() + 60]
                print(f"PRESENT {a['id']} [{name}] matched: ...{ctx}...")
        if not any(pattern.search(texts[n]) for n in a["pages"]):
            print(f"OK      {a['id']} absent on {', '.join(a['pages'])}: {a['claim']}")

    print(f"\n{len(sources['quotes'])} quotes, {len(sources['absent'])} absence checks, "
          f"{failures} failure(s)")
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pages", required=True, help="directory with publish.html, rules.html, faq.html, terms.html, timeline.html")
    parser.add_argument("--sources", default=str(HERE / "sources.json"))
    args = parser.parse_args(argv)
    return 1 if run(args.pages, args.sources) else 0


if __name__ == "__main__":
    sys.exit(main())
