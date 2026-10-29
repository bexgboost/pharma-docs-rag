# Decisions

What is true now: each choice and the reason for it. When a decision changes, edit its entry in place, so this file never holds two answers to one question. The story of how we got here lives in `build-log.md`.

## Purpose and scope

1. **A public RAG project built and evaluated like a production system.** It is not production experience with real users, and the README says so.
2. **Live by 6 Nov:** the evaluation pipeline, the metrics table, and a deployed Streamlit chat with citations and document preview.
3. **Budget: up to $100 in total**, for parsing, evaluation and hosting.

## Data

1. **Dataset: ViDoRe V3 Pharmaceuticals** (`vidore/vidore_v3_pharmaceuticals` on Hugging Face). 52 FDA PDFs, 2,313 pages, mostly slides with charts, tables and infographics. The labels are CC-BY-4.0 and the PDFs are US public domain, so the repo can ship them. The About page credits the dataset.
2. **Questions: the 182 human-written English queries only** (`query_generator == "human"`), because their gold answers and evidence pages are the most trustworthy. About 20 hand-written unanswerable questions and 5–10 prompt-injection questions are added for the RAG rows.

## Approach

1. **Build in stages; each stage is a row in the metrics table.** First closed-book (the models answer with no documents), then a naive text-only RAG baseline, then one improvement per row. Each row changes one thing, so the table shows what each change is worth.
2. **The naive RAG baseline is the plainest working RAG:** the PDF text layer, one chunk per page, embedding search only (`text-embedding-3-small`, top 5 pages, no keyword search, no re-ranker), and the 3 answer models reading those pages and citing page numbers. Each later row changes one thing: the parser, hybrid search, the re-ranker, page images for the answer.
3. **The web-search row uses OpenRouter's Exa engine for all three models**, so every model gets the same search and the row stays fair. It blocks only the sites that hold the dataset and its gold answers: `huggingface.co`, `arxiv.org`, `github.com` and paper mirrors. It does not block fda.gov or the source documents, because finding the source is a fair win for web search. Cost: $0.007 per search, about $4 per run plus tokens. Built-in search per provider was rejected because OpenAI ignores exclude lists and Google allows no filtering.
4. **A visual-retrieval variant** (page images) comes after 6 Nov as a comparison row.

## Models

1. **All models go through OpenRouter**: one API format and one key, with no lock-in to a provider. OpenRouter also serves embeddings and re-ranking.
2. **Answer models: `openai/gpt-6-luna`, `anthropic/claude-haiku-5.5` and `qwen/qwen3.8-flash`** (open weights). Light models first; move up to `gpt-6.1-terra` or `claude-sonnet-5.5` only if the metrics show reasoning failures.
3. **Judge: `google/gemini-3.8-flash`**, from a different family than the answer models, so it does not favour its own style. It gives pass or fail against the gold answer. It is checked against about 30 hand labels; if agreement is poor, the judge moves up to `gemini-4-argon`.

## Parsing

1. **Five parsers go into a 20-page test:** the PDF text layer (the free floor), Docling with Granite Vision 4.1 (local), LightOnOCR-3 (the top open-weights chart score), Nemotron-3.5-Parse (small, works inside Docling) and Gemini 3 Flash through OpenRouter (the paid reference). The test pages are 12 visual slides, 4 text slides or dividers and 4 book pages, each with 3–5 pass/fail checks. Chart scores matter most, because most OCR models skip charts.
2. **One markdown chunk per page, the same shape for every parser.** A header line gives the document title, the page number and the slide title. Then come the body text, tables as markdown tables, and each chart as a small data table with a one-line takeaway when the parser gives chart data. Hidden text is stored in a separate field and kept out of the index; a later row can test adding it. One shape keeps the parser comparison fair, and the header helps search.
3. **Left out:** MinerU (a known bug changes chemical names, a risk for drug names), Chandra (about 106 s per page on an M1 Max) and PaddleOCR-VL (a lower chart score).

## Build

