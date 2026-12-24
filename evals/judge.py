"""judge(question, gold, answer) → pass or fail against the gold answer.

Reference-label check: `python -m evals.judge sample <setup> [<setup> ...]` fills evals/hand_labels.csv up to 100 rows and keeps the rows it has;
a stronger model fills the `label` column with pass or fail (decisions.md, Models 3); `python -m evals.judge agree` prints the two agreement numbers.
"""
import csv
import json
import random
import sys
from pathlib import Path

from rag import llm

JUDGE = "google/gemini-3.8-flash"
JUDGE_EFFORT = "medium"  # its reasoning cannot be turned off; the effort is fixed and saved in the results
JUDGE_VERSION = 2  # bump on any prompt change; it is part of the eval resume hash. Re-grade saved answers: python -m evals.run <setup> --rejudge
LABELS = Path("evals/hand_labels.csv")
RESULTS = Path("results")

SCHEMA = {
    "type": "object",
    "properties": {"verdict": {"type": "string", "enum": ["pass", "fail"]}, "reason": {"type": "string"}},
    "required": ["verdict", "reason"],
    "additionalProperties": False,
}

SYSTEM = """You grade an answer to a question about FDA documents against a gold answer written by an expert.
Return pass only when the answer gives every point in the gold answer and contradicts none of them. Extra correct detail is fine.
Different wording, units or number formats are fine when the values are equal (for example, 35 per 100,000 equals 0.035%).
Return fail when the answer misses any point of the gold answer, gives a wrong value, contradicts the gold answer, or does not answer.
Give a one-sentence reason."""


def judge(question, gold, answer):
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Question: {question}\n\nGold answer: {gold}\n\nAnswer to grade: {answer}"}]
    try:
        reply, meta, _ = llm.call(JUDGE, messages, schema=SCHEMA, effort=JUDGE_EFFORT)
    except llm.CallError as e:
        return {"verdict": "error", "judge_reason": str(e), "judge_cost": None}
    return {"verdict": reply["verdict"], "judge_reason": reply["reason"], "judge_cost": meta["cost"]}


def _items(setup):
    return json.loads((RESULTS / f"{setup}.json").read_text())["items"]


def sample(setups, n=100):
    """A random sample of judged answers, so the labels show the real mix. The file shows no verdict. Rows it already has stay as they are."""
    old = list(csv.reader(LABELS.open()))[1:] if LABELS.exists() else []
    have = {(row[0], row[1]) for row in old}
    judged = [(r, k, i) for r in setups for k, i in _items(r).items() if i["verdict"] in ("pass", "fail") and (r, k) not in have]
    pick = random.Random(0).sample(judged, min(max(0, n - len(old)), len(judged)))
    with LABELS.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["setup", "key", "question", "gold", "answer", "label"])
        w.writerows(old)
        for r, k, i in pick:
            w.writerow([r, k, i["question"], i["gold"], i["answer"], ""])
    print(f"added {len(pick)} rows to {LABELS}, now {len(old) + len(pick)}")


def _wilson(k, n, z=1.96):
    """95% range for k agreements out of n (Wilson score interval)."""
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return c - h, c + h


def agreement():
    """When the reference says pass, how often the judge says pass; the same for fail.

    Returns ({side: (agree, n, low, high)}, disagreements). The reference labels come from a stronger model (decisions.md, Models 3).
    """
    labels = list(csv.DictReader(LABELS.open()))
    items = {r: _items(r) for r in {x["setup"] for x in labels}}
    out, missed = {}, []
    for side in ("pass", "fail"):
        mine = [x for x in labels if x["label"].strip().lower() == side]
        same = 0
        for x in mine:
            verdict = items[x["setup"]][x["key"]]["verdict"]
            if verdict == side:
                same += 1
            else:
                missed.append(f"{x['setup']} {x['key']}: judge {verdict}, reference {side}\n  Q: {x['question']}")
        out[side] = (same, len(mine), *_wilson(same, len(mine)))
    return out, missed


def agree():
    out, missed = agreement()
    for m in missed:
        print(f"DISAGREE {m}\n")
    for side, (same, n, lo, hi) in out.items():
        print(f"Reference {side}: judge agrees {same}/{n} (95% range {lo:.0%} to {hi:.0%})")


if __name__ == "__main__":
    {"sample": lambda: sample(sys.argv[2:]), "agree": agree}[sys.argv[1]]()
