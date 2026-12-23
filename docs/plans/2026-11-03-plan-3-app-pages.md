# Plan 3: the four app pages

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Definition of Done:**

- **Access:** the public Cloud Run URL opens the Chat page with no login.
- **Answer:** a visitor asks a question. The visitor sees a status line immediately, then the pages found, then the answer word by word. Each cited page appears as an image, with a link that opens the PDF at that page.
- **Follow-up:** a follow-up question works.
- **Details:** "How this answer was made" shows the pages with rank and score, the prompt, the model, the tokens, the cost and the time of each step.
- **Documents page:** it shows the 52 PDFs one page at a time.
- **Evaluations page:** it shows the metrics table for the four setups, a chart, the search scores, the checks on both judges, and a drill-down to each answer.
- **About page:** it credits the dataset and the books and states the limits.
- **Errors:** when the key's budget is used, the app shows the budget message. A failed call shows a short message. No page shows a stack trace.
- **Tests:** every test passes in CI.

This definition comes from `docs/definition-of-done.md` (Must-have by 6 Nov, Chat, Documents, Evaluations and About pages). Bex corrects it if it is wrong.

**Goal:** replace the hello-world page with the four app pages, on the naive RAG setup with haiku as the default model.

**Architecture:** `app.py` lists four pages with `st.navigation`. Each page file in `views/` only draws the page.

The logic that the tests need is in plain modules with no Streamlit code:

- `rag/chat.py`: one chat turn.
- `rag/answer.py`: `rewrite()`.
- `rag/parse.py`: `page_image()`.
- `evals/report.py`: the tables.

The chat calls the same `search()` and `answer()` as the evals, so the metrics describe what visitors see.

**Tech stack:** Streamlit 1.66.1 (`st.navigation`, `st.chat_input`, `st.status`, `st.badge`, `st.column_config.LinkColumn`, `streamlit.testing.v1.AppTest`), pypdfium2 5.14 (page images), pandas, LanceDB 0.41, the existing `rag/llm.py`.

**Spec:** `docs/specs/2026-10-29-pharma-docs-rag-design.md` (App).

**Reasons:** `docs/decisions.md` (App 1–15, Guardrails 1–3).

**Done for the whole project:** `docs/definition-of-done.md`.

---

## Scope

This plan builds the four pages for 6 Nov. It omits the parts that Bex moved to after 6 Nov:

- the check before search (Plan 2; the About page says so)
- the parser test
- hybrid search
- the re-ranker

Langfuse is no longer in the plan (Bex, 3 Nov).

## Choices for Bex before the build

Decided by Bex on 3 Nov:

1. **Length caps (Task 3):** the question has a cap of 1,000 characters.

   The answer has no separate cap. It keeps the 32,000-token limit of the evals, because a lower limit changes haiku's reasoning budget (`decisions.md`, Models 5). The $2 daily key limit already bounds the cost.

2. **Speed on the deployed app (Task 11), measured two ways:**

   - On the server: one log line per answer records the step times. This excludes the network.
   - In the browser: a timer in Chrome records when the status, the pages, the first answer word and the end appear on screen. This includes the network from Tashkent.

   Both results are saved in `results/speed.json`, and the Evaluations page shows both.

3. **No GitHub link on the About page (Task 9)** while the repo is private. The link needs one line of code later.
4. **No Langfuse.** The log line per answer and OpenRouter's activity log are enough (`decisions.md`, Tracking 2).
5. **Cloud Run memory (Task 5):** 2 GiB.

These points are already decided and need no choice from Bex:

- The Documents page shows one page at a time with a page picker, because the books have 373 and 452 pages.
- Page images are JPEG bytes in a small cache, so the cache stays near 30 MB.
- `client.showErrorDetails = "none"` hides every stack trace.
- The follow-up rewrite uses the default model with no reasoning request and a 300-token limit.
- "New chat" clears the chat but not the 20-question count.

## Cost of this plan (estimates)

| Item | Cost |
| --- | --- |
| Tests (all model calls are fakes) | $0 |
| One live rewrite check (Task 2) | under $0.01 |
| Local checks, about 20 questions (Task 10) | about $0.05 |
| Deployed checks and speed run, about 25 questions on the app key (Tasks 10–11) | about $0.05 |
| **Total** | **about $0.10** |
| Cloud Run with 2 GiB | near $0 (scaled to zero) |

## User journey

**A visitor opens the URL:**

1. The Chat page opens with no login. A model picker shows haiku, with a "New chat" button next to it. Built in Tasks 5 and 6.
2. The visitor types a question and presses Enter. A status line "Searching the documents…" appears immediately (Task 6). `rag.chat.ask()` searches the naive RAG index (Task 3).
3. The pages found appear as five "Source N" lines. Each line has the document title and the PDF page, and links to the PDF at that page. The status changes to "Writing the answer…". Built in Tasks 3 and 6.
4. The answer appears word by word (`on_answer`, Tasks 3 and 6). Then each cited page appears as an image with its link (`page_image`, Task 1).

   When no page holds the answer, the answer says so, and the page lists the closest pages (Task 6).

5. "How this answer was made" opens and shows these details. Built in Tasks 3 and 6.

   - the rewritten question (on a follow-up)
   - the pages with rank and cosine distance
   - the model, the tokens and the cost
   - the time of each step
   - the prompt

6. The visitor asks "and in 2019?". `rewrite()` changes it to a full question before search. Built in Tasks 2 and 3.
7. The app shows a message at each limit or failure. Built in Tasks 3 and 6.

   - A question over 1,000 characters gets a message.
   - The 21st question in one browser session gets the limit message.
   - When the key's budget is used, the visitor sees "The demo's daily budget is used up. Try again tomorrow, or see the Evaluations page."
   - A failed call gets a short message.

8. The visitor opens Documents and sees the 52 documents with type, page count and a PDF link. The visitor selects one and moves through its pages as images. Built in Task 7.
9. The visitor opens Evaluations. Built in Tasks 4 and 8. The page shows:

   - the metrics table and chart
   - the search scores, with explanations in simple language
   - the checks on both judges
   - a drill-down from setup to question to each model's answer, verdict, judge reason, evidence pages, pages found and coloured sentence labels

10. The visitor opens About: how the system works, page numbers, limits and credits. Built in Task 9.

**Bex:**

1. Bex opens the deployed URL after Task 10 and reviews the layout of each page.
2. Bex reads the speed and the cold-start time in the build log and on the Evaluations page (Task 11).

## File structure

