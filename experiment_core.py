"""SCoIn-Miner corrected experimental framework (clean-room re-implementation).

Key corrections vs original code (see AUDIT_REPORT.md):
  1. Reference state diagram is learned from the complete log as a weighted
     directly-follows graph, instead of hard-coded sequences.
  2. activity->organization map is derived from data (majority vote), with an
     optional context-aware variant for one-to-many activities.
  3. Every metric has an explicit numerator/denominator.
  4. All methods share the same gap definition and input representation.
  5. Consecutive duplicate activities are never suppressed (each observed
     event is appended exactly once).
  6. Shortest-path selection is deterministic (min cost -> min hops ->
     lexicographic label order).

State representation note (audit item A1):
  The reference graph uses activity-name nodes.  The graph does NOT
  distinguish organisations at the node level; organisation attribution is a
  separate, data-derived component.
"""
import csv
import random
import time
from collections import defaultdict, Counter
from datetime import datetime

import networkx as nx


def parse_ts(s):
    s = str(s).strip()
    if not s or s.lower() in ("null", "none", "nan", ""):
        return None
    s2 = s.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s2.replace(" ", "T"))
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f",
                "%Y/%m/%d %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    return None


def load_csv_traces(path, case_col="order_id", act_col="activity",
                    org_col="organization", ts_col="timestamp",
                    valid_orgs=None, sort_by="timestamp"):
    """Load a CSV event log into a list of case dicts.

    Each case: {"case_id", "events":[{"activity","organization",
    "timestamp","_idx"}]}.  sort_by="file" preserves file order (used for
    supply_chain_log.csv whose order-4 timestamps are corrupted).
    """
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader):
            org = row.get(org_col)
            if valid_orgs is not None and org not in valid_orgs:
                continue
            ts = parse_ts(row.get(ts_col))
            rows.append((row[case_col], org, row[act_col], ts, idx))

    cases = defaultdict(list)
    for case, org, act, ts, idx in rows:
        cases[case].append({"activity": act, "organization": org,
                            "timestamp": ts, "_idx": idx})

    out = []
    for case in cases:
        evs = cases[case]
        if sort_by == "file":
            evs = sorted(evs, key=lambda e: e["_idx"])
        else:
            evs = sorted(evs, key=lambda e: ((e["timestamp"] is None),
                                             e["timestamp"], e["_idx"]))
        out.append({"case_id": case, "events": evs})
    return out


def build_reference_graph(traces):
    """Weighted directly-follows graph over activity names."""
    G = nx.DiGraph()
    for tr in traces:
        acts = [e["activity"] for e in tr["events"]]
        for i in range(len(acts) - 1):
            u, v = acts[i], acts[i + 1]
            if G.has_edge(u, v):
                G[u][v]["weight"] += 1
            else:
                G.add_edge(u, v, weight=1)
    return G


def derive_activity_org_multi(traces):
    """activity -> Counter(organisation) (full one-to-many statistics)."""
    m = defaultdict(Counter)
    for tr in traces:
        for e in tr["events"]:
            m[e["activity"]][e["organization"]] += 1
    return m


def derive_activity_org_map(traces, multi=None):
    """activity -> majority organisation (most frequent; ties -> lexicographic)."""
    multi = multi if multi is not None else derive_activity_org_multi(traces)
    act2org = {}
    for act, cnt in multi.items():
        best_org, best_n = None, -1
        for org, n in cnt.items():
            if n > best_n or (n == best_n and org < best_org):
                best_org, best_n = org, n
        act2org[act] = best_org
    return act2org


def derive_org_list(traces):
    orgs = []
    seen = set()
    for tr in traces:
        for e in tr["events"]:
            if e["organization"] not in seen:
                seen.add(e["organization"])
                orgs.append(e["organization"])
    return orgs


def derive_global_activity_freq(traces):
    c = Counter()
    for tr in traces:
        for e in tr["events"]:
            c[e["activity"]] += 1
    return [a for a, _ in c.most_common()]


