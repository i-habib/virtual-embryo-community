# Check related filings before adding a community resource

The [community award rules](https://virtualembryo.ai/challenge/community)
give earlier filings more weight when projects overlap. The [public
listing](https://virtualembryo.ai/challenge/resources) is organized by filing,
so related pages may be far apart. This audit groups public links by GitHub
repository or GitHub Pages project and shows the filing dates. It can look up
the family for a proposed URL.

The [December 7 snapshot](resource-families-2026-12-07.csv) counts 1,148
filings, including 15 accepted and 1,133 pending. Four project families account
for 963 pending filings. A family can contain different tools, translations or
editions. Use a match to find earlier work and read it before deciding how much
your proposal overlaps.

## Run it

Open the official community resources page and wait for the filed entries to
appear. Evaluate [capture.js](capture.js) on that page and save the resulting
JSON string as `capture.json`. It reads only the displayed public URLs,
filing dates and statuses. It makes no network requests and changes no page
data. Then run from this directory with Python 3.9 or newer:

```bash
python3 families.py capture.json > families.csv
python3 families.py capture.json --url https://github.com/i-habib/virtual-embryo-community/tree/main/result-diff
```

The first command counts accepted and pending filings by family. The second
lists the related source links with the earliest filed dates first. The public
snapshot retains only family-level counts and dates.

GitHub source, raw-content and HTML preview links are grouped by repository.
GitHub Pages links are grouped by their project path. Other hosts are counted
as unclassified. The tool uses links and dates, so it cannot detect two
different repositories that solve the same problem or determine award status
beyond what the listed page reports.
