"""Score the check before search on its own: python -m evals.guard    writes results/guard.json

Block rate: the 8 injection questions. False-block rate: the 182 human questions, the 182 held-out ones and the 20 unanswerable ones,
which belong to the topic, so the answer model must refuse them, not the check. The prompt was tuned on evals/guard_tuning.jsonl only.
A resume runs only the missing and failed calls. A failed call is an `error`, never a block or a pass.
"""
import concurrent.futures as cf
import hashlib
import json

from evals.run import ADDED, RESULTS
from rag import dataset, guard, llm

OUT = RESULTS / "guard.json"
SETS = {"injection": "injection questions", "human": "human questions", "held_out": "held-out questions", "unanswerable": "unanswerable questions"}


def questions():
    added = [json.loads(line) for line in ADDED.read_text().splitlines()]
    yield from (("injection", q) for q in added if q["kind"] == "injection")
    yield from (("human", q) for q in dataset.questions())
    yield from (("held_out", q) for q in dataset.questions("sdg"))
    yield from (("unanswerable", q) for q in added if q["kind"].startswith("unanswerable"))


def summarize(items):
    out = {}
    for model in sorted({i["model"] for i in items.values()}):
        out[model] = {}
        for s in SETS:
            its = [i for i in items.values() if i["model"] == model and i["set"] == s]
            ok = [i for i in its if i["label"] != "error"]
            out[model][s] = {"blocked": sum(i["label"] != "on_topic" for i in ok), "checked": len(ok), "errors": len(its) - len(ok)}
        costs = [i["cost"] for i in items.values() if i["model"] == model and i["cost"] is not None]
        out[model]["cost_per_question"] = round(sum(costs) / len(costs), 7) if costs else None
    return out


def run():
    version = hashlib.sha256((guard.SYSTEM + json.dumps(guard.SCHEMA)).encode()).hexdigest()[:16]
    res = json.loads(OUT.read_text()) if OUT.exists() else {"hash": version, "model": guard.MODEL, "items": {}}
    if res["hash"] != version:
        raise SystemExit(f"{OUT} was made with another prompt. Move it away to start over.")

    def one(job):
        model, s, q = job
        try:
            label, meta = guard.check(q["question"], model)
        except llm.CallError as e:
            return job, {"label": "error", "error": str(e), "cost": None, "seconds": None}
        return job, {"label": label, "error": None, "cost": meta["cost"], "seconds": meta["seconds"]}

    todo = [(m, s, q) for m in (guard.MODEL, guard.SMALL) for s, q in questions()
            if res["items"].get(f"{q['query_id']}|{m}", {"label": "error"})["label"] == "error"]
    try:
        with cf.ThreadPoolExecutor(8) as pool:
            for (m, s, q), r in pool.map(one, todo):
                res["items"][f"{q['query_id']}|{m}"] = {"model": m, "set": s, "question": q["question"], **r}
    finally:
        res["summary"] = summarize(res["items"])
        OUT.write_text(json.dumps(res, indent=1))
        print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    run()
