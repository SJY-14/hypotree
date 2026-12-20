"""Generate the example input: 200k orders and 20k active customer ids (deterministic)."""
import csv, random, sys
random.seed(7)
out = sys.argv[1] if len(sys.argv) > 1 else "data"
import os; os.makedirs(out, exist_ok=True)
cust = [f"C{n:06d}" for n in range(60000)]
with open(f"{out}/active_customers.txt", "w") as f:
    f.write("\n".join(sorted(random.sample(cust, 20000))))
with open(f"{out}/orders.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["order_id", "customer_id", "amount_jpy"])
    for i in range(200000):
        w.writerow([f"O{i:07d}", random.choice(cust), random.randint(300, 30000)])