1. **Plain Python functions on top of libraries, no RAG framework.** Docling parses and chunks, LanceDB stores and searches, and the `openai` library calls every model through OpenRouter. Re-ranking is our own call to OpenRouter's rerank endpoint, because no framework supports it. Each step is one function, so each metrics row swaps one function. No LangChain (its versions break too often) and no LlamaIndex (hidden prompts, slowing maintenance).
2. **LangGraph is added on top later**, when a multi-step flow such as an agent needs it.
3. **Vector database: LanceDB, embedded.** It runs inside the app's own Python process and stores the index as files, so there is no server or account. Hybrid search (vectors plus keywords) is built in.
4. **Repo layout: flat folders, one uv project, no `src/`.** `app.py` at the root is the Streamlit entry; it lists the four pages with `st.navigation`, so file names stay lowercase (`pages/chat.py`, `documents.py`, `evaluations.py`, `about.py`). `rag/` holds the pipeline, one file per step (`parse`, `index`, `search`, `answer`, `guard`); `evals/` runs a metrics row and the judge; `results/` holds committed eval outputs as JSON, which the Evaluations page reads; `data/` holds the PDFs and labels; plus `tests/`, `docs/`, `Dockerfile` and `.env.example`. This matches the common pattern in public RAG repos: the pipeline in one package, imported by both the evals and the app.

## App

1. **Streamlit on Google Cloud Run**, scaled to zero.
2. **Four pages, one job each:** Chat; Documents (browse and preview the 52 PDFs); Evaluations; About (dataset credit, method, limits). An interviewer reaches the evaluations in one click.
3. **The PDFs and the index ship inside the container image.** Streamlit serves the PDFs as static files and the app opens the LanceDB folder directly, so there is no bucket or access setup. Each deploy carries one index, so the image version is the index version. To re-index, run the ingest script and deploy again. A Cloud Storage bucket comes later if the data grows (for example, the visual index).
4. **Chat history: one conversation per browser session**, with a "New chat" button. Follow-up questions are rewritten into a full question before search. There is no saved-chat list, because the demo has no login.
5. **An Evaluations page** reads the saved eval results and shows the metrics table, a chart, and a drill-down to each question's answer, verdict and pages.
6. **Under each chat answer, "How this answer was made"** shows the pages found and their scores, the prompt, the model, the tokens, the cost and the time.
7. **Deploys run from GitHub Actions from day one.** Every push to `main` builds the image and deploys it to Cloud Run. GitHub signs in to Google Cloud through Workload Identity Federation, set up with the `gcloud` CLI, so no service-account key is stored anywhere. The OpenRouter key lives in Google Secret Manager, never in the image or the repo.

## Guardrails

1. **No password; strict spending limits instead.** Anyone can open the link at once, which matters when an interviewer or a client clicks it. The limits: a daily cap on the OpenRouter key (about $2 a day), at most 1–2 Cloud Run instances, caps on question and answer length, and about 20 questions per browser session. A password can be added later if strangers abuse the chat. The evals use a separate OpenRouter key, so the app's cap cannot stop a row halfway.
2. **"Not in the documents" means refuse.** The model answers only from the pages it found. When those pages do not support an answer, it says it could not find this in the documents and lists the closest pages. It never falls back to its own knowledge, because a confident drug answer with no source is the worst failure. The ~20 unanswerable questions measure the refusal rate.
3. **Prompt injection: the system prompt plus a check before search.** The system prompt says to answer only about the documents, to treat page text as data, and never to reveal the prompt. Before any search, a small, cheap model labels each question as on-topic, off-topic or an injection attempt; blocked questions get a polite refusal. The 5–10 injection questions show what the check is worth. The check model is chosen later, after research. No check after the answer, because it adds a call and latency to every question.

## Tracking

1. **No MLflow for now.** Each eval run's `results/*.json` file holds its settings and scores, and the Evaluations page shows them publicly, so a local tracker adds a second record that nobody else can see.
2. **Langfuse** receives live traces from OpenRouter's Broadcast feature, with no code.

## Not decided yet

- The parser for the full run, after the 20-page test.
- The layout inside each page.
- The model for the pre-search check.
