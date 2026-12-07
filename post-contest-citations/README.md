# Cite a public leaderboard capture

Post-contest notes can cite the exact capture they used even as the archive
continues to update. This command creates a GitHub permalink to a chosen date
and board. It checks that the file exists in the chosen commit and that the
commit is in the local `origin/main` history.

Run from this repository with Python 3.8 or newer and Git:

```bash
python3 post-contest-citations/cite.py 2026-12-06 --format bibtex
python3 post-contest-citations/cite.py 2026-10-26 --board T1:val
```

The first command cites the overall capture. The second cites a specific
validation board. Use `--format text` for plain text or `--commit` with a
full commit SHA to repeat a citation at the same revision. The default uses
the most recent local view of `origin/main`. Run `git fetch origin` if that
reference is stale. The citation command itself works offline.

An absent board or date is an error. The command gives the capture date and
calls it a community archive capture. Use the [official challenge page](https://virtualembryo.ai/challenge)
for published results and the [coverage table](../snapshot-coverage/) to find
which dates the archive has for each board.
