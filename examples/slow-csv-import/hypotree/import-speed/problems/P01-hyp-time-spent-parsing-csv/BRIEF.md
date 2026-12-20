# P01 — Time is spent parsing the CSV

- **Kind:** hypothesis
- **Folder:** `problems/P01-hyp-time-spent-parsing-csv/`
- **Write results to:** `problems/P01-hyp-time-spent-parsing-csv/results/`
- **May also modify:** _none_
- **Covers acceptance items:** — (it decides the branch)

## Claim
Most of the 24 s is spent inside `csv.DictReader`.

## Why it matters
| Verdict | What we do next |
|---|---|
| true | P02: switch to a faster reader |
| false | P03: fix the hot loop in `main()`, then P04: measure |

## Test
Profile one full run with `cProfile` (`src/import_orders.py`, data from `src/make_data.py`). Sort by internal time.

- **Pass (true):** `csv` / `DictReader` cumulative time > 50 % of the total.
- **Fail (false):** < 20 %.
- **Between:** inconclusive; profile again with a line profiler.

## Report back
`results/profile.txt` and `results/REPORT.md`.
