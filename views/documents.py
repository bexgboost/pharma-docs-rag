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


st.title("Documents", anchor=False)
st.markdown("50 FDA presentations and 2 open-access books. Page numbers are PDF pages, counted from 1; the books print other numbers.")
docs = documents()
st.dataframe(docs.drop(columns="doc_id"), hide_index=True,
             column_config={"title": st.column_config.TextColumn(width="large"),
                            "PDF": st.column_config.LinkColumn(display_text="Open PDF")})
doc = st.selectbox("Document", docs.doc_id, format_func=dataset.doc_titles().get)
pages = int(docs.set_index("doc_id").pages[doc])
page = st.number_input(f"PDF page (1 to {pages})", min_value=1, max_value=pages, value=1)
st.image(page_image(doc, page), width=800)
