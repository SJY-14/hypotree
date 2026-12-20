# Verification: the checklist and knowledge checks

Two things keep a "solved" problem honest:
1. an **acceptance checklist** written before the work starts;
2. **knowledge checks** that stop hallucinated or outdated facts from getting into the result.

## 1. Acceptance checklist

The checklist lives in `tree.json` → `acceptance`. `render` copies it to `CHECKLIST.md`.

```json
"acceptance": [
  { "id": "A1",
    "criterion": "Part survives 10 000 load cycles at 50 N without a crack",
    "verify": "Cycle test on 3 printed samples; photos + counter log in problems/P04-fatigue/results/",
    "verifier": "user",
    "status": "open" }
]
```

### Writing good items
- **Judgeable by a third party.** "Works well" fails this test; "≤ 0.3 mm deviation on the 120 mm bar" passes.
- **Say how it will be verified, and with what evidence**, before the work starts. If you can't say how you would check an item, it isn't a criterion yet.
- **Cover what "looks done" usually hides:**
  - edge cases
  - safety and failure behaviour
  - interfaces between parts
  - limits under real conditions
  - cost and lead time
  - whether it can be reproduced from the files alone
- **Pick the verifier.** Prefer someone other than the one who did the work: the user, a different model, or a fresh subagent.
- **Size.** Match the item count to the problem size (S: 3–5, M: 5–10, L: 10–15). If you have more, group them. If you have fewer than 3, you are probably missing failure modes.

### Rules
- The checklist is **locked** at the end of Phase 0. If you need to change it, log the change and the reason in LOG.md. Never relax a criterion just to pass.
- Every item is covered by at least one node (`covers`). `validate` warns when an item is uncovered.
- Status is one of:
  - `open`
  - `pass`: needs `evidence`
  - `fail`
  - `waived`: needs a `note` and the user's approval logged in LOG.md
- The root cannot be `done` while any item is `open` or `fail`.

## 2. Knowledge checks (anti-hallucination)

Models state wrong things fluently. Treat your own recall as a lead to follow up, not as evidence.

| Origin tag | Meaning | Can it close a checklist item? |
|---|---|---|
| `[measured]` | measured on the real thing; the log or photo is in `results/` | yes |
| `[cited: …]` | a source that was **opened and read**: URL or path, an exact quote with its conditions and footnotes, the access date; a saved copy under `results/sources/` when possible | yes, after the reference check |
| `[simulated]` | output of a model, script, or simulation we ran | only for claims about the model itself; never as a measurement of the world |
| `[user-set]` | a requirement or decision by the user | yes, as a requirement; never as a fact about the world |
| `[user-reported]` | the user states something about the world ("the bus never drops below 11.5 V") | **no**, until it is measured or cited; ask whether it should be checked |
| `[model knowledge — unverified]` | recalled, not checked | **no** |
| `[estimate — no basis]` | a placeholder | **no** |

`hypotree.py status` counts the untagged-for-evidence mentions (`[model knowledge …]`, `[estimate …]`, `[user-reported …]`, `unconfirmed`) per file. From phase 5 on, `validate` warns about each one. Mentions written inside backticks, as in these docs, are not counted.

### Reference check: for each fact the result depends on, including facts behind verdicts that pruned branches
1. **Open the source.** Do not cite from memory. Check that the URL or document exists.
2. **Confirm it says what you claim.** Copy the exact sentence or table row into the evidence.
3. **Check the conditions.** Look at the version or date, units, test conditions, region or market, and AC vs DC or continuous vs peak.
4. **Prefer primary sources.** In order:
   - datasheets, standards, and official documentation
   - peer-reviewed papers
   - vendor pages
   - blog posts and forum answers, which serve only as leads
5. **Cross-check every load-bearing number**, meaning every number the conclusion depends on, against a second independent source or by recomputing it from primary data. Checking one sample number is not enough.
6. **Where you could not check something, say so.** List it as `unconfirmed`, together with what would confirm it.

### Calculation checks
- Recompute every key result yourself from its inputs.
- Look for constants or factors that have no source: safety factors, efficiencies, derating, "×0.5".
- Check units and the order of magnitude. Look at the boundary cases too: zero load, maximum load, and the lowest supply voltage.
- Make sure each rating fits the way the part is actually used. Examples: coil voltage against the real supply rail, continuous current against the real load.

### Code and API checks
- Check the library version and read the current documentation before you rely on a function, flag, or default.
- Run the code. Claimed behaviour that has never been executed is not evidence.

## 3. Independent falsification

These steps need review by someone other than the producer. How much review each size needs is set in the size table in SKILL.md.
- a verdict that prunes branches;
- a step that is costly or cannot be undone, at **every** size;
- the final checklist pass.

**Who reviews.** Prefer a **different model family**, or the user. A fresh subagent of the same model shares the same blind spots. Use one only when nothing else is available, and record that in `LOG.md`.

**How.**
- Give the reviewer the brief, the outputs, and the checklist.
- Ask: *"What here is wrong, unsupported, or physically impossible?"*
- The reviewer must **re-open the cited sources itself**. It must also challenge the brief's premises, not only the outputs.
- Then check every load-bearing claim the reviewer makes, because reviewers hallucinate too.

**Decisions.** Falsify the analysis you present before the user chooses. Don't put the user's choice itself up for review.
