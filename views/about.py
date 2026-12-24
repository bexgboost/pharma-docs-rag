"""About: how it works, its limits and the credits (decisions.md, App 2)."""
import streamlit as st

st.title("About", anchor=False)
st.markdown("""
This demo answers questions about 50 FDA presentations and 2 open-access books. It is a portfolio project, built and measured like a production system. It is not production experience with real users.

The code, the reason for each choice and the eval results are [on GitHub](https://github.com/bexgboost/pharma-docs-rag).

## How it works

1. **Parse.** The text layer of each PDF page becomes one chunk. Its first line gives the document title, the PDF page and the slide title.
2. **Index.** Each page is embedded with `text-embedding-3-small` and stored in LanceDB.
3. **Check.** A small model reads the question. It stops off-topic questions and attempts to change the chat's instructions, so they cause no search.
4. **Search.** Embedding search and keyword search run together, and their joined ranking gives the best 15 pages. A follow-up question ("and in 2019?") is first rewritten into a full question.
5. **Answer.** The model (haiku by default) gets those 15 pages as text, and the first 5 also as images, so it can also read charts. It answers only from them and cites them as "Source N". When the pages do not hold the answer, it says so and does not answer from its own knowledge.

Spending limits also protect the demo: a daily budget and 20 questions per browser session.

## Page numbers

All page numbers are PDF pages, counted from 1. The books print other page numbers.

## Limits

- The answers are not fully repeatable: two of the three models do not accept a fixed temperature.
- The judge makes mistakes. Its rule is strict, and about 1 answer in 6 is a close call. It was checked against labels from a stronger model, Claude Opus 5.5, not from a person.
- The gold answers come from the dataset. Some can be wrong, and 66 questions have no single page that holds the full answer.

## Credits

- **Dataset:** [ViDoRe V3 Pharmaceuticals](https://huggingface.co/datasets/vidore/vidore_v3_pharmaceuticals). The questions, gold answers and page labels are under CC BY 4.0.
- **The FDA presentations** are works of the US government and are in the public domain.
- **Books** (Springer, open access, CC BY 4.0):
  - Euzebiusz Jamrozik and Michael Selgelid (eds.), *Ethics and Drug Resistance: Collective Responsibility for Global Public Health*, 2020. <https://doi.org/10.1007/978-3-030-27874-8>
  - Carlos M. Correa and Reto M. Hilty (eds.), *Access to Medicines and Vaccines: Implementing Flexibilities Under Intellectual Property Law*, 2022. <https://doi.org/10.1007/978-3-030-83114-1>
""", anchors=False)
