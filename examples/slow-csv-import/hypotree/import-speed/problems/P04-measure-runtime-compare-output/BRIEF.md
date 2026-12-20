# P04 — Measure runtime and compare output

- **Kind:** measure
- **Folder:** `problems/P04-measure-runtime-compare-output/`
- **Write results to:** `…/results/`
- **May also modify:** _none_
- **Covers acceptance items:** A1, A2

## Method
1. Run `/usr/bin/time -p python3 src/import_orders.py data totals_after.json` 3 times. Report the median `real`.
2. `shasum -a 256 totals_before.json totals_after.json`.
3. Compare the import lines of the old and new script.

## Done when
- [x] `timing_after.txt`, `sha256.txt`, and `imports.txt` exist in `results/`.
