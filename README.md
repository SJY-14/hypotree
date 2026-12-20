<p align="center">
  <img src="assets/logo.svg" alt="hypotree" width="520">
</p>

<p align="center">
  <b>An agent skill for solving hard engineering problems together with an AI peer engineer.</b><br>
  Frame the problem, split it into hypotheses, give each piece its own folder, rank the work,<br>
  plan it as a branching tree, and watch progress in a live <code>TREE.html</code>.
</p>

---

## Why

Hard problems don't fail on effort. They fail on structure: the wrong split, the riskiest assumption tested last, a "complete" result that is physically wrong, or a plan nobody can see.

hypotree gives an AI agent a fixed way to work **with** you, the way a good colleague would:

- **Proposes, doesn't just ask.** It drafts 2–3 ways to split the problem, recommends one, and lets you push back.
- **Hypotheses first.** Uncertain claims become falsifiable cards: claim, test, pass/fail criteria, and **what happens next if true or false**.
- **One folder per subproblem.** Each one has a self-contained `BRIEF.md`, so you can hand it straight to a subagent.
- **Prioritized together.** Work is ranked by value, uncertainty, cost, and blocking. The riskiest assumption goes first.
- **The plan is a tree.** Hypothesis and decision nodes branch on true / false / option. Branches not taken stay visible as pruned.
- **Live progress view.** `TREE.html` is a single offline file that shows status, verdicts, evidence links, and what can start right now.
- **Honest numbers.** Every value is tagged measured / cited / user-set / estimate. Unknowns stay `unconfirmed`; they are never guessed.

## How it works

```
frame → decompose → folderize → prioritize → plan tree → execute & track → close
         ↑______________ revise whenever a result surprises you ______________|
```

Each phase ends at a gate: you agree before the agent moves on.

```
my-problem/
├── PROBLEM.md      goal, success criteria, constraints, unknowns, priority table
├── tree.json       the plan (single source of truth)
├── TREE.html       generated progress view (open in any browser)
├── LOG.md          decisions, disagreements, surprises
└── problems/
    ├── P01-bed-adhesion/   BRIEF.md · NOTES.md · results/
    └── P02-thermal-gradient/
```

## Install

hypotree follows the [Agent Skills](https://agentskills.io) format: a folder with a `SKILL.md`. Copy or clone it into your agent's skills directory.

```bash
# Claude Code (personal skills)
git clone https://github.com/SJY-14/hypotree ~/.claude/skills/hypotree

# any other Agent-Skills-compatible agent: clone into its skills folder
```

Then start a conversation with a problem, for example: *"Let's use hypotree on why our printed brackets crack at the boss."*

The helper script needs only Python 3.8+ and no other packages:

```bash
python3 scripts/hypotree.py init  ./my-problem --title "Brackets crack at the boss"
python3 scripts/hypotree.py add   ./my-problem --id P01 --slug layer-adhesion \
        --title "Cracks start at a layer line" --kind hypothesis
python3 scripts/hypotree.py validate ./my-problem   # schema, branches, verdicts, missing briefs
python3 scripts/hypotree.py ready    ./my-problem   # what can start now (in parallel)
python3 scripts/hypotree.py render   ./my-problem   # writes TREE.html
```

## What's inside

| Path | Purpose |
|---|---|
| `SKILL.md` | The workflow the agent follows |
| `references/tree-schema.md` | `tree.json` fields and validation rules |
| `references/hypotheses.md` | Writing hypotheses that can fail |
| `references/peer-protocol.md` | How to propose, disagree, and report as a peer |
| `references/delegation.md` | Briefs, parallel subagents, verifying results |
| `templates/` | `PROBLEM.md`, `BRIEF.md`, the hypothesis brief, `LOG.md` |
| `scripts/hypotree.py` | `init` · `add` · `validate` · `ready` · `status` · `render` |
| `assets/tree_template.html` | The offline tree viewer |

## Principles

1. **The user owns the decisions; the agent makes them well posed.**
2. **Test the riskiest assumption first, with the cheapest discriminating test.**
3. **Fix the pass/fail criteria before you see the data.**
4. **"Complete" is not "correct."** Check results against real ratings, units, and limits.
5. **Don't certify your own work.** Have important results falsified independently.
6. **Never fill an unknown with a plausible value.**

## License

MIT
