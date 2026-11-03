import streamlit as st

st.set_page_config(page_title="Pharma docs RAG", layout="centered", initial_sidebar_state=260)
# The theme's 20 px base font reads well in the desktop column; on a phone it fits ~28 characters a line and pushes
# the title off screen, and the theme has no per-screen size
st.html("<style>@media (max-width: 640px) { html { font-size: 17px; } }</style>")
st.navigation({"Pharma docs RAG": [
    st.Page("pages/chat.py", title="Chat", icon=":material/chat:", default=True),
    st.Page("pages/documents.py", title="Documents", icon=":material/folder_open:"),
    st.Page("pages/evaluations.py", title="Evaluations", icon=":material/fact_check:"),
    st.Page("pages/about.py", title="About", icon=":material/info:"),
]}).run()
