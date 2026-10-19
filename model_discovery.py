"""Petri-net / workflow-net discovery and structural/quality validation.

Uses PM4Py (2.7.9.4).  Discovery algorithm: Inductive Miner
(pm4py.discover_petri_net_inductive), which returns a PM4Py PetriNet with
initial and final markings and (for most logs) a sound workflow net.

We deliberately separate three checks:
  * structural validity (bipartite, no transition-transition arcs),
  * workflow-net definition (unique source/sink, all nodes on a path),
  * soundness (pm4py.check_soundness / Woflan).
"""
import pm4py
from pm4py.objects.log.obj import EventLog, Trace, Event


def traces_to_event_log(completed_traces):
    """Convert completed traces into a PM4Py EventLog."""
    log = EventLog()
    for tr in completed_traces:
        t = Trace()
        t.attributes["concept:name"] = tr["case_id"]
        for e in tr["events"]:
            ev = Event()
            ev["concept:name"] = e["activity"]
            if e.get("timestamp") is not None:
                ev["time:timestamp"] = e["timestamp"]
            if e.get("organization") is not None:
                ev["org:group"] = e["organization"]
            t.append(ev)
        log.append(t)
    return log


def discover(log, algo="inductive"):
    """Discover a Petri net. Returns (net, im, fm) or (None,None,None) on failure."""
    try:
        if algo == "inductive":
            return pm4py.discover_petri_net_inductive(log)
        if algo == "heuristics":
            return pm4py.discover_petri_net_heuristics(log)
        if algo == "alpha":
            return pm4py.discover_petri_net_alpha(log)
        raise ValueError("unknown algo " + algo)
    except Exception as e:
        print("discovery failed:", repr(e))
        return None, None, None


def model_structure(net):
    """Count model elements."""
    trans = list(net.transitions)
    visible = [t for t in trans if t.label is not None]
    invisible = [t for t in trans if t.label is None]
    return {
        "n_places": len(net.places),
        "n_transitions": len(trans),
        "n_visible": len(visible),
        "n_invisible": len(invisible),
        "n_arcs": len(net.arcs),
        "visible_labels": sorted(set(t.label for t in visible)),
    }


def structural_checks(net):
    """Bipartite and arc-validity checks."""
    t2t = 0
    p2p = 0
    for a in net.arcs:
        s, t = type(a.source).__name__, type(a.target).__name__
        if s == "Transition" and t == "Transition":
            t2t += 1
        if s == "Place" and t == "Place":
            p2p += 1
    return {
        "bipartite": (t2t == 0 and p2p == 0),
        "n_transition_transition_arcs": t2t,
        "n_place_place_arcs": p2p,
    }


def wfnet_checks(net, im, fm):
    """Workflow-net definition checks (structure, not soundness)."""
    in_deg = {n: 0 for n in list(net.places) + list(net.transitions)}
    out_deg = {n: 0 for n in list(net.places) + list(net.transitions)}
    for a in net.arcs:
        out_deg[a.source] += 1
        in_deg[a.target] += 1

    sources = [n for n in net.places if in_deg[n] == 0]
    sinks = [n for n in net.places if out_deg[n] == 0]

    # directed reachability (source -> all; all -> sink)
    def reachable_from(start):
        seen = {start}
        stack = [start]
        while stack:
            n = stack.pop()
            for a in n.out_arcs:
                m = a.target
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        return seen

    def can_reach_sink(start):
        seen = {start}
        stack = [start]
        while stack:
            n = stack.pop()
            for a in n.out_arcs:
                m = a.target
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        return any(s in seen for s in sinks)

    all_nodes = set(in_deg.keys())
    src = sources[0] if len(sources) == 1 else None
    snk = sinks[0] if len(sinks) == 1 else None
    all_on_path = False
    n_reachable = None
    if src is not None:
        reach = reachable_from(src)
        n_reachable = len(reach)
        all_on_path = (reach == all_nodes)

    isolated = [n for n in all_nodes if in_deg[n] == 0 and out_deg[n] == 0]

    return {
        "unique_source_place": (len(sources) == 1),
        "unique_sink_place": (len(sinks) == 1),
        "n_sources": len(sources),
        "n_sinks": len(sinks),
        "n_nodes": len(all_nodes),
        "n_reachable_from_source": n_reachable,
        "all_nodes_on_source_sink_path": all_on_path,
        "n_isolated_nodes": len(isolated),
    }


def model_quality(log, net, im, fm):
    """Token-based replay fitness and precision + F1 (0..1)."""
    try:
        fit = pm4py.fitness_token_based_replay(log, net, im, fm)
        fitness = fit.get("log_fitness")
    except Exception as e:
        print("fitness failed:", repr(e))
        fitness = None
    try:
        precision = pm4py.precision_token_based_replay(log, net, im, fm)
    except Exception as e:
        print("precision failed:", repr(e))
        precision = None
    f1 = None
    if fitness is not None and precision is not None and (fitness + precision) > 0:
        f1 = 2 * fitness * precision / (fitness + precision)
    return {"fitness": fitness, "precision": precision, "f1": f1}


def soundness(net, im, fm):
    """Woflan soundness check. Returns (is_sound, diagnostics) or (None, None)."""
    try:
        return pm4py.check_soundness(net, im, fm)
    except Exception as e:
        print("soundness failed:", repr(e))
        return None, None
