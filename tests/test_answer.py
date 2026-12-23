from rag import answer as ans
from rag import llm

HITS = [{"doc_id": "a", "page": 3, "text": "# A | PDF page 3 | x\n\nfoo"}, {"doc_id": "b", "page": 9, "text": "# B | PDF page 9 | y\n\nbar"}]
META = {"tokens": 10, "reasoning_tokens": 2, "cost": 0.0001, "seconds": 1.0}


def fake_call(reply, raw=None):
    def call(model, messages, **kw):
        fake_call.messages, fake_call.kw = messages, kw
        return reply, META, raw or {}

    return call


def test_rag_maps_source_numbers_to_pages(monkeypatch):
    monkeypatch.setattr(llm, "call", fake_call({"answer": "foo (Source 2)", "cited_sources": [2, 7], "refused": False}))
    r = ans.answer("q?", "m", hits=HITS)
    assert r["cited"] == [["b", 9]]
    assert r["invalid_citations"] == 1  # source 7 does not exist
    assert "[Source 1]" in fake_call.messages[1]["content"]
    assert r["cost"] == 0.0001 and r["error"] is None


def test_closed_book_sends_no_sources(monkeypatch):
    monkeypatch.setattr(llm, "call", fake_call({"answer": "x", "cited_sources": [], "refused": False}))
    ans.answer("q?", "m")
    assert "Source" not in fake_call.messages[1]["content"]
    assert fake_call.kw["schema"] == ans.SCHEMA


def test_web_flags_blocked_urls_and_counts_searches(monkeypatch):
    raw = {
        "choices": [{"message": {"annotations": [
            {"type": "url_citation", "url_citation": {"url": "https://www.fda.gov/x"}},
            {"type": "url_citation", "url_citation": {"url": "https://huggingface.co/datasets/vidore/x"}},
        ]}}],
        "usage": {"server_tool_use_details": {"web_search_requests": 2}},
    }
    monkeypatch.setattr(llm, "call", fake_call("text answer", raw))
    r = ans.answer("q?", "m", web=True)
    assert r["answer"] == "text answer" and r["searches"] == 2
    assert r["blocked_urls"] == ["https://huggingface.co/datasets/vidore/x"]
    assert fake_call.kw["tools"][0]["parameters"]["engine"] == "exa"


def test_web_search_with_no_results_is_an_error(monkeypatch):
    raw = {"choices": [{"message": {}}], "usage": {"server_tool_use_details": {"web_search_requests": 1}}}
    monkeypatch.setattr(llm, "call", fake_call("text", raw))
    assert ans.answer("q?", "m", web=True)["error"] == "web search returned no results"


def test_on_answer_gets_the_growing_answer(monkeypatch):
    final = {"answer": "Zarxio (Source 1)", "cited_sources": [1], "refused": False}

    def call(model, messages, **kw):
        for t in ['{"ans', '{"answer": "Zar', '{"answer": "Zarxio (Source 1)", "cited_sources": [1', '{"answer": "Zarxio (Source 1)", "cited_sources": [1], "refused": false}']:
            kw["on_text"](t)
        return final, META, {}

    monkeypatch.setattr(llm, "call", call)
    seen = []
    assert ans.answer("q?", "m", hits=HITS, on_answer=seen.append)["answer"] == "Zarxio (Source 1)"
    assert seen == ["", "Zar", "Zarxio (Source 1)", "Zarxio (Source 1)"]


def test_web_removes_luna_markers(monkeypatch):
    raw = {"choices": [{"message": {"annotations": [{"type": "url_citation", "url_citation": {"url": "https://www.fda.gov/x"}}]}}],
           "usage": {"server_tool_use_details": {"web_search_requests": 1}}}
    monkeypatch.setattr(llm, "call", fake_call("Zarxio, in 2015. \ue200cite\ue202turn0search0\ue201", raw))
    assert ans.answer("q?", "m", web=True)["answer"] == "Zarxio, in 2015."


def test_call_error_becomes_error_field(monkeypatch):
    def boom(*a, **k):
        raise llm.CallError("finish_reason length")

    monkeypatch.setattr(llm, "call", boom)
    r = ans.answer("q?", "m", hits=HITS)
    assert r["error"] == "finish_reason length" and r["answer"] is None


def test_rewrite_sends_the_chat_and_returns_the_question(monkeypatch):
    monkeypatch.setattr(llm, "call", fake_call(" How many ANDAs did FDA approve in 2019?\n"))
    q, cost = ans.rewrite("and in 2019?", [("How many ANDAs did FDA approve in 2018?", "781 (Source 1).")], "m")
    assert q == "How many ANDAs did FDA approve in 2019?" and cost == 0.0001
    sent = fake_call.messages[1]["content"]
    assert "approve in 2018" in sent and sent.endswith("Last question: and in 2019?")
    assert "schema" not in fake_call.kw and "effort" not in fake_call.kw  # plain text, no reasoning request


