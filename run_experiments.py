"""Reproducible experiment runner for the controlled datasets.

Produces machine-readable JSON in ./results and a short console summary.
All random seeds, rates and configuration are recorded in the JSON outputs.
"""
import json
import os
import random
import time
from collections import Counter

import experiment_core as ec

RESULTS_DIR = "results"
os.makedirs(RESULTS_DIR, exist_ok=True)

MISSING_RATES = [0.1, 0.2, 0.3, 0.4, 0.5]
SEEDS = [0, 1, 2]

SOFTWARE = {
    "python": "3.10.2",
    "pm4py": "2.7.9.4 (not used by corrected framework)",
    "networkx": "2.7.1",
    "pandas": "2.2.3",
    "matplotlib": "3.10.0",
}


def gt_by_case(traces):
    return {t["case_id"]: t["events"] for t in traces}


def run_comparative(gt_traces, dataset_name, sort_by="timestamp"):
    G = ec.build_reference_graph(gt_traces)
    a2o = ec.derive_activity_org_map(gt_traces)
    org_list = ec.derive_org_list(gt_traces)
    freq_list = ec.derive_global_activity_freq(gt_traces)
    default_org = Counter(e["organization"] for t in gt_traces
                          for e in t["events"]).most_common(1)[0][0]
    gtc = gt_by_case(gt_traces)

    rows = []
    methods = {
        "OURS": lambda inc, g, a2o: ec.our_method(inc, g, a2o, "full"),
        "SP_ONLY": lambda inc, g, a2o: ec.shortest_path_only(inc, g, a2o),
        "FREQ": lambda inc, g, a2o: ec.frequency_completion(inc, g, a2o,
                                                            freq_list, org_list),
        "SINGLE": lambda inc, g, a2o: ec.single_org_completion(inc, g, a2o,
                                                               default_org),
    }

    for rate in MISSING_RATES:
        for seed in SEEDS:
            rng = random.Random(seed * 97 + int(rate * 100))
            incomplete, removed_gt = ec.create_incomplete(gt_traces, rate, rng)

            for name in ["OURS", "SP_ONLY", "FREQ", "SINGLE"]:
                t0 = time.perf_counter()
                completed, no_path = methods[name](incomplete, G, a2o)
                dt = time.perf_counter() - t0
                m = ec.compute_metrics(completed, removed_gt, gtc, G)
                rows.append({"rate": rate, "seed": seed, "method": name,
                             "runtime_s": dt, "no_path": no_path, "metrics": m})

            # RAND uses an independent, recorded seed
            t0 = time.perf_counter()
            rng_rand = random.Random(seed * 1000 + int(rate * 100) + 7)
            completed, no_path = ec.random_completion(incomplete, G, a2o,
                                                      org_list, rng_rand)
            dt = time.perf_counter() - t0
            m = ec.compute_metrics(completed, removed_gt, gtc, G)
            rows.append({"rate": rate, "seed": seed, "method": "RAND",
                         "runtime_s": dt, "no_path": no_path, "metrics": m})

    out = {
        "dataset": dataset_name,
        "n_traces": len(gt_traces),
        "n_events": sum(len(t["events"]) for t in gt_traces),
        "n_activities": len(a2o),
        "graph_nodes": len(G.nodes()),
        "graph_edges": len(G.edges()),
        "sort_by": sort_by,
        "missing_rates": MISSING_RATES,
        "seeds": SEEDS,
        "software": SOFTWARE,
        "default_org": default_org,
        "rows": rows,
    }
    return out


def run_ablation(gt_traces, dataset_name):
    G = ec.build_reference_graph(gt_traces)
    a2o = ec.derive_activity_org_map(gt_traces)
    gtc = gt_by_case(gt_traces)
    rows = []
    for rate in MISSING_RATES:
        for seed in SEEDS:
            rng = random.Random(seed * 97 + int(rate * 100))
            incomplete, removed_gt = ec.create_incomplete(gt_traces, rate, rng)
            for mode in ["full", "no_path", "no_org", "no_ts"]:
                t0 = time.perf_counter()
                completed, no_path = ec.our_method(incomplete, G, a2o, mode)
                dt = time.perf_counter() - t0
                m = ec.compute_metrics(completed, removed_gt, gtc, G)
                rows.append({"rate": rate, "seed": seed, "variant": mode,
                             "runtime_s": dt, "no_path": no_path, "metrics": m})
    return {
        "dataset": dataset_name,
        "missing_rates": MISSING_RATES,
        "seeds": SEEDS,
        "software": SOFTWARE,
        "rows": rows,
    }


def run_robustness(gt_traces, dataset_name):
    G = ec.build_reference_graph(gt_traces)
    a2o = ec.derive_activity_org_map(gt_traces)
    gtc = gt_by_case(gt_traces)
    rows = []
    conditions = {"original": (0.0, 0.0),
                  "add_edges": (0.2, 0.0),
                  "remove_edges": (0.0, 0.2),
                  "both": (0.2, 0.2)}
    for rate in [0.2, 0.4]:
        for seed in SEEDS:
            for cond, (add_frac, rem_frac) in conditions.items():
                if cond == "original":
                    H, n_add, n_rem = G, 0, 0
                else:
                    rng_g = random.Random(seed * 53 + int(rate * 100) + 11)
                    H, n_add, n_rem = ec.perturb_graph(
                        G, rng_g, add_frac=add_frac, remove_frac=rem_frac)
                rng = random.Random(seed * 97 + int(rate * 100))
                incomplete, removed_gt = ec.create_incomplete(gt_traces, rate, rng)
                t0 = time.perf_counter()
                completed, no_path = ec.our_method(incomplete, H, a2o, "full")
                dt = time.perf_counter() - t0
                m = ec.compute_metrics(completed, removed_gt, gtc, G)
                rows.append({"rate": rate, "seed": seed, "condition": cond,
                             "n_added": n_add, "n_removed": n_rem,
                             "graph_edges": len(H.edges()),
                             "runtime_s": dt, "no_path": no_path,
                             "metrics": m})
    return {
        "dataset": dataset_name,
        "software": SOFTWARE,
        "perturbation_note": "add_frac/remove_frac are fractions of original edge count",
        "rows": rows,
    }


def save(name, obj):
    path = os.path.join(RESULTS_DIR, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, default=str)
    print("wrote", path)


if __name__ == "__main__":
    # Primary controlled dataset (synthetic, complete ground truth)
    med = ec.load_csv_traces("medical_supply_chain_log.csv")
    save("comparative_medical.json", run_comparative(med, "medical_supply_chain_log.csv"))
    save("ablation_medical.json", run_ablation(med, "medical_supply_chain_log.csv"))
    save("robustness_medical.json", run_robustness(med, "medical_supply_chain_log.csv"))

    # Secondary illustrative dataset (order-4 timestamps corrupted -> sort by file)
    sc = ec.load_csv_traces("supply_chain_log.csv", sort_by="file")
    save("comparative_supplychain.json",
         run_comparative(sc, "supply_chain_log.csv", sort_by="file"))
    print("DONE")
