<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo.svg" alt="hypotree" width="520">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/SJY-14/hypotree/actions/workflows/tests.yml"><img src="https://github.com/SJY-14/hypotree/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/format-Agent%20Skill%20(SKILL.md)-14213d" alt="Agent Skill">
  <img src="https://img.shields.io/badge/python-3.9%2B%20stdlib%20only-2bb673" alt="Python 3.9+">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-fca311" alt="MIT"></a>
</p>

<p align="center"><b>Solve hard engineering problems with an AI peer engineer: checklist first, split into folders, test the risky guesses, finish with evidence.</b></p>

## TL;DR

**What it does.** You bring a messy problem. The agent works through it with you like a colleague would:
1. It writes down **how "done" will be proven**, before any work starts.
2. It **splits** the problem into small pieces, each in its own readable folder, and tells you what it plans to **skip**.
3. Where the next step depends on an unknown, it adds a **hypothesis that branches**. The result picks the branch, and the dead branch is pruned.
4. It **finishes** the work, in parallel workers when Orca, herdr, or subagents are available. Every fact must be measured or come from a source someone opened; nothing is invented.
5. You follow it all in **one offline `TREE.html`**.

**How to use it.**
```bash
git clone https://github.com/SJY-14/hypotree ~/.claude/skills/hypotree   # or any Agent Skills folder
```
Then tell your agent: *"Use hypotree on: our printed brackets crack at the screw boss."* You answer a few questions and approve the plan. The agent does the rest, and asks again only when a result changes the plan or when it is time to confirm "done".

<p align="center">
  <img src="docs/concept.svg" alt="The flow (frame, split, triage, plan tree, execute, verify) with human approval points, the workspace files, and a branching plan tree" width="900">
</p>

<p align="center">
  <img src="docs/overview.png" alt="Overview tab of TREE.html" width="900"><br>
  <sub><b>TREE.html → Overview</b>: the problem, status, phase, progress, the "done" checklist, and the key concepts on one page. The <b>Tree</b> tab shows the branching plan.</sub>
</p>

---

## Why

Hard problems usually fail for one of these reasons:
- the problem was split the wrong way;
- the riskiest assumption was tested last;
- a confident "fact" turned out to be made up;
- a "complete" result was physically wrong;
- nobody wrote down how "done" would be proven.

None of these is a lack of effort.

hypotree gives an AI agent a fixed way to work **with** you, the way a good colleague would:

- **Checklist before solving.** Acceptance criteria are written and locked up front. Each one says how it will be verified and what evidence it needs. The problem isn't "solved" until each item passes, checked by someone other than whoever did the work.
- **Proposes, doesn't just ask.** The agent drafts 2–3 ways to split the problem, recommends one, and lets you push back.
- **Plays to both strengths.** The agent says where it is strong (breadth, search, calculation, consistency, parallel work) and where you are (abstraction, intent, tacit knowledge, taste, judgment). It asks you concrete questions in those areas, and offers a draft answer for each one. Your answers are kept in `HUMAN.md`, which the agent re-reads in every phase and passes to subagents.
- **One readable folder per subproblem.** Folders are named `P03-design-fillet-boss-root` (`<ID>-<kind>-<what>`). `problems/INDEX.md` lists them all in tree order. Each folder holds a self-contained `BRIEF.md`, so it can go straight to a subagent.
- **Orchestrates workers for you.** If **Orca**, **herdr**, or a native subagent tool is available, the agent proposes an execution plan once (which nodes run in parallel, where, and which other model falsifies the results). After that it dispatches the startable nodes itself. Workers get a `HANDOFF.md` and answer with a `REPORT.md`. The coordinator checks the evidence before recording anything, and it is the only one that writes the plan.
- **Triage like an engineer.** Every piece is marked `now`, `later`, or `skip`. Each skip states the risk you accept.
- **A plan shaped like a tree.** Most nodes are plain tasks that get finished. Where something is genuinely unknown, a hypothesis or decision node branches on true / false / option. Branches that aren't taken stay visible.
- **Anti-hallucination.** Every fact carries an origin tag. Only facts that were **measured**, or **cited** from a source someone actually opened and quoted, count as evidence. These tags never close a checklist item: simulated, user-reported, model-knowledge, estimate. Every load-bearing number is recomputed. Important verdicts and every costly step get falsified independently, preferably by a different model family. `status` reports the unverified mentions left in each file.
- **Live progress view.** `TREE.html` is one offline file with two tabs. **Overview** summarizes the whole effort on one page: the definition, key concepts, phase, progress, checklist, triage, your open prompts and insights, and recent decisions. **Tree** shows the branching plan with status, verdicts, and evidence links.

## See it in action

A complete, real run lives in [`examples/slow-csv-import`](examples/slow-csv-import). A script took **23.86 s**. The obvious guess was "CSV parsing is slow", and the hypothesis tree **rejected** it: parsing was 1.2 % of the time. The tree pruned that branch, and the real cause (a list lookup inside the loop) was fixed in one line. Final time: **0.23 s**, with byte-identical output and every checklist item backed by an evidence file.