```text
app.py                          st.navigation over the four pages (replaces the hello-world page)
views/chat.py                   Chat page: draws turns, streams the answer
views/documents.py              Documents page
views/evaluations.py            Evaluations page
views/about.py                  About page
rag/chat.py                     ask(): one chat turn (rewrite, search, answer) with step times; limits and messages
rag/answer.py                   + rewrite()
rag/parse.py                    + page_image()
evals/report.py                 tables for the Evaluations page from results/*.json
evals/judge.py                  agree() split into agreement() (data) and agree() (print)
evals/faithfulness.py           the same split
evals/speed.py                  median and 95th-percentile times from the Cloud Run logs
.streamlit/config.toml          + showErrorDetails = "none"
.dockerignore                   evals/ goes into the image
.github/workflows/deploy.yml    + --memory=2Gi
tests/test_chat.py, test_report.py, test_judge.py, test_speed.py, test_pages.py; + one test each in test_answer.py and test_parse.py
```

All commands run from the repo root, `~/projects/pharma-docs-rag`. **Commit after each task, but do not push until Task 10, because every push to `main` deploys.**

---

### Task 1: page images

**Files:**

- Modify: `rag/parse.py`
- Test: `tests/test_parse.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_parse.py`:

```python
def test_page_image_is_a_jpeg_of_the_asked_width():
    import io

    from PIL import Image

    img = Image.open(io.BytesIO(parse.page_image("AAMkeynoteChoe2021", 1)))
    assert img.format == "JPEG" and abs(img.width - 800) <= 1
```

- [ ] **Step 2: Run it and confirm that it fails**

Run: `uv run pytest -q tests/test_parse.py -k page_image`
Expected: FAIL with `AttributeError: module 'rag.parse' has no attribute 'page_image'`.

- [ ] **Step 3: Add `page_image`**

In `rag/parse.py`, add `import io` to the imports, then add after `PDFIUM_LOCK`:

```python
@functools.lru_cache(maxsize=256)
def page_image(doc_id, page, width=800) -> bytes:
    """One PDF page (counted from 1) as JPEG bytes, `width` pixels wide, for the app. 256 pages take about 30 MB."""
    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(dataset.pdf_path(doc_id))
        p = pdf[page - 1]
        img = p.render(scale=width / p.get_width()).to_pil().convert("RGB")
        p.close()
        pdf.close()
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add rag/parse.py tests/test_parse.py
git commit -m "Page images for the app"
```

### Task 2: the follow-up rewrite

**Files:**

- Modify: `rag/answer.py`
- Test: `tests/test_answer.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_answer.py`:

```python
def test_rewrite_sends_the_chat_and_returns_the_question(monkeypatch):
    monkeypatch.setattr(llm, "call", fake_call(" How many ANDAs did FDA approve in 2019?\n"))
    q, cost = ans.rewrite("and in 2019?", [("How many ANDAs did FDA approve in 2018?", "781 (Source 1).")], "m")
    assert q == "How many ANDAs did FDA approve in 2019?" and cost == 0.0001
    sent = fake_call.messages[1]["content"]
    assert "approve in 2018" in sent and sent.endswith("Last question: and in 2019?")
    assert "schema" not in fake_call.kw and "effort" not in fake_call.kw  # plain text, no reasoning request
```

- [ ] **Step 2: Run it and confirm that it fails**

Run: `uv run pytest -q tests/test_answer.py -k rewrite`
Expected: FAIL with `AttributeError: module 'rag.answer' has no attribute 'rewrite'`.

- [ ] **Step 3: Add `rewrite`**

Add to the end of `rag/answer.py`:

```python
# Not part of PROMPT_VERSION: the evals have no follow-up questions
REWRITE_SYSTEM = """You turn the last question of a chat about FDA documents into one full question that needs no chat to understand.
Use the names, drugs, years and topics from the chat that the last question refers to. Keep its meaning. Do not answer it.
If the last question is already complete, return it unchanged. Return only the question."""


def rewrite(question, history, model):
    """A follow-up ("and in 2019?") becomes a full question before search. `history` holds (question, answer) pairs.

    No reasoning is requested, so haiku does not reason (decisions.md, App 13). Returns (question, cost).
    """
    chat = "\n\n".join(f"Question: {q}\nAnswer: {a}" for q, a in history[-3:])
    messages = [{"role": "system", "content": REWRITE_SYSTEM},
                {"role": "user", "content": f"Chat so far:\n{chat}\n\nLast question: {question}"}]
    text, meta, _ = llm.call(model, messages, max_tokens=300)
    return text.strip(), meta["cost"]
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Check one live rewrite**

Run:

```bash
uv run python -c "
from rag import answer as ans, llm
print(ans.rewrite('and in 2019?', [('How many ANDAs did FDA approve in 2018?', '781 (Source 1).')], 'anthropic/claude-haiku-5.5'))
_, meta, _ = llm.call('anthropic/claude-haiku-5.5', [{'role': 'user', 'content': 'Say OK.'}], max_tokens=300)
print('reasoning tokens:', meta['reasoning_tokens'])
"
```

Expected: a full question about 2019, a cost under $0.001, and `reasoning tokens: 0` or `None`. If haiku reasons, stop and tell Bex.

- [ ] **Step 6: Commit**

```bash
git add rag/answer.py tests/test_answer.py
git commit -m "Rewrite a follow-up into a full question"
```

### Task 3: one chat turn

**Files:**

- Create: `rag/chat.py`
- Test: `tests/test_chat.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_chat.py`:

```python
import pytest

from rag import answer as ans
from rag import chat, llm

HITS = [{"doc_id": f"d{i}", "page": i, "rank": i, "distance": 0.1 * i, "bm25": None, "text": f"page {i}"} for i in range(1, 11)]


def fake_answer(question, model, hits=None, effort="low", on_answer=None):
    fake_answer.question, fake_answer.hits = question, hits
    on_answer("Zarxio")
    on_answer("Zarxio was approved in 2015 (Source 1).")
    return {"answer": "Zarxio was approved in 2015 (Source 1).", "refused": False, "cited": [["d1", 1]], "error": None,
            "cost": 0.001, "tokens": 50, "prompt": []}


@pytest.fixture
def fakes(monkeypatch):
    monkeypatch.setattr(chat, "search", lambda q, table, mode: HITS)
    monkeypatch.setattr(ans, "answer", fake_answer)
    monkeypatch.setattr(ans, "rewrite", lambda q, history, model: (f"full: {q}", 0.0002))


