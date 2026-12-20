# Order import takes 24 s — human thinking

_The agent re-reads this file at the start of every phase and before writing any brief._

## Role split
| Area | Agent leads | Human leads | Why |
|---|---|---|---|
| Finding the cause | profiling, reading the code | — | measurable; no judgment needed |
| What "done" means | drafts the checklist | approves it, sets the 2 s target | the target depends on how the script is used |
| Dependencies | — | stdlib-only rule | a deployment constraint the agent cannot see |

## Prompts for the human
- [x] **Q1** — Is 2 s fast enough, or does the target depend on file growth? · decides A1 · draft: 2 s for today's 200k rows → answered H1

## Human insights

### H1 — 2026-12-21
- 2 s is enough; the file grows slowly. "Don't guess where the time goes. Profile it first: last time we 'optimised' the parser and nothing changed."