<p align="center">
  <img src="docs/tree.png" alt="Tree tab: hypothesis P01 with verdict false, pruned true-branch, details panel" width="880"><br>
  <sub><b>Tree</b> tab: P01's verdict was <i>false</i>, so the "faster parser" branch was pruned automatically. The side panel shows the claim, the pass/fail criteria fixed in advance, the result, and the evidence links.</sub>
</p>

Read the [condensed conversation](examples/slow-csv-import/CONVERSATION.md) to see where the human stepped in.

## How it works

```
frame + acceptance checklist → decompose → triage → plan tree → execute → verify → close
                    ↑_________ re-plan when a result contradicts the plan _________|
```

The agent sizes the problem first: **S** (hours), **M** (days), or **L** (weeks). The size sets how many gates there are, how many questions you are asked, and how heavy verification is, so a small problem stays light. For size M, planning (frame → plan tree) and the final verification are gated: you agree before the agent moves on. Execution runs on its own, and stops only when a result contradicts the plan, a decision is needed, or the budget runs out.

```
my-problem/
├── PROBLEM.md      goal, constraints, sourced facts, unknowns, triage
├── tree.json       the plan + acceptance checklist (single source of truth)
├── TREE.html       generated progress view (open in any browser)
├── CHECKLIST.md    generated acceptance checklist with evidence
├── HUMAN.md        role split, prompts for you, your insights (re-read every phase)
├── LOG.md          decisions, disagreements, surprises
└── problems/
    ├── INDEX.md                        generated: every subproblem, its folder, status, worker
    ├── P01-hyp-time-spent-parsing-csv/ BRIEF.md · NOTES.md · results/
    └── P03-build-make-active-customer-lookup-constant/
```

Folders are named `<ID>-<kind>-<what>`, built automatically from each node's title.

## Install

hypotree follows the [Agent Skills](https://agentskills.io) format: a folder with a `SKILL.md`. Copy or clone it into your agent's skills directory.

```bash
# Claude Code (personal skills)
git clone https://github.com/SJY-14/hypotree ~/.claude/skills/hypotree

# any other Agent-Skills-compatible agent: clone into its skills folder
```

Then start a conversation with a problem, for example: *"Let's use hypotree on why our printed brackets crack at the boss."*

The helper script needs only Python 3.9+ and no packages. Agents call it by its full path, `<skill>/scripts/hypotree.py`:

```bash
H=~/.claude/skills/hypotree/scripts/hypotree.py
python3 $H init     ./hypotree/brackets --title "Brackets crack at the boss" --size M
python3 $H accept   ./hypotree/brackets A1 criterion="No crack after 10k cycles at 50 N" verify="cycle rig log + photos" verifier=user
python3 $H add      ./hypotree/brackets --id P01 --title "Cracks start at a layer line" \
                    --kind hypothesis --triage now --owner subagent
python3 $H set      ./hypotree/brackets P01 status=done verdict=false summary="Origins in bulk (3/3)"   # prunes the 'true' branch
python3 $H status   ./hypotree/brackets   # progress, open checklist items, what needs you, unverified mentions
python3 $H ready    ./hypotree/brackets   # what can start now, in parallel
```

`set`, `accept`, `meta`, and `add` save, validate, and re-render `TREE.html` and `CHECKLIST.md` on every call. Tests: `python3 -m unittest discover -s tests`.

## What's inside

| Path | Purpose |
|---|---|
| `SKILL.md` | The workflow the agent follows |
| `references/tree-schema.md` | `tree.json` fields, acceptance items, and validation rules |
| `references/roles.md` | Human/agent strengths, writing prompts for the human, using `HUMAN.md` |
| `references/verification.md` | Acceptance checklist, reference checks, calculation checks, independent falsification |
| `references/hypotheses.md` | Writing hypotheses that can fail |
| `references/peer-protocol.md` | How to propose, disagree, and report as a peer |
| `references/delegation.md` | Briefs, parallel subagents, verifying results |
| `references/orchestration.md` | Running nodes on Orca, herdr, or native subagents: handoff, report, collect, limits |
| `templates/` | `PROBLEM.md`, `HUMAN.md`, `BRIEF.md`, the hypothesis brief, `LOG.md` |
| `scripts/hypotree.py` | `init` · `add` · `set` · `accept` · `meta` · `validate` · `ready` · `status` · `render` · `detect` · `handoff` · `collect` |
| `tests/` | Standard-library unit tests (CI on Python 3.9–3.13) |
| `examples/` | A complete, real worked example |
| `assets/tree_template.html` | The offline tree viewer |

## Principles

1. **The user owns the decisions; the agent makes them well posed.** Each side leads where it is stronger.
2. **Decide how "done" will be proven before you start.** Lock the checklist.
3. **Finish things.** Use hypotheses only where the answer changes what you do next. Everything else is a task to complete.
4. **Do the riskiest work first. Skip what doesn't matter, and say what risk you accept.**
5. **Fix pass/fail criteria before you see the data.**
6. **Open the source.** Recalled facts are unverified until they are checked. Never fill an unknown with a plausible value.
7. **"Complete" is not "correct."** Check results against real ratings, units, and limits.
8. **Don't certify your own work.** Important results get falsified independently.

## License

MIT