def test_first_question_goes_straight_to_search(fakes):
    seen, text = [], []
    turn = chat.ask("When was Zarxio approved?", [], chat.DEFAULT_MODEL, on_pages=seen.append, on_answer=text.append)
    assert turn["search_question"] == "When was Zarxio approved?" and "rewrite" not in turn["times"]
    assert seen == [HITS[:5]] and fake_answer.hits == HITS[:5]
    assert text[-1] == "Zarxio was approved in 2015 (Source 1)."
    assert turn["times"]["first_word"] <= turn["times"]["full_answer"] and turn["error"] is None


def test_follow_up_is_rewritten_before_search(fakes):
    turn = chat.ask("and in 2019?", [("q1", "a1")], chat.DEFAULT_MODEL)
    assert turn["search_question"] == fake_answer.question == "full: and in 2019?"
    assert turn["rewrite_cost"] == 0.0002 and "rewrite" in turn["times"]


def test_failed_search_is_an_error_not_a_crash(fakes, monkeypatch):
    def boom(*a):
        raise llm.CallError("HTTP 500")

    monkeypatch.setattr(chat, "search", boom)
    turn = chat.ask("q?", [], chat.DEFAULT_MODEL)
    assert turn["error"] == "HTTP 500" and turn["result"] is None


def test_spent_key_stops_the_turn(fakes, monkeypatch):
    def spent(*a):
        raise llm.BudgetExhausted("Key limit exceeded")

    monkeypatch.setattr(chat, "search", spent)
    with pytest.raises(llm.BudgetExhausted):
        chat.ask("q?", [], chat.DEFAULT_MODEL)


def test_limits_and_markdown():
    assert chat.too_long("x" * (chat.MAX_CHARS + 1)) and not chat.too_long("x" * chat.MAX_CHARS)
    assert chat.md("$5 and $6") == r"\$5 and \$6"
```

- [ ] **Step 2: Run them and confirm that they fail**

Run: `uv run pytest -q tests/test_chat.py`
Expected: FAIL with `ImportError: cannot import name 'chat' from 'rag'`.

- [ ] **Step 3: Write `rag/chat.py`**

```python
"""One chat turn: rewrite a follow-up, search, answer. The Chat page draws the turn; this module holds no Streamlit code."""
import json
import time

from rag import answer as ans
from rag import llm
from rag.search import search

SETUP = {"parser": "text_layer", "mode": "vector", "effort": "low"}  # naive RAG, the setup the evals chose (decisions.md, App 12)
DEFAULT_MODEL = "anthropic/claude-haiku-5.5"
MAX_CHARS = 1000
MAX_QUESTIONS = 20  # per browser session; a reload resets it, so the key's daily limit is the real limit
BUDGET_MESSAGE = "The demo's daily budget is used up. Try again tomorrow, or see the Evaluations page."
FAILED_MESSAGE = "Something went wrong with this answer. Please ask again."


def too_long(question: str) -> bool:
    return len(question) > MAX_CHARS


def md(text: str) -> str:
    """Model text for st.markdown: a $ would start a formula."""
    return text.replace("$", r"\$")


def ask(question, history, model, on_pages=None, on_answer=None):
    """Returns the turn: the question searched for, the 5 pages, the answer record and the time of each step in seconds.

    A failed call is the turn's `error`. A spent key raises llm.BudgetExhausted, so the page can show BUDGET_MESSAGE.
    """
    start = time.perf_counter()
    times = {}
    turn = {"question": question, "search_question": question, "model": model, "hits": [], "result": None,
            "rewrite_cost": None, "error": None, "times": times}
    try:
        if history:  # the first question goes straight to search (decisions.md, App 13)
            turn["search_question"], turn["rewrite_cost"] = ans.rewrite(question, history, DEFAULT_MODEL)
            times["rewrite"] = round(time.perf_counter() - start, 2)
        t = time.perf_counter()
        turn["hits"] = search(turn["search_question"], SETUP["parser"], SETUP["mode"])[:5]
        times["search"] = round(time.perf_counter() - t, 2)
    except llm.CallError as e:
        turn["error"] = str(e)
        return turn
    if on_pages:
        on_pages(turn["hits"])

    def on_text(text):
        if text and "first_word" not in times:
            times["first_word"] = round(time.perf_counter() - start, 2)
        if on_answer:
            on_answer(text)

    turn["result"] = ans.answer(turn["search_question"], model, hits=turn["hits"], effort=SETUP["effort"], on_answer=on_text)
    turn["error"] = turn["result"]["error"]
    times["full_answer"] = round(time.perf_counter() - start, 2)
    print(json.dumps({"turn_times": times, "model": model}), flush=True)  # Cloud Run keeps stdout; evals/speed.py reads it
    return turn
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add rag/chat.py tests/test_chat.py
git commit -m "One chat turn: rewrite, search, answer, step times"
```

### Task 4: tables for the Evaluations page

**Files:**

- Create: `evals/report.py`
- Modify: `evals/judge.py`, `evals/faithfulness.py`
- Test: `tests/test_report.py`, `tests/test_judge.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_report.py`:

```python
from evals import report


def test_metrics_has_a_row_per_setup_and_model(tmp_path, monkeypatch):
    s = {m: {"pass_rate": 0.5, "citation_match": 0.6, "refusal_rate_far": 1.0, "refusal_rate_near": 0.9, "errors": 0,
             "cost_per_question": 0.001, "seconds_per_question": 2.0} for m in report.MODELS}
    f = {m: {"faithfulness": 0.45, "cited": 0.7, "supported_when_cited": 0.9} for m in report.MODELS}
    (tmp_path / "naive_rag.json").write_text(report.json.dumps({"summary": {**s, "retrieval": {"mrr": 0.6}}}))
    (tmp_path / "naive_rag.faithfulness.json").write_text(report.json.dumps({"summary": f}))
    (tmp_path / "closed_book.json").write_text(report.json.dumps({"summary": s}))
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    t = report.metrics()
    assert list(t.setup) == ["Closed-book"] * 3 + ["Naive RAG"] * 3  # build order, setups not run are left out
    assert t.iloc[3]["faithful answers"] == 0.45 and t.iloc[0]["model"] == "gpt-6-luna"
    assert report.retrieval().to_dict("records") == [{"setup": "Naive RAG", "mrr": 0.6}]


def test_best_recall_counts_the_ceiling(monkeypatch):
    qs = ({"evidence": {("a", 1): 1}}, {"evidence": {("a", i): 1 for i in range(10)}})
    monkeypatch.setattr(report.dataset, "questions", lambda: qs)
    assert report.best_recall(5) == 0.75  # (1 + 5/10) / 2
```

Create `tests/test_judge.py`:

```python
from evals import judge as jd


