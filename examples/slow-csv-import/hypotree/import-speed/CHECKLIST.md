# Acceptance checklist: Order import takes 24 s

_Generated from tree.json by `hypotree.py render`. Do not edit by hand._

Legend: [x] pass, [ ] open, [!] fail, [~] waived (user-approved, see LOG.md)

- [x] **A1**: Runtime < 2 s on data/orders.csv (200k rows), median of 3 runs
  - Verify: timing log from /usr/bin/time -p
  - Covered by: P03, P04
  - Evidence: problems/P04-measure-runtime-compare-output/results/timing_after.txt
- [x] **A2**: totals.json is byte-identical to the original output
  - Verify: sha256 of both files
  - Covered by: P04
  - Evidence: problems/P04-measure-runtime-compare-output/results/sha256.txt
- [x] **A3**: No new dependencies (standard library only)
  - Verify: import lines diff
  - Verifier: agent
  - Covered by: P03
  - Evidence: problems/P04-measure-runtime-compare-output/results/imports.txt

**3 / 3 passed or waived.**
