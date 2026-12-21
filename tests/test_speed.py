from evals import speed


def test_summary_gives_median_and_p95():
    rows = [{"search": 0.3, "first_word": float(i), "full_answer": float(i) + 1} for i in range(1, 21)]
    s = speed.summarize(rows)
    assert s["turns"] == 20 and s["first_word"]["median"] == 10.5
    assert 19 <= s["first_word"]["p95"] <= 20 and s["full_answer"]["median"] == 11.5


def test_summary_skips_a_step_that_did_not_happen():
    s = speed.summarize([{"status": 0.1, "first_word": None, "full_answer": 2.0}, {"status": 0.2, "first_word": 1.0, "full_answer": 3.0}])
    assert s["status"]["median"] == 0.15 and s["first_word"] == {"median": 1.0, "p95": 1.0}
