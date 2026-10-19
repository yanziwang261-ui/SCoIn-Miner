"""Final reproducible experiment runner (staged).

Usage:
  python run_final.py comparative   # controlled setting A
  python run_final.py independent   # setting B (train/test split)
  python run_final.py ablation
  python run_final.py robustness
  python run_final.py models        # Petri net discovery + validation + quality
  python run_final.py reallog       # EM_Log scale/feasibility

All results go to results_final/.  Software versions and seeds are recorded.
"""
import argparse
import json
import os
import random
import time
from collections import Counter

import experiment_core as ec
import model_discovery as md

RESULTS = "results_final"
os.makedirs(RESULTS, exist_ok=True)

RATES = [0.1, 0.2, 0.3, 0.4, 0.5]
SEEDS = list(range(10))

SOFTWARE = {
    "python": "3.10.2",
    "networkx": "2.7.1",
    "pm4py": "2.7.9.4",
    "pandas": "2.2.3",
}


def save(name, obj):
    path = os.path.join(RESULTS, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, default=str)
    print("wrote", path)


def gt_by_case(traces):
    return {t["case_id"]: t["events"] for t in traces}


def load_medical():
    return ec.load_csv_traces("medical_supply_chain_log.csv")


def load_supply():
    return ec.load_csv_traces("supply_chain_log.csv", sort_by="file")


def _agg(rows, group_keys, value_key):
    from statistics import mean, stdev
    groups = {}
    for r in rows:
        k = tuple(r[g] for g in group_keys)
        v = r["metrics"].get(value_key)
        if v is not None:
            groups.setdefault(k, []).append(v)
    return {k: (mean(v), stdev(v) if len(v) > 1 else 0.0)
            for k, v in groups.items()}


def run_comparative():
    datasets = [("medical_supply_chain_log.csv", load_medical()),
                ("supply_chain_log.csv", load_supply())]
    out = {"software": SOFTWARE, "rates": RATES, "seeds": SEEDS,
           "datasets": {}}
    for name, gt in datasets:
        G = ec.build_reference_graph(gt)
        multi = ec.derive_activity_org_multi(gt)
        a2o = ec.derive_activity_org_map(gt, multi)
        org_list = ec.derive_org_list(gt)
        freq = ec.derive_global_activity_freq(gt)
        default_org = Counter(e["organization"] for t in gt
                              for e in t["events"]).most_common(1)[0][0]
        gtc = gt_by_case(gt)
        rows = []
        for rate in RATES:
            for seed in SEEDS:
                rng = random.Random(seed * 97 + int(rate * 100))
                inc, removed = ec.create_incomplete(gt, rate, rng)
                for method in ["OURS", "SP_ONLY", "FREQ", "SINGLE", "RAND"]:
                    t0 = time.perf_counter()
                    if method == "OURS":
                        comp, np_ = ec.our_method(inc, G, a2o, "full", multi)
                    elif method == "SP_ONLY":
                        comp, np_ = ec.shortest_path_only(inc, G, a2o)
                    elif method == "FREQ":
                        comp, np_ = ec.frequency_completion(inc, G, a2o, freq, org_list)
                    elif method == "SINGLE":
                        comp, np_ = ec.single_org_completion(inc, G, a2o, default_org)
                    else:
                        rng2 = random.Random(seed * 1000 + int(rate * 100) + 7)
                        comp, np_ = ec.random_completion(inc, G, a2o, org_list, rng2)
                    dt = time.perf_counter() - t0
                    m = ec.compute_metrics(comp, removed, gtc, G)
                    rows.append({"rate": rate, "seed": seed, "method": method,
                                 "runtime_s": dt, "no_path": np_, "metrics": m})
        out["datasets"][name] = {
            "n_traces": len(gt),
            "n_events": sum(len(t["events"]) for t in gt),
            "n_activities": len(a2o),
            "graph_edges": len(G.edges()),
            "default_org": default_org,
            "rows": rows,
        }
    save("comparative_results.json", out)
    return out


