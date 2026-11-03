from evals import report


def test_metrics_has_a_row_per_setup_and_model(tmp_path, monkeypatch):
    s = {m: {"pass_rate": 0.5, "citation_match": 0.6, "refusal_rate_far": 1.0, "refusal_rate_near": 0.9, "errors": 0,
             "cost_per_question": 0.001, "seconds_per_question": 2.0} for m in report.MODELS}
    f = {m: {"faithfulness": 0.45, "cited": 0.7, "supported_when_cited": 0.9} for m in report.MODELS}
    (tmp_path / "naive_rag.json").write_text(report.json.dumps({"summary": {**s, "retrieval": {"mrr": 0.6}}}))
    (tmp_path / "naive_rag.faithfulness.json").write_text(report.json.dumps({"summary": f}))
    (tmp_path / "closed_book.json").write_text(report.json.dumps({"summary": s}))
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    t = report.metrics()
    assert list(t.setup) == ["Closed-book"] * 3 + ["Naive RAG"] * 3  # build order, setups not run are left out
    assert t.iloc[3]["faithful answers"] == 0.45 and t.iloc[0]["model"] == "gpt-6-luna"
    assert report.retrieval().to_dict("records") == [{"setup": "Naive RAG", "mrr": 0.6}]


def test_best_recall_counts_the_ceiling(monkeypatch):
    qs = ({"evidence": {("a", 1): 1}}, {"evidence": {("a", i): 1 for i in range(10)}})
    monkeypatch.setattr(report.dataset, "questions", lambda: qs)
    assert report.best_recall(5) == 0.75  # (1 + 5/10) / 2
