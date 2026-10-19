"""Unit tests for the corrected completion framework (experiment_core)."""
import unittest
import random

import networkx as nx

import experiment_core as ec


def ev(act, org="o", ts=None, idx=0):
    return {"activity": act, "organization": org, "timestamp": ts, "_idx": idx}


def trace(case, acts):
    return {"case_id": case, "events": [ev(a, idx=i) for i, a in enumerate(acts)]}


class TestGapCompletion(unittest.TestCase):
    def setUp(self):
        self.G = nx.DiGraph()
        self.G.add_edge("A", "A", weight=2)
        self.G.add_edge("A", "B", weight=1)
        self.G.add_edge("B", "B", weight=2)
        self.G.add_edge("B", "C", weight=1)
        self.G.add_edge("C", "D", weight=1)
        self.a2o = {"A": "o", "B": "o", "C": "o", "D": "o"}

    def acts(self, comp):
        return [e["activity"] for e in comp[0]["events"]]

    def test_two_consecutive_same_activity(self):
        comp, np_ = ec.our_method([trace("c", ["A", "A"])], self.G, self.a2o)
        self.assertEqual(self.acts(comp), ["A", "A"])
        self.assertEqual(np_, 0)

    def test_three_consecutive_same_activity(self):
        comp, _ = ec.our_method([trace("c", ["A", "A", "A"])], self.G, self.a2o)
        self.assertEqual(self.acts(comp), ["A", "A", "A"])

    def test_normal_distinct_direct_follow(self):
        comp, np_ = ec.our_method([trace("c", ["A", "B"])], self.G, self.a2o)
        self.assertEqual(self.acts(comp), ["A", "B"])
        self.assertEqual(np_, 0)

    def test_one_intermediate_insertion(self):
        # A -> C has no direct edge; shortest path A->B->C inserts B
        comp, np_ = ec.our_method([trace("c", ["A", "C"])], self.G, self.a2o)
        self.assertEqual(self.acts(comp), ["A", "B", "C"])
        self.assertEqual(np_, 0)

    def test_multiple_intermediate_insertion(self):
        # A -> D : path A->B->C->D inserts B, C
        comp, np_ = ec.our_method([trace("c", ["A", "D"])], self.G, self.a2o)
        self.assertEqual(self.acts(comp), ["A", "B", "C", "D"])
        self.assertEqual(np_, 0)

    def test_duplicate_with_gap(self):
        # B -> B exists (self-loop), no insertion, both preserved
        comp, _ = ec.our_method([trace("c", ["B", "B"])], self.G, self.a2o)
        self.assertEqual(self.acts(comp), ["B", "B"])

    def test_no_path(self):
        G = nx.DiGraph()
        G.add_edge("A", "B", weight=1)  # no A->Z path, no Z node
        comp, np_ = ec.our_method([trace("c", ["A", "Z"])], G, {"A": "o", "B": "o", "Z": "o"})
        # A->Z: no path; Z appended, no intermediate
        self.assertEqual(self.acts(comp), ["A", "Z"])
        self.assertGreaterEqual(np_, 1)

    def test_equal_cost_shortest_path_deterministic(self):
        G = nx.DiGraph()
        G.add_edge("A", "X", weight=1)
        G.add_edge("X", "B", weight=1)
        G.add_edge("A", "Y", weight=1)
        G.add_edge("Y", "B", weight=1)
        a2o = {"A": "o", "X": "o", "Y": "o", "B": "o"}
        # deterministic rule picks lexicographically smallest intermediate: X
        comp, _ = ec.our_method([trace("c", ["A", "B"])], G, a2o)
        self.assertEqual(self.acts(comp), ["A", "X", "B"])
        # repeat to confirm determinism
        comp2, _ = ec.our_method([trace("c", ["A", "B"])], G, a2o)
        self.assertEqual(self.acts(comp2), ["A", "X", "B"])


class TestHeadTailMissing(unittest.TestCase):
    def test_head_and_tail_not_reconstructed(self):
        # Head/tail missing events cannot be recovered by gap-based completion;
        # this is a documented limitation (no leading/trailing anchor).
        G = nx.DiGraph()
        G.add_edge("B", "C", weight=1)
        a2o = {"A": "o", "B": "o", "C": "o", "D": "o"}
        # original A,B,C,D; incomplete after removing A and D = B,C
        comp, _ = ec.our_method([trace("c", ["B", "C"])], G, a2o)
        self.assertEqual([e["activity"] for e in comp[0]["events"]], ["B", "C"])


class TestOrgMapping(unittest.TestCase):
    def test_majority_map(self):
        traces = [
            trace("c1", ["A", "B"]),
            trace("c2", ["A", "C"]),
        ]
        # A appears under o and o2 -> majority ambiguous? make explicit
        traces[0]["events"][0]["organization"] = "o"
        traces[1]["events"][0]["organization"] = "o2"
        multi = ec.derive_activity_org_multi(traces)
        self.assertEqual(set(multi["A"].keys()), {"o", "o2"})
        m = ec.derive_activity_org_map(traces, multi)
        # tie -> lexicographic smallest ('o' < 'o2')
        self.assertEqual(m["A"], "o")


if __name__ == "__main__":
    unittest.main(verbosity=2)
