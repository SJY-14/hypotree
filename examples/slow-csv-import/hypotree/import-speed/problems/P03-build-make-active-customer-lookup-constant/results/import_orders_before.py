"""Sum order amounts per active customer. (Original version: the one that is too slow.)"""
import csv, json, sys

def main(data="data", out="totals.json"):
    with open(f"{data}/active_customers.txt") as f:
        active = f.read().split("\n")
    totals = {}
    with open(f"{data}/orders.csv", newline="") as f:
        for row in csv.DictReader(f):
            if row["customer_id"] in active:
                totals[row["customer_id"]] = totals.get(row["customer_id"], 0) + int(row["amount_jpy"])
    with open(out, "w") as f:
        json.dump(totals, f, sort_keys=True)

if __name__ == "__main__":
    main(*sys.argv[1:])
