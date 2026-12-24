"""Chat: one conversation per browser session (decisions.md, App 4, 6, 8 and 11).

A status line names each step as it runs, and a finished turn folds the steps into one line. Citations show as small number
badges in the text and a row of sources under the answer; a click on a source shows its page.
There is no st.rerun after a turn: the live turn and the redrawn history have the same layout, so nothing jumps or greys out.
"""
import streamlit as st

from evals.run import MODELS
from rag import chat, dataset, llm
from rag.parse import page_image

st.session_state.setdefault("turns", [])
st.session_state.setdefault("asked", 0)  # "New chat" does not reset it: the limit is per browser session
N_DOCS = len(dataset.doc_titles())
AVATARS = {"user": ":material/person:", "assistant": ":material/library_books:"}
EXAMPLES = [
    "Summarize the steps involved in error reporting in ISMP's MERP.",
    "Describe the process for a biosimilar to gain approval under the 351(k) pathway.",
    "When was the opioid crisis declared a Public Health Emergency?",
    "List the key elements of the Principal Display Panel.",
]


def short(model):
    return model.split("/")[1]


@st.dialog("Source", width="medium", position="right")
def source_page(n, h):
    st.markdown(f"**{n}** · {dataset.doc_titles()[h['doc_id']]}, PDF page {h['page']}")
    st.markdown(f"[Open the PDF at this page](/app/static/pdfs/{h['doc_id']}.pdf#page={h['page']})")
    st.image(page_image(h["doc_id"], h["page"]))


def sources(i, pairs):
    """The sources of turn i grouped by document: the title once, then one small button per page.
    A click opens the page in a side panel (a popover opened below the last answer and was cut off)."""
    docs = {}
    for n, h in pairs:
        docs.setdefault(h["doc_id"], []).append((n, h))
    for doc_id, group in docs.items():
        st.caption(f":material/description: {dataset.doc_titles()[doc_id]}")
        with st.container(horizontal=True, gap="xsmall"):
            for n, h in group:
                if st.button(f"{n} · p. {h['page']}", key=f"source-{i}-{n}"):
                    source_page(n, h)


def how(turn):
    r, t = turn["result"], turn["times"]
    with st.expander("How this answer was made", type="compact"):
        st.caption("Setup: hybrid search, 15 pages. Embedding and keyword search over the text of each page, and the model gets the top 15 as text, "
                   "the first 5 also as images.")
        if turn["search_question"] != turn["question"]:
            st.caption(f"**The follow-up was rewritten to:** {chat.md(turn['search_question'])}")
        st.dataframe([{"source": n, "PDF page": h["page"], "cosine distance": h["distance"], "keyword score": h["bm25"],
                       "document": dataset.doc_titles()[h["doc_id"]]} for n, h in enumerate(turn["hits"], 1)], hide_index=True,
                     placeholder="–",  # a page that only one of the two searches found has one score
                     column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ("cosine distance", "keyword score")})
        cost = (r["cost"] or 0) + (turn["rewrite_cost"] or 0) + (turn["guard_cost"] or 0)
        st.caption(f"**Model:** {short(turn['model'])} · **tokens:** {r['tokens']} · **cost:** \\${cost:.4f}")
        st.caption(" · ".join(f"**{k.replace('_', ' ')}:** {v:.2f} s" for k, v in t.items()))
        st.json(r["prompt"], expanded=False)


def found_lines(hits, box=st):
    for n, h in enumerate(hits, 1):
        box.markdown(f"{n}. {dataset.doc_titles()[h['doc_id']]}, PDF page {h['page']}")


def blocked(turn):
    return not turn["error"] and turn["guard"] != "on_topic"


def folded_steps(turn):
    """The steps of a finished turn, folded into one line; a click opens them."""
    t = turn["times"]
    if blocked(turn):
        st.status(f"Checked the question in {t['guard']:.1f} s · no search", state="complete", type="compact")
        return
    if turn["error"]:
        st.status("Stopped", state="error", type="compact")
        return
    with st.status(f"Answered in {t['full_answer']:.1f} s · {len(turn['hits'])} pages read", state="complete", type="compact"):
        if "rewrite" in t:
            st.markdown(f"Rewrote the follow-up as: {chat.md(turn['search_question'])}")
        st.markdown(f"Searched {N_DOCS} documents and found {len(turn['hits'])} pages in {t['search']:.1f} s:")
        found_lines(turn["hits"])
        st.markdown(f"The first answer word came after {t['first_word']:.1f} s.")


