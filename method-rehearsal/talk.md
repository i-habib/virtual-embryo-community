# 12-minute talk: a green check is only as strong as its tolerance

Tool: [result-diff](../result-diff/) in this community repo. It compares a published JSON or CSV result with a reproduced one. Standard library, offline, writes nothing. The demo uses synthetic toy inputs.

Total time: 12:00. Slides: 7. Bring one terminal open in this folder, with `python3 check_answers.py` already run once.

| Time | Slide | Goal |
|---:|---|---|
| 0:00–1:00 | 1. The claim | Say what the tool answers, and what it does not |
| 1:00–2:00 | 2. Why it matters | Give a reason to care in one sentence |
| 2:00–3:30 | 3. What it compares | Show the four rules a reader needs |
| 3:30–5:30 | 4. The tolerance trap, then the live demo | Show a match despite a 45-fold difference |
| 5:30–7:00 | 5. Which file is the reference | Baseline choice |
| 7:00–9:00 | 6. The tempting wrong explanation | "A-001 reproduced" is wrong |
| 9:00–10:30 | 7. What exit 0 does not mean | Scope |
| 10:30–12:00 | Questions | Use [questions.md](questions.md) |

---

## Slide 1. The claim (0:00–1:00)

**On the slide:**

> `result-diff` answers one question: do two result files agree, under tolerances I chose?
> It does not check the method.

**Say:**

"I want to show you one tool and one way it can give a wrong green light. The tool is a comparison of two result files. It is offline and it is short. Its output is a verdict, and a verdict is only as good as the tolerance behind it."

Define the two terms in one sentence each, when they first appear:

- "A **tolerance** is how far apart two numbers may be and still count as equal."
- "An **identity column** is the column that names each row."

---

## Slide 2. Why it matters (1:00–2:00)

**On the slide:**

> A reproduction check that passes for the wrong reason can send a team to the next step with a bad number.

**Say:**

"After a contest, people rerun a published method and compare numbers. The natural question is whether the rerun matches. A check that returns 'match' is easy to trust, so it is worth knowing exactly what 'match' means."

---

## Slide 3. What it compares (2:00–3:30)

**On the slide:** a three-row table.

| Input | Rule | Exit code |
|---|---|---:|
| JSON | Numbers match under the tolerance formula; strings, booleans and nulls match exactly | 0 match, 1 differ, 2 bad input |
| CSV | Rows matched by the identity column; row order ignored; only named numeric columns get a tolerance | same |
| Both | Duplicate keys are reported and not compared | same |

**Say:**

"For numbers, the tool checks whether the gap is at most `abs_tol + rel_tol times the larger value`. Both tolerances default to zero, so the default is an exact comparison. Exit 1 means the files differ, and the report names every difference. Exit 2 means the input could not be read, which is a different problem."

---

## Slide 4. The tolerance trap (3:30–5:30)

**On the slide:**

> published `loss_small` = 2e-08
> reproduced `loss_small` = 9e-07
> `--abs-tol 1e-6` → exit 0

**Say:**

"Run this with `--abs-tol 1e-6`. The tool says MATCH. The gap is 8.8e-07, which is below 1e-6. But the reproduced value is 45 times the published one. An absolute tolerance is a fixed size. On a value of about 1, it is a tight check. On a value of about 1e-8, it accepts almost anything."

Then cut to the terminal.

---

## Live demo (about 1:30, inside slide 4)

**Run, from this folder:**

```bash
python3 demo/run_demo.py
```

**Expected last line:** `Exit 0 accepted a reproduced loss 45 times the reference loss.` Exit code 0.

**Say while it runs:** "The script does three things. It runs the tool with the loose tolerance and shows the exit 0. It computes the relative gap. Then it runs the same pair with `--rel-tol 1e-6` and gets exit 1. The appropriate verdict depends on the scale and the tolerance you can justify."

**If the demo fails on stage:** the output of the three steps is in the script's output block. Do not improvise a new one. Show `python3 check_answers.py` instead, which prints PASS or FAIL for each claim.

---

## Slide 5. Which file is the reference (5:30–7:00)

**On the slide:**

> First file = reference (the author's published result).
> Swapping the files keeps the verdict and flips the labels.

**Say:**

"The first file is the reference. The tool calls it `published`. If you swap the two files, you still get exit 1, but the report now says `missing_in_reproduced` where it used to say `extra_in_reproduced`. That is why the order matters for reading the report.

Use the author's file as the reference. If you compare two of your own runs, you learn whether your method is deterministic. That is a useful check, but it answers a different question."

Show the two commands from [questions.md](questions.md#q1-baseline-choice-which-file-is-the-reference-and-does-the-order-matter) if the room asks.

---

## Slide 6. The tempting wrong explanation (7:00–9:00)

**On the slide:**

> The report only mentions A-002 and 007.
> So A-001 reproduced.
> **Wrong.** A-001 appears twice in the reproduced file. Its rows were not compared.

**Say:**

"The CSV report lists differences in some rows. It is tempting to read the rows that are absent from the list as the rows that passed. That reading is wrong here. `A-001` is duplicated in the reproduced file. The tool reports `duplicate_key_in_reproduced` for it and says its rows are not compared. Nothing was checked for `A-001`, so it is unverified."

Then the mirror case: "Reordered rows are not a failure. The tool ignores row order, and the reordered toy file exits 0."

Run one command to show it:

```bash
cd ../result-diff
python3 result_diff.py fixtures/csv/published.csv fixtures/csv/reproduced_diff.csv --csv --id-column item_id --numeric-column weight --abs-tol 1e-6
```

Point at the `A-001` line in the output.

---

## Slide 7. What exit 0 does not mean (9:00–10:30)

**On the slide:**

> Exit 0 means the two files agree under the tolerances I set.
> It does not say the method is correct, how the numbers were produced, or which tolerance is scientifically right.

**Say:**

"The README says the same thing in its scope section. The tool does not interpret numbers. It does not choose tolerances for you. Tolerances need at least one named numeric column. Choosing them is the person's job, and it should be written down with the check."

---

## Close (10:30–12:00)

**Say:**

"Three things to take away. Check which file is the reference. Read a tolerance as a size, not a number of decimal places. And when a row is missing from the comparison, look for the reason in the report, because a row that is not compared has not passed.

The code and the checks are in the community repo, in `result-diff` and `method-rehearsal`. Everything uses synthetic data."

Then open for questions, using [questions.md](questions.md).

---

## Speaker notes

- Keep every sentence on the slides in plain words. If a sentence needs a definition, define it in the same breath.
- The one slide people will remember is slide 4. Pause after "45 times" before you go to the terminal.
- If someone asks whether relative tolerance is better in all cases: no. For a value that should be exactly zero, a relative tolerance gives no room, and an absolute one is the right tool. Mention this only if asked.
- Stop at 12:00 even if the questions are not finished. Point to `questions.md`.
