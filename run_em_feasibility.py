"""EM_Log feasibility analysis (real log, NO known complete ground truth).

Because EM_Log is a real event log without a known complete version, we do NOT
report recovery accuracy (CA).  We report only rule consistency (RC) against a
reference graph learned from the log itself, plus runtime and the number of
cases where no path was found.  This is a feasibility/consistency analysis,
not a reconstruction-accuracy experiment.
"""
import json
import os
import random
import time
from collections import Counter

import experiment_core as ec

RESULTS_DIR = "results"
os.makedirs(RESULTS_DIR, exist_ok=True)

SUBSAMPLE_N = 2000          # documented subsample size
MISSING_RATE = 0.2
SEED = 0

SOFTWARE = {
    "python": "3.10.2",
    "networkx": "2.7.1",
}


def main():
    all_traces = ec.load_csv_traces("EM_Log.csv")
    print("EM_Log full:", len(all_traces), "traces,",
          sum(len(t["events"]) for t in all_traces), "events")

    # document org distribution over the full log
    org_counter = Counter(e["organization"] for t in all_traces
                          for e in t["events"])
    print("organizations:", dict(org_counter))

    traces = all_traces[:SUBSAMPLE_N]
    print("subsample:", len(traces), "traces,",
          sum(len(t["events"]) for t in traces), "events")

    G = ec.build_reference_graph(traces)
    a2o = ec.derive_activity_org_map(traces)
    org_list = ec.derive_org_list(traces)

    rng = random.Random(SEED)
    incomplete, removed_gt = ec.create_incomplete(traces, MISSING_RATE, rng)

    rows = []
    for name in ["OURS", "RAND"]:
        t0 = time.perf_counter()
        if name == "OURS":
            completed, no_path = ec.our_method(incomplete, G, a2o, "full")
        else:
            completed, no_path = ec.random_completion(incomplete, G, a2o,
                                                      org_list, rng)
        dt = time.perf_counter() - t0
        # RC only (no CA / timestamp: no ground truth)
        m = ec.compute_metrics(completed, removed_gt, {}, G)
        rows.append({"method": name, "runtime_s": dt, "no_path": no_path,
                     "rc_all": m["rc_all"], "rc_inserted": m["rc_inserted"],
                     "rc_crossorg": m["rc_crossorg"],
                     "n_inserted": m["n_inserted"]})

    out = {
        "dataset": "EM_Log.csv",
        "nature": "real event log, no known complete ground truth",
        "full_n_traces": len(all_traces),
        "full_n_events": sum(len(t["events"]) for t in all_traces),
        "organizations": dict(org_counter),
        "subsample_n_traces": SUBSAMPLE_N,
        "subsample_n_events": sum(len(t["events"]) for t in traces),
        "missing_rate": MISSING_RATE,
        "seed": SEED,
        "software": SOFTWARE,
        "note": ("No CA/timestamp metrics are reported because ground truth "
                 "is unavailable; RC is consistency with the learned reference "
                 "graph, not real-world correctness."),
        "rows": rows,
    }
    path = os.path.join(RESULTS_DIR, "feasibility_em.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False, default=str)
    print("wrote", path)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
