import pandas as pd

from rag import dataset


def test_page_map_is_one_based_and_keeps_text_sorted_ids():
    # Inside a document the dataset sorts pages as text: 0, 1, 10, 11
    corpus = pd.DataFrame({"corpus_id": [3, 0, 1, 2], "doc_id": ["a"] * 4, "page_number_in_doc": [11, 0, 1, 10]})
    m = dataset.page_map(corpus)
    assert m.corpus_id.tolist() == [0, 1, 2, 3]
    assert m.page.tolist() == [1, 2, 11, 12]


def test_committed_page_map():
    m = dataset.corpus_map()
    assert len(m) == 2313
    assert m[2] == ("final_ce_dental_caries", 11)  # page index 10, sorted as text after 0 and 1


def test_questions_have_evidence():
    qs = dataset.questions()
    assert len(qs) == 182
    assert all(q["evidence"] and set(q["evidence"].values()) <= {1, 2} for q in qs)
    assert sum(len(q["evidence"]) > 5 for q in qs) == 42


def test_every_document_has_a_title():
    titles = dataset.doc_titles()
    assert set(titles) == set(dataset.doc_types())
    assert all(t.strip() for t in titles.values())


def test_held_out_questions_are_182_others_with_evidence():
    held_out = dataset.questions("sdg")
    assert len(held_out) == 182 and all(q["evidence"] and q["gold"] for q in held_out)
    assert not {q["query_id"] for q in held_out} & {q["query_id"] for q in dataset.questions()}
