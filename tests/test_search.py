import numpy as np

from rag import index, llm, search

TEXTS = ["REMS program for opioids", "biosimilar interchangeable products", "drug shortage list",
         "naloxone overdose rescue", "generic drug approvals"]
VECS = {t: np.eye(8, dtype=np.float32)[i] for i, t in enumerate(TEXTS)}


def make_table(tmp_path, monkeypatch, name):
    monkeypatch.setattr(index, "INDEX_DIR", tmp_path)
    rows = [{"doc_id": "d", "page": i + 1, "doc_title": "D", "slide_title": "", "text": t, "vector": VECS[t]} for i, t in enumerate(TEXTS)]
    index.write_table(name, rows)
    # the question's vector equals the vector of the page that holds the question's words
    monkeypatch.setattr(llm, "embed", lambda texts: [next((VECS[t] for t in TEXTS if t.split()[0].lower() in texts[0].lower()), VECS[TEXTS[0]]).tolist()])


def test_vector_search(tmp_path, monkeypatch):
    make_table(tmp_path, monkeypatch, "t_vector")
    hits = search.search("naloxone dose?", "t_vector")
    assert hits[0]["page"] == 4 and hits[0]["rank"] == 1
    assert set(hits[0]) == {"doc_id", "page", "rank", "distance", "bm25", "rerank_score", "rerank_cost", "text"}
    assert len(hits) == 5


def test_hybrid_search_with_a_fully_quoted_question(tmp_path, monkeypatch):
    make_table(tmp_path, monkeypatch, "t_hybrid")
    hits = search.search('"REMS"', "t_hybrid", mode="hybrid")  # a phrase query: needs word positions in the index
    assert hits[0]["page"] == 1 and hits[0]["bm25"] is not None


def test_rerank_orders_the_candidates_by_the_rerankers_score(tmp_path, monkeypatch):
    make_table(tmp_path, monkeypatch, "t_rerank")
    monkeypatch.setattr(llm, "rerank", lambda question, texts: ([float("shortage" in t) for t in texts], 0.002))
    hits = search.search("naloxone dose?", "t_rerank", mode="hybrid", rerank=True)
    assert hits[0]["page"] == 3 and hits[0]["rank"] == 1
    assert hits[0]["rerank_score"] == 1.0 and hits[0]["rerank_cost"] == 0.002


def test_keyword_search_needs_no_embedding_and_returns_n_pages(tmp_path, monkeypatch):
    make_table(tmp_path, monkeypatch, "t_keyword")
    monkeypatch.setattr(llm, "embed", None)  # a call would fail
    hits = search.search("drug approvals or shortage", "t_keyword", mode="keyword")
    assert {h["page"] for h in hits} == {3, 5} and hits[0]["bm25"] is not None and hits[0]["distance"] is None
    assert len(search.search("drug approvals or shortage", "t_keyword", mode="keyword", n=1)) == 1
