# What the VEC pages say about publishing after the contest

Checked December 7, 2026. The official pages address two separate questions. The rules say who owns a method and what organisers may publish. The Terms and the publishing page address permission to use the dataset in a paper or talk. Keep those questions separate when planning a write-up. [Rules, §15](https://virtualembryo.ai/challenge/rules) · [Terms, clause 14](https://virtualembryo.ai/challenge/terms) · [Publish with us](https://virtualembryo.ai/challenge/publish)

| Material | What the official pages say | Question to settle for a specific paper |
| --- | --- | --- |
| Your method, code or models | Teams retain ownership. Organisers get a non-exclusive licence for contest-related uses described in the rules. | Check permissions for any co-authored or third-party material in the release. |
| Challenge dataset | The publishing page requires written approval from Dr. Neil Chi and the data-generating team before using the dataset in a publication or public presentation. Clause 14 specifies acknowledgement and publication credit. | Record which files and uses the approval covers. |
| A score table or leaderboard image | The rules permit organisers to publish scores and leaderboards. The pages reviewed give no example that settles how the dataset approval route applies to an entrant's use of a public score. | Describe the exact figure and where every number came from. Check the scope with the organisers before relying on an interpretation. |
| Your agent trajectory | The rules describe how the organisers handle evidence they receive. | Check separately whether the proposed excerpt includes third-party content, private details, or data that require permission. |

The publishing page asks teams to raise planned papers early. Its request is phrased more broadly than the dataset approval clause. The pages reviewed do not give a turnaround time or say whether a future dataset release changes the approval route. Teams in the EigenLab Yukon category should also check its separate restrictions on P3 materials. [Publish with us](https://virtualembryo.ai/challenge/publish) · [Yukon arrangements, §§5–6](https://virtualembryo.ai/challenge/partner-rules)

## Three examples

- **An architecture diagram you drew.** Record who contributed to the method and the diagram. Read the ownership rules and list any reused third-party software or figures.
- **A results table with your public validation score.** Record the date, split and source of the score. Treat the applicability of the dataset approval clause to that table as an open question.
- **An excerpt from your own agent run.** Identify exactly which turns you want to show. Review the prompts, paths, identifiers, and embedded outputs before sharing the excerpt. Use the organisational evidence-handling rule to understand what happens to the submitted copy.

For each item in a paper, record the material, source link, rights holder, and any permission needed. The table above is a dated reading of the published pages. It does not grant permission or cover venue rules. For a paper outline, see the [workshop-paper skill](../agent-skills/vec-workshop-paper/SKILL.md).

## Recheck the cited wording

The standard-library checker looks for six short phrases in saved official pages. A match indicates the phrase is present. Read the surrounding section to see whether it still supports the guide.

```bash
mkdir -p pages
for p in publish rules terms; do
  curl -fsS -o "pages/$p.html" "https://virtualembryo.ai/challenge/$p"
done
python3 check_sources.py --pages pages
python3 -m unittest discover -s tests
```
