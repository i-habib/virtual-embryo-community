# post-contest-handoff

When a contest closes, the people who knew why things were decided often move on. This tool turns a short JSON template into two files for whoever takes over:

- `HANDOFF.md`, a readable page with the summary, reproduction status, who owns what, open questions, next steps, public artifacts, documented commands, caveats and a contact route.
- `handoff_manifest.json`, the same content as machine-readable data, with counts and a record that no command was executed.

The purpose is to pass on **ownership decisions and open questions**. It does not check file hashes (use [release-smoke-check](../release-smoke-check/) for that), score submissions, or compare results (use [result-diff](../result-diff/)).

Stdlib only (tested on Python 3.12). No network access. It never runs the commands in the template; they appear as text, labelled "not run by this tool".

## Quick start

```bash
cd post-contest-handoff
python3 post_contest_handoff.py check examples/fictional_handoff_template.json
python3 post_contest_handoff.py build examples/fictional_handoff_template.json --out my_output
```

The committed result of the second line is in [examples/output/HANDOFF.md](examples/output/HANDOFF.md) and [examples/output/handoff_manifest.json](examples/output/handoff_manifest.json). The example is entirely fictional: the project, people, contest and numbers are invented.

Run the tests with `python3 -m unittest -v test_post_contest_handoff.py`.

## Writing a template

Copy `examples/fictional_handoff_template.json` and replace its contents. Every top-level field is required except `contact`. A list that has nothing to report must be written as `[]`, so that an empty section is a decision and not an omission.

| Field | What to put there |
| --- | --- |
| `template_version` | `1` |
| `project` | `name`, `contest`, `summary` (a few plain sentences), `as_of` (the date the handoff describes, `YYYY-MM-DD`) |
| `contributors` | `id`, `name`, `role` (organizer, entrant, maintainer, reviewer or contributor), `areas`, `active` |
| `artifacts` | public material only: `id`, `kind`, `location` (an `https://` link or a repository-relative path), `visibility` (must be `public`), `description` |
| `commands` | commands a new owner might run: `id`, `purpose`, `command` (one line), `requires` |
| `reproduction` | `status`, `checked_on`, `environment`, `matched`, `not_matched` |
| `ownership` | `id`, `item`, `owner`, `status` (owned, transferred or open), `decision` |
| `open_questions` | `id`, `question`, `blocking`, `suggested_owner` |
| `caveats` | `id`, `text` |
| `next_steps` | `id`, `action`, `owner`, `status` (todo, doing or done) |
| `contact` (optional) | `channel` (issue_tracker, discussion or public_note), `where`. Use a link for the first two; never a personal email address. |

Owners are contributor ids, or `unassigned` for something nobody has taken on yet. An `owned` or `transferred` item must name a real owner.

### Reproduction status

The status must agree with the two lists:

| Status | `matched` | `not_matched` |
| --- | --- | --- |
| `reproduced` | at least one item | empty |
| `partly_reproduced` | at least one item | at least one item |
| `not_reproduced` | empty | at least one item |
| `not_attempted` | empty | empty |

## What the tool checks

**Errors** (the template is refused, nothing is written):

- every required field is present, no unknown fields (a typo in a field name is an error, not silently ignored)
- enumerated values, real calendar dates, and `checked_on` not later than `as_of`
- ids are lowercase, unique within their list, and `unassigned` is reserved
- every owner refers to a contributor or `unassigned`; owned or transferred items have a named owner
- the reproduction status matches its lists (table above)
- text is one line, within length limits, and free of control characters
- only `public` artifacts; locations are `https://` links or relative paths (no `/absolute`, no `..`, no `file:` or `http://`)
- commands are one line and contain no backticks
- privacy guard: text containing an absolute local path (`/home/`, `/Users/`, `/root/`, `C:\`) or an email address is refused

**Warnings** (the handoff is still written; `check --strict` makes them failures):

- a command uses the network, installs packages, deletes recursively or pushes to a remote
- a reproduction was attempted but no commands are documented
- blocking open questions, or open ownership items, exist but no next step is still open

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | valid (and no warnings under `--strict`) |
| 1 | the template is invalid, or has warnings under `--strict` |
| 2 | the tool could not run: unreadable template, bad arguments, output files already exist (add `--force` to overwrite) |

## Limits

- It checks structure and consistency, not truth. Whether the `matched` items really match is for the people who did the comparison to say.
- It does not verify that links resolve or that paths exist in a repository. Run [release-smoke-check](../release-smoke-check/) on the release folder if you need that.
- It is deliberately small: one template, one page, one manifest. If a handoff needs several decisions per item or a history, keep that in the repository's own notes and link to them.
- Only Python 3.12 was tested here.

## Files

- `post_contest_handoff.py`: the tool
- `test_post_contest_handoff.py`: unit tests, including a check that the output in `examples/output/` matches a fresh build
- `examples/fictional_handoff_template.json`: a realistic, fully fictional template
- `examples/output/`: the committed build of that template
