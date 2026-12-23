from evals import image_pick


def test_reorder_puts_the_picked_pages_first_and_loses_none():
    pages = [("d", 1), ("d", 2), ("d", 3), ("d", 4)]
    assert image_pick.reorder(pages, [3, 1, 3, 99, 0]) == [("d", 3), ("d", 1), ("d", 2), ("d", 4)]
    assert image_pick.reorder(pages, []) == pages


def test_a_failed_call_is_an_error_and_not_scored(monkeypatch):
    def fail(*a, **kw):
        raise image_pick.llm.CallError("HTTP 500")

    monkeypatch.setattr(image_pick.answer, "_image_sources", lambda hits, question: [])
    monkeypatch.setattr(image_pick.llm, "call", fail)
    item = image_pick.ask("q", [("d", 1)])
    assert item == {"error": "HTTP 500"}
    assert image_pick.summarize({"1": item})["errors"] == 1
