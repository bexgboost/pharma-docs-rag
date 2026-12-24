from evals import parser_test as pt


def test_the_20_pages_and_their_checks():
    ps = pt.pages()
    kinds = [p["kind"] for p in ps]
    assert len(ps) == 20 and all(3 <= len(p["checks"]) <= 5 for p in ps)
    assert (kinds.count("chart, pixels only"), kinds.count("table"), kinds.count("book page")) == (6, 2, 4)


def test_a_value_needs_its_label_and_series():
    c = {"value": 1804, "label": "2018", "series": "Biologic"}
    assert pt.passes("| Year | Drug INDs | Biologic INDs |\n|---|---|---|\n| 2017 | 5358 | 1662 |\n| 2018 | 5,397 | 1,804 |", c)
    assert pt.passes("<table><tr><th></th><th>2017</th><th>2018</th></tr><tr><td>Biologic INDs</td><td>1662</td><td>1804</td></tr></table>", c)  # turned
    assert not pt.passes("| Year | Drug INDs | Biologic INDs |\n|---|---|---|\n| 2017 | 5358 | 1804 |\n| 2018 | 5397 | 1662 |", c)  # wrong year
    assert not pt.passes("| Year | Drug INDs | Biologic INDs |\n|---|---|---|\n| 2018 | 1804 | 5397 |", c)  # wrong series
    assert pt.passes("| Quality Issues | 62% |\n| Unknown | 18% |", {"value": 62, "label": "Quality Issues", "series": None})  # no header row
    assert not pt.passes("1662\n1804\n2017\n2018\nBiologic INDs", c)  # numbers with no link to a label


def test_a_value_read_from_an_axis_has_a_tolerance():
    c = {"value": 19, "label": "2014", "series": "Requests", "tol": 1}
    assert pt.passes("| Year | RPD Requests |\n|---|---|\n| 2014 | 18.5 |", c)
    assert not pt.passes("| Year | RPD Requests |\n|---|---|\n| 2014 | 15 |", c)


def test_other_number_separators():
    assert pt.passes("| Year | Units | Price |\n|---|---|---|\n| 2016 | 2,983.458 | R$ 179,41 |", {"value": 2983458, "label": "2016", "series": None})
    assert pt.passes("| Year | Units | Price |\n|---|---|---|\n| 2015 | 2,708.328 | R$ 256,34 |", {"value": 256.34, "label": "2015", "series": "price"})


def test_a_row_keeps_its_cells_together():
    c = {"row": ["Dermatologic Surgery", "9", "3-20", "4", "1", "5"]}
    assert pt.passes("| Dermatologic Surgery | 9 (3–20) | 4 | 1 | 5 |", c)
    assert pt.passes("<tr><td>Dermatologic Surgery</td><td>9 (3-20)</td><td>4</td><td>1</td><td>5</td></tr>", c)
    assert not pt.passes("Partial Mastectomy\nDermatologic Surgery\n21 (0-50)\n9 (3-20)\n3\n4", c)  # column by column
    assert pt.passes("| RARE (N=113) | 19% |", {"row": ["RARE (N = 113)", "19%"]})
    assert pt.passes("Nov 23rd\nREGEN-COV", {"row": ["Nov 23", "REGEN-COV"]})
    assert not pt.passes("Boxed Warnings | 251 | 28 | 51", {"row": ["Boxed Warnings", "25", "28", "51"]})


def test_text_ignores_spacing_and_hyphenation():
    assert pt.passes("in these 2 docu-\nments and **hence**", {"text": "in these 2 documents and hence"})
