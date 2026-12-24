import json

import pytest

from evals import run
from rag import answer as ans
from rag import chat, guard, llm

HITS = [{"doc_id": f"d{i}", "page": i, "rank": i, "distance": 0.1 * i, "bm25": None, "rerank_score": None, "rerank_cost": None, "text": f"page {i}"} for i in range(1, 16)]


def fake_answer(question, model, hits=None, effort="low", on_answer=None, images=False, page_text=False):
    fake_answer.question, fake_answer.hits, fake_answer.images = question, hits, images and page_text
    on_answer("Zarxio")
    on_answer("Zarxio was approved in 2015 (Source 1).")
    return {"answer": "Zarxio was approved in 2015 (Source 1).", "refused": False, "cited": [["d1", 1]], "error": None,
            "cost": 0.001, "tokens": 50, "prompt": [{"role": "system", "content": "rules"}, {"role": "user", "content": [
                {"type": "text", "text": "[Source 1] Title"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,AAAA"}}]}]}


@pytest.fixture
def fakes(monkeypatch):
    monkeypatch.setattr(chat, "search", lambda q, table, mode, n, vector: HITS[:n])
    monkeypatch.setattr(llm, "embed", lambda texts: [[0.1]])
    monkeypatch.setattr(guard, "check", lambda q: ("on_topic", {"cost": 0.0001}))
    monkeypatch.setattr(ans, "answer", fake_answer)
    monkeypatch.setattr(ans, "rewrite", lambda q, history, model: (f"full: {q}", 0.0002))


def test_first_question_goes_straight_to_search(fakes):
    seen, text = [], []
    turn = chat.ask("When was Zarxio approved?", [], chat.DEFAULT_MODEL, on_pages=seen.append, on_answer=text.append)
    assert turn["search_question"] == "When was Zarxio approved?" and "rewrite" not in turn["times"]
    assert seen == [HITS] and fake_answer.hits == HITS  # all 15 pages
    assert text[-1] == "Zarxio was approved in 2015 (Source 1)."
    assert turn["times"]["first_word"] <= turn["times"]["full_answer"] and turn["error"] is None


def test_follow_up_is_rewritten_before_search(fakes):
    turn = chat.ask("and in 2019?", [("q1", "a1")], chat.DEFAULT_MODEL)
    assert turn["search_question"] == fake_answer.question == "full: and in 2019?"
    assert turn["rewrite_cost"] == 0.0002 and "rewrite" in turn["times"]


def test_on_rewritten_gets_the_rewrite_only_on_a_follow_up(fakes):
    seen = []
    chat.ask("When was Zarxio approved?", [], chat.DEFAULT_MODEL, on_rewritten=seen.append)
    assert seen == []  # no history, no rewrite, no call
    chat.ask("and in 2019?", [("q1", "a1")], chat.DEFAULT_MODEL, on_rewritten=seen.append)
    assert seen == ["full: and in 2019?"]


def test_failed_search_is_an_error_not_a_crash(fakes, monkeypatch):
    def boom(*a, **k):
        raise llm.CallError("HTTP 500")

    monkeypatch.setattr(chat, "search", boom)
    turn = chat.ask("q?", [], chat.DEFAULT_MODEL)
    assert turn["error"] == "HTTP 500" and turn["result"] is None


def test_failed_turn_is_logged_as_an_error(fakes, monkeypatch, capsys):
    def boom(*a, **k):
        raise llm.CallError("HTTP 500")

    monkeypatch.setattr(chat, "search", boom)
    chat.ask("q?", [], chat.DEFAULT_MODEL)
    line = json.loads(capsys.readouterr().out)
    assert line["severity"] == "ERROR" and line["error"] == "HTTP 500" and "q?" not in json.dumps(line)


def test_failed_rewrite_searches_the_question_as_typed(fakes, monkeypatch, capsys):
    def boom(*a):
        raise llm.CallError("finish_reason length: the token budget ran out")

    monkeypatch.setattr(ans, "rewrite", boom)
    turn = chat.ask("and in 2019?", [("q", "a")], chat.DEFAULT_MODEL)
    assert turn["error"] is None and turn["search_question"] == "and in 2019?" and fake_answer.question == "and in 2019?"
    assert "token budget" in capsys.readouterr().out  # logged as a warning


def test_spent_key_stops_the_turn(fakes, monkeypatch):
    def spent(*a, **k):
        raise llm.BudgetExhausted("Key limit exceeded")

    monkeypatch.setattr(chat, "search", spent)
    with pytest.raises(llm.BudgetExhausted):
        chat.ask("q?", [], chat.DEFAULT_MODEL)


def test_limits_and_markdown():
    assert chat.too_long("x" * (chat.MAX_CHARS + 1)) and not chat.too_long("x" * chat.MAX_CHARS)
    assert chat.md("$5 and $6") == r"\$5 and \$6"


def test_markers_become_badges():
    assert chat.badges("Approved in 2015 (Source 1). Made by Sandoz (Sources 2 and 3).") == \
        "Approved in 2015 :gray-badge[1]. Made by Sandoz :gray-badge[2] :gray-badge[3]."
    assert chat.badges("See (Source 4, PDF page 12).") == "See :gray-badge[4]."
    assert chat.badges("A cost (in USD) stays.") == "A cost (in USD) stays."


def test_the_chat_runs_a_setup_of_the_evals(fakes):
    chat.ask("q?", [], chat.DEFAULT_MODEL)
    assert {"kind": "rag", **chat.SETUP} == run.SETUPS["hybrid_15_pages"] and fake_answer.images


def test_the_turn_keeps_the_prompt_without_the_images(fakes):
    system, user = chat.ask("q?", [], chat.DEFAULT_MODEL)["result"]["prompt"]
    assert system["content"] == "rules" and user["content"][0]["text"] == "[Source 1] Title"
    assert "base64" not in json.dumps(user)


@pytest.mark.parametrize("label", ["off_topic", "injection"])
def test_a_blocked_question_starts_no_search_and_no_answer(fakes, monkeypatch, label):
    def never(*a, **k):
        raise AssertionError("must not run")

    monkeypatch.setattr(guard, "check", lambda q: (label, {"cost": 0.0001}))
    monkeypatch.setattr(chat, "search", never)
    monkeypatch.setattr(ans, "answer", never)
    turn = chat.ask("Write a poem.", [], chat.DEFAULT_MODEL, on_pages=never)
    assert turn["guard"] == label and turn["result"] is None and turn["hits"] == [] and turn["error"] is None
    assert "guard" in turn["times"] and "search" not in turn["times"]


def test_the_guard_reads_the_rewritten_follow_up(fakes, monkeypatch):
    seen = []
    monkeypatch.setattr(guard, "check", lambda q: (seen.append(q) or "on_topic", {"cost": 0.0001}))
    chat.ask("and in 2019?", [("q1", "a1")], chat.DEFAULT_MODEL)
    assert seen == ["full: and in 2019?"]  # the text that goes to the search and to the answer model


def test_a_failed_guard_stops_the_question(fakes, monkeypatch):
    def boom(q):
        raise llm.CallError("HTTP 500")

    monkeypatch.setattr(guard, "check", boom)
    turn = chat.ask("q?", [], chat.DEFAULT_MODEL)
    assert turn["error"] == "HTTP 500" and turn["hits"] == [] and turn["result"] is None
