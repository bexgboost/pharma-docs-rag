from rag import dataset, parse


def test_clean():
    raw = "patho￾gens and immu\x02\r\nnity\r\n bullet here x"
    assert parse.clean(raw) == "pathogens and immunity\n• bullet here x"


def test_text_layer_records():
    recs = parse.parse("final_ce_dental_caries", "text_layer")
    pages = [p for d, p in dataset.corpus_map().values() if d == "final_ce_dental_caries"]
    assert [r["page"] for r in recs] == sorted(pages)  # counted from 1, one record per PDF page
    r = recs[0]
    assert set(r) == {"doc_id", "page", "doc_title", "slide_title", "text", "parser", "error"}
    assert r["text"].startswith(f"# {dataset.doc_titles()['final_ce_dental_caries']} | PDF page 1 | ")
    assert r["error"] is None


def test_book_pages_get_the_heading_path():
    title = next(r["slide_title"] for r in parse.parse("drug_resistance_book", "text_layer") if r["page"] == 120)
    assert title.startswith("Chapter 6: ") and title.endswith(" > References")  # not the book's own title, not "References" alone


def test_dataset_ocr_records_match_the_map():
    recs = parse.parse("final_ce_dental_caries", "dataset_ocr")
    assert len(recs) == len(parse.parse("final_ce_dental_caries", "text_layer"))
    assert all(r["parser"] == "dataset_ocr" for r in recs)


def test_page_image_is_a_jpeg_of_the_asked_width():
    import io

    from PIL import Image

    img = Image.open(io.BytesIO(parse.page_image("AAMkeynoteChoe2021", 1)))
    assert img.format == "JPEG" and abs(img.width - 800) <= 1
