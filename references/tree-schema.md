# tree.json schema

`tree.json` is the plan's single source of truth. `TREE.html` is generated from it; never edit the HTML.

```json
{
  "schema": "hypotree/1",
  "title": "Why do printed parts warp?",
  "goal": "Warp < 0.3 mm on the 120 mm test bar",
  "updated": "2027-01-05T14:20:00+09:00",
  "phase": 4,
  "size": "M",
  "acceptance": [
    { "id": "A1", "criterion": "Warp < 0.3 mm on 3 consecutive test bars",
      "verify": "Feeler gauge on a flat plate, photos in results/", "verifier": "user", "status": "open" }
  ],
  "nodes": [
    { "id": "G",   "title": "Warp < 0.3 mm", "kind": "goal", "status": "doing" },
    { "id": "P01", "parent": "G", "title": "Bed adhesion is the main cause",
      "kind": "hypothesis", "status": "done", "owner": "subagent", "triage": "now", "covers": ["A1"],
      "problem": "problems/P01-bed-adhesion",
      "claim": "Corner lift appears before layer 20",
      "test": "Print 3 test bars, photograph corners every 5 layers",
      "pass": "Lift ≥ 0.2 mm before layer 20 in ≥ 2 of 3",
      "fail": "No lift before layer 20 in all 3",
      "result": { "verdict": "false", "summary": "No early lift; warp grows after layer 60",
                  "evidence": ["problems/P01-bed-adhesion/results/corners.csv"] } },
    { "id": "P02", "parent": "P01", "branch": "true",  "title": "Try brim + PEI", "kind": "build", "status": "pruned" },
    { "id": "P03", "parent": "P01", "branch": "false", "title": "Measure chamber gradient", "kind": "measure", "status": "ready" }
  ]
}
```

## Top-level fields
`title`, `goal`, `updated`, `orchestrator` (`orca`, `herdr`, `native`, or `none`), `max_workers`, `size` (`S`, `M`, or `L`; see SKILL.md, "Scale to the problem"), `phase`, `acceptance`, and `nodes`. `phase` is an integer from 0 to 6:
- 0 frame
- 1 decompose
- 2 triage
- 3 plan
- 4 execute
- 5 verify
- 6 close

It drives the phase indicator in the Overview tab.

## Node fields

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Stable ID: starts with a letter; letters, digits, `-`, `_`, `.`; max 32 characters. Problem nodes use `P01`, `P02`, … to match folder names. The root is usually `G` |
| `title` | yes | Short imperative or claim. Keep it under about 60 characters, because it is the label in the tree |
| `kind` | yes | One of `goal`, `task`, `question`, `hypothesis`, `design`, `build`, `measure`, `decision`, `milestone` |
| `status` | yes | One of `todo`, `ready`, `doing`, `done`, `blocked`, `pruned` (a branch that was not taken), `skipped` (dropped in triage); the root may also be `stopped` (closed without solving; needs a `note`). Descendants of a pruned or skipped node count as closed too |
| `triage` | no | `now`, `later`, or `skip`. A `skip` node needs a `note` giving the reason and the risk accepted |
| `covers` | no | IDs of the acceptance items this node serves |
| `parent` | all but root | The tree edge |
| `branch` | children of `hypothesis` / `decision` | Always a **string**. For hypotheses: `"true"`, `"false"`, or `"inconclusive"`. For decisions: an option name |
| `depends_on` | no | List of IDs that must be `done` first. These are extra edges outside the tree, drawn dashed |
| `owner` | no | `user`, `agent`, or `subagent` |
| `worker` | no | Who is running the node right now, e.g. `orca:ctx_8a1…`, `herdr:P03-design-fillet`, `native` |
| `problem` | no | Path of the problem folder, relative to the workspace. Named `problems/<ID>-<kind>-<what>` |
| `claim`, `test`, `pass`, `fail` | `hypothesis` | The falsifiable statement and how it is judged |
| `options` | `decision` | Required list of option names. Children's `branch` values and the verdict must come from this list |
| `result.summary` | when `done` | One or two sentences |
| `result.verdict` | `hypothesis` when `done` | `true`, `false`, or `inconclusive`. For a `decision`, the chosen option |
| `result.evidence` | no | Paths or URLs |
| `note` | no | Anything else, such as a blocker reason |

## Acceptance items (`acceptance[]`)

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | `A1`, `A2`, … |
| `criterion` | yes | A statement a third party could judge |
| `verify` | yes | How it will be checked, and what evidence must exist |
| `verifier` | no | Who checks it. Prefer someone other than whoever did the work |
| `status` | yes | `open`, `pass`, `fail`, or `waived` |
| `evidence` | when `pass` | Paths or URLs |
| `note` | when `waived` | The reason. The user's approval goes in `LOG.md` |

## Rules `validate` enforces

- IDs are unique. Exactly one node has no parent, and it is the root.
- Every `parent` and every `depends_on` ID exists, and there are no cycles.
- Every `kind` and `status` value is valid.
- A child of a `hypothesis` has `branch` ∈ {`true`, `false`, `inconclusive`}.
- A child of a `decision` has a `branch` value listed in that decision's `options` (if `options` is given).
- A `hypothesis` has `claim`, `test`, `pass`, and `fail`.
- A `done` hypothesis or decision has `result.verdict`.
- After a verdict, children on other branches are `pruned`. This is a **warning**: you may keep one alive on purpose, but say why in `note`.
- A `done` node has `result.summary`. This is a warning.
- Every `problem` path exists, and its folder contains a `BRIEF.md`. This is a warning.
- Every acceptance item has a `criterion` and a `verify` method. A `pass` item has `evidence`. A `waived` item has a `note`.
- Every `covers` ID exists. Every acceptance item is covered by at least one live node (a warning if not).
- A `skip` or `skipped` node has a `note`. This is a warning.
- **The root cannot be `done`** while:
  - the checklist is empty;
  - any item is `open` or `fail`;
  - any live node is unfinished.
- A `stopped` root needs a `note`.
- List fields (`depends_on`, `covers`, `options`, `evidence`) must be lists of strings. `verdict` must be a string.
- Evidence must be an `http(s)` URL or a file path. Other schemes (`javascript:`, `data:` …) are rejected.

## Readiness (`ready`)

Edit with `hypotree.py set / accept / meta` rather than by hand. These commands keep types right, prune untaken branches when a verdict is set, and re-render the view.

A node is **startable** when all of the following hold:

- its status is `todo` or `ready`, and its triage is not `skip`
- every `depends_on` node is `done`
- it is not inside a pruned or skipped branch
- its parent is `done`, or its parent is a `goal` or `milestone` whose status is `doing` or `done`
- if its parent is a hypothesis or decision, the parent has a verdict that matches this node's `branch`

`ready` lists `now` nodes first. Startable nodes that do not depend on each other can run in parallel.
