# Test-phase switchover checklist

This checklist is an archive of the October 14 plan. The competition has closed.
The corrected dates below are from the [official timeline](https://virtualembryo.ai/challenge/timeline)
and [rules](https://virtualembryo.ai/challenge/rules), checked December 7, 2026.

[Corrected visual timeline](official-workflow.html) · [Original October plan](https://github.com/i-habib/virtual-embryo-community/blob/bc106bcf72e52d271da950f698e0ddbac8935094/test-phase-switchover/README.md)

## Verified timeline corrections

| Milestone | October 14 guide | Final schedule |
| --- | --- | --- |
| P3 opens and P2 standings freeze | October 20 | October 27, 09:00 Pacific (16:00 UTC) |
| Final submissions, nominations and evidence due | December 2 | November 25, 23:59 AoE. This is November 26, 11:59 UTC. The change was announced November 16. |
| Official evaluation starts | December 4 | November 26 |
| Winners announced at NeurIPS | December 11 | December 12 |

The final rules also clarify that eligible participants had to opt in to P2
validation answers during P3. Opting in ended P2 submissions. The scored
attempt limit applied per board, and a separate daily upload limit applied.

The community archive shows the last P2 capture on October 27, the first P3
capture on October 28, and the first closed capture on November 26. These
are observations at capture time. See the [snapshot coverage](../snapshot-coverage/)
before using the archive as a daily series.

## What was read

- Official pages, read 7 Dec 2026: [overview](https://virtualembryo.ai/challenge), [rules](https://virtualembryo.ai/challenge/rules), [timeline](https://virtualembryo.ai/challenge/timeline), [FAQ](https://virtualembryo.ai/challenge/faq), [data](https://virtualembryo.ai/challenge/data), [tasks](https://virtualembryo.ai/challenge/tasks), [evaluation](https://virtualembryo.ai/challenge/evaluation), [panels/index.json](https://virtualembryo.ai/challenge/panels/index.json).
- The 14 Oct reading had found the overview page at HTTP 404. On 7 Dec it returned 200.
- Community sources (not official): the tools linked below. Where they make a claim about the rules, the official pages were checked instead.

## Test targets

| Task | Test target | Source |
|---|---|---|
| T1 | E12.5, ranked on a hidden E12.5 (extrapolation) | [tasks](https://virtualembryo.ai/challenge/tasks) |
| T2 embryo | E7.75 (interpolation), the only interpolation test | [tasks](https://virtualembryo.ai/challenge/tasks), [data](https://virtualembryo.ai/challenge/data) |
| T2 heart | E12.5 (extrapolation). Heart E8.5 is validation only, not a test | [tasks](https://virtualembryo.ai/challenge/tasks), [data](https://virtualembryo.ai/challenge/data) |
| T3 | Beta-catenin knockout at E8.75, "the hidden test" | [tasks](https://virtualembryo.ai/challenge/tasks) |

## Checklist (14 Oct plan, with corrections)

### Preparation, to 26 Oct (historical)

- [ ] Follow the rules watch: https://github.com/xxx12e/vec-community-kit/tree/main/vec_rules_watch (community tool; the organisers' pages stay authoritative).
- [ ] Pin the scorer version with [../scorer-versions/](../scorer-versions/). Official text does not name the scorer version the leaderboard runs. The scorer-versions README states that "the version the leaderboard itself runs is not published."
- [ ] Set up the external-source disclosure process with [../data-safety/](../data-safety/). Rules section 10: "Every external source must be disclosed with the submission."

**Correction (7 Dec):** the 14 Oct plan had this window end on 19 Oct. The P3 opening is now 27 Oct.

### Day 0: P3 opens, 27 Oct 2026 (originally planned as 20 Oct)

- [ ] ~~Validation answers are released. Tasks page: "At the start of the final phase the validation answers are released for every task".~~ **Correction (7 Dec):** this quote does not appear in the live tasks page. The live text is "During P3, eligible participants can explicitly request the P2 validation answers for model development." Opting in ends P2 submissions permanently, and it consumes no P3 attempt (rules §10, §11). Rescoring your own history with [../history-rescore/](../history-rescore/) is possible only after opt-in. Rules section 10: "Returned scores may be used to choose among predictions, not to compute them."
- [ ] ~~Validation data becomes training material. Data page: "At the final test phase the validation stages are released too".~~ **Correction (7 Dec):** this quote does not appear in the live data page. The live rules say the P2 validation files obtained through opt-in are "a specific exception to the held-out-data restrictions ... solely for preparing P3 predictions after access is granted." The exception does not extend to other external data.
- [ ] ~~Test inputs are released without labels. Timeline: "The test inputs are released without their labels ... the test answers never are."~~ **Correction (7 Dec):** this quote is not on the live timeline. The data page says test "ground truth is never released." Whether test inputs are downloadable is not stated on the pages read.
- [ ] Test leaderboard opens. **Correction (7 Dec):** the default leaderboard becomes "Test (P3)", and a separate Frozen P2 board preserves the standings from the opening cutoff (rules §11). Run `python check_test_contract.py --list` in this folder. It now shows the four test keys listed in the evidence table.
- [ ] Re-check each test board's cell bounds. Data page: "Machine-readable index, including cell limits and the required obsm keys: index.json." **Correction (7 Dec):** the live index already gives bounds for the test boards, for example `T1:test` 638 to 5,118 cells.

### Opening week (originally 20 to 27 Oct, now the first week after 27 Oct)

- [ ] Check every candidate file locally against its test board: `python check_test_contract.py PRED.h5ad BOARD_KEY`. Rules section 11: "Format checks are unlimited in every phase and spend nothing." The checker does not replace the organisers' upload check or scorer.
- [ ] Freeze the candidate files with checksums before the first upload, using [random-guy-05/vec-p3-freeze](https://github.com/random-guy-05/vec-toolkit/tree/bc2e0e5b3e7ff7700712650b7a9f47dc0b80a2fd/tools/p3-freeze) (community tool). Rules section 11: "Each is scored and published when it is made, and cannot be withdrawn."
- [ ] Choose the two official files per board. Rules section 11: "2 official submissions per board, for the whole phase rather than per day." **Conflict (7 Dec):** the overview page says "up to two official test submissions per task". Rules section 11 governs; ask the organisers. How the captain designates a file: Not stated; ask the organisers.
- [ ] Confirm what feedback a P3 submission returns. The overview says teams "receive no biological performance feedback before designating up to two official test submissions per task". Rules section 11 says each submission is "scored and published when it is made". Whether a per-metric breakdown is returned: Not stated; ask the organisers.
- [ ] Check each external source against the test target windows (table below), using [../data-safety/](../data-safety/) for the mechanical checks. Ask the organisers about any source that the tool returns as ASK_ORGANIZERS.
- [ ] Decide the track before the deadline. Rules section 8: "A captain may change track before the final deadline. Doing so retires every score the team has earned."
- [ ] Before publishing any result, note the approval requirement. FAQ: "any use of the data in a publication or public presentation must receive prior approval from Dr. Neil Chi and the data-generating team."

**Correction (7 Dec):** there is no separate "first week" window on the live pages. The per-board limit runs for the whole phase.

### Before the deadline (originally "until 2 Dec 2026"; now closed)

- [ ] ~~Final submissions are due on 2 December 2026.~~ **Correction (7 Dec):** final submissions were due **25 Nov 2026 at 23:59 AoE**, which is 26 Nov 11:59 UTC. The timeline says this was "Moved forward from 2 December, with notice given on 16 November." Rules section 17 says "a deadline is never brought forward without notice", and the notice was given. The timeline's own words: "The last moment a submission can be made, a final entry nominated, or Agent Team evidence attached. Nothing after this counts, in either track."
- [ ] Keep your own copy of every upload with its checksum. Rules section 12: "Keep your own copy of everything you submit." Also: "Do not leave a final submission to the last hour of a deadline."
- [ ] Agent Team entries: a submission is held until at least two distinct kinds of evidence are attached, one of them the trajectory (rules section 9). "A final entry nominated for prizes must carry its evidence." **Correction (7 Dec):** the evidence deadline is the same 25 Nov 23:59 AoE deadline, per the timeline. It is no longer "not stated".
- [ ] Agent Team entries: state the framework and the model string actually run with each submission (rules section 9).
- [ ] Rescoring: FAQ says "after a phase closes the board is fixed". **Correction (7 Dec):** the phase has closed.
- [ ] Daily limits in the final phase. **Correction (7 Dec):** the earlier line "none beyond the per-board total" is wrong. Rules section 11 says "every upload counts toward a separate daily upload limit, which exists to bound storage rather than to limit scoring." The number is not stated. A single prediction file may not exceed 1200 MB (rules section 11).

### After the deadline

- [ ] ~~4 December 2026: official evaluation starts on the hidden test sets.~~ **Correction (7 Dec):** evaluation started **26 Nov 2026**, per the timeline. Agent Team entries are checked against the evidence attached to them.
- [ ] ~~11 December 2026: winners announced at NeurIPS.~~ **Correction (7 Dec):** winners are announced at NeurIPS on **12 December 2026** (rules §14; timeline). Rules section 13: "Final rankings are determined by the hidden test sets, not by the development leaderboard."
- [ ] Winners: a written method report within 14 days of notification (rules section 15). Winners may be asked for code or documentation to reproduce the result (rules section 14).

## Historical external-data notes

For an archived copy of the October notes, use the original plan linked
above. The official [rules](https://virtualembryo.ai/challenge/rules) are the
reference for eligibility.

## Related tools

- [../history-rescore/](../history-rescore/): rescores your submitted files locally once the validation answers are out.
- [../scorer-versions/](../scorer-versions/): identifies which veckit scorer code is installed. Pin the version you use.
- [../data-safety/](../data-safety/): checks external sources against the rules' stage windows and renders the disclosure text.
- [check_test_contract.py](check_test_contract.py) (this folder): re-checks a prediction against any board in index.json. Tests: `python -m pytest -q` in this folder.
- Community validators, which do more than this checker: [vec_submit_check](https://github.com/xxx12e/vec-community-kit/tree/main/vec_submit_check) in xxx12e/vec-community-kit, and [gh-dv-openclaw/vec-submit-check](https://github.com/gh-dv-openclaw/vec-submit-check). Both check the log1p(CP10k) scale that the checker here does not.
- [random-guy-05/vec-splitforge](https://github.com/random-guy-05/vec-toolkit/tree/bc2e0e5b3e7ff7700712650b7a9f47dc0b80a2fd/tools/splitforge): builds pseudo-validation splits with a P3 preview mode. Its P3 windows are its author's reading, not official text.
- [random-guy-05/vec-p3-freeze](https://github.com/random-guy-05/vec-toolkit/tree/bc2e0e5b3e7ff7700712650b7a9f47dc0b80a2fd/tools/p3-freeze): freezes candidate files with checksums and manages the two slots per board.
- [xxx12e/vec-community-kit](https://github.com/xxx12e/vec-community-kit): tutorial section 11 covers the final-phase changes and the held-out-list question in more detail.

## Open questions in the historical record

The official pages discussed the limit per board and the evidence deadline.
They did not specify every detail of the nomination flow or whether the
score response included a per-metric breakdown. The archived guide does
not infer those details.
