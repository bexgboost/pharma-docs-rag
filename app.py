import streamlit as st

st.set_page_config(page_title="Pharma docs RAG", layout="centered")
st.navigation([
    st.Page("pages/chat.py", title="Chat", default=True),
    st.Page("pages/documents.py", title="Documents"),
    st.Page("pages/evaluations.py", title="Evaluations"),
    st.Page("pages/about.py", title="About"),
], position="top").run()
