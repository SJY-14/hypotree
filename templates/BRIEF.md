# {{ID}} — {{TITLE}}

- **Kind:** {{KIND}}
- **Folder:** `{{FOLDER}}/`
- **Write results to:** `{{FOLDER}}/results/`
- **May also modify:** _none_ (list here any files outside this folder that this node delivers, e.g. `src/foo.py`, `cad/part.step`)
- **Covers acceptance items:** {{COVERS}}

This brief must stand on its own. Anyone who reads only this file should be able to do the work.

## Context
Why this subproblem exists, and how it serves the goal. Give only what is needed.

## Human insights that apply
Copy the relevant `H#` entries from `HUMAN.md` here. Treat them as guidance; if your evidence contradicts one, report it.

## Inputs
Files, data, and earlier results, with their paths.

## Task
The exact question to answer, or the thing to design, build, or measure.

## Method
How to do it. Name the tools, sources, and steps.

## Done when
- [ ] Concrete, checkable criteria.
- [ ] Every number the result depends on is `[measured]` or `[cited]` (or a `[user-set]` requirement). A result that rests on `[estimate]`, `[model knowledge — unverified]`, `[user-reported]`, or `[simulated]` values is **not done**. Report it as blocked, with what would confirm those values.
- [ ] Items you could not confirm are listed as `unconfirmed`, together with what would confirm them. Do not guess.

## Sources and fact checks
For every fact this work depends on (rating, formula, API behaviour, price, standard clause):
- Open the source. Save a copy (PDF or page snapshot) under `results/sources/` when you can. Write down the URL or path, quote the exact sentence or table row **together with its conditions and footnotes**, and note the date you read it.
- Anything you only remember is `[model knowledge — unverified]`. Check it before you rely on it.
- Recompute the key numbers yourself. Check units and operating conditions.
- Script or simulation output is `[simulated]`. It is not a measurement.

## Report back
1. A one- or two-sentence summary. It goes into `result.summary` in `tree.json`.
2. A list of evidence files under `results/`, including the source quotes for every fact you used.
3. Anything surprising that might change the plan.

## Do not
- Do not edit files outside this folder, except those listed under "May also modify".
- Do not invent numbers, part numbers, prices, or sources.
- Do not declare it done until every "Done when" box is checked.