def create_incomplete(traces, rate, rng):
    """Remove `rate` fraction of events per trace (keep >= 1 event).

    Returns (incomplete, removed_gt); removed_gt maps case_id -> the list of
    ground-truth events that were removed (activity/org/timestamp).
    """
    incomplete = []
    removed_gt = {}
    for tr in traces:
        evs = tr["events"]
        n = len(evs)
        keep = max(1, int(round(n * (1 - rate))))
        keep = min(keep, n)
        keep_idx = set(rng.sample(range(n), keep))
        inc, rem = [], []
        for i, e in enumerate(evs):
            if i in keep_idx:
                inc.append(dict(e))
            else:
                rem.append(dict(e))
        incomplete.append({"case_id": tr["case_id"], "events": inc})
        removed_gt[tr["case_id"]] = rem
    return incomplete, removed_gt


# ----------------------------------------------------------------------
# Deterministic shortest path
# ----------------------------------------------------------------------
def _deterministic_shortest_path(graph, u, v):
    """Return a deterministic shortest path from u to v (endpoints included).

    Edge cost = 1 / max(w(a,b), 1).  Among minimum-cost paths choose:
    (1) fewest hops, (2) lexicographically smallest label sequence.
    Returns None when no path exists.
    """
    if u == v:
        return [u]
    try:
        paths = list(nx.all_shortest_paths(
            graph, u, v,
            weight=lambda a, b, d: 1.0 / max(d.get("weight", 1), 1)))
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    if not paths:
        return None
    paths.sort(key=lambda p: (len(p), tuple(p)))
    return paths[0]


def _shortest_path_cb(cur, nxt, graph, act2org, rng=None):
    path = _deterministic_shortest_path(graph, cur["activity"], nxt["activity"])
    if path is None:
        return None
    return path[1:-1]


def _classify_ts_case(t0, t1, n_ins, ts_mode):
    if ts_mode == "none":
        return "none"
    if t0 is None and t1 is None:
        return "missing_both"
    if t0 is None or t1 is None:
        return "missing_one"
    if t1 > t0:
        return "ok"
    if t1 == t0:
        return "equal"
    return "reversed"


def _insert_intermediate(inter, cur, nxt, act2org, org_mode, ts_mode,
                         act2org_multi=None):
    """Build inserted events for an intermediate node list.

    org_mode:
      "map"         -> majority organisation (act2org).
      "map_context" -> if the preceding observed organisation is a candidate
                       organisation for the activity, use it; else majority.
      "preceding"   -> fallback to preceding organisation.
      "single:<org>"-> fixed single organisation.
    ts_mode: "interp" (linear interpolation) or "none" (missing-time sentinel).
    """
    out = []
    n_ins = len(inter)
    t0, t1 = cur["timestamp"], nxt["timestamp"]
    ts_case = _classify_ts_case(t0, t1, n_ins, ts_mode)
    times = [None] * n_ins
    if ts_case == "ok":
        base = (t1 - t0) / (n_ins + 1)
        acc = t0
        for k in range(n_ins):
            acc += base
            times[k] = acc
    for k, act in enumerate(inter):
        if org_mode.startswith("single:"):
            org = org_mode.split(":", 1)[1]
        elif org_mode == "map":
            org = act2org.get(act, cur["organization"])
        elif org_mode == "map_context":
            cands = (act2org_multi.get(act, {}) if act2org_multi else {})
            if cur["organization"] in cands:
                org = cur["organization"]
            else:
                org = act2org.get(act, cur["organization"])
        else:  # "preceding"
            org = cur["organization"]
        out.append({"activity": act, "organization": org,
                    "timestamp": times[k] if ts_mode != "none" else None,
                    "is_inserted": True, "_ts_case": ts_case})
    return out


def _gap_completion(incomplete, graph, act2org, org_mode, ts_mode,
                    insert_callback, act2org_multi=None):
    """Shared skeleton: for each adjacent observed pair, insert intermediate
    activities when the graph has no direct edge; every observed event is
    appended exactly once (consecutive duplicates are preserved)."""
    completed = []
    no_path = 0
    for tr in incomplete:
        evs = [dict(e) for e in tr["events"]]
        new_evs = []
        if not evs:
            completed.append({"case_id": tr["case_id"], "events": []})
            continue
        first = dict(evs[0])
        first["is_inserted"] = False
        new_evs.append(first)
        for i in range(len(evs) - 1):
            cur, nxt = evs[i], evs[i + 1]
            u, v = cur["activity"], nxt["activity"]
            if not graph.has_edge(u, v):
                inter = insert_callback(cur, nxt, graph, act2org)
                if inter is None:
                    no_path += 1
                else:
                    new_evs.extend(_insert_intermediate(
                        inter, cur, nxt, act2org, org_mode, ts_mode,
                        act2org_multi))
            c = dict(nxt)
            c["is_inserted"] = False
            new_evs.append(c)
        completed.append({"case_id": tr["case_id"], "events": new_evs})
    return completed, no_path


