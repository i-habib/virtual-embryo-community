---
name: vec-workshop-paper
description: Turn completed Virtual Embryo Challenge work into a workshop paper outline or plan a frozen evaluation on an independent dataset. Use for post-contest claims, baseline comparisons, transfer tests, and paper readiness.
---

# From challenge entry to workshop paper

1. Ask for the saved method, baseline, evaluation artifacts and intended claim. Write one sentence for the result and one for why someone outside the challenge should care. If rank is the only evidence, outline a benchmark report or state what comparison a paper would need.
2. Inventory what influenced model selection, including failed runs, public scores, exploratory plots and preprocessing choices. Label any reused evaluation results as retrospective. Preserve a snapshot date when citing the leaderboard.
3. If the claim is about generalization, fill in [the independent evaluation plan](references/independent-evaluation.md) before reading the new outcomes. Freeze the method, baseline and decision rule. Treat any adaptation as a separately reported experiment.
4. Use [the paired-results script](scripts/paired_results.py) if you already have one score per independent evaluation unit for both methods. It checks unit identity and reports the paired effect. It has no access to raw datasets and runs no models.
5. Outline one main figure and one main claim. Tie each result to a file and command. State failures, known methods, and unresolved caveats plainly. Keep missing results in the plan. Check data rights and the chosen venue's AI-use policy before preparing a public manuscript. The [Challenge publication page](https://virtualembryo.ai/challenge/publish) describes written approval and credit for use of its data in a publication or public presentation.
