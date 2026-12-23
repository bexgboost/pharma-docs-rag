from evals import search_only


def test_rrf_puts_a_page_found_by_both_searches_first():
    assert search_only.rrf(["a", "b"], ["c", "b"])[0] == "b"


def test_rankings_reorder_only_their_own_candidates():
    item = {"vector": [["d", 1], ["d", 2]], "keyword": [["d", 3], ["d", 2]],
            "rerank": [[["d", 1], 0.1], [["d", 2], 0.5], [["d", 3], 0.9]]}
    r = search_only.rankings(item)
    assert r["vector"] == [("d", 1), ("d", 2)]
    assert r["vector + re-ranker"] == [("d", 2), ("d", 1)]
    assert r["hybrid + re-ranker"] == [("d", 3), ("d", 2), ("d", 1)]
