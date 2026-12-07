"""Group public filing links by repository or GitHub Pages project."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit


def family(url):
    """Return a project location, or None when the URL does not identify one."""
    parsed = urlsplit(url)
    if parsed.hostname == "htmlpreview.github.io":
        parsed = urlsplit(unquote(parsed.query))
    host = parsed.hostname
    if parsed.scheme not in {"https", "http"} or host is None:
        return None
    parts = [unquote(part) for part in parsed.path.strip("/").split("/") if part]
    if host in {"github.com", "raw.githubusercontent.com"} and len(parts) >= 2:
        owner, repo = parts[:2]
        repo = repo.removesuffix(".git")
        if not owner or not repo or any("/" in part for part in (owner, repo)):
            return None
        return f"github.com/{owner.lower()}/{repo.lower()}"
    if host.endswith(".github.io") and host.count(".") == 2:
        return f"{host}/{parts[0]}" if parts else host
    return None


def filing_date(value):
    if value is None:
        return ""
    return datetime.strptime(value, "%b %d, %Y").date().isoformat()


def summarize(rows):
    output = {}
    unmatched = Counter()
    for row in rows:
        status = row["status"]
        if status not in {"accepted", "pending"}:
            raise ValueError(f"unknown status: {status!r}")
        group = family(row["url"])
        if group is None:
            unmatched[status] += 1
            continue
        counter, dates = output.setdefault(group, (Counter(), []))
        counter[status] += 1
        day = filing_date(row.get("filed"))
        if day:
            dates.append(day)
    return output, unmatched


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="JSON array from capture.js")
    parser.add_argument("--url", help="show filed links from the proposed URL's resource family")
    args = parser.parse_args()
    try:
        rows = json.loads(args.capture.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("expected a JSON array from capture.js")
        groups, unmatched = summarize(rows)
        writer = csv.writer(sys.stdout, lineterminator="\n")
        if args.url:
            target = family(args.url)
            if target is None:
                raise ValueError("the proposed URL is not a supported repository or project site")
            writer.writerow(("filed", "status", "public_url"))
            matches = [r for r in rows if family(r["url"]) == target]
            for row in sorted(matches, key=lambda row: (filing_date(row.get("filed")), row["url"])):
                writer.writerow((filing_date(row.get("filed")), row["status"], row["url"]))
            return
        writer.writerow(("public_resource_family", "accepted", "pending", "total", "first_filed", "last_filed"))
        for name, (counts, dates) in sorted(groups.items(), key=lambda item: (-sum(item[1][0].values()), item[0])):
            writer.writerow((name, counts["accepted"], counts["pending"], sum(counts.values()),
                             min(dates, default=""), max(dates, default="")))
        writer.writerow(("unclassified links", unmatched["accepted"], unmatched["pending"], sum(unmatched.values()), "", ""))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.exit(2, f"resource families: {exc}\n")


if __name__ == "__main__":
    main()
