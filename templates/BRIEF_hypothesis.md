# {{ID}} — {{TITLE}}

- **Kind:** hypothesis
- **Folder:** `{{FOLDER}}/`
- **Write results to:** `{{FOLDER}}/results/`
- **May also modify:** _none_
- **Covers acceptance items:** {{COVERS}}

This brief must stand on its own. Anyone who reads only this file should be able to run the test.

## Claim
A statement that a result could prove false.

## Why it matters
What changes in the plan if this claim is true, and what changes if it is false.

| Verdict | What we do next |
|---|---|
| true | |
| false | |
| inconclusive | |

## Test
The cheapest test that can tell true from false. Name the method, the setup, and the sample size.

## Judging criteria
Fix these **before** running the test. Do not move them afterwards.
- **Pass (true) if:**
- **Fail (false) if:**
- **Inconclusive if:**

## Human insights that apply
Copy the relevant `H#` entries from `HUMAN.md` here. Treat them as guidance; if your evidence contradicts one, report it.

## Inputs
Files, data, and earlier results, with their paths.

## Sources and fact checks
Open every source you rely on. Quote the exact text, with its conditions and footnotes, and save a copy under `results/sources/` when possible. Recalled facts are `[model knowledge — unverified]` until checked, and script or simulation output is `[simulated]`. Neither one decides the verdict on its own.

## Cost / time box
Spend at most this much. If the limit is reached, stop and report "inconclusive" together with what you learned.

## Report back
1. The verdict: true, false, or inconclusive.
2. A one- or two-sentence summary.
3. Evidence files under `results/`.
4. Threats to validity. What could make this result wrong?

## Do not
- Do not change the judging criteria after you see the data.
- Do not edit files outside this folder, except those listed under "May also modify".
- Do not invent numbers or sources.
