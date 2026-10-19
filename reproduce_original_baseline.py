"""Reproduce the ORIGINAL implementation's baseline on a documented subsample.

This imports the original completion_comparison.py module *unchanged* and runs
its functions (hard-coded state graph, VALID_ORGS filtering, its CA/RC
definitions) on the first N traces of EM_Log.  It records the original method's
behaviour so the corrected framework can be compared against it.

NOTE: the original full-log run does not finish within the execution window,
so this uses a fixed 500-trace subsample.  This is a documented limitation.
"""
import csv
import json
import os
import random
import time

import completion_comparison as cc

SUBSAMPLE_N = 100
SUBSAMPLE_PATH = "EM_Log_subsample_100.csv"
RATES = [0.2, 0.5]


def make_subsample():
    seen = set()
    rows_out = []
    with open("EM_Log.csv", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        for row in reader:
            cid = row["order_id"]
            if cid not in seen:
                if len(seen) >= SUBSAMPLE_N:
                    break
                seen.add(cid)
            rows_out.append(row)
    with open(SUBSAMPLE_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows_out)
    return len(seen)


def main():
    if not os.path.exists(SUBSAMPLE_PATH):
        n = make_subsample()
        print("wrote subsample with", n, "traces")
    else:
        print("using existing", SUBSAMPLE_PATH)

    gold_log = cc.csv_to_event_log(SUBSAMPLE_PATH, is_gold_standard=True)
    n_events = sum(len(t) for t in gold_log)
    print("gold_log after VALID_ORGS filter:", len(gold_log), "traces,",
          n_events, "events")
    state_graph = cc.create_medical_state_graph()

    results = []
    for rate in RATES:
        random.seed(0)
        incomplete_log = cc.generate_incomplete_log(gold_log, rate)
        for name, fn in [
            ("本文方法(OURS)", lambda lg, g: cc.our_method(lg, g, gold_log)),
            ("随机补全法(RAND)", cc.random_completion),
            ("频率优先法(FREQ)", lambda lg, g: cc.frequency_based_completion(lg, g, gold_log)),
            ("单组织流程补全法(SINGLE)", cc.single_org_completion),
        ]:
            t0 = time.perf_counter()
            completed = fn(incomplete_log, state_graph)
            completed = cc.sorting.sort_timestamp(completed)
            dt = time.perf_counter() - t0
            ca = cc.calculate_ca(completed, gold_log, time_tolerance=1800)
            rc = cc.calculate_rc(completed, state_graph)
            results.append({"rate": rate, "method": name,
                            "runtime_s": dt, "CA": ca, "RC": rc})
            print(f"rate={rate} {name}: CA={ca:.4f} RC={rc:.4f} "
                  f"runtime={dt:.3f}s")

    out = {
        "source": "original completion_comparison.py (unchanged)",
        "subsample_traces": SUBSAMPLE_N,
        "gold_traces_after_filter": len(gold_log),
        "gold_events_after_filter": n_events,
        "note": ("Original code filters out 'Surgical, Cardiovascular' events "
                 "via VALID_ORGS and uses a hard-coded t1-t32 state graph; "
                 "CA/RC use the original (undocumented) definitions."),
        "results": results,
    }
    os.makedirs("results", exist_ok=True)
    with open("results/baseline_original_em_subsample.json", "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False, default=str)
    print("wrote results/baseline_original_em_subsample.json")


if __name__ == "__main__":
    main()
