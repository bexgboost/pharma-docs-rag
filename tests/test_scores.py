import math

import pytest

from evals import scores

EV = {("a", 1): 2, ("a", 2): 1, ("b", 7): 1}
RANKED = [("x", 1), ("a", 2), ("y", 1), ("a", 1), ("z", 1), ("b", 7), ("x", 2), ("x", 3), ("x", 4), ("x", 5)]


def test_small_case():
    s = scores.all_scores(RANKED, EV)
    assert s["recall@5"] == pytest.approx(2 / 3)
    assert s["recall@10"] == 1.0
    assert s["r_cap@5"] == pytest.approx(2 / 3)  # min(5, 3) = 3, so capped equals plain here
    assert s["hit@5"] == 1.0
    assert s["mrr"] == 0.5
    dcg = 1 / math.log2(3) + 2 / math.log2(5) + 1 / math.log2(7)
    ideal = 2 / math.log2(2) + 1 / math.log2(3) + 1 / math.log2(4)
    assert s["ndcg@10"] == pytest.approx(dcg / ideal)


def test_capped_recall_reaches_one_when_evidence_exceeds_k():
    ev = {("d", p): 1 for p in range(1, 8)}  # 7 evidence pages
    ranked = [("d", p) for p in range(1, 11)]
    s = scores.all_scores(ranked, ev)
    assert s["recall@5"] == pytest.approx(5 / 7)
    assert s["r_cap@5"] == 1.0
    assert s["ndcg@10"] == pytest.approx(1.0)


def test_nothing_found():
    s = scores.all_scores([("x", i) for i in range(10)], EV)
    assert s == {k: 0.0 for k in s}