def our_method(incomplete, graph, act2org, mode="full", act2org_multi=None):
    """Full SCoIn-Miner. mode in {"full","no_path","no_org","no_ts"}.

    - full:   path inference + context-aware org attribution + timestamp.
    - no_path: no insertion (observed events only).
    - no_org:  path inference + fallback org (preceding) + timestamp.
    - no_ts:   path inference + context org, missing-time sentinel.
    """
    if mode == "no_path":
        completed = []
        for tr in incomplete:
            evs = [dict(e) for e in tr["events"]]
            for e in evs:
                e["is_inserted"] = False
            completed.append({"case_id": tr["case_id"], "events": evs})
        return completed, 0

    org_mode = {"full": "map_context", "no_org": "preceding",
                "no_ts": "map_context"}[mode]
    ts_mode = "interp" if mode != "no_ts" else "none"
    return _gap_completion(incomplete, graph, act2org, org_mode, ts_mode,
                           _shortest_path_cb, act2org_multi)


def shortest_path_only(incomplete, graph, act2org):
    """Baseline 1: shortest-path completion WITHOUT organisational attribution
    or timestamp estimation (fallback org = preceding observed org, ts=None)."""
    return _gap_completion(incomplete, graph, act2org, "preceding", "none",
                           _shortest_path_cb)


def random_completion(incomplete, graph, act2org, org_list, rng):
    def cb(cur, nxt, graph, act2org, rng=rng):
        nodes = [n for n in graph.nodes()
                 if n not in (cur["activity"], nxt["activity"])]
        if not nodes:
            return None
        k = rng.randint(1, 3)
        return rng.sample(nodes, k=min(k, len(nodes)))
    return _gap_completion(incomplete, graph, act2org, "single:RANDOM",
                           "interp", cb)


def frequency_completion(incomplete, graph, act2org, freq_list, org_list):
    def cb(cur, nxt, graph, act2org):
        cands = [a for a in freq_list
                 if a not in (cur["activity"], nxt["activity"])]
        return cands[:2] if cands else None
    return _gap_completion(incomplete, graph, act2org, "map", "interp", cb)


def single_org_completion(incomplete, graph, act2org, default_org):
    return _gap_completion(incomplete, graph, act2org,
                           "single:" + default_org, "interp",
                           _shortest_path_cb)


def perturb_graph(G, rng, add_frac=0.2, remove_frac=0.2):
    """Copy G, add/remove a fraction of edges. Returns (H, n_added, n_removed).

    No self-loops are added; added edges get weight 1; only existing genuine
    edges are candidates for removal.
    """
    H = nx.DiGraph()
    H.add_nodes_from(G.nodes())
    for u, v, d in G.edges(data=True):
        H.add_edge(u, v, weight=d.get("weight", 1))

    nodes = list(H.nodes())
    existing = set(H.edges())
    non_edges = [(u, v) for u in nodes for v in nodes
                 if u != v and (u, v) not in existing]
    n_add = int(round(add_frac * len(existing)))
    n_rem = int(round(remove_frac * len(existing)))

    if non_edges and n_add > 0:
        for u, v in rng.sample(non_edges, k=min(n_add, len(non_edges))):
            H.add_edge(u, v, weight=1)
        n_add = min(n_add, len(non_edges))
    else:
        n_add = 0

    if existing and n_rem > 0:
        to_remove = rng.sample(list(existing), k=min(n_rem, len(existing)))
        H.remove_edges_from(to_remove)
        n_rem = len(to_remove)
    else:
        n_rem = 0
    return H, n_add, n_rem


def _multiset_match(keys_a, keys_b):
    ca = Counter(keys_a)
    cb = Counter(keys_b)
    return sum(min(ca[k], cb[k]) for k in cb)