def test_agreement_counts_each_side(tmp_path, monkeypatch):
    f = tmp_path / "labels.csv"
    f.write_text("setup,key,question,gold,answer,label\ns,1|m,q1,g,a,pass\ns,2|m,q2,g,a,pass\ns,3|m,q3,g,a,fail\n")
    monkeypatch.setattr(jd, "LABELS", f)
    monkeypatch.setattr(jd, "_items", lambda setup: {"1|m": {"verdict": "pass"}, "2|m": {"verdict": "fail"}, "3|m": {"verdict": "fail"}})
    out, missed = jd.agreement()
    assert out["pass"][:2] == (1, 2) and out["fail"][:2] == (1, 1)
    assert len(missed) == 1 and "2|m" in missed[0]
```

- [ ] **Step 2: Run them and confirm that they fail**

Run: `uv run pytest -q tests/test_report.py tests/test_judge.py`
Expected: FAIL with `ImportError: cannot import name 'report'` and `AttributeError: ... no attribute 'agreement'`.

- [ ] **Step 3: Split `agree()` in `evals/judge.py`**

Replace `agree()` with:

```python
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
```

- [ ] **Step 4: The same split in `evals/faithfulness.py`**

Replace `agree()` with:

```python
def agreement():
    """As for the judge: when the reference says supported, how often the judge agrees; the same for not.

    Returns ({side: (agree, n, low, high)}, disagreements).
    """
    rows = list(csv.DictReader(HAND.open()))
    outs = {s: json.loads((RESULTS / f"{s}.faithfulness.json").read_text()) for s in {r["setup"] for r in rows}}
    out, missed = {}, []
    for side in ("supported", "not"):
        mine = [r for r in rows if r["label"].strip().lower() == side]
        same = 0
        for r in mine:
            got = outs[r["setup"]]["items"][r["key"]]["sentences"][int(r["n"])]["label"]
            if ("supported" if got == "supported" else "not") == side:
                same += 1
            else:
                missed.append(f"{r['key']} sentence {int(r['n']) + 1}: judge {got}, reference {side}\n  {r['sentence']}")
        out[side] = (same, len(mine), *jd._wilson(same, len(mine)))
    return out, missed


def agree():
    out, missed = agreement()
    for m in missed:
        print(f"DISAGREE {m}\n")
    for side, (same, n, lo, hi) in out.items():
        print(f"Reference {side}: judge agrees {same}/{n} (95% range {lo:.0%} to {hi:.0%})")
```

- [ ] **Step 5: Write `evals/report.py`**

```python
"""Tables for the Evaluations page, read from results/*.json. No Streamlit code, so the tests can call it."""
import json

import pandas as pd

from evals.run import MODELS, RESULTS, SETUPS
from rag import dataset

LABELS = {"closed_book": "Closed-book", "web_search": "Web search", "naive_rag": "Naive RAG", "dataset_ocr": "Dataset OCR"}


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
        for m in MODELS:
            s, f = res["summary"][m], faith["summary"][m] if faith else {}
            rows.append({"setup": LABELS[name], "model": m.split("/")[1], "pass rate": s["pass_rate"],
                         "citation match": s["citation_match"], "refusal (far)": s["refusal_rate_far"],
                         "refusal (near miss)": s["refusal_rate_near"], "faithful answers": f.get("faithfulness"),
                         "cited sentences": f.get("cited"), "supported when cited": f.get("supported_when_cited"),
                         "errors": s["errors"], "cost per question ($)": s["cost_per_question"],
                         "seconds per question": s["seconds_per_question"]})
    return pd.DataFrame(rows)


def retrieval() -> pd.DataFrame:
    """One row per RAG setup with the search scores."""
    return pd.DataFrame([{"setup": LABELS[n], **r["summary"]["retrieval"]}
                         for n in SETUPS if (r := load(n)) and r["summary"].get("retrieval")])


def best_recall(k):
    """The highest plain Recall@k any search can reach: a question with more than k evidence pages caps it."""
    qs = dataset.questions()
    return sum(min(1, k / len(q["evidence"])) for q in qs) / len(qs)
```

- [ ] **Step 6: Run the tests and both agreement commands**

Run: `uv run pytest -q && uv run python -m evals.judge agree | tail -2 && uv run python -m evals.faithfulness agree | tail -2`
Expected:

- All tests pass.
- The judge lines say `Reference pass: judge agrees 20/25` and `Reference fail: judge agrees 34/35`.
- The faithfulness lines say `30/32` and `15/18`.

- [ ] **Step 7: Commit**

```bash
git add evals/report.py evals/judge.py evals/faithfulness.py tests/test_report.py tests/test_judge.py
git commit -m "Tables and judge agreement for the Evaluations page"
```

### Task 5: the app shell, config and image

**Files:**

- Modify: `app.py`, `.streamlit/config.toml`, `.dockerignore`, `.github/workflows/deploy.yml`
- Create: `views/chat.py`, `views/documents.py`, `views/evaluations.py`, `views/about.py` (one line each here; Tasks 6–9 fill them)

- [ ] **Step 1: Write `app.py`**

```python
import streamlit as st

st.set_page_config(page_title="Pharma docs RAG", layout="wide")
st.navigation([
    st.Page("views/chat.py", title="Chat", default=True),
    st.Page("views/documents.py", title="Documents"),
    st.Page("views/evaluations.py", title="Evaluations"),
    st.Page("views/about.py", title="About"),
], position="top").run()
```

- [ ] **Step 2: Create a placeholder for each of the four pages**

Create each of `views/chat.py`, `views/documents.py`, `views/evaluations.py` and `views/about.py` with one line, for example `import streamlit as st; st.title("Chat")`, with the page's own title.

- [ ] **Step 3: Hide stack traces**

`.streamlit/config.toml` becomes:

```toml
[server]
enableStaticServing = true

[client]
toolbarMode = "viewer"
showErrorDetails = "none"
```

- [ ] **Step 4: Include `evals/` in the image**

The Evaluations page imports `evals/` and reads the label files. In `.dockerignore`, delete the line `evals`. The file becomes:

```text
.env
.venv
.git
.github
.pytest_cache
**/__pycache__
docs
tests
data/parsed
```

- [ ] **Step 5: 2 GiB of memory**

In `.github/workflows/deploy.yml`, add `--memory=2Gi` to the end of the `flags:` line of the deploy step.

- [ ] **Step 6: Run it locally**

Run: `uv run streamlit run app.py --server.headless true` and open `http://localhost:8501`.
Expected: four pages in the top bar, each with its title. Stop the server.

- [ ] **Step 7: Commit (no push)**

