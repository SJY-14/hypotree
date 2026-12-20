# Order import takes 24 s

<!-- The agent keeps the status blockquote below current. -->
> **Status:** Solved. `import_orders.py` now runs in 0.23 s (median of 3) instead of 23.86 s, and its output is byte-identical (same sha256). All 3 checklist items pass.
> The cause was not CSV parsing, as first assumed (P01 rejected it: parsing is 1.2 % of the time). The cause was a linear `in list` lookup over 20 000 ids, made once per row (200 000 rows).
> Nothing is waived. Not tested: inputs larger than 200k rows, and other Python versions than 3.9.6.

_Started 2026-12-21. Size M (one hypothesis, one fix, one measurement; low risk, easy to undo)._

## Goal
`import_orders.py` finishes in under 2 s on the 200k-row file, with identical output.

## Key concepts
| Concept | Meaning here | Origin |
|---|---|---|
| Runtime | wall-clock `real` from `/usr/bin/time -p`, median of 3 runs | [user-set] |
| Identical output | `totals.json` has the same sha256 as the original script's output | [user-set] |
| Active customer | an id listed in `data/active_customers.txt` (20 000 ids) | [measured] |

## Constraints
- Budget: none
- Time: one sitting
- Tools / materials / access: Python 3.9.6 on a macOS laptop [measured]; the input data comes from `src/make_data.py`
- Must: keep the output identical
- Must not: add dependencies (standard library only)

## Known facts
- The original run takes 23.86 s [measured: `timing_before.txt`]
- `orders.csv` has 200 000 rows and 4.7 MB; there are 20 000 active ids [measured]
- `x in l` on a list is O(n); `key in d` is O(1) for dict, and set has the same costs on average ("set and frozenset implementations are similar") [cited: https://docs.python.org/3/builtins/time-complexity.html, tables for `list` and `dict`; average case, worst case O(n); read 2026-12-21]

## Unknowns
- (none left)

## Approach
Profile first rather than guess (H1). One hypothesis splits the plan: if parsing dominates, change the reader (P02); if not, fix the hot loop (P03), then measure (P04). The pandas rewrite (P05) was skipped: it adds a dependency and does not address an unknown cause.

## Acceptance checklist
See `CHECKLIST.md` (generated from `tree.json`).
