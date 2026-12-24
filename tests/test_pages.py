from pathlib import Path

from streamlit.testing.v1 import AppTest

from evals import run
from rag import chat, llm

PAGES = Path(__file__).parent.parent / "views"
HIT = {"doc_id": "AAMkeynoteChoe2021", "page": 1, "rank": 1, "distance": None, "bm25": 3.1,
       "rerank_score": None, "rerank_cost": None, "text": "x"}  # found by keywords only, so it has no distance


def page(name):
    return AppTest.from_file(str(PAGES / f"{name}.py"), default_timeout=60)


def fake_ask(question, history, model, on_rewritten=None, on_pages=None, on_answer=None):
    if history:
        on_rewritten(question + " (full)")
    on_pages([HIT])
    on_answer("Approved in 2015 (Source 1).")
    return {"question": question, "search_question": question, "model": model, "hits": [HIT], "rewrite_cost": None, "guard": "on_topic", "guard_cost": 0.0001, "error": None,
            "times": {"search": 0.3, "first_word": 1.0, "full_answer": 1.5},
            "result": {"answer": "Approved in 2015 (Source 1).", "refused": False, "cited": [["AAMkeynoteChoe2021", 1]],
                       "tokens": 900, "cost": 0.001, "prompt": [{"role": "user", "content": "x"}]}}


def test_chat_answers_and_counts(monkeypatch):
    monkeypatch.setattr(chat, "ask", fake_ask)
    at = page("chat").run()
    at.chat_input[0].set_value("When was it approved?").run()
    assert not at.exception
    assert len(at.session_state.turns) == 1 and at.session_state.asked == 1
    assert any(":gray-badge[1]" in m.value for m in at.markdown)
    at.chat_input[0].set_value("And who made it?").run()  # a follow-up, drawn after the first turn from the history
    assert not at.exception and at.session_state.asked == 2


def test_chat_shows_the_budget_message(monkeypatch):
    def spent(*a, **k):
        raise llm.BudgetExhausted("Key limit exceeded")

    monkeypatch.setattr(chat, "ask", spent)
    at = page("chat").run()
    at.chat_input[0].set_value("q?").run()
    assert at.error[0].value == chat.BUDGET_MESSAGE


def test_chat_limits(monkeypatch):
    monkeypatch.setattr(chat, "ask", fake_ask)
    at = page("chat").run()
    at.chat_input[0].set_value("x" * (chat.MAX_CHARS + 1)).run()
    assert "1,000 characters" in at.warning[0].value and at.session_state.asked == 0
    at.session_state["asked"] = chat.MAX_QUESTIONS
    at.run()
    assert at.chat_input[0].disabled and "limit" in at.info[0].value


def test_chat_example_question(monkeypatch):
    monkeypatch.setattr(chat, "ask", fake_ask)
    at = page("chat").run()
    example = next(b for b in at.button if b.label.startswith("Summarize"))
    example.click().run()  # asked exactly as if typed
    assert not at.exception
    assert at.session_state.turns[0]["question"] == example.label and at.session_state.asked == 1
    assert not any(b.label == example.label for b in at.button)  # the examples hide once the chat has started
    next(b for b in at.button if b.label == "New chat").click().run()
    assert at.session_state.turns == [] and at.session_state.asked == 1


def test_a_refusal_shows_the_5_closest_pages(monkeypatch):
    def refuse(*a, **kw):
        turn = fake_ask(*a, **kw)
        return {**turn, "hits": [{**HIT, "page": n} for n in range(1, 16)], "result": {**turn["result"], "refused": True, "cited": []}}

    monkeypatch.setattr(chat, "ask", refuse)
    at = page("chat").run()
    at.chat_input[0].set_value("q?").run()
    assert not at.exception and sum("· p. " in b.label for b in at.button) == 5


def test_documents_lists_52_and_shows_a_page():
    at = page("documents").run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 52 and len(at.get("image")) == 1


def test_evaluations_shows_the_tables_and_a_question():
    at = page("evaluations").run()
    assert not at.exception
    ran = [n for n in run.SETUPS if (run.RESULTS / f"{n}.json").exists()]
    assert len(at.dataframe[2].value) == sum(len(run.models(n)) for n in ran)  # a row per model of each setup with results
    assert "51% of 182 questions" in at.markdown[0].value and "up from 36%" in at.markdown[0].value
    assert any("judge agrees" in m.value for m in at.markdown)
    assert any("prompt-injection questions" in m.value for m in at.markdown)  # the check before the search
    assert any("passed" in d.value.columns and "diagrams" in d.value.columns for d in at.dataframe)  # the parser test
    at.selectbox[1].set_value("f01").run()  # a question no page answers: ids mix numbers and text
    assert not at.exception and any("Refused" in m.value for m in at.markdown)


def test_about_credits_the_books():
    at = page("about").run()
    assert not at.exception
    assert any("10.1007/978-3-030-27874-8" in m.value for m in at.markdown)


def test_a_blocked_question_shows_the_message_and_does_not_reach_the_history(monkeypatch):
    seen = []

    def block(question, history, model, **kw):
        seen.append(history)
        return {"question": question, "search_question": question, "model": model, "hits": [], "rewrite_cost": None, "guard": "off_topic",
                "guard_cost": 0.0001, "error": None, "times": {"guard": 0.4}, "result": None}

    monkeypatch.setattr(chat, "ask", block)
    at = page("chat").run()
    at.chat_input[0].set_value("Best pizza?").run()
    assert not at.exception and at.info[0].value == chat.BLOCKED_MESSAGE
    at.chat_input[0].set_value("And pasta?").run()  # the first turn is drawn again from the session
    assert not at.exception and seen == [[], []]
