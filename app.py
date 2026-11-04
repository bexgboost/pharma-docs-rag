import streamlit as st

st.set_page_config(page_title="Pharma docs RAG", layout="centered", initial_sidebar_state=260)
# The theme's 20 px base font reads well in the desktop column; on a phone it fits ~28 characters a line and pushes
# the title off screen, and the theme has no per-screen size
st.html("<style>@media (max-width: 640px) { html { font-size: 17px; } }</style>")


@st.cache_resource(show_spinner="The app was asleep and is waking up. This takes about 15 seconds.")
def wake():
    """Cloud Run stops the app after a quiet spell. The first visit after that loads the search, PDF and model libraries,
    which takes seconds; the spinner tells the visitor why the page waits. Later visits find them loaded."""
    import evals.run, rag.chat, rag.parse  # noqa: F401, E401


wake()
st.navigation({"Pharma docs RAG": [
    st.Page("views/chat.py", title="Chat", icon=":material/chat:", default=True),
    st.Page("views/documents.py", title="Documents", icon=":material/folder_open:"),
    st.Page("views/evaluations.py", title="Evaluations", icon=":material/fact_check:"),
    st.Page("views/about.py", title="About", icon=":material/info:"),
]}).run()
