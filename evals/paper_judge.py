"""The ViDoRe V3 paper's own judge, so our scores compare with the paper's (arXiv 2601.08620, Appendix I and Figure 24).

python -m evals.paper_judge <setup> [--model M] [--limit N]    writes results/<setup>.paper_judge.json; a re-run grades only new and failed items

The paper grades with GPT 5.2 at medium reasoning effort and three labels, and reports the share marked "Correct".
Its rule lets minor omissions pass. Our own judge (evals/judge.py) is stricter: it fails an answer that misses any point.
The saved answers are graded as they are; nothing is answered again.
"""
import argparse
import concurrent.futures as cf
import json
import statistics

from evals.run import RESULTS
from rag import llm

JUDGE = "openai/gpt-5.2"
EFFORT = "medium"
LABELS = ["Correct", "Partially Correct", "Incorrect"]
SCHEMA = {
    "type": "object",
    "properties": {"explanation": {"type": "string"}, "judgment": {"type": "string", "enum": LABELS}},
    "required": ["explanation", "judgment"],
    "additionalProperties": False,
}
# Figure 24, word for word; only the template's typo "{{ true_answer} }" is fixed
PROMPT = """You are an expert judge evaluating the accuracy of a test answer against a gold-standard true answer.
Your goal is to determine if the test answer captures the essential "core information."

### Evaluation Criteria:
- Correct: The test answer contains all core information of the true answer. Minor omissions of
non-essential details or the addition of minor, non-contradictory information should still be marked
as "Correct."
- Partially Correct: The test answer captures some of the core information, but suffers from
significant omissions or includes substantial extra information that was not requested or present in
the true answer.
- Incorrect: The test answer is fundamentally wrong, contradicts the true answer, or misses the core
information entirely.

### Input Data:
Query: {query}

True Answer: {true_answer}

Test Answer: {test_answer}

### Output Format:
Provide a very brief explanation for your judgment. You must output your final response in a JSON
format with two fields: "explanation" and "judgment" (which must be "Correct", "Partially Correct",
or "Incorrect")."""


def grade(item):
    text = PROMPT.format(query=item["question"], true_answer=item["gold"], test_answer=item["answer"])
    try:
        reply, meta, _ = llm.call(JUDGE, [{"role": "user", "content": text}], schema=SCHEMA, effort=EFFORT)
    except llm.CallError as e:
        return {"judgment": "error", "explanation": str(e), "cost": None}
    return {"judgment": reply["judgment"], "explanation": reply["explanation"], "cost": meta["cost"]}


def summarize(items):
    """Per answer model: the share of each label among the graded answers (errors left out), the errors and the cost."""
    out = {}
    for m in dict.fromkeys(i["model"] for i in items.values()):
        its = [i for i in items.values() if i["model"] == m]
        graded = [i for i in its if i["judgment"] in LABELS]
        share = {lab: round(sum(i["judgment"] == lab for i in graded) / len(graded), 4) if graded else None for lab in LABELS}
        costs = [i["cost"] for i in its if i["cost"] is not None]
        out[m] = {"correct": share["Correct"], "partially_correct": share["Partially Correct"], "incorrect": share["Incorrect"],
                  "graded": len(graded), "errors": len(its) - len(graded),
                  "cost_per_answer": round(statistics.mean(costs), 5) if costs else None}
    return out


def main(setup, limit=None, model=None):
    answers = json.loads((RESULTS / f"{setup}.json").read_text())["items"]
    path = RESULTS / f"{setup}.paper_judge.json"
    res = json.loads(path.read_text()) if path.exists() else {"setup": setup, "judge": JUDGE, "effort": EFFORT, "items": {}}
    # an answer that failed with an error is an error in the main results; it gets no grade here
    keys = [k for k, i in answers.items() if i["kind"] == "labelled" and not i["error"] and model in (None, i["model"])][:limit]
    todo = [k for k in keys if res["items"].get(k, {}).get("judgment") not in LABELS]
    with cf.ThreadPoolExecutor(8) as pool:
        for k, g in zip(todo, pool.map(lambda k: grade(answers[k]), todo)):
            res["items"][k] = {"model": answers[k]["model"], **g}
    res["summary"] = summarize(res["items"])
    path.write_text(json.dumps(res, indent=1))
    print(f"graded {len(todo)} answers")
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("setup")
    p.add_argument("--model", help="grade only this answer model")
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    main(a.setup, a.limit, a.model)
