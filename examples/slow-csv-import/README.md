# Example: a slow CSV import

A small, complete hypotree run, size **M**, with real measurements. The "obvious" cause turned out to be wrong, and the hypothesis tree caught it.

| | |
|---|---|
| Problem | `src/import_orders.py` took **23.86 s** on 200 000 orders |
| Hypothesis P01 | "Most of the time is CSV parsing." **False**: parsing took 1.2 % of the time |
| Real cause | `x in list` over 20 000 ids, once per row |
| Fix | `active = set(...)`, one line |
| Result | **0.23 s** (median of 3). Output sha256 identical. Checklist 3/3 pass |

Open [`hypotree/import-speed/TREE.html`](hypotree/import-speed/TREE.html) in a browser. You can also start with:
- [`CONVERSATION.md`](CONVERSATION.md): how the human and the agent worked through it
- [`hypotree/import-speed/PROBLEM.md`](hypotree/import-speed/PROBLEM.md): the frame and final status
- [`hypotree/import-speed/CHECKLIST.md`](hypotree/import-speed/CHECKLIST.md): what "done" meant, with evidence
- [`hypotree/import-speed/problems/INDEX.md`](hypotree/import-speed/problems/INDEX.md): the subproblem folders

To reproduce:
```bash
cd examples/slow-csv-import
python3 src/make_data.py data          # 200k orders, 20k active ids (seeded)
B=hypotree/import-speed/problems/P03-build-make-active-customer-lookup-constant/results/import_orders_before.py
time python3 $B data /tmp/before.json                  # ~24 s
time python3 src/import_orders.py data /tmp/after.json # ~0.2 s
shasum -a 256 /tmp/before.json /tmp/after.json
```
