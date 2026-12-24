"""One chat turn: rewrite a follow-up, check it, search, answer. The Chat page draws the turn; this module holds no Streamlit code."""
import concurrent.futures as cf
import json
import re
import time

from rag import answer as ans
from rag import guard, llm
from rag.search import search

# hybrid_15_pages: as good as the best setup of the evals within the sampling variation, and its answer starts sooner (decisions.md, App 12)
SETUP = {"parser": "text_layer", "mode": "hybrid", "effort": "low", "pages": "image_and_text", "shown": 15}
DEFAULT_MODEL = "anthropic/claude-haiku-5.5"
MAX_CHARS = 1000
MAX_QUESTIONS = 20  # per browser session; a reload resets it, so the key's daily limit is the real limit
BUDGET_MESSAGE = "The demo's daily budget is used up. Try again tomorrow, or see the Evaluations page."
FAILED_MESSAGE = "Something went wrong with this answer. Please ask again."
BLOCKED_MESSAGE = ("I can only answer questions about the documents in this demo: FDA presentations on medicines and their regulation, "
                   "and two books on drug resistance and access to medicines. Please ask about one of these topics.")


def too_long(question: str) -> bool:
    return len(question) > MAX_CHARS


def md(text: str) -> str:
    """Model text for st.markdown: a $ would start a formula."""
    return text.replace("$", r"\$")


MARKER = re.compile(r"\s*\(([^)]*Source[^)]*)\)")  # "(Source 1)", "(Sources 2 and 3)", "(Source 4, PDF page 12)"


def badges(text: str) -> str:
    """Each "(Source N)" marker as a small grey badge "N", the way the chat shows citations."""
    def one(m):
        ns = re.findall(r"\d+", re.sub(r"(?i)page\s*\d+", "", m.group(1)))
        return " " + " ".join(f":gray-badge[{n}]" for n in ns) if ns else m.group(0)
    return MARKER.sub(one, text)


def without_images(prompt):
    """The prompt for the page to show, with a short note in place of each image: 5 images are several hundred KB of base64 text."""
    return [m if isinstance(m["content"], str) else
            {**m, "content": [c if c["type"] == "text" else {"type": "text", "text": "(the image of this page)"} for c in m["content"]]}
            for m in prompt]


def _checked_search(turn):
    """The guard and the embedding of the question run at the same time; the search starts only when the guard says on_topic (decisions.md, App 11)."""
    q, times, t = turn["search_question"], turn["times"], time.perf_counter()
    with cf.ThreadPoolExecutor(2) as pool:
        label, vector = pool.submit(guard.check, q), pool.submit(llm.embed, [q])
        turn["guard"], meta = label.result()  # a failed guard call raises, so it never lets a question through
        turn["guard_cost"], times["guard"] = meta["cost"], round(time.perf_counter() - t, 2)
        if turn["guard"] != "on_topic":
            return
        turn["hits"] = search(q, SETUP["parser"], SETUP["mode"], n=SETUP["shown"], vector=vector.result()[0])
    times["search"] = round(time.perf_counter() - t, 2)


def ask(question, history, model, on_rewritten=None, on_pages=None, on_answer=None):
    """Returns the turn: the question searched for, the pages, the answer record and the time of each step in seconds.

    The callbacks let the page show each step as it happens: the rewritten question (follow-ups only), the pages, the answer so far.
    A question that the guard blocks gets no search and no answer: `guard` is then "off_topic" or "injection".
    A failed call is the turn's `error`. A spent key raises llm.BudgetExhausted, so the page can show BUDGET_MESSAGE.
    """
    start = time.perf_counter()
    times = {}
    turn = {"question": question, "search_question": question, "model": model, "hits": [], "result": None,
            "rewrite_cost": None, "guard": None, "guard_cost": None, "error": None, "times": times}
    try:
        if history:  # the first question goes straight to search (decisions.md, App 13)
            try:
                turn["search_question"], turn["rewrite_cost"] = ans.rewrite(question, history, DEFAULT_MODEL)
            except llm.CallError as e:  # a failed rewrite does not cost the turn: search the question as typed
                print(json.dumps({"severity": "WARNING", "rewrite_error": str(e)}), flush=True)
            times["rewrite"] = round(time.perf_counter() - start, 2)
            if on_rewritten:
                on_rewritten(turn["search_question"])
        _checked_search(turn)
    except llm.CallError as e:
        turn["error"] = str(e)
        _log(turn)
        return turn
    if turn["guard"] != "on_topic":
        _log(turn)
        return turn
    if on_pages:
        on_pages(turn["hits"])

    def on_text(text):
        if text and "first_word" not in times:
            times["first_word"] = round(time.perf_counter() - start, 2)
        if on_answer:
            on_answer(text)

    turn["result"] = ans.answer(turn["search_question"], model, hits=turn["hits"], effort=SETUP["effort"], on_answer=on_text,
                                images=True, page_text=SETUP["pages"] == "image_and_text")
    turn["result"]["prompt"] = without_images(turn["result"]["prompt"])
    turn["error"] = turn["result"]["error"]
    times["full_answer"] = round(time.perf_counter() - start, 2)
    _log(turn)
    return turn


def _log(turn):
    """One JSON line per turn on stdout. Cloud Run reads its `severity`, so a failed turn shows as an ERROR with its cause.
    evals/speed.py reads the times. The question is left out: it is the visitor's text."""
    line = {"turn_times": turn["times"], "model": turn["model"], "guard": turn["guard"]}
    if turn["error"]:
        line.update(severity="ERROR", error=turn["error"])
    print(json.dumps(line), flush=True)
