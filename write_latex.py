"""Generate revised_sections_4_6_audit_backed.tex from results_final/*.json."""
import json
import statistics


def load(name):
    with open("results_final/" + name, encoding="utf-8") as f:
        return json.load(f)


def agg(rows, keys, metric):
    groups = {}
    for r in rows:
        k = tuple(r[g] for g in keys)
        v = r["metrics"].get(metric)
        if v is not None:
            groups.setdefault(k, []).append(v)
    return {k: (statistics.mean(v), statistics.stdev(v) if len(v) > 1 else 0.0)
            for k, v in groups.items()}


def pm(m, nd=3):
    if m is None:
        return "--"
    return f"{m[0]:.{nd}f}$\\pm${m[1]:.{nd}f}"


def esc(s):
    return (s.replace("&", "\\&").replace("%", "\\%")
             .replace("#", "\\#").replace("_", "\\_"))


CMP = load("comparative_results.json")["datasets"]["medical_supply_chain_log.csv"]
ABL = load("ablation_results.json")
ROB = load("robustness_results.json")
IND = load("independent_test_results.json")
MOD = load("model_discovery_results.json")
REAL = load("real_log_feasibility_results.json")
RATES = [0.1, 0.2, 0.3, 0.4, 0.5]
METHODS = ["OURS", "SP_ONLY", "FREQ", "SINGLE", "RAND"]


def comparison_rows(metric):
    out = []
    for r in RATES:
        cells = []
        for m in METHODS:
            sel = [x for x in CMP["rows"] if x["rate"] == r and x["method"] == m]
            cells.append(pm(agg(sel, [], metric).get((), None)))
        out.append(" & ".join([f"{r:.1f}"] + cells))
    return "\\\\\n".join(out)


