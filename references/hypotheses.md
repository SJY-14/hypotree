# Writing hypotheses that can fail

Use a hypothesis node only when two things are both true: a claim might be false, and the answer changes what you do next. When the work is clear, make it a `task` and get it done. A plan full of hypotheses and empty of finished tasks does not solve anything.

A hypothesis node is useful only if a result could prove it wrong, and only if each outcome changes what you do next.

## The card
| Field | Good | Bad |
|---|---|---|
| Claim | "Corner lift starts before layer 20" | "Bed adhesion might be an issue" |
| Test | "Print 3 bars; photograph the corners every 5 layers" | "Look into adhesion" |
| Pass | "Lift ≥ 0.2 mm before layer 20 in ≥ 2 of 3 bars" | "It looks lifted" |
| Fail | "No lift before layer 20 in all 3" | (missing) |
| If true / if false | "→ adhesion fixes / → thermal gradient study" | Both outcomes lead to the same next step. That means the test is useless |

## Checks before you accept a hypothesis
1. **Falsifiable.** Could a realistic result make it false? If not, rewrite it or turn it into a `question`.
2. **Decision-relevant.** Do the true and false outcomes lead to different next nodes? If not, drop it.
3. **Criteria fixed in advance.** Write pass and fail before any data exists, and never move them afterwards. If the criteria turn out to be wrong, record that in LOG.md and make a new hypothesis.
4. **Cheapest discriminating test.** Look for something you can do in minutes or hours, such as a calculation, a datasheet check, a quick prototype, or a search, before something that takes days.
5. **Competing hypotheses.** When there are several candidate causes, list them side by side. Look for a test that separates them, not one that only confirms your favourite.
6. **Time box.** Set a cost limit. If you hit it, the verdict is `inconclusive`.

## Inconclusive is a real outcome
Plan for it. If no `inconclusive` path is planned, the default is to stop and re-plan with the user. Usually it leads to one of two things:
- a better test, which becomes a new hypothesis node with tighter criteria, or
- a `decision` node: proceed under the assumption that the claim is true or false, and record the risk.

## Sources of evidence, from strongest to weakest
1. Your own measurement on the real thing
2. Calculation from verified ratings or datasheets, with the inputs cited
3. A published measurement in a comparable setup
4. An expert claim or a vendor claim
5. An analogy or an estimate. Tag these `[estimate — no basis]`. They cannot support a verdict at all. A `[simulated]` result only says what the model predicts.

## Common failure modes
- A "complete" calculation that hides a fudge factor, such as `× 0.5` with no source. Read the actual formula, not just the conclusion.
- A rating used outside its condition: AC versus DC, a 12 V part on a 16.8 V rail, the peak value used as the continuous value.
- Confirmation by the same agent that produced the result. Falsify it independently.
- A substitute part or source that quietly changes the claim, for example "out of stock, so we used the NoIR camera".
