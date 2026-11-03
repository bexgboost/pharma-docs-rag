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


def short(model):
    return model.split("/")[1]


def sources(pairs):
    """One button per source; a click shows the page and a link to the PDF at that page."""
    with st.container(horizontal=True):
        for n, h in pairs:
            with st.popover(f"{n} · {dataset.doc_titles()[h['doc_id']]}, p. {h['page']}"):
                st.image(page_image(h["doc_id"], h["page"]))
                st.markdown(f"[Open the PDF at this page](/app/static/pdfs/{h['doc_id']}.pdf#page={h['page']})")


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


def found_lines(hits, box=st):
    for n, h in enumerate(hits, 1):
        box.markdown(f"{n}. {dataset.doc_titles()[h['doc_id']]}, PDF page {h['page']}")


def folded_steps(turn):
    """The steps of a finished turn, folded into one line; a click opens them."""
    t = turn["times"]
    if turn["error"]:
        st.status("Stopped", state="error", type="compact")
        return
    with st.status(f"Answered in {t['full_answer']:.1f} s · {len(turn['hits'])} pages read", state="complete", type="compact"):
        if "rewrite" in t:
            st.markdown(f"Rewrote the follow-up as: {chat.md(turn['search_question'])}")
        st.markdown(f"Searched {N_DOCS} documents and found {len(turn['hits'])} pages in {t['search']:.1f} s:")
        found_lines(turn["hits"])
        st.markdown(f"The first answer word came after {t['first_word']:.1f} s.")


def answer_part(turn):
    if turn["error"]:
        st.warning(chat.FAILED_MESSAGE)
        return
    r = turn["result"]
    if r["refused"]:
        st.info(chat.badges(chat.md(r["answer"])))
        st.caption("The closest pages:")
        sources(list(enumerate(turn["hits"], 1)))
    else:
        st.markdown(chat.badges(chat.md(r["answer"])))
        sources([(n, h) for n, h in enumerate(turn["hits"], 1) if [h["doc_id"], h["page"]] in r["cited"]])
    how(turn)


def draw(turn):
    with st.chat_message("user"):
        st.markdown(chat.md(turn["question"]))
    with st.chat_message("assistant"):
        folded_steps(turn)
        answer_part(turn)


def ask_live(question, model):
    """One turn. One status line names the step now running; its body lists the steps done; the answer streams below.
    When the turn ends, the status folds into the same line that draw() shows, so the next rerun changes nothing."""
    history = [(t["question"], t["result"]["answer"]) for t in st.session_state.turns if not t["error"]]
    with st.chat_message("assistant"):
        status = st.status("Rewriting your follow-up…" if history else f"Searching {N_DOCS} documents…", type="compact")
        body = st.empty()
        body.markdown(f":shimmer[{'Rewriting your follow-up…' if history else f'Searching {N_DOCS} documents…'}]")
        writing = []

        def on_rewritten(q):
            status.update(label=f"Searching {N_DOCS} documents…")
            status.markdown(f"Rewrote the follow-up as: {chat.md(q)}")
            body.markdown(f":shimmer[Searching {N_DOCS} documents…]")

        def on_pages(hits):
            status.update(label=f"Reading {len(hits)} pages…")
            status.markdown(f"Found {len(hits)} pages:")  # not `with status`: leaving it marks the status complete
            found_lines(hits, status)
            body.markdown(f":shimmer[Reading {len(hits)} pages and thinking…]")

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
        else:
            status.update(label=f"Answered in {t['full_answer']:.1f} s · {len(turn['hits'])} pages read", state="complete")
            status.markdown(f"The first answer word came after {t['first_word']:.1f} s.")
        with body.container():
            answer_part(turn)
    return turn


st.title("Ask the FDA documents")
left, right = st.columns([3, 1], vertical_alignment="bottom")
model = left.selectbox("Answer model", MODELS, index=MODELS.index(chat.DEFAULT_MODEL), format_func=short)
if right.button("New chat"):
    st.session_state.turns = []

st.container()  # an empty first element keeps a ghost of the last message from showing, as in Streamlit's own demo chatbot
for turn in st.session_state.turns:
    draw(turn)

full = st.session_state.asked >= chat.MAX_QUESTIONS
question = st.chat_input("Ask a question about the FDA documents", disabled=full)
if full:
    st.info(f"This browser session has reached its limit of {chat.MAX_QUESTIONS} questions. Thank you for trying the demo.")
if question:
    if chat.too_long(question):
        st.warning(f"Please keep the question under {chat.MAX_CHARS:,} characters.")
        st.stop()
    st.session_state.asked += 1
    with st.chat_message("user"):
        st.markdown(chat.md(question))
    st.session_state.turns.append(ask_live(question, model))