```bash
git add app.py pages .streamlit/config.toml .dockerignore .github/workflows/deploy.yml
git commit -m "App shell: four pages, no stack traces, evals in the image, 2 GiB"
```

### Task 6: the Chat page

**Files:**

- Modify: `views/chat.py`
- Test: `tests/test_pages.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_pages.py`:

```python
from pathlib import Path

from streamlit.testing.v1 import AppTest

from rag import chat, llm

PAGES = Path(__file__).parent.parent / "pages"
HIT = {"doc_id": "AAMkeynoteChoe2021", "page": 1, "rank": 1, "distance": 0.2, "bm25": None, "text": "x"}


def page(name):
    return AppTest.from_file(str(PAGES / f"{name}.py"), default_timeout=60)


def fake_ask(question, history, model, on_pages=None, on_answer=None):
    on_pages([HIT])
    on_answer("Approved in 2015 (Source 1).")
    return {"question": question, "search_question": question, "model": model, "hits": [HIT], "rewrite_cost": None, "error": None,
            "times": {"search": 0.3, "first_word": 1.0, "full_answer": 1.5},
            "result": {"answer": "Approved in 2015 (Source 1).", "refused": False, "cited": [["AAMkeynoteChoe2021", 1]],
                       "tokens": 900, "cost": 0.001, "prompt": [{"role": "user", "content": "x"}]}}


def test_chat_answers_and_counts(monkeypatch):
    monkeypatch.setattr(chat, "ask", fake_ask)
    at = page("chat").run()
    at.chat_input[0].set_value("When was it approved?").run()
    assert not at.exception
    assert len(at.session_state.turns) == 1 and at.session_state.asked == 1


def test_chat_shows_the_budget_message(monkeypatch):
    def spent(*a, **k):
        raise llm.BudgetExhausted("Key limit exceeded")

    monkeypatch.setattr(chat, "ask", spent)
    at = page("chat").run()
    at.chat_input[0].set_value("q?").run()
    assert at.error[0].value == chat.BUDGET_MESSAGE


def test_chat_limits(monkeypatch):
    monkeypatch.setattr(chat, "ask", fake_ask)
    at = page("chat").run()
    at.chat_input[0].set_value("x" * (chat.MAX_CHARS + 1)).run()
    assert "1,000 characters" in at.warning[0].value and at.session_state.asked == 0
    at.session_state["asked"] = chat.MAX_QUESTIONS
    at.run()
    assert at.chat_input[0].disabled and "limit" in at.info[0].value
```

- [ ] **Step 2: Run them and confirm that they fail**

Run: `uv run pytest -q tests/test_pages.py`
Expected: FAIL (the placeholder page has no chat input).

- [ ] **Step 3: Write `views/chat.py`**

```python
"""Chat: one conversation per browser session (decisions.md, App 4, 6, 8 and 11)."""
import streamlit as st

from evals.run import MODELS
from rag import chat, dataset, llm
from rag.parse import page_image

st.session_state.setdefault("turns", [])
st.session_state.setdefault("asked", 0)  # "New chat" does not reset it: the limit is per browser session


def short(model):
    return model.split("/")[1]


def source_line(n, hit):
    title, page = dataset.doc_titles()[hit["doc_id"]], hit["page"]
    return f"Source {n}: [{title}, PDF page {page}](/app/static/pdfs/{hit['doc_id']}.pdf#page={page})"


def show_found(box, hits, expanded):
    with box.expander("Pages found", expanded=expanded):
        for n, h in enumerate(hits, 1):
            st.markdown(source_line(n, h))


def how(turn):
    r, t = turn["result"], turn["times"]
    with st.expander("How this answer was made"):
        st.caption("Setup: naive RAG. The PDF text layer, one chunk per page, embedding search, the top 5 pages to the model.")
        if turn["search_question"] != turn["question"]:
            st.markdown(f"**The follow-up was rewritten to:** {chat.md(turn['search_question'])}")
        st.dataframe([{"source": n, "document": dataset.doc_titles()[h["doc_id"]], "PDF page": h["page"], "rank": h["rank"],
                       "cosine distance": round(h["distance"], 3)} for n, h in enumerate(turn["hits"], 1)], hide_index=True)
        cost = (r["cost"] or 0) + (turn["rewrite_cost"] or 0)
        st.markdown(f"**Model:** {short(turn['model'])} · **tokens:** {r['tokens']} · **cost:** \\${cost:.4f}")
        st.markdown(" · ".join(f"**{k.replace('_', ' ')}:** {v:.2f} s" for k, v in t.items()))
        st.json(r["prompt"], expanded=False)


def draw(turn):
    with st.chat_message("user"):
        st.markdown(chat.md(turn["question"]))
    with st.chat_message("assistant"):
        r = turn["result"]
        if turn["error"]:
            st.warning(chat.FAILED_MESSAGE)
            return
        if r["refused"]:
            st.info(chat.md(r["answer"]))
            show_found(st.container(), turn["hits"], expanded=True)  # the closest pages
        else:
            st.markdown(chat.md(r["answer"]))
        cited = [(n, h) for n, h in enumerate(turn["hits"], 1) if [h["doc_id"], h["page"]] in r["cited"]]
        for col, (n, h) in zip(st.columns(3) * 2, cited):
            with col:
                st.image(page_image(h["doc_id"], h["page"]))
                st.markdown(source_line(n, h))
        how(turn)


st.title("Ask the FDA documents")
left, right = st.columns([3, 1], vertical_alignment="bottom")
model = left.selectbox("Answer model", MODELS, index=MODELS.index(chat.DEFAULT_MODEL), format_func=short)
if right.button("New chat"):
    st.session_state.turns = []

for turn in st.session_state.turns:
    draw(turn)

full = st.session_state.asked >= chat.MAX_QUESTIONS
question = st.chat_input("Ask a question, give an instruction or type a keyword phrase", disabled=full)
if full:
    st.info(f"This browser session has reached its limit of {chat.MAX_QUESTIONS} questions. Thank you for trying the demo.")
if question:
    if chat.too_long(question):
        st.warning(f"Please keep the question under {chat.MAX_CHARS:,} characters.")
        st.stop()
    st.session_state.asked += 1
    with st.chat_message("user"):
        st.markdown(chat.md(question))
    with st.chat_message("assistant"):
        status = st.status("Searching the documents…")
        found, text = st.container(), st.empty()

        def on_pages(hits):
            status.update(label="Writing the answer…")
            show_found(found, hits, expanded=True)

        history = [(t["question"], t["result"]["answer"]) for t in st.session_state.turns if not t["error"]]
        try:
            turn = chat.ask(question, history, model, on_pages=on_pages, on_answer=lambda s: text.markdown(chat.md(s)))
        except llm.BudgetExhausted:
            status.update(label="Stopped", state="error")
            st.error(chat.BUDGET_MESSAGE)
            st.stop()
        status.update(label="Done", state="complete")
    st.session_state.turns.append(turn)
    st.rerun()
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit (no push)**

```bash
git add views/chat.py tests/test_pages.py
git commit -m "Chat page"
```

### Task 7: the Documents page

**Files:**

- Modify: `views/documents.py`
- Test: `tests/test_pages.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_pages.py`:

```python
def test_documents_lists_52_and_shows_a_page():
    at = page("documents").run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 52 and len(at.get("imgs")) == 1
