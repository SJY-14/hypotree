# Orchestration: running subproblems with workers

When the environment has a workspace orchestrator such as **Orca** or **herdr**, or the host agent has its own subagent tool, hypotree can run the startable nodes in parallel. Each node goes to its own worker. The coordinator (you) keeps a single view of the plan.

## The contract (any backend)

- **One writer.** Only the coordinator edits `tree.json`, `PROBLEM.md`, `HUMAN.md`, and `LOG.md`. A worker writes only:
  - inside its own problem folder;
  - the paths listed under "May also modify" in its brief.
- **Handoff file.** `hypotree.py handoff <dir> <NODE>` writes `problems/<node>/HANDOFF.md`, which contains:
  - the worker rules;
  - the full brief;
  - the report format.

  Hand this one file to the worker.
- **Report file.** The worker finishes by writing `problems/<node>/results/REPORT.md`, giving its status, verdict, summary, evidence, unverified items, and surprises. A report with no evidence, or with evidence files that are missing, is recorded as `blocked`, never `done`.
- **Paths.** If the workspace is inside a git repository, `HANDOFF.md` gives paths relative to the repository root. That way a worker in its own worktree writes into the same relative place, and the coordinator merges and then collects.
- **Collect after checking.**
  1. Run `hypotree.py collect <dir> <NODE>`. It shows the report and flags missing evidence.
  2. Open the sources and recompute the load-bearing numbers (`references/verification.md`).
  3. Run `collect --apply` to record the result. A verdict prunes the untaken branches.
- **Record the worker** on the node: `set <dir> P03 status=doing worker=orca:<dispatch-id>`. `status` and the Overview tab show it.

## Choosing a backend: decide once, then just do it

1. Run `hypotree.py detect <dir>`. It looks for the executables `orca` (and whether the app is running), `herdr`, and agent CLIs (claude, codex, gemini, agy, opencode).
2. At the Phase 3 gate, include an **execution plan** in the proposal, for example: "P02 and P03 run in parallel as 2 Orca workers (claude); the falsification goes to agy (Gemini); at most 3 workers at once." When the user agrees to the plan, they agree to this too. Store the choice with `meta <dir> orchestrator=orca max_workers=3`.
3. From then on, in Phase 4, **dispatch the ready nodes without asking again**. Follow the size table, the time and usage budgets, and `max_workers`.

| Use | When |
|---|---|
| **orca** | Orca is running; this is the default when present. Workers get supervised terminals, git worktrees, and wake-ups when they finish. Best for long work that commits code or CAD. |
| **herdr** | herdr is installed, and the user works in its terminal workspace. |
| **native** | Use the host agent's own subagent tool (Claude Code Task tool, Codex, Hermes `delegate_task` …). This is the lightest option, good for reading, research, and short analysis. |
| **none** | Size S, or nothing is available. Do the nodes yourself, in `ready` order. |

Use workers only where parallel work pays off: two or more independent ready nodes, or one long node. A single short node is faster to do inline.

## Orca

Orca's command set changes between versions. **Read its own guide first:** `orca skills get orchestration` (also `orca skills get orca-cli`). Then:

1. Optionally create one Run for the whole problem: `orca orchestration run-create ...`.
2. For each ready node, run `hypotree.py handoff`, then start the worker:
   ```
   orca orchestration worker-start --spec-file <problems/P0x-…/HANDOFF.md> --agent claude \
       --name <P0x-kind-what> --task-title "<P0x title>" [--worktree new-child] [--model <id>]
   ```
   - Use `--worktree new-child` when the node changes files in a git repository, so that parallel workers never share a checkout.
   - Start independent workers in **one** shell command, so that they begin together.
3. Record each worker: `hypotree.py set <dir> P0x status=doing worker=orca:<dispatch-id>`.
4. **End your turn.** Orca wakes the coordinator when a worker finishes or asks a question. Don't poll the mailbox in a loop; to inspect one worker, use `orca orchestration worker-show --dispatch <id>` or `worker-read`.
5. When it is done:
   1. If the worker ran in its own worktree or branch, **merge or fetch its branch first**, so that its `REPORT.md` and evidence are visible in your checkout.
   2. Run `hypotree.py collect`, check the evidence, then run `collect --apply`.
   3. Release the worker with `orca orchestration worker-release`.
   4. Remove its worktree once `git status` there is clean.
6. Use a different agent (for example `--agent antigravity` with a Gemini model) for the **independent falsification** step, so that the reviewer is a different model family.

## herdr

**Read its own guide first:** `herdr --skill`. Then:

1. Create or open a pane for the worker. Use a `herdr worktree` if the node changes a git repository.
2. Start the agent: `herdr agent start <P0x-name> --kind claude --pane <pane-id>`. Other `--kind` values include `codex`, `gemini`, and `agy`.
3. Hand over the work: `herdr agent prompt <P0x-name> "Read <path>/HANDOFF.md and do exactly what it says."`
4. Record it with `hypotree.py set <dir> P0x status=doing worker=herdr:<P0x-name>`.
5. Wait and read: `herdr agent wait <P0x-name> --until idle` and `herdr agent read <P0x-name>`. Then run `collect`.

## Native subagents

Give the subagent the **full text** of `HANDOFF.md` as its prompt, not just a path, so that it needs no other context. Run independent ones in parallel up to `max_workers`. When each one returns, run `collect` and check the result before `--apply`. Don't trust the summary in its reply.

## Limits and safety

- **Parallelism.** Use `max_workers`, which defaults to 3. Lower it on small machines or tight usage budgets. Check memory before starting a batch.
- **Usage.** Every worker spends the same subscription or API budget. State the expected spend in the execution plan, and stop when the budget gate trips.
- **Progress.** Judge progress by artifacts (commits, the files in `results/`, `REPORT.md`), never by what a worker says about itself. Silence alone doesn't mean a worker has died: check the worker's state.
- **Failed or abandoned workers.** Don't blindly restart them. Read what they left behind, then either finish the node in the coordinator or hand it off again with a narrower brief.
- **Clean up.** Close workers and remove worktrees when nodes are collected, so the user's machine doesn't fill up with leftovers.
