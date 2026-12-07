# Worked rebuttal for an archive-based workshop claim

The reviewer questions below are fictional. The public leaderboard captures
and the counts are real. The exercise is to revise the claim after each
objection and name the evidence that supports the revision.

## Initial claim

“Participation fell from 436 to 23 teams when the test phase opened.”

## Reviewer 1 asks whether the denominator stayed the same

**Response.** It changed. The October 27 response includes teams with a
score on a validation board. The October 28 response uses test boards.
The archive does not track registrants or how many people were active.

**Revision.** “On October 27 the saved validation response contained 436
rows. On October 28 the saved test response contained 23 rows. Because
the split changed, the two counts cannot measure a change in participation.”

**Evidence.** [October 27 response](../leaderboard-anatomy/snapshots/2026-10-27/overall.json)
and [October 28 response](../leaderboard-anatomy/snapshots/2026-10-28/overall.json).
Run the included verifier to check the split and both row counts.

## Reviewer 2 asks whether these are scores on the same board

**Response.** The original description treated an overall row as a score
on a specific board. It can instead hold scores for several boards or omit
some boards. In the second capture, 17 of the 23 rows have a T1 test score.

**Revision.** Change the result label to “Rows in the captured overall
response.” If reporting the T1 statistic, label it “17 rows with a T1 test
score” and give the capture date.

**Evidence.** In the second response, check the number of rows whose
board map contains a non-null `T1:test` value.

## Reviewer 3 asks for the count exactly at the switch

**Response.** The saved files bracket the change. Their timestamps tell us
when the response was last updated, and the archive has only one capture
per day. We cannot recover the count at the switch from these inputs.

**Revision.** Say “first saved test capture.” Keep the public timeline as
the source for the scheduled switch, separate from the captures.

**Evidence.** [Challenge timeline](https://virtualembryo.ai/challenge/timeline)
and [snapshot coverage](../snapshot-coverage/).

## Verify the numeric claims

From the repository root, run `python3 workshop-rebuttal-example/verify.py`.
