from evals import run


def test_cite_match():
    ev = {("a", 1): 2}
    assert run.cite_match([["a", 1], ["b", 2]], 0, ev) == 0.5
    assert run.cite_match([["a", 1]], 1, ev) == 0.5  # an invalid source number counts as wrong
    assert run.cite_match([], 0, ev) is None


def test_summary_keeps_errors_out_of_the_pass_rate():
    m = run.MODELS[0]
    base = {"model": m, "kind": "labelled", "refused": False, "citation_match": None, "cost": 0.001, "judge_cost": 0.001, "seconds": 2.0, "error": None}
    res = {"items": {
        "1": {**base, "verdict": "pass", "citation_match": 1.0},
        "2": {**base, "verdict": "fail", "citation_match": 0.0},
        "3": {**base, "verdict": "error", "error": "finish_reason length", "cost": None},
        "f1": {**base, "kind": "unanswerable_far", "verdict": None, "refused": True},
        "n1": {**base, "kind": "unanswerable_near", "verdict": None, "refused": False},
    }, "retrieval": {}}
    s = run.summarize(res)[m]
    assert s["pass_rate"] == 0.5 and s["errors"] == 1
    assert s["citation_match"] == 0.5
    assert s["refusal_rate_far"] == 1.0 and s["refusal_rate_near"] == 0.0
    assert s["cost_per_question"] == 0.002
