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
    res["items"]["1"]["search_cost"] = 0.004
    assert run.summarize(res)[m]["cost_per_question"] == 0.003  # 4 answers have a cost


def test_rejudge_regrades_saved_answers_only(tmp_path, monkeypatch):
    m = run.MODELS[0]
    base = {"model": m, "kind": "labelled", "question": "q", "gold": "g", "answer": "a", "refused": False, "citation_match": None,
            "cost": 0.001, "judge_cost": 0.001, "seconds": 2.0, "error": None, "verdict": "pass", "judge_reason": "old"}
    items = {"1": base, "2": {**base, "error": "HTTP 500", "verdict": "error", "answer": None}, "f1": {**base, "kind": "unanswerable_far", "verdict": None}}
    (tmp_path / "closed_book.json").write_text(run.json.dumps({"hash": "old", "items": items, "retrieval": {}}))
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(run.jd, "judge", lambda q, g, a: {"verdict": "fail", "judge_reason": "new", "judge_cost": 0.002})
    run.rejudge("closed_book")
    out = run.json.loads((tmp_path / "closed_book.json").read_text())
    assert out["items"]["1"]["verdict"] == "fail" and out["items"]["1"]["answer"] == "a"
    assert out["items"]["2"]["verdict"] == "error" and out["items"]["f1"]["verdict"] is None  # a failed answer needs a full run
    assert out["hash"] == run.setup_hash(run.SETUPS["closed_book"])


def test_gold_pages_gives_every_evidence_page_with_its_text(monkeypatch):
    monkeypatch.setattr(run, "_parsed", lambda parser: {("b", 2): "page b2", ("a", 7): "page a7", ("a", 1): "page a1"})
    hits = run.gold_pages({"evidence": {("b", 2): 1, ("a", 7): 2, ("a", 1): 1}}, "text_layer")
    assert [(h["doc_id"], h["page"], h["rank"], h["text"]) for h in hits] == [("a", 1, 1, "page a1"), ("a", 7, 2, "page a7"), ("b", 2, 3, "page b2")]


def test_gold_pages_setup_has_no_unanswerable_questions():
    qs = run.load_questions(run.SETUPS["gold_pages"])
    assert len(qs) == 182 and {q["kind"] for q in qs} == {"labelled"}


def test_the_strong_model_runs_on_two_setups_only():
    assert [n for n in run.SETUPS if run.STRONG in run.models(n)] == ["reranked_page_images", "gold_page_images"]
    assert run.models("naive_rag") == run.MODELS
    assert run.STRONG not in run.MODELS  # the chat page offers MODELS to visitors


def test_the_10_page_setup_shows_haiku_10_pages_and_the_others_show_5(tmp_path, monkeypatch):
    from rag import search

    hits = [{"doc_id": "a", "page": n, "rank": n, "distance": 0.1, "bm25": None, "rerank_score": 0.5, "rerank_cost": 0.002, "text": "t"} for n in range(1, 11)]
    q = {"query_id": 1, "kind": "labelled", "question": "q", "gold": "g", "evidence": {("a", 7): 2}}
    seen = {}

    def answer(question, model, hits, **kw):
        seen.setdefault(model, []).append(len(hits))
        return {"model": model, "answer": "a", "refused": False, "cited": [["a", 7]], "invalid_citations": 0, "cost": 0.001,
                "seconds": 1.0, "error": None, "prompt": []}

    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "setup_hash", lambda setup: "h")
    monkeypatch.setattr(run, "load_questions", lambda setup, held_out: [q])
    monkeypatch.setattr(search, "search", lambda *a: hits)
    monkeypatch.setattr(run.ans, "answer", answer)
    monkeypatch.setattr(run.jd, "judge", lambda q, g, a: {"verdict": "pass", "judge_reason": "r", "judge_cost": 0.001})
    run.run("reranked_10_page_images")
    assert seen == {run.HAIKU: [10]}
    run.run("page_images")
    assert seen == {run.HAIKU: [10, 5], **{m: [5] for m in run.MODELS if m != run.HAIKU}}


def test_a_held_out_run_has_its_own_questions_and_file_and_runs_haiku_only(tmp_path, monkeypatch):
    from rag import search

    asked = []
    hits = [{"doc_id": "a", "page": n, "rank": n, "distance": 0.1, "bm25": None, "rerank_score": None, "rerank_cost": None, "text": "t"} for n in range(1, 16)]

    def answer(question, model, hits, **kw):
        asked.append((question, model))
        return {"model": model, "answer": "a", "refused": False, "cited": [], "invalid_citations": 0, "cost": 0.001,
                "seconds": 1.0, "error": None, "prompt": []}

    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "setup_hash", lambda setup: "h")
    monkeypatch.setattr(search, "search", lambda *a: hits)
    monkeypatch.setattr(run.ans, "answer", answer)
    monkeypatch.setattr(run.jd, "judge", lambda q, g, a: {"verdict": "pass", "judge_reason": "r", "judge_cost": 0.001})
    run.run("naive_rag", limit=2, held_out=True)
    assert sorted(asked) == sorted((q["question"], run.HAIKU) for q in run.dataset.questions("sdg")[:2])
    summary = run.json.loads((tmp_path / "naive_rag.held_out.json").read_text())["summary"]
    assert summary[run.HAIKU]["pass"] == 2 and not (tmp_path / "naive_rag.json").exists()
