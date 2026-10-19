import csv
import collections

# EM_Log activity -> org mapping
actorg = collections.defaultdict(set)
with open('EM_Log.csv', encoding='utf-8') as f:
    r = csv.DictReader(f)
    for row in r:
        actorg[row['activity']].add(row['organization'])

print("=== EM_Log activity -> org (actual) ===")
for a in sorted(actorg, key=lambda x: int(x[1:])):
    print(a, sorted(actorg[a]))

print()
print("=== Hardcoded org_medical_acts in completion_comparison.py ===")
hard = {
    "Emergency": {"t12", "t27", "t10", "t11", "t28", "t29", "t32"},
    "Surgical": {"t1", "t2", "t3", "t4", "t5", "t6", "t7"},
    "Charge office": {"t18", "t19", "t30", "t31", "t16", "t17"},
    "X_ray": {"t20", "t21", "t22", "t23", "t24", "t25", "t26"},
    "Cardiovascular": {"t8", "t9"},
    "Pharmacy": {"t13", "t14", "t15"},
}
for org, acts in sorted(hard.items()):
    print(org, sorted(acts, key=lambda x: int(x[1:])))

print()
print("=== medical_supply_chain_log.csv stats ===")
orgs = collections.Counter()
acts = collections.Counter()
orders = collections.Counter()
with open('medical_supply_chain_log.csv', encoding='utf-8') as f:
    r = csv.DictReader(f)
    for row in r:
        orgs[row['organization']] += 1
        acts[row['activity']] += 1
        orders[row['order_id']] += 1
print("orgs", dict(orgs))
print("orders", len(orders), "total events", sum(orders.values()))
print("activities", dict(acts))

print()
print("=== supply_chain_log.csv stats ===")
orgs = collections.Counter()
orders = collections.Counter()
with open('supply_chain_log.csv', encoding='utf-8') as f:
    r = csv.DictReader(f)
    for row in r:
        orgs[row['organization']] += 1
        orders[row['order_id']] += 1
print("orgs", dict(orgs))
print("orders", len(orders), "total events", sum(orders.values()))