def run_ablation():
    gt = load_medical()
    G = ec.build_reference_graph(gt)
    multi = ec.derive_activity_org_multi(gt)
    a2o = ec.derive_activity_org_map(gt, multi)
    gtc = gt_by_case(gt)
    rows = []
    for rate in RATES:
        for seed in SEEDS:
            rng = random.Random(seed * 97 + int(rate * 100))
            inc, removed = ec.create_incomplete(gt, rate, rng)
            for variant in ["full", "no_path", "no_org", "no_ts"]:
                t0 = time.perf_counter()
                comp, np_ = ec.our_method(inc, G, a2o, variant, multi)
                dt = time.perf_counter() - t0
                m = ec.compute_metrics(comp, removed, gtc, G)
                rows.append({"rate": rate, "seed": seed, "variant": variant,
                             "runtime_s": dt, "no_path": np_, "metrics": m})
    save("ablation_results.json",
         {"software": SOFTWARE, "rates": RATES, "seeds": SEEDS, "rows": rows})


def run_robustness():
    gt = load_medical()
    G = ec.build_reference_graph(gt)
    multi = ec.derive_activity_org_multi(gt)
    a2o = ec.derive_activity_org_map(gt, multi)
    gtc = gt_by_case(gt)
    rows = []
    deltas = [0.05, 0.10, 0.20, 0.30]
    for rate in [0.2, 0.4]:
        for seed in SEEDS:
            # delta series for add/remove/both
            for delta in deltas:
                for cond in ["add", "remove", "both"]:
                    af = delta if cond in ("add", "both") else 0.0
                    rf = delta if cond in ("remove", "both") else 0.0
                    rng_g = random.Random(seed * 53 + int(delta * 100) + 11)
                    H, n_add, n_rem = ec.perturb_graph(G, rng_g, af, rf)
                    rng = random.Random(seed * 97 + int(rate * 100))
                    inc, removed = ec.create_incomplete(gt, rate, rng)
                    t0 = time.perf_counter()
                    comp, np_ = ec.our_method(inc, H, a2o, "full", multi)
                    dt = time.perf_counter() - t0
                    m = ec.compute_metrics(comp, removed, gtc, G)
                    rows.append({"rate": rate, "seed": seed, "condition": cond,
                                 "delta": delta, "n_added": n_add,
                                 "n_removed": n_rem, "graph_edges": len(H.edges()),
                                 "runtime_s": dt, "no_path": np_, "metrics": m})
            # original condition
            rng = random.Random(seed * 97 + int(rate * 100))
            inc, removed = ec.create_incomplete(gt, rate, rng)
            t0 = time.perf_counter()
            comp, np_ = ec.our_method(inc, G, a2o, "full", multi)
            dt = time.perf_counter() - t0
            m = ec.compute_metrics(comp, removed, gtc, G)
            rows.append({"rate": rate, "seed": seed, "condition": "original",
                         "delta": 0.0, "n_added": 0, "n_removed": 0,
                         "graph_edges": len(G.edges()), "runtime_s": dt,
                         "no_path": np_, "metrics": m})
    save("robustness_results.json",
         {"software": SOFTWARE, "deltas": deltas, "seeds": SEEDS, "rows": rows})


def run_independent():
    """Setting B: reference graph / org map learned only from a train split;
    evaluation traces are held-out test cases (artificially made incomplete).
    """
    all_traces = ec.load_csv_traces("EM_Log.csv")
    rng_split = random.Random(12345)
    cases = [t["case_id"] for t in all_traces[:2000]]
    rng_split.shuffle(cases)
    n_train = 1200
    train_ids = set(cases[:n_train])
    test_ids = set(cases[n_train:])
    train = [t for t in all_traces if t["case_id"] in train_ids]
    test = [t for t in all_traces if t["case_id"] in test_ids]

    G = ec.build_reference_graph(train)
    multi = ec.derive_activity_org_multi(train)
    a2o = ec.derive_activity_org_map(train, multi)
    gtc = gt_by_case(test)

    train_acts = set(G.nodes())
    train_edges = set(G.edges())
    test_acts = {e["activity"] for t in test for e in t["events"]}
    test_edges = set()
    for t in test:
        acts = [e["activity"] for e in t["events"]]
        for i in range(len(acts) - 1):
            test_edges.add((acts[i], acts[i + 1]))
    uncovered_acts = sorted(test_acts - train_acts)
    uncovered_edges = sorted(test_edges - train_edges)

    rows = []
    for rate in [0.2, 0.4]:
        for seed in [0, 1, 2]:
            rng = random.Random(seed * 97 + int(rate * 100))
            inc, removed = ec.create_incomplete(test, rate, rng)
            t0 = time.perf_counter()
            comp, np_ = ec.our_method(inc, G, a2o, "full", multi)
            dt = time.perf_counter() - t0
            m = ec.compute_metrics(comp, removed, gtc, G)
            rows.append({"rate": rate, "seed": seed, "runtime_s": dt,
                         "no_path": np_, "metrics": m})

    save("independent_test_results.json", {
        "software": SOFTWARE,
        "note": "Setting B: graph/org-map learned from train only; test cases are "
                "held out and artificially made incomplete.",
        "n_train": len(train), "n_test": len(test),
        "n_uncovered_activities": len(uncovered_acts),
        "uncovered_activities": uncovered_acts,
        "n_uncovered_edges": len(uncovered_edges),
        "uncovered_edges": uncovered_edges[:50],
        "rows": rows,
    })