def answer_part(i, turn):
    if turn["error"]:
        st.warning(chat.FAILED_MESSAGE)
        return
    if blocked(turn):
        st.info(chat.BLOCKED_MESSAGE)
        return
    r = turn["result"]
    if r["refused"]:
        st.info(chat.badges(chat.md(r["answer"])))
        st.caption("The closest pages:")
        sources(i, list(enumerate(turn["hits"][:5], 1)))
    else:
        st.markdown(chat.badges(chat.md(r["answer"])))
        sources(i, [(n, h) for n, h in enumerate(turn["hits"], 1) if [h["doc_id"], h["page"]] in r["cited"]])
    how(turn)


def draw(i, turn):
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(chat.md(turn["question"]))
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        folded_steps(turn)
        answer_part(i, turn)


def ask_live(question, model):
    """One turn. One status line names the step now running; its body lists the steps done; the answer streams below.
    When the turn ends, the status folds into the same line that draw() shows, so the next rerun changes nothing."""
    history = [(t["question"], t["result"]["answer"]) for t in st.session_state.turns if t["result"] and not t["error"]]
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        status = st.status("Rewriting your follow-up…" if history else f"Searching {N_DOCS} documents…", type="compact")
        body = st.empty()  # the answer streams here; until then the status line is the only progress sign
        writing = []

        def on_rewritten(q):
            status.update(label=f"Searching {N_DOCS} documents…")
            status.markdown(f"Rewrote the follow-up as: {chat.md(q)}")

        def on_pages(hits):
            status.update(label=f"Reading {len(hits)} pages…")
            status.markdown(f"Found {len(hits)} pages:")  # not `with status`: leaving it marks the status complete
            found_lines(hits, status)

        def on_answer(text):
            if not writing:
                status.update(label="Writing the answer…")
                writing.append(True)
            body.markdown(chat.badges(chat.md(text)))

        try:
            turn = chat.ask(question, history, model, on_rewritten=on_rewritten, on_pages=on_pages, on_answer=on_answer)
        except llm.BudgetExhausted:
            status.update(label="Stopped", state="error")
            body.error(chat.BUDGET_MESSAGE)
            st.stop()
        t = turn["times"]
        if turn["error"]:
            status.update(label="Stopped", state="error")
        elif blocked(turn):
            status.update(label=f"Checked the question in {t['guard']:.1f} s · no search", state="complete")
        else:
            status.update(label=f"Answered in {t['full_answer']:.1f} s · {len(turn['hits'])} pages read", state="complete")
            status.markdown(f"The first answer word came after {t['first_word']:.1f} s.")
        with body.container():
            answer_part(len(st.session_state.turns), turn)
    return turn


def pick(question):
    st.session_state.example = question


full = st.session_state.asked >= chat.MAX_QUESTIONS
# chat_input stays pinned at the bottom wherever it is called; it is read first so an empty chat knows a question is coming
question = st.chat_input("Ask a question about the FDA documents", disabled=full) or st.session_state.pop("example", None)
started = bool(st.session_state.turns or question)

with st.container(horizontal=True, vertical_alignment="center"):
    st.title("Ask the FDA documents", anchor=False)
    if started:
        st.button("New chat", icon=":material/add_comment:", type="tertiary", on_click=st.session_state.turns.clear)
    with st.popover(short(st.session_state.get("model", chat.DEFAULT_MODEL)), icon=":material/tune:", type="tertiary"):
        model = st.selectbox("Answer model", MODELS, index=MODELS.index(chat.DEFAULT_MODEL), format_func=short, key="model")
if not started:
    st.markdown(f"Answers come from {N_DOCS} public FDA presentations, webinars and reports (2017–2024) on generic drugs, "
                "biosimilars, opioids, drug safety and regulation. Each answer cites the pages it used.")
    st.caption("Try a question")
    for col, q in zip(st.columns(2) * 2, EXAMPLES):
        col.button(q, width="stretch", wrap=True, disabled=full, on_click=pick, args=(q,))

st.container()  # an empty first element keeps a ghost of the last message from showing, as in Streamlit's own demo chatbot
for i, turn in enumerate(st.session_state.turns):
    draw(i, turn)

if full:
    st.info(f"This browser session has reached its limit of {chat.MAX_QUESTIONS} questions. Thank you for trying the demo.")
if question:
    if chat.too_long(question):
        st.warning(f"Please keep the question under {chat.MAX_CHARS:,} characters.")
        st.stop()
    st.session_state.asked += 1
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(chat.md(question))
    st.session_state.turns.append(ask_live(question, model))
