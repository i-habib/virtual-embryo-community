# Handoff: fgs, a fictional grid solver

*Example Grid Challenge 2026 (fictional contest, invented for this example). As of 2026-09-30. Written by post-contest-handoff 0.1.0. No command in this document was run.*

## Summary

A made-up numeric package that solves a two-dimensional heat equation on a grid, used here only to show the handoff format. The contest scored grid errors and iteration counts for three submitted preconditioners. The contest has closed; the maintainer is handing the repository to a new owner and listing what is still open.

## Reproduction status

**Partly reproduced**, checked on 2026-09-28.

Environment: One reviewer laptop, Python 3.11, numpy 1.26 (placeholder values for this example)

Matched:

- Table 1 (grid error): within 1e-3 of the published value at all four grid sizes
- Table 3 (iteration counts for the baseline solver): exact match

Did not match:

- Table 2 (wall-clock time): not compared, because timings depend on the machine
- Table 4 (preconditioner A, 12 iterations published, 14 observed): not reproduced; see question q-1

## Ownership decisions

| Item | Owner | Status | Decision |
| --- | --- | --- | --- |
| Release tags and package uploads | maint-a | owned | Maintainer A keeps release rights. No change. |
| Scoring rules script | unassigned | open | Organizer B has left the project. Nobody has taken over the scoring script yet. |
| Preconditioner A experiment branch | entrant-c | transferred | Entrant C agreed to keep the branch and the experiment notes. |

## Open questions

- **Blocking** (q-1): Does preconditioner A need 12 or 14 iterations on the reference machine, or is the difference caused by the BLAS build? Suggested owner: entrant-c.
- **Blocking** (q-2): Who approves changes to the scoring script now that the contest has closed? Suggested owner: unassigned.
- **Not blocking** (q-3): Should the timing table be left out of the public report? Suggested owner: maint-a.

## Next steps

| Status | Owner | Action |
| --- | --- | --- |
| todo | entrant-c | Ask Entrant C to rerun the iteration count on the reference BLAS build (q-1). |
| todo | maint-a | Decide who maintains the scoring script (q-2). |
| done | maint-a | Record the commit hash that produced Table 3 in the report header. |

## Public artifacts

- **code**: Solver source at the tagged release v1.2.0. [https://example.org/fgs/tree/v1.2.0](https://example.org/fgs/tree/v1.2.0)
- **report**: Reproduction tables written by the release script. `reports/tables_v1.2.0.md`
- **config**: The 32 by 32 demo grid used by the first command below. `configs/demo_grid.json`

## Commands (documented only; not run by this tool)

### run-demo: Solve the 32 by 32 demo grid

Requires: Python 3.10 or later, numpy

```sh
python -m fgs.solve --config configs/demo_grid.json --out out/demo.json
```

### run-tests: Run the unit tests

Requires: pytest

```sh
python -m pytest -q
```

### rebuild-tables: Regenerate the reproduction tables from a finished run

Requires: a completed run in out/

```sh
python scripts/make_tables.py --runs out/ --out reports/
```

## Caveats

- Only one machine was used for reproduction, so timings cannot be compared across machines.
- The demo grid is 32 by 32. Results at the production grid sizes were not checked.

## Contributors

- **Maintainer A** (maintainer, active): solver core, release tags
- **Organizer B** (organizer, inactive): scoring rules
- **Entrant C** (entrant, active): preconditioner A experiments

## Contact route

issue tracker: https://example.org/fgs/issues
