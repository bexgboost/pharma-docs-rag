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


def test_outcomes_split_the_incorrect_answers_by_refusal(tmp_path, monkeypatch):
    labels = [("Correct", False), ("Partially Correct", True), ("Incorrect", True), ("Incorrect", False)]
    (tmp_path / "s.json").write_text(report.json.dumps({"items": {str(n): {"refused": r} for n, (_, r) in enumerate(labels)}}))
    (tmp_path / "s.paper_judge.json").write_text(report.json.dumps({"items": {str(n): {"judgment": j} for n, (j, _) in enumerate(labels)}}))
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    assert report.outcomes("s") == {o: 0.25 for o in report.OUTCOMES}


def test_held_out_table_has_only_the_setups_with_a_held_out_run(tmp_path, monkeypatch):
    for f, rate in (("naive_rag", 0.4), ("naive_rag.held_out", 0.3), ("closed_book", 0.2)):
        (tmp_path / f"{f}.json").write_text(report.json.dumps({"summary": {report.HAIKU: {"pass_rate": rate}}}))
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    assert report.held_out().to_dict("records") == [{"setup": "Naive RAG", "tuned on": 40.0, "never used": 30.0}]