def _order_preserving_pairs(inserted, removed):
    """Pair inserted events to removed events by activity, preserving order."""
    ins_by = defaultdict(list)
    rem_by = defaultdict(list)
    for e in inserted:
        ins_by[e["activity"]].append(e)
    for e in removed:
        rem_by[e["activity"]].append(e)
    pairs = []
    for act in ins_by:
        il, rl = ins_by[act], rem_by[act]
        for i in range(min(len(il), len(rl))):
            pairs.append((il[i], rl[i]))
    return pairs


def compute_metrics(completed, removed_gt, gt_by_case, graph):
    """Compute all documented metrics.

    completed : list of {"case_id", "events":[{activity,organization,
                 timestamp,is_inserted,_ts_case}]}
    removed_gt: {case_id: [removed ground-truth events]}
    gt_by_case: {case_id: [full ground-truth events]}
    graph     : reference graph
    """
    n_removed = sum(len(v) for v in removed_gt.values())
    n_inserted = 0
    n_traces = len(completed)

    ca_act_num = 0
    ca_org_num = 0
    n_order_exact = 0
    n_order_org_exact = 0
    n_order_evaluated = 0
    ts_errors = []
    ts_total = 0
    ts_ok = 0
    ts_cases = Counter()

    rc_all_num = rc_all_den = 0
    rc_ins_num = rc_ins_den = 0
    rc_cross_num = rc_cross_den = 0
    edges = set(graph.edges())

    for tr in completed:
        cid = tr["case_id"]
        evs = tr["events"]
        ins = [e for e in evs if e.get("is_inserted")]
        rem = removed_gt.get(cid, [])
        n_inserted += len(ins)
        for e in ins:
            ts_cases[e.get("_ts_case", "none")] += 1

        if rem:
            ca_act_num += _multiset_match([e["activity"] for e in ins],
                                          [e["activity"] for e in rem])
            ca_org_num += _multiset_match([(e["activity"], e["organization"])
                                           for e in ins],
                                          [(e["activity"], e["organization"])
                                           for e in rem])
            for ins_e, rem_e in _order_preserving_pairs(ins, rem):
                if ins_e["timestamp"] is not None and rem_e["timestamp"] is not None:
                    ts_total += 1
                    err = abs((ins_e["timestamp"] - rem_e["timestamp"]).total_seconds())
                    ts_errors.append(err)
                    if err <= 1800:
                        ts_ok += 1

        if cid in gt_by_case:
            n_order_evaluated += 1
            gt_acts = [e["activity"] for e in gt_by_case[cid]]
            comp_acts = [e["activity"] for e in evs]
            if comp_acts == gt_acts:
                n_order_exact += 1
            gt_acts_org = [(e["activity"], e["organization"])
                           for e in gt_by_case[cid]]
            comp_acts_org = [(e["activity"], e["organization"]) for e in evs]
            if comp_acts_org == gt_acts_org:
                n_order_org_exact += 1

        for i in range(len(evs) - 1):
            u, v = evs[i]["activity"], evs[i + 1]["activity"]
            uo, vo = evs[i]["organization"], evs[i + 1]["organization"]
            rc_all_den += 1
            if (u, v) in edges:
                rc_all_num += 1
            if evs[i].get("is_inserted") or evs[i + 1].get("is_inserted"):
                rc_ins_den += 1
                if (u, v) in edges:
                    rc_ins_num += 1
            if uo != vo:
                rc_cross_den += 1
                if (u, v) in edges:
                    rc_cross_num += 1

    return {
        "n_traces": n_traces,
        "n_removed": n_removed,
        "n_inserted": n_inserted,
        "ca_act": ca_act_num / n_removed if n_removed else None,
        "ca_org": ca_org_num / n_removed if n_removed else None,
        "ca_order_trace": (n_order_exact / n_order_evaluated
                           if n_order_evaluated else None),
        "ca_order_org_trace": (n_order_org_exact / n_order_evaluated
                               if n_order_evaluated else None),
        "ts_mae_seconds": (sum(ts_errors) / len(ts_errors)) if ts_errors else None,
        "ts_acc_1800": ts_ok / ts_total if ts_total else None,
        "ts_n_evaluated": ts_total,
        "ts_cases": dict(ts_cases),
        "rc_all": rc_all_num / rc_all_den if rc_all_den else None,
        "rc_inserted": rc_ins_num / rc_ins_den if rc_ins_den else None,
        "rc_crossorg": rc_cross_num / rc_cross_den if rc_cross_den else None,
    }