```

- [ ] **Step 2: Run it and confirm that it fails**

Run: `uv run pytest -q tests/test_pages.py -k documents`
Expected: FAIL (`IndexError` on `at.dataframe`).

- [ ] **Step 3: Write `views/documents.py`**

```python
"""Documents: the 52 PDFs, one page at a time (decisions.md, App 2)."""
import pandas as pd
import streamlit as st

from rag import dataset
from rag.parse import page_image


@st.cache_data
def documents():
    counts = pd.read_csv(dataset.DATA / "corpus_map.csv").groupby("doc_id").size()
    t = pd.DataFrame({"doc_id": counts.index, "pages": counts.values})
    t["title"] = t.doc_id.map(dataset.doc_titles())
    t["type"] = t.doc_id.map(dataset.doc_types())
    t["PDF"] = "/app/static/pdfs/" + t.doc_id + ".pdf"
    return t.sort_values("title")[["title", "type", "pages", "PDF", "doc_id"]]


st.title("Documents")
st.markdown("50 FDA presentations and 2 open-access books. Page numbers are PDF pages, counted from 1; the books print other numbers.")
docs = documents()
st.dataframe(docs.drop(columns="doc_id"), hide_index=True,
             column_config={"PDF": st.column_config.LinkColumn(display_text="Open or download")})
doc = st.selectbox("Document", docs.doc_id, format_func=dataset.doc_titles().get)
pages = int(docs.set_index("doc_id").pages[doc])
page = st.number_input(f"PDF page (1 to {pages})", min_value=1, max_value=pages, value=1)
st.image(page_image(doc, page), width=800)
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

If `at.get("imgs")` finds nothing, read how `AppTest` names image elements in `.venv/lib/python3.12/site-packages/streamlit/testing/v1/element_tree.py`. Use that name.

- [ ] **Step 5: Commit (no push)**

```bash
git add views/documents.py tests/test_pages.py
git commit -m "Documents page"
```

### Task 8: the Evaluations page

**Files:**

- Modify: `views/evaluations.py`
- Test: `tests/test_pages.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_pages.py`:

```python
def test_evaluations_shows_the_tables_and_a_question():
    at = page("evaluations").run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 12  # 4 setups × 3 models
    assert any("judge agrees" in m.value for m in at.markdown)
```

- [ ] **Step 2: Run it and confirm that it fails**

Run: `uv run pytest -q tests/test_pages.py -k evaluations`
Expected: FAIL.

- [ ] **Step 3: Write `views/evaluations.py`**

