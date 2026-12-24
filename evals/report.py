"""Tables for the Evaluations page, read from results/*.json. No Streamlit code, so the tests can call it."""
import json

import pandas as pd

from evals.run import HAIKU, MODELS, RESULTS, SETUPS, models
from rag import dataset

LABELS = {"closed_book": "Closed-book", "web_search": "Web search", "naive_rag": "Naive RAG", "dataset_ocr": "Dataset OCR",
          "page_images": "Page images", "reranked_page_images": "Re-ranked page images",
          "reranked_10_page_images": "Re-ranked page images (10 pages)",
          "complete_page_images": "Re-ranked page images (complete answers)",
          "small_images_and_text": "Re-ranked small images with text",
          "hybrid_15_pages": "Hybrid search (15 pages)", "keyword_15_pages": "Keyword search (15 pages)",
          "hybrid_15_combine": "Hybrid search (15 pages, combine sources)",
          "hybrid_15_cited": "Hybrid search (15 pages, a source on every sentence)",
          "gold_pages": "Gold pages (text)", "gold_page_images": "Gold pages (images)"}


def load(name, kind=""):
    """results/<name>.json, or results/<name>.<kind>.json; None when it does not exist yet."""
    path = RESULTS / (f"{name}.{kind}.json" if kind else f"{name}.json")
    return json.loads(path.read_text()) if path.exists() else None


def metrics() -> pd.DataFrame:
    """One row per setup and answer model, in build order. Faithfulness exists for the RAG setups only."""
    rows = []
    for name in SETUPS:
        res, faith = load(name), load(name, "faithfulness")
        if res is None:
            continue
        for m in models(name):
            s, f = res["summary"][m], faith["summary"][m] if faith else {}
            rows.append({"setup": LABELS[name], "model": m.split("/")[1], "pass rate": s["pass_rate"],
                         "citation match": s["citation_match"], "refusal (far)": s["refusal_rate_far"],
                         "refusal (near miss)": s["refusal_rate_near"], "faithful answers": f.get("faithfulness"),
                         "cited sentences": f.get("cited"), "supported when cited": f.get("supported_when_cited"),
                         "errors": s["errors"], "cost per question ($)": s["cost_per_question"],
                         "seconds per question": s["seconds_per_question"]})
    return pd.DataFrame(rows)


OUTCOMES = ["Correct", "Partly correct", "Refused by mistake", "Incorrect"]


def outcomes(name) -> dict[str, float]:
    """The share of each outcome: the paper judge's three labels, with "Incorrect" split by refusal. `name` can end in ".held_out"."""
    answers, grades = load(name)["items"], load(name, "paper_judge")["items"]
    counts = dict.fromkeys(OUTCOMES, 0)
    for k, g in grades.items():
        i = {"Correct": 0, "Partially Correct": 1}.get(g["judgment"], 2 if answers[k]["refused"] else 3)
        counts[OUTCOMES[i]] += 1
    return {o: n / len(grades) for o, n in counts.items()}


def held_out() -> pd.DataFrame:
    """haiku's pass rate (%) on the questions that guided every choice and on those no choice used, best held-out score first."""
    rows = [{"setup": LABELS[n], "tuned on": load(n)["summary"][HAIKU]["pass_rate"] * 100, "never used": r["summary"][HAIKU]["pass_rate"] * 100}
            for n in SETUPS if (r := load(n, "held_out"))]
    return pd.DataFrame(rows).sort_values("never used", ascending=False, ignore_index=True)


PARSERS = {"gemini": "Gemini 3 Flash", "lighton": "LightOnOCR-3-0.8B", "docling": "Docling + Granite", "nemotron": "Nemotron-3.5-Parse",
           "dataset_ocr": "Dataset OCR", "text_layer": "PDF text layer"}
PAGE_KINDS = {"charts": ("chart, pixels only", "chart, printed numbers"), "tables": ("table",), "diagrams": ("diagram",), "text, books": ("text slide", "book page")}


def parser_test() -> pd.DataFrame:
    """One row per parser that read all 20 pages, best first: checks passed in total and per kind of page, median time and mean cost per page."""
    rows = []
    for name, p in load("parser_test").items():
        s = p["summary"]
        if s["pages"] == 20:
            rows.append({"parser": PARSERS[name], "passed": s["passed"], **{k: "/".join(str(sum(s["by_kind"][x][n] for x in xs)) for n in (0, 1)) for k, xs in PAGE_KINDS.items()},
                         "seconds per page": s["seconds_per_page"] or None,  # 0: a saved parse that the test did not time
                         "cost per page ($)": s["cost_per_page"] if s["seconds_per_page"] else None})
    return pd.DataFrame(rows).sort_values("passed", ascending=False, ignore_index=True)


def guard() -> dict:
    """The guard's counts per question set, for the model the chat uses."""
    res = load("guard")
    return res["summary"][res["model"]]


def retrieval() -> pd.DataFrame:
    """One row per RAG setup with the search scores."""
    return pd.DataFrame([{"setup": LABELS[n], **r["summary"]["retrieval"]}
                         for n in SETUPS if (r := load(n)) and r["summary"].get("retrieval")])


def best_recall(k):
    """The highest plain Recall@k any search can reach: a question with more than k evidence pages caps it."""
    qs = dataset.questions()
    return sum(min(1, k / len(q["evidence"])) for q in qs) / len(qs)