def _discover_and_report(name, log, ref_log):
    net, im, fm = md.discover(log, "inductive")
    rec = {"name": name}
    if net is None:
        rec["status"] = "discovery_failed"
        return rec
    rec["status"] = "ok"
    rec["structure"] = md.model_structure(net)
    rec["structural"] = md.structural_checks(net)
    rec["wfnet"] = md.wfnet_checks(net, im, fm)
    is_sound, _ = md.soundness(net, im, fm)
    rec["sound"] = bool(is_sound) if is_sound is not None else None
    rec["quality_vs_reference"] = md.model_quality(ref_log, net, im, fm)
    return rec


def run_models():
    gt = load_medical()
    G = ec.build_reference_graph(gt)
    multi = ec.derive_activity_org_multi(gt)
    a2o = ec.derive_activity_org_map(gt, multi)
    org_list = ec.derive_org_list(gt)
    ref_log = md.traces_to_event_log(gt)

    rng = random.Random(30)
    inc, _ = ec.create_incomplete(gt, 0.3, rng)
    comp_ours, _ = ec.our_method(inc, G, a2o, "full", multi)
    rng2 = random.Random(3007)
    comp_rand, _ = ec.random_completion(inc, G, a2o, org_list, rng2)

    records = [
        _discover_and_report("complete_log", ref_log, ref_log),
        _discover_and_report("incomplete_log", md.traces_to_event_log(inc), ref_log),
        _discover_and_report("OURS_completed", md.traces_to_event_log(comp_ours), ref_log),
        _discover_and_report("RAND_completed", md.traces_to_event_log(comp_rand), ref_log),
    ]
    save("model_discovery_results.json",
         {"software": SOFTWARE, "dataset": "medical_supply_chain_log.csv",
          "discovery_algo": "inductive", "records": records})


def run_reallog():
    all_traces = ec.load_csv_traces("EM_Log.csv")
    rows = []
    for n in [500, 1000, 2000]:
        sub = all_traces[:n]
        t0 = time.perf_counter()
        G = ec.build_reference_graph(sub)
        multi = ec.derive_activity_org_multi(sub)
        a2o = ec.derive_activity_org_map(sub, multi)
        rng = random.Random(0)
        inc, removed = ec.create_incomplete(sub, 0.2, rng)
        t1 = time.perf_counter()
        comp, np_ = ec.our_method(inc, G, a2o, "full", multi)
        t2 = time.perf_counter()
        m = ec.compute_metrics(comp, removed, gt_by_case(sub), G)
        net, im, fm = md.discover(md.traces_to_event_log(comp), "inductive")
        model = None
        if net is not None:
            model = md.model_structure(net)
        rows.append({
            "n_traces": len(sub), "n_events": sum(len(t["events"]) for t in sub),
            "n_removed": m["n_removed"], "n_inserted": m["n_inserted"],
            "no_path": np_, "rc_all": m["rc_all"], "rc_inserted": m["rc_inserted"],
            "rc_crossorg": m["rc_crossorg"],
            "runtime_prep_s": t1 - t0, "runtime_completion_s": t2 - t1,
            "runtime_total_s": t2 - t0, "model_structure": model,
        })
    save("real_log_feasibility_results.json", {
        "software": SOFTWARE,
        "note": "Real log (no ground truth): RC is consistency with the learned "
                "reference graph, NOT recovery accuracy.",
        "subsample_note": "first N traces in file order; documented limitation.",
        "rows": rows,
    })
    save("runtime_results.json", {"software": SOFTWARE, "rows": rows})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["comparative", "independent", "ablation",
                                     "robustness", "models", "reallog"])
    args = p.parse_args()
    fn = {"comparative": run_comparative, "ablation": run_ablation,
          "robustness": run_robustness,
          "independent": run_independent, "models": run_models,
          "reallog": run_reallog}[args.stage]
    fn()