```python
"""Evaluations: the metrics table, a chart, the checks on the judges and a drill-down to each answer (decisions.md, App 5)."""
import streamlit as st

from evals import faithfulness as fa
from evals import judge as jd
from evals import report
from evals.run import MODELS, SETUPS
from rag import dataset
from rag.chat import md

SHARES = ["pass rate", "citation match", "refusal (far)", "refusal (near miss)", "faithful answers", "cited sentences", "supported when cited"]
COLOURS = {"supported": "green", "other_page": "orange", "unsupported": "red", "no_claim": "gray"}
NAMES = {"supported": "supported", "other_page": "wrong citation", "unsupported": "unsupported", "no_claim": "no claim"}


@st.cache_data
def load(name, kind=""):
    return report.load(name, kind)


@st.cache_data
def tables():
    return report.metrics(), report.retrieval(), report.best_recall(5), report.best_recall(10)


@st.cache_data
def agreements():
    return jd.agreement()[0], fa.agreement()[0]


def share(x):
    return f"{x[0]}/{x[1]} (95% range {x[2]:.0%} to {x[3]:.0%})"


def pages(pairs, evidence):
    return "; ".join(f"{dataset.doc_titles()[d]}, p. {p}{' ✓' if (d, p) in evidence else ''}" for d, p in pairs)


answers, search_scores, best5, best10 = tables()
st.title("Evaluations")
st.markdown("Every setup answers the same 182 questions, written by people with gold answers, with three answer models. "
            "The RAG setups also get 20 questions that no page answers. Each setup changes one thing, so the table shows what each change is worth.")

st.subheader("Answers")
st.dataframe(answers, hide_index=True, column_config={c: st.column_config.NumberColumn(format="percent") for c in SHARES})
st.bar_chart(answers, x="setup", y="pass rate", color="model", stack=False)
st.markdown("""
- **Pass rate:** the judge (`gemini-3.8-flash`) compares the answer with the gold answer. It passes only an answer that gives every point of the gold answer.
- **Citation match:** the share of cited pages that are evidence pages.
- **Refusal:** how often the model says the documents do not hold the answer, on 10 questions far from the documents and 10 near misses (a covered topic, a fact no page holds). Higher is better.
- **Faithful answers:** the share of answers where every factual sentence is supported by the page it cites. **Cited sentences** and **supported when cited** split its failures: a sentence with no citation, or a cited page that does not say what the sentence claims.
- **Cost** includes the judge. **Seconds** is the whole answer, measured on the laptop that ran the evals.
""")

st.subheader("Search")
st.dataframe(search_scores, hide_index=True,
             column_config={c: st.column_config.NumberColumn(format="%.3f") for c in search_scores.columns if c != "setup"})
st.markdown(f"""
- **Recall@k:** the share of a question's evidence pages in the top k pages. 42 questions have more than 5 evidence pages, so plain recall cannot reach 1.0: the best possible Recall@5 is {best5:.3f} and Recall@10 is {best10:.3f}.
- **R_cap@k:** recall divided by the smaller of k and the number of evidence pages (BEIR's definition), so 1.0 is possible.
- **hit@k:** the share of questions with at least one evidence page in the top k.
- **MRR:** 1 divided by the rank of the first evidence page, averaged over the questions.
- **nDCG@10:** rewards evidence pages near the top, with the dataset's grades (1 or 2) as gains.

Only the top 5 pages go to the answer model.
""")

st.subheader("How far to trust the judges")
j, f = agreements()
st.markdown(f"""The judges grade every answer, so their errors are in every number above. They were checked against blind reference labels from Claude Opus 5.5 at its highest reasoning setting. The labels come from a stronger model, not from a person, because the author is not a pharma expert, and two models can share a blind spot.

- **Answer judge, 60 answers.** When the reference says pass, the judge agrees {share(j['pass'])}. When it says fail, {share(j['fail'])}. The rule is strict: pass only when the answer gives every point of the gold answer. About 1 answer in 6 is a close call that no rule settles, so the pass rates lean low, not high.
- **Faithfulness judge, 50 naive RAG sentences.** When the reference says supported, the judge agrees {share(f['supported'])}. When it says not, {share(f['not'])}. It flagged 19 of 20 planted errors; the one miss moved a citation to a page with the same chart, so it was right. Labelled twice, 14 of 165 sentence labels and 4 of 50 verdicts changed.
""")

speed = load("speed")
if speed:
    st.subheader("Speed on the deployed app")
    st.markdown(f"{speed['turns']} questions with the default model on {speed['measured']}, timed on the server, so the network to the browser is not included. Seconds:")
    st.dataframe([{"step": k.replace("_", " "), **v} for k, v in speed.items() if isinstance(v, dict)], hide_index=True)

st.subheader("Look at one question")
name = st.selectbox("Setup", [n for n in SETUPS if load(n)], index=2, format_func=report.LABELS.get)
res, faith = load(name), load(name, "faithfulness")
first = {}
for i in res["items"].values():
    first.setdefault(i["query_id"], i)
qid = st.selectbox("Question", sorted(first), format_func=lambda q: f"{q}: {first[q]['question'][:100]}")
q = first[qid]
evidence = next((x["evidence"] for x in dataset.questions() if x["query_id"] == qid), {})
st.markdown(f"**Question:** {md(q['question'])}")
st.markdown(f"**Gold answer:** {md(q['gold'])}" if q["gold"] else f"**No page answers this question** ({q['kind'].replace('_', ' ')}).")
if evidence:
    st.markdown(f"**Evidence pages:** {pages(evidence, evidence)}")
found = res["retrieval"].get(str(qid))
if found:
    st.markdown(f"**Pages found, best first (✓ = evidence page):** {pages([(h['doc_id'], h['page']) for h in found['hits']], evidence)}")
for tab, m in zip(st.tabs([m.split("/")[1] for m in MODELS]), MODELS):
    with tab:
        i = res["items"].get(f"{qid}|{m}")
        if i is None:
            st.write("Not run.")
            continue
        st.markdown(f"**Verdict:** {i['verdict'] or 'not judged'}" + (f". {md(i['judge_reason'])}" if i["judge_reason"] else ""))
        if i["error"]:
            st.warning(f"Error: {i['error']}")
            continue
        st.markdown(md(i["answer"] or "(empty)"))
        if i.get("urls"):
            st.markdown("**Web pages:** " + ", ".join(i["urls"][:10]))
        sents = ((faith or {}).get("items", {}).get(f"{qid}|{m}") or {}).get("sentences")
        if sents:
            st.markdown("**Each sentence against the page it cites:**")
            for s in sents:
                st.badge(NAMES[s["label"]], color=COLOURS[s["label"]])
                st.markdown(md(s["text"]))
                if s["quote"]:
                    st.caption(f"The page says: “{s['quote']}”")
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit (no push)**

```bash
git add views/evaluations.py tests/test_pages.py
git commit -m "Evaluations page"
```

### Task 9: the About page

**Files:**

- Modify: `views/about.py`
- Test: `tests/test_pages.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_pages.py`:

```python
def test_about_credits_the_books():
    at = page("about").run()
    assert not at.exception
    assert any("10.1007/978-3-030-27874-8" in m.value for m in at.markdown)
```

- [ ] **Step 2: Run it and confirm that it fails**

Run: `uv run pytest -q tests/test_pages.py -k about`
Expected: FAIL.

- [ ] **Step 3: Write `views/about.py`**

```python
"""About: how it works, its limits and the credits (decisions.md, App 2)."""
import streamlit as st

st.title("About")
st.markdown("""
This demo answers questions about 50 FDA presentations and 2 open-access books. It is a portfolio project, built and measured like a production system. It is not production experience with real users.

## How it works

1. **Parse.** The text layer of each PDF page becomes one chunk. Its first line gives the document title, the PDF page and the slide title.
2. **Index.** Each page is embedded with `text-embedding-3-small` and stored in LanceDB.
3. **Search.** The question is embedded, and the 5 closest pages go to the model. A follow-up question ("and in 2019?") is first rewritten into a full question.
4. **Answer.** The model (haiku by default) answers only from those 5 pages and cites them as "Source N". When the pages do not hold the answer, it says so and does not answer from its own knowledge.

A check that blocks off-topic questions and prompt-injection attempts before the search is not built yet. Until then, the system prompt and the spending limits protect the demo: a daily budget and 20 questions per browser session.

## Page numbers

All page numbers are PDF pages, counted from 1. The books print other page numbers.

## Limits

- The answers are not fully repeatable: two of the three models do not accept a fixed temperature.
- The judge makes mistakes. Its rule is strict, and about 1 answer in 6 is a close call. It was checked against labels from a stronger model, Claude Opus 5.5, not from a person.
- The gold answers come from the dataset. Some can be wrong, and 66 questions have no single page that holds the full answer.
- The speed on the Evaluations page is measured on the server; your network adds to it.

## Credits

- **Dataset:** [ViDoRe V3 Pharmaceuticals](https://huggingface.co/datasets/vidore/vidore_v3_pharmaceuticals). The questions, gold answers and page labels are under CC BY 4.0.
- **The FDA presentations** are works of the US government and are in the public domain.
- **Books** (Springer, open access, CC BY 4.0):
  - Euzebiusz Jamrozik and Michael Selgelid (eds.), *Ethics and Drug Resistance: Collective Responsibility for Global Public Health*, 2020. <https://doi.org/10.1007/978-3-030-27874-8>
  - Carlos M. Correa and Reto M. Hilty (eds.), *Access to Medicines and Vaccines: Implementing Flexibilities Under Intellectual Property Law*, 2022. <https://doi.org/10.1007/978-3-030-83114-1>
""")
```

- [ ] **Step 4: Run the tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit (no push)**

```bash
git add views/about.py tests/test_pages.py
git commit -m "About page"
```

### Task 10: check locally, then deploy

- [ ] **Step 1: Run the app locally**

Run: `uv run streamlit run app.py --server.headless true`, then open `http://localhost:8501` with Claude in Chrome (load the `anthropic-skills:chrome-browser` skill first; use a new tab).