def test_images_send_each_page_as_a_picture_after_its_title(monkeypatch):
    monkeypatch.setattr(llm, "call", fake_call({"answer": "foo (Source 1)", "cited_sources": [1], "refused": False}))
    monkeypatch.setattr(ans, "page_image", lambda doc_id, page, width: b"jpeg")
    monkeypatch.setattr(ans.dataset, "doc_titles", lambda: {"a": "Title A", "b": "Title B"})
    r = ans.answer("q?", "m", hits=HITS, images=True)
    content = fake_call.messages[1]["content"]
    assert [c["type"] for c in content] == ["text", "image_url", "text", "image_url", "text"]
    assert content[2]["text"] == "[Source 2] Title B, PDF page 9" and content[-1]["text"] == "Question: q?"
    assert content[1]["image_url"]["url"] == "data:image/jpeg;base64,anBlZw=="
    assert "foo" not in str(content)  # the page text is not sent
    assert fake_call.messages[0]["content"] == ans.IMAGE_SYSTEM and r["cited"] == [["a", 3]]


def test_complete_adds_its_instruction_and_the_default_prompt_stays_the_same(monkeypatch):
    monkeypatch.setattr(ans.llm, "call", lambda *a, **kw: ({"answer": "a", "cited_sources": [1], "refused": False}, {}, {}))
    system = [ans.answer("q?", "m", hits=HITS, complete=c)["prompt"][0]["content"] for c in (False, True)]
    assert system == [ans.RAG_SYSTEM, ans.RAG_SYSTEM + "\n" + ans.COMPLETE]


def test_page_text_sends_small_images_each_with_its_text(monkeypatch):
    widths = []
    monkeypatch.setattr(ans.llm, "call", lambda *a, **kw: ({"answer": "a", "cited_sources": [1], "refused": False}, {}, {}))
    monkeypatch.setattr(ans, "page_image", lambda doc_id, page, width: widths.append(width) or b"jpeg")
    monkeypatch.setattr(ans.dataset, "doc_titles", lambda: {"a": "Title A", "b": "Title B"})
    system, user = ans.answer("q?", "m", hits=HITS, images=True, page_text=True)["prompt"]
    assert [c["type"] for c in user["content"]] == ["text", "image_url", "text"] * 2 + ["text"]
    assert user["content"][2]["text"] == f"Text of this page:\n{HITS[0]['text']}" and widths == [ans.SMALL_WIDTH] * 2
    assert "and then the text of the page" in system["content"]


def test_page_text_sends_images_for_the_first_5_pages_only(monkeypatch):
    monkeypatch.setattr(ans.llm, "call", lambda *a, **kw: ({"answer": "a", "cited_sources": [7], "refused": False}, {}, {}))
    monkeypatch.setattr(ans, "page_image", lambda doc_id, page, width: b"jpeg")
    monkeypatch.setattr(ans.dataset, "doc_titles", lambda: {"a": "Title A"})
    hits = [{"doc_id": "a", "page": n, "text": f"text {n}"} for n in range(1, 8)]
    r = ans.answer("q?", "m", hits=hits, images=True, page_text=True)
    system, user = r["prompt"]
    assert [c["type"] for c in user["content"]] == ["text", "image_url", "text"] * 5 + ["text", "text"] * 2 + ["text"]
    assert user["content"][-2]["text"] == "Text of this page:\ntext 7" and r["cited"] == [["a", 7]]
    assert system["content"] == ans.IMAGE_TEXT_SYSTEM + "\n" + ans.TEXT_ONLY
    assert ans.answer("q?", "m", hits=hits[:5], images=True, page_text=True)["prompt"][0]["content"] == ans.IMAGE_TEXT_SYSTEM


def test_combine_adds_its_instruction_after_the_page_text_prompt(monkeypatch):
    monkeypatch.setattr(ans.llm, "call", lambda *a, **kw: ({"answer": "a", "cited_sources": [1], "refused": False}, {}, {}))
    monkeypatch.setattr(ans, "page_image", lambda doc_id, page, width: b"jpeg")
    monkeypatch.setattr(ans.dataset, "doc_titles", lambda: {"a": "Title A", "b": "Title B"})
    system = [ans.answer("q?", "m", hits=HITS, images=True, page_text=True, combine=c)["prompt"][0]["content"] for c in (False, True)]
    assert system == [ans.IMAGE_TEXT_SYSTEM, ans.IMAGE_TEXT_SYSTEM + "\n" + ans.COMBINE]
