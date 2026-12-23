import openai
import pytest

from rag import llm


def reply(content='{"a": 1}', finish="stop", **message):
    return {"choices": [{"finish_reason": finish, "message": {"content": content, **message}}], "usage": {}}


def test_good_json_reply():
    assert llm.check(reply(), want_json=True) == {"a": 1}


def test_good_text_reply():
    assert llm.check(reply("plain"), want_json=False) == "plain"


@pytest.mark.parametrize(
    "raw, why",
    [
        ({"error": {"message": "upstream failed"}}, "error in 200"),
        ({"choices": []}, "no choices"),
        (reply("", finish="length"), "length"),
        (reply(finish=None), "without a normal finish"),
        (reply(finish="error"), "without a normal finish"),
        (reply(None, finish="content_filter", refusal="no"), "content filter"),
        (reply("   "), "empty"),
        (reply('{"a": 1'), "not JSON"),
        (reply('[{"a": 1}]'), "not a JSON object"),
    ],
)
def test_silent_failures_raise(raw, why):
    with pytest.raises(llm.CallError, match=why):
        llm.check(raw, want_json=True)


class Chunk:
    def __init__(self, d):
        self.d = d

    def model_dump(self):
        return self.d


def delta(content=None, finish=None):
    return Chunk({"choices": [{"delta": {"content": content}, "finish_reason": finish}]})


def test_collect_joins_the_stream():
    seen = []
    raw = llm._collect([delta('{"a"'), delta(": 1}", finish="stop"), Chunk({"choices": [], "usage": {"cost": 0.001}})], seen.append)
    assert seen == ['{"a"', '{"a": 1}']
    assert llm.check(raw, want_json=True) == {"a": 1}
    assert raw["usage"]["cost"] == 0.001


def test_error_inside_the_stream_raises():
    raw = llm._collect([delta("Zar"), Chunk({"error": {"message": "upstream died"}, "choices": [{"delta": {}, "finish_reason": "error"}]})])
    with pytest.raises(llm.CallError, match="error in 200"):
        llm.check(raw, want_json=False)


def test_rate_limit_inside_the_stream_is_retried(monkeypatch):
    limited = openai.APIError("Provider returned error", request=None, body={"code": 429, "message": "Provider returned error"})
    tries = iter([limited, limited, [delta('{"a": 1}', finish="stop")]])

    def create(**kw):
        x = next(tries)
        if isinstance(x, Exception):
            raise x
        return x

    monkeypatch.setattr(llm.client.chat.completions, "create", create)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.call("m", [], schema={"type": "object"})[0] == {"a": 1}


def test_rerank_gives_one_score_per_document_in_document_order(monkeypatch):
    raw = {"results": [{"index": 1, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.2}], "usage": {"cost": 0.002}}
    monkeypatch.setattr(llm.client, "post", lambda path, **kw: raw)
    assert llm.rerank("q", ["a", "b"]) == ([0.2, 0.9], 0.002)


@pytest.mark.parametrize("raw", [{"error": {"message": "upstream failed"}}, {"results": [{"index": 0, "relevance_score": 0.2}]}])
def test_rerank_raises_on_an_error_or_a_missing_document(monkeypatch, raw):
    monkeypatch.setattr(llm.client, "post", lambda path, **kw: raw)
    with pytest.raises(llm.CallError):
        llm.rerank("q", ["a", "b"])
