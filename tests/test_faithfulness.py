import pytest

from evals import faithfulness as fa
from evals.run import MODELS
from rag import llm


def test_split_reads_each_sentences_markers():
    text = "Zarxio was approved in 2015 (Source 1). It copies Neupogen (Sources 2 and 3).\n- Made by Sandoz (Source 1)\n1. No marker here."
    assert fa.split(text) == [
        {"text": "Zarxio was approved in 2015 (Source 1).", "cites": [1]},
        {"text": "It copies Neupogen (Sources 2 and 3).", "cites": [2, 3]},
        {"text": "Made by Sandoz (Source 1)", "cites": [1]},
        {"text": "No marker here.", "cites": []},
    ]


def test_label_needs_every_sentence(monkeypatch):
    monkeypatch.setattr(llm, "call", lambda *a, **k: ({"sentences": [{"n": 1, "label": "supported", "quote": "x"}]}, {"cost": 0.002}, {}))
    sents = [{"text": "A (Source 1).", "cites": [1]}, {"text": "B (Source 2).", "cites": [2]}]
    with pytest.raises(llm.CallError, match="expected 1..2"):
        fa.label("q?", ["page one", "page two"], sents)
    twice = [{"n": 1, "label": "supported", "quote": "x"}] * 2 + [{"n": 2, "label": "supported", "quote": "y"}]
    monkeypatch.setattr(llm, "call", lambda *a, **k: ({"sentences": twice}, {"cost": 0.002}, {}))
    with pytest.raises(llm.CallError, match="expected 1..2"):
        fa.label("q?", ["page one", "page two"], sents)


def test_split_keeps_a_marker_after_the_period_with_its_sentence():
    assert fa.split("Approved in 2015. (Source 4) Made by Sandoz. (Sources 1, 2)") == [
        {"text": "Approved in 2015 (Source 4).", "cites": [4]},
        {"text": "Made by Sandoz (Sources 1, 2).", "cites": [1, 2]},
    ]


def test_split_skips_page_numbers():
    assert fa.split("Approved in 2015 (Source 1, PDF page 4).")[0]["cites"] == [1]


def test_faithful_means_every_factual_sentence_is_supported():
    assert fa.faithful([{"label": "supported"}, {"label": "no_claim"}])
    assert not fa.faithful([{"label": "supported"}, {"label": "other_page"}])


def test_planted_errors():
    s = {"text": "Approved in 2015 for 35 adults (Source 1).", "cites": [1]}
    assert fa.mutate(s, "number", 5) == {"text": "Approved in 2016 for 35 adults (Source 1).", "cites": [1]}
    assert fa.mutate(s, "source", 5) == {"text": "Approved in 2015 for 35 adults (Source 2).", "cites": [2]}
    assert fa.mutate({"text": "No number (Source 1).", "cites": [1]}, "number", 5) is None


def test_summary_per_model():
    m = MODELS[0]
    sup, none = {"label": "supported", "cites": [1]}, {"label": "no_claim", "cites": []}
    out = {"items": {
        f"1|{m}": {"faithful": True, "cost": 0.004, "error": None, "sentences": [none, sup]},
        f"2|{m}": {"faithful": False, "cost": 0.004, "error": None,
                   "sentences": [{"label": "unsupported", "cites": [2]}, {"label": "other_page", "cites": []}]},
        f"3|{m}": {"error": "HTTP 500"},
    }}
    s = fa.summarize(out)[m]
    assert s == {"faithfulness": 0.5, "cited": 0.6667, "supported_when_cited": 0.5, "checked": 2, "errors": 1, "cost": 0.008}