- [ ] **Step 2: Check the user journey**

On the Chat page, check each step of the user journey:

1. Ask `When was Zarxio approved?`. Expected: the status line appears immediately, then 5 "Source N" lines, then the streamed answer, then the cited page images with links. A link opens the PDF at that page in a new tab.
2. Ask `and who makes it?`. Expected: "How this answer was made" shows the rewritten question and a `rewrite` time.
3. Ask `What is the capital of Australia?`. Expected: the answer says the documents do not hold it, and the closest pages are listed.
4. Paste 1,001 characters. Expected: the length message.
5. Click "New chat". Expected: the chat clears.
6. Open Documents, Evaluations and About. On Evaluations, select a question in the drill-down and open each model's tab. Expected: no error on any page.

Stop the server. Fix anything that fails, and add a test where the logic is testable. Then commit.

- [ ] **Step 3: Check the repo before the push**

Run: `git grep -n -i -E "sk-or-|deepgram|jabari|/Users/bexgboost" ; git ls-files | grep -E "^\.env$"`
Expected: only the lines in Plan 1 and this plan that hold this same command. Check every other match manually.

- [ ] **Step 4: Push and watch the deploy**

```bash
git push
gh run watch "$(gh run list --limit 1 --json databaseId --jq '.[0].databaseId')" --exit-status --interval 20
```

Expected: every step succeeds.

- [ ] **Step 5: Check the deployed app**

Run: `gcloud run services describe pharma-docs-rag --region=europe-west1 --project <the pharma-docs-rag project> --format='value(status.url,spec.template.spec.containers[0].resources.limits.memory)'`
Expected: the URL and `2Gi`. Use the project named pharma-docs-rag, not the shell's default project. Never write its ID into a file.

Open the URL with Claude in Chrome and repeat checks 1, 2 and 6 from Step 2. Expected: the same results, on the app's own key.

- [ ] **Step 6: Bex reviews the layout**

Give Bex the URL. He opens each page and says what to change. Commit each change separately, and push after each commit.

### Task 11: speed and cold start

**Files:**

- Create: `evals/speed.py`
- Test: `tests/test_speed.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_speed.py`:

```python
from evals import speed


def test_summary_gives_median_and_p95():
    rows = [{"search": 0.3, "first_word": float(i), "full_answer": float(i) + 1} for i in range(1, 21)]
    s = speed.summarize(rows)
    assert s["turns"] == 20 and s["first_word"]["median"] == 10.5
    assert 19 <= s["first_word"]["p95"] <= 20 and s["full_answer"]["median"] == 11.5
```

- [ ] **Step 2: Run it and confirm that it fails**

Run: `uv run pytest -q tests/test_speed.py`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Write `evals/speed.py`**

```python
"""Median and 95th-percentile chat times on the deployed app, from the Cloud Run logs of the last 24 hours.

python -m evals.speed <gcp-project>    writes results/speed.json; the project ID never goes into the repo
"""
import json
import statistics
import subprocess
import sys
from datetime import date

from evals.run import RESULTS
from rag.chat import DEFAULT_MODEL


def summarize(rows):
    out = {"turns": len(rows), "measured": date.today().isoformat()}
    for step in ("search", "first_word", "full_answer"):
        xs = [r[step] for r in rows if r.get(step) is not None]
        p95 = statistics.quantiles(xs, n=20, method="inclusive")[-1] if len(xs) > 1 else (xs or [None])[0]
        out[step] = {"median": round(statistics.median(xs), 2), "p95": round(p95, 2)} if xs else None
    return out


def main(project):
    log = subprocess.run(["gcloud", "logging", "read", 'resource.type="cloud_run_revision" AND textPayload:"turn_times"',
                          "--project", project, "--freshness=1d", "--format=value(textPayload)"],
                         capture_output=True, text=True, check=True).stdout
    lines = [json.loads(x) for x in log.splitlines() if x.startswith("{")]
    out = summarize([x["turn_times"] for x in lines if x["model"] == DEFAULT_MODEL])
    (RESULTS / "speed.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
```

- [ ] **Step 4: Run the tests and commit**

Run: `uv run pytest -q`
Expected: all pass.

```bash
git add evals/speed.py tests/test_speed.py
git commit -m "Speed from the Cloud Run logs"
```

- [ ] **Step 5: Measure the cold start**

Wait until the app has had no visitor for 20 minutes (Cloud Run then stops the instance). Run `curl -s -o /dev/null -w "%{time_total}\n" <URL>/_stcore/health` three times.
Expected: the first time is the cold start, and the next two are warm. Record all three.

- [ ] **Step 6: Ask 20 questions on the deployed app**

Use Claude in Chrome, in one browser session on the deployed URL with the default model.

Ask the first 20 questions of `uv run python -c "from rag import dataset; [print(q['question']) for q in dataset.questions()[:20]]"`. Ask them one at a time, each after the last answer ends.

- [ ] **Step 7: Read the times and commit them**

Run: `uv run python -m evals.speed <the pharma-docs-rag project>`
Expected: `"turns": 20` (more if other visitors asked), with the median and p95 for search, first word and full answer.

```bash
git add results/speed.json
git commit -m "Speed on the deployed app"
git push
```

### Task 12: docs

**Files:**

- Modify: `docs/build-log.md`, `docs/decisions.md`, `docs/definition-of-done.md`

- [ ] **Step 1: Build log**

Add one dated entry at the end. It records:

- the four pages
- the cold start time
- the median and p95 times
- anything that failed, and its fix

- [ ] **Step 2: Decisions**

Edit these entries in place:

- **Guardrails 1:** the question cap of 1,000 characters. The answer keeps the eval output limit, and the entry says why.
- **App 2:** Documents shows one page at a time.
- **App 10:** the measured times, against the target.
- **App 14:** the measured cold start and the 2 GiB of memory.
- **Tracking 2:** Langfuse after 6 Nov, if Bex chose that.

- [ ] **Step 3: Definition of done**

Mark each box that this plan finished. Do not mark the boxes for Plan 2 and Plan 4.

- [ ] **Step 4: Lint and commit**

Run: `npx markdownlint-cli2 --fix docs/build-log.md docs/decisions.md docs/definition-of-done.md && npx markdownlint-cli2 docs/build-log.md docs/decisions.md docs/definition-of-done.md`
Expected: `0 error(s)`.

```bash
git add docs/build-log.md docs/decisions.md docs/definition-of-done.md
git commit -m "Docs: the app pages, speed and cold start"
git push
```
