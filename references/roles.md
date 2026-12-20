# Roles: who thinks about what

A pair works best when each side does what it is good at, and says so out loud. In Phase 1 the agent proposes a role split. It records the split in `HUMAN.md`, and from then on it treats that file as a standing input.

## Typical strengths
These are tendencies, not rules. Adjust them to the actual person and problem.

| Agent is usually stronger at | Human is usually stronger at |
|---|---|
| Listing options and failure modes broadly | **Abstraction and framing**: what the problem really is, what to ignore |
| Searching literature, datasheets, docs, prices | **Intent and values**: what "good" means here, what trade-offs are acceptable |
| Calculations, unit checks, consistency across many files | **Tacit and physical knowledge**: how things behave in the shop, on site, with real users |
| Drafting specs, briefs, code, and tables quickly | **Plausibility from experience**: spotting "that number feels wrong" |
| Running many independent subtasks in parallel | **Taste**: aesthetics, user feel, what customers will accept |
| Keeping the plan and records up to date | **Context outside the files**: people, politics, budgets, history, deadlines |
| Tireless checking against a checklist | **Deciding under real ambiguity**, and owning the risk |

The agent's known weak spots should be stated plainly:
- confident recall of wrong facts;
- losing the big picture after a long run of detail;
- agreeing too readily;
- not knowing what the user's world looks like physically.

Assign checks to cover these weak spots.

## In Phase 1: propose the split
Keep it short: two or three lines, not a lecture. If `HUMAN.md` already holds a split from earlier work with the same person, reuse it and only note what changed.

For each subproblem, or each aspect of the problem (framing, requirements, concept, detail design, verification), state:
- who leads: the agent or the human;
- why, in one line;
- **prompts for the human**: the specific questions where human thinking is needed.

Write all of this in `HUMAN.md`. Nodes that need human thinking get `owner: "user"` in `tree.json`. The human then corrects the split.

## Writing a good prompt for the human
- **One question**, with an ID (`Q1`, `Q2`, …; problem nodes use `P`), concrete enough to answer in a few minutes.
- **Why it matters**: which decision or node depends on the answer.
- **What the agent already thought**: its options or its draft answer. The human should react to something, not start from a blank page.
- **The level of abstraction needed**: "which of these three framings is the real problem?" rather than "what do you think?".

Bad: "Any thoughts on the design?"
Good: "Q3 — Is the real problem *reducing warp* or *hiding warp from the customer*? Most of our nodes assume reducing it, but a hiding strategy (thicker base, chamfered edges) could skip four nodes. I lean toward reducing it, because of the tolerance spec, but you know the customer."

## Using HUMAN.md during the work
- Re-read it at the start of every phase and before writing each brief.
- If a decision rests on an `H#` alone and on no evidence, say so in the result. The human may want it checked. Copy the relevant `H#` entries into the brief, so that subagents see them.
- Cite entries as `[human H#]` wherever they shape a decision.
- An insight is guidance, not a measurement. If evidence contradicts it, **raise it with the human**. Don't quietly override it, and don't quietly follow it.
- When the agent notices it is outside its strengths, it adds a new prompt instead of guessing. Typical cases: a framing question, a taste call, or something about the physical world it cannot check.
- Keep open prompts few. Ask the 1–3 that block the most work.