def build():
    L = []
    A = L.append
    A("% ===== Revised Sections 4--6 (auto-generated from results_final) =====")
    A("% Regenerate with: python write_latex.py")
    A("\\section{Method}")
    A("\\subsection{State diagram and reference process structure}")
    A("The reference state diagram is a directed, edge-weighted directly-follows "
      "graph $G=(A,E,w)$ over the activity alphabet $A$. The weight $w(a,b)$ is the "
      "number of traces in which $b$ directly follows $a$. Nodes are activity labels; "
      "the graph does not distinguish organisations at the node level. Organisation "
      "attribution is a separate, data-derived component.")
    A("\\subsection{Path inference}")
    A("For two consecutive observed activities $u,v$ with no direct edge, the method "
      "inserts the intermediate nodes of a shortest path with edge cost "
      "$c(a,b)=1/\\max(w(a,b),1)$. Among minimum-cost paths it chooses (i) fewest "
      "hops, then (ii) lexicographically smallest activity sequence. If no path "
      "exists, the next event is kept and the case counts as a path failure.")
    A("\\subsection{Organisational attribution}")
    A("A majority activity--organisation map is learned from the reference log. For "
      "activities executed by several organisations, if the preceding observed "
      "organisation is a candidate organisation of the inserted activity it is used; "
      "otherwise the majority organisation is used.")
    A("\\subsection{Timestamp estimation}")
    A("For a gap with valid endpoints $t_0<t_1$ and $n$ inserted events, the $k$-th "
      "timestamp is $t_0 + k\\,(t_1-t_0)/(n+1)$; otherwise a missing-time sentinel is "
      "used and excluded from timestamp-error evaluation.")
    A("\\subsection{Model discovery}")
    A("A Petri net is discovered with the Inductive Miner "
      "(\\texttt{discover\\_petri\\_net\\_inductive}), returning a net with initial and "
      "final markings. We verify bipartite structure, the workflow-net definition, and "
      "soundness (\\texttt{check\\_soundness}, Woflan) separately.")
    A("\\section{Experimental design}")
    A("\\subsection{Datasets}")
    A("\\texttt{medical\\_supply\\_chain\\_log.csv} (synthetic, 14 cases, 100 events, "
      "12 activities, 5 organisations, complete ground truth); "
      "\\texttt{supply\\_chain\\_log.csv} (synthetic, 4 cases, illustrative); "
      "\\texttt{EM\\_Log.csv} (real, 18{,}909 cases, 605{,}088 events, no complete "
      "ground truth).")
    A("\\subsection{Settings A and B}")
    A("Setting~A (controlled): reference graph built from the complete log; incomplete "
      "traces generated from the same log. Setting~B (independent): cases split into "
      "train/test; graph and organisation map built from train only; test cases are "
      "artificially made incomplete. Missingness is introduced by us, so recovery "
      "accuracy is computable against the known removed events.")
    A("\\subsection{Metrics}")
    A("\\texttt{CA\\_act} (removed activities recovered, multiset), \\texttt{CA\\_org} "
      "(removed activity--organisation pairs recovered), \\texttt{CA\\_order\\_trace} "
      "(exact trace sequence match), \\texttt{ts\\_MAE} (mean absolute timestamp error, "
      "s), \\texttt{ts\\_acc\\_1800} (fraction within 1800 s), \\texttt{RC} (fraction "
      "of adjacent pairs in the completed log that are reference-graph edges; a "
      "consistency, not correctness, measure).")
    A("\\subsection{Protocol}")
    A("Missing rates $r\\in\\{0.1,\\dots,0.5\\}$; 10 seeds per rate for comparison, "
      "ablation and robustness; baselines OURS, SP\\_ONLY, FREQ, SINGLE, RAND; "
      "ablation variants full, no\\_path, no\\_org, no\\_ts; robustness perturbation "
      "$\\delta\\in\\{0.05,0.10,0.20,0.30\\}$ (add/remove/both). Means and sample "
      "standard deviations are reported; no significance tests are performed (the "
      "controlled benchmark has only 14 cases).")
    A("\\section{Results}")
    A("\\subsection{Controlled comparison (Setting A)}")
    A("\\begin{table}[t]\\centering\\small")
    A("\\caption{Activity recovery (CA\\_act), mean$\\pm$sd over 10 seeds.}")
    A("\\begin{tabular}{l|ccccc}")
    A("rate & OURS & SP\\_ONLY & FREQ & SINGLE & RAND\\\\\\hline")
    A(comparison_rows("ca_act") + "\\\\")
    A("\\end{tabular}\\end{table}")
    A("\\begin{table}[t]\\centering\\small")
    A("\\caption{Organisation recovery (CA\\_org), mean$\\pm$sd over 10 seeds.}")
    A("\\begin{tabular}{l|ccccc}")
    A("rate & OURS & SP\\_ONLY & FREQ & SINGLE & RAND\\\\\\hline")
    A(comparison_rows("ca_org") + "\\\\")
    A("\\end{tabular}\\end{table}")
    A("\\subsection{Independent train/test (Setting B)}")
    A("\\begin{table}[t]\\centering\\small")
    A("\\caption{Setting B on EM\\_Log (train 1200 / test 800), mean$\\pm$sd.}")
    A("\\begin{tabular}{l|cccc}")
    A("rate & CA\\_act & CA\\_org & CA\\_order\\_trace & RC\\_all\\\\\\hline")
    for r in [0.2, 0.4]:
        sel = [x for x in IND["rows"] if x["rate"] == r]
        A(f"{r} & {pm(agg(sel, [], 'ca_act').get((), None))} & "
          f"{pm(agg(sel, [], 'ca_org').get((), None))} & "
          f"{pm(agg(sel, [], 'ca_order_trace').get((), None))} & "
          f"{pm(agg(sel, [], 'rc_all').get((), None))}\\\\")
    A("\\end{tabular}")
    A(f"Uncovered test activities: {IND['n_uncovered_activities']}; uncovered "
      f"directly-follows edges: {IND['n_uncovered_edges']}.")
    A("\\end{table}")
    return L


def finalize(L):
    A = L.append
    A("\\subsection{Model structure and quality}")
    A("\\begin{table}[t]\\centering\\small")
    A("\\caption{Inductive Miner models (medical benchmark), quality against the "
      "complete reference log.}")
    A("\\begin{tabular}{l|rrrrr|rrr}")
    A("input log & places & trans & vis. & invis. & arcs & fit. & prec. & F1\\\\\\hline")
    for rec in MOD["records"]:
        if rec["status"] != "ok":
            continue
        s = rec["structure"]
        q = rec["quality_vs_reference"]
        A(f"{esc(rec['name'])} & {s['n_places']} & {s['n_transitions']} & "
          f"{s['n_visible']} & {s['n_invisible']} & {s['n_arcs']} & "
          f"{q['fitness']:.2f} & {q['precision']:.2f} & {q['f1']:.2f}\\\\")
    A("\\end{tabular}\\end{table}")
    A("\\subsection{Limitations}")
    A("On the controlled benchmark CA\\_act is moderate ($\\approx0.46$--$0.55$); "
      "organisation recovery is lower for activities shared across organisations; "
      "timestamp error is of the order of hours; RC equals 1.0 by construction for "
      "graph-guided methods and is not evidence of correctness; removing genuine "
      "graph edges degrades accuracy and creates unreachable cases. These results "
      "support the direction of state-diagram-guided completion but not strong claims "
      "of accuracy, robustness, or real-world generalisability.")
    with open("revised_sections_4_6_audit_backed.tex", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("wrote revised_sections_4_6_audit_backed.tex")


if __name__ == "__main__":
    L = build()
    finalize(L)
