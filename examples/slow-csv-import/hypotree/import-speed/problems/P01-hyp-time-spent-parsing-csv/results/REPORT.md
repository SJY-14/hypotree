status: done
verdict: false
summary: csv.DictReader takes 0.28 s of 23.82 s (1.2 %) [measured]; 23.49 s is spent in main() itself, i.e. in the `row["customer_id"] in active` test against a 20 000-item list.
evidence:
- results/profile.txt
unverified:
- none
surprises:
- none
