from evals import paper_judge as pj
from rag import llm


def test_summary_counts_each_label_and_keeps_errors_out():
    m = "openai/gpt-6-luna"
    items = {"1": {"model": m, "judgment": "Correct", "cost": 0.004}, "2": {"model": m, "judgment": "Partially Correct", "cost": 0.006},
             "3": {"model": m, "judgment": "Incorrect", "cost": 0.005}, "4": {"model": m, "judgment": "Correct", "cost": 0.005},
             "5": {"model": m, "judgment": "error", "cost": None}}
    s = pj.summarize(items)[m]
    assert s["correct"] == 0.5 and s["partially_correct"] == 0.25 and s["incorrect"] == 0.25
    assert s["graded"] == 4 and s["errors"] == 1 and s["cost_per_answer"] == 0.005


def test_grade_sends_the_paper_prompt(monkeypatch):
    def call(model, messages, **kw):
        call.model, call.messages, call.kw = model, messages, kw
        return {"judgment": "Correct", "explanation": "ok"}, {"cost": 0.01}, {}

    monkeypatch.setattr(llm, "call", call)
    g = pj.grade({"question": "Q?", "gold": "G", "answer": "A (Source 1)"})
    assert g == {"judgment": "Correct", "explanation": "ok", "cost": 0.01}
    text = call.messages[0]["content"]
    assert "Query: Q?\n\nTrue Answer: G\n\nTest Answer: A (Source 1)" in text and "{" not in text.split("### Output")[0]
    assert call.model == "openai/gpt-5.2" and call.kw["effort"] == "medium"


def test_failed_grade_is_an_error(monkeypatch):
    def boom(*a, **k):
        raise llm.CallError("HTTP 500")

    monkeypatch.setattr(llm, "call", boom)
    assert pj.grade({"question": "q", "gold": "g", "answer": "a"})["judgment"] == "error"


def test_main_grades_only_the_model_asked_for(tmp_path, monkeypatch):
    base = {"kind": "labelled", "error": None, "question": "q", "gold": "g", "answer": "a"}
    (tmp_path / "s.json").write_text(pj.json.dumps({"items": {"1|a": {**base, "model": "a"}, "1|b": {**base, "model": "b"}}}))
    monkeypatch.setattr(pj, "RESULTS", tmp_path)
    monkeypatch.setattr(pj, "grade", lambda item: {"judgment": "Correct", "explanation": "", "cost": 0.003})
    pj.main("s", model="b")
    assert list(pj.json.loads((tmp_path / "s.paper_judge.json").read_text())["items"]) == ["1|b"]
