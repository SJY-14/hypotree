# Delegating subproblems to subagents

Folder-per-problem exists so that any node can go to a fresh agent with nothing but its brief.

## A good BRIEF.md
- **Self-contained.** The subagent knows nothing about the conversation. Give it the context, the inputs with paths, the task, the method, the done criteria, the place to put results, and what not to do. If you find yourself writing "as discussed", the brief is not finished.
- **Bounded.** One question, one design, or one test. If the work needs sub-splitting, split it in the tree first.
- **Checkable.** Write "Done when" as boxes that a reviewer can verify from the files alone.
- **Honest about uncertainty.** Tell the subagent to write `unconfirmed` rather than guess.
- **Time-boxed.** Set a cost or time limit, and say what to return if the limit is hit.

## Write scope
A subagent writes inside its own problem folder. If the node delivers changes to the real system, such as code, CAD, firmware or a shared spec, list those exact paths in the brief under **"May also modify"**. Two parallel nodes must never list the same path. When results come back, the coordinator integrates them and records the integration as part of the node's evidence.

## Orchestrators
If Orca, herdr, or a native subagent tool is available, follow `references/orchestration.md`. It covers `handoff` → worker → `REPORT.md` → `collect`.

## No subagents available?
Work through `ready` nodes yourself, one at a time, using the same brief as your instructions. Independent falsification then has to come from another model or from the user; record which one you used.

## What to run in parallel
`hypotree.py ready <dir>` lists startable nodes. Nodes in that list can run in parallel if:
- neither one is in the other's `depends_on`, and
- they write only inside their own problem folders.

Keep the number of parallel workers within what the machine and the usage budget can carry.

## When results come back
1. **Don't trust the self-report.** Open the evidence files. Check **every load-bearing number** against its source (`references/verification.md`). Check that every quoted source exists and says what the subagent claims it says.
2. For important results, **falsify independently**: use a different model, or a fresh subagent that gets the brief and the outputs and is asked "what is wrong here?"
3. Update `tree.json`: status, summary, evidence, and verdict. Prune the branches that were not taken. Then run `validate` and `render`.
4. If the result changes the plan, go back to the user before starting the next nodes.

## Long autonomous runs
- Judge progress by artifacts (new files, commits), not by what the worker says. A worker can show "ready" while it is still busy, or claim it is done when it is not.
- Set a time box and a usage gate, and stop the run when either one trips.
- Tell the worker that **finishing early is not allowed** unless every done criterion is met. Give it an ordered list of what to do with spare time: resolve unconfirmed items, then widen its checks, then try to break its own result.
- Look-ups that the worker cannot do itself (logins, bot-blocked sites, paid quotes) should be handed back as an explicit to-do list for the coordinator to fill. The worker should not stall waiting for them.
