from evals import judge as jd


def test_agreement_counts_each_side(tmp_path, monkeypatch):
    f = tmp_path / "labels.csv"
    f.write_text("setup,key,question,gold,answer,label\ns,1|m,q1,g,a,pass\ns,2|m,q2,g,a,pass\ns,3|m,q3,g,a,fail\n")
    monkeypatch.setattr(jd, "LABELS", f)
    monkeypatch.setattr(jd, "_items", lambda setup: {"1|m": {"verdict": "pass"}, "2|m": {"verdict": "fail"}, "3|m": {"verdict": "fail"}})
    out, missed = jd.agreement()
    assert out["pass"][:2] == (1, 2) and out["fail"][:2] == (1, 1)
    assert len(missed) == 1 and "2|m" in missed[0]
