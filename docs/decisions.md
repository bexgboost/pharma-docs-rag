# Decisions

What is true now: each choice and the reason for it. When a decision changes, edit its entry in place, so this file never holds two answers to one question. The story of how we got here lives in `build-log.md`.

## Purpose and scope

1. **A public RAG project built and evaluated like a production system.** It is not production experience with real users, and the README says so.
2. **Live by 6 Nov:** the evaluation pipeline, the metrics table, and a deployed Streamlit chat with citations and document preview.
3. **Budget: up to $100 in total**, for parsing, evaluation and hosting.

## Data

1. **Dataset: ViDoRe V3 Pharmaceuticals** (`vidore/vidore_v3_pharmaceuticals` on Hugging Face). 52 PDFs (50 FDA slide decks and 2 books), 2,313 pages, mostly slides with charts, tables and infographics. The labels are CC BY 4.0. The 50 FDA decks are US public domain; the 2 books are Springer open-access books under CC BY 4.0 (the dataset's `license` field is wrong for them). So the repo can ship all of them, and the About page credits the dataset and both books.
2. **Questions: the 182 human-written English queries only** (`query_generator == "human"`), because their gold answers and evidence pages are the most trustworthy. About 20 hand-written unanswerable questions and 5–10 prompt-injection questions are added for the RAG setups.
3. **Pages are PDF pages, counted from 1.** The dataset counts from 0 and sorts its page ids as text, so all code looks pages up in `corpus_map.csv`. The books print different page numbers, so the app says "PDF page".
4. **Document titles come from a hand-checked `doc_titles.csv`.** PDF metadata gives a usable title for only 36 of 52 files.

## Approach

1. **Build in stages; each stage is a setup in the metrics table.** First closed-book (the models answer with no documents), then a naive text-only RAG baseline, then one improvement per setup. Each setup changes one thing, so the table shows what each change is worth.
2. **The naive RAG baseline is the plainest working RAG:** the PDF text layer, one chunk per page, embedding search only (`text-embedding-3-small`, top 5 pages, no keyword search, no re-ranker), and the 3 answer models reading those pages and citing page numbers. Each later setup changes one thing: the parser, hybrid search, the re-ranker, page images for the answer.
3. **The web-search setup uses OpenRouter's Exa engine for all three models**, through the `openrouter:web_search` server tool (the `web` plugin is deprecated) with the engine set explicitly, so every model gets the same search and the setup stays fair. It blocks only the sites that hold the dataset and its gold answers: `huggingface.co`, `arxiv.org`, `github.com` and paper mirrors. It does not block fda.gov or the source documents, because finding the source is a fair win for web search. Cost: $0.007 per search, about $4 per run plus tokens. Built-in search per provider was rejected because OpenAI ignores exclude lists and Google allows no filtering.
4. **A visual-retrieval variant** (page images) comes after 6 Nov as a comparison setup.
5. **A dataset-OCR setup** uses the dataset's own OCR text in place of the text layer. It reads chart values the text layer misses (200 pages have 5 or more such numbers) but garbles some words and drug names. It costs one embedding run and shows what free OCR is worth.
6. **Retrieval metrics:** plain Recall@5 and @10, capped recall R_cap@5 and @10 (BEIR's definition: divide by the smaller of k and the number of evidence pages), hit@5 and @10, MRR, and nDCG@10 with the qrels' grades as gains. Plain recall is the standard form; capped recall removes the ceiling that 42 questions with more than 5 evidence pages put on it; hit shows how often the model has any evidence. The README explains the difference.
7. **One reasoning effort, `low`, for all answer models,** recorded in each setup. Medium is the default and it caused an empty answer in testing (the reasoning used the whole token budget). Higher effort only if the metrics show reasoning failures. Temperature cannot be set on luna or haiku, so answers are not fully repeatable.
8. **No Batch API.** It halves the cost but can take up to 24 hours, has no web search, and the whole eval budget is small.
9. **All 182 questions stay in every setup**, including the ones the closed-book setup already answers. Then every setup is scored on the same questions and can be compared with the closed-book setup.
10. **Citation faithfulness: does each sentence's cited page say what the sentence claims?** The judge and citation match cannot see this: an answer can be right, cite an evidence page, and still state a fact that page does not hold. Method: ALCE's citation recall (Princeton, 2023), scored by the judge model in one call per answer. The code splits the answer into sentences and reads each sentence's "(Source N)" markers; the judge sees the question and the 5 pages the answer model saw, and labels each sentence `supported`, `other_page` (another shown page supports it: a wrong citation), `unsupported` (no page supports it, or a page contradicts it) or `no_claim`, with a quote from the page. Numbers, years and units must match; partial support does not count. The score per setup and model: the share of answered questions where every factual sentence is `supported`; refusals are skipped. It runs on the 5 setups with pages, needs no gold answer, and costs an estimated $2–3 per setup, measured on 20 answers first. RAGAS and DeepEval were rejected: RAGAS joins all pages into one text, so it cannot see a wrong citation, and DeepEval passes an unsupported claim by default. Whole sentences, not atomic facts: the MiniCheck paper found no steady gain from splitting, at 2–4 times the cost. Checked three ways: 20 answers with one planted wrong number or swapped source number, which the judge must all flag; about 50 sentences hand-labelled by Bex; 50 answers judged twice to count changed labels.

## Models

1. **All models go through OpenRouter**: one API format and one key, with no lock-in to a provider. OpenRouter also serves embeddings and re-ranking.
2. **Answer models: `openai/gpt-6-luna`, `anthropic/claude-haiku-5.5` and `qwen/qwen3.8-flash`** (open weights). Light models first; move up to `gpt-6.1-terra` or `claude-sonnet-5.5` only if the metrics show reasoning failures.
3. **Judge: `google/gemini-3.8-flash`**, from a different family than the answer models, so it does not favour its own style. It gives pass or fail against the gold answer. It is checked against about 30 hand labels; if agreement is poor, the judge moves up to `gemini-4-argon`.
4. **Re-ranker: `cohere/rerank-4-fast`** ($0.002 per search, 32k context). It put the right page first in a live test. `rerank-v3.5` silently cuts input over 4k tokens.

## Parsing

1. **Five parsers go into a 20-page test:** the PDF text layer (the free floor), Docling's standard pipeline with Granite Vision 4.1 as its chart step (local), LightOnOCR-3-0.8B on MLX (the open-weights chart leader in a size the Mac can run on the whole corpus), Nemotron-3.5-Parse on CPU (on the Mac's GPU it needs more than 12 GB per page) and Gemini 3 Flash through OpenRouter (the paid reference). The test is run on the model that would do the full run, which is why LightOnOCR is the 0.8B: the 4B takes about 65 s per page on the Mac, about 41 hours for the corpus. Chart scores matter most, because most OCR models skip charts.
2. **The test pages favour charts whose values exist only as pixels.** On a chart that prints its numbers, every vision model copies numbers the text layer already has. The 20 pages: 6 pixel-only charts, 2 charts with printed numbers, 2 tables, 2 diagrams, 4 text slides or dividers, 4 book pages. They are picked without looking at the qrels, so the parser is not tuned to the eval questions. The checks are written before any parser runs.
3. **One parser for the whole corpus, no mixing.** The winner parses all 2,313 pages: overnight on the Mac if it is a local model, online if it is Gemini (about $4.60 at minimal effort). A vision model on the slides with Docling on the books would save hours, but it adds steps and a second parser to track.
4. **One markdown chunk per page, the same shape for every parser.** A header line gives the document title, the page number and the slide title. Then come the body text, tables as markdown tables, and each chart as a small data table with a one-line takeaway when the parser gives chart data. One shape keeps the parser comparison fair, and the header helps search. There is no hidden-text field: all hidden text in the corpus is 141 characters of a repeated heading in one deck.
5. **Left out:** MinerU (a known bug changes chemical names, a risk for drug names), Chandra (about 106 s per page on an M1 Max), PaddleOCR-VL (a lower chart score), Mistral OCR 4 (ParseBench charts 2.35, or 40 with its paid image descriptions), Qwen 3.8 27B on Groq (better charts but tables 17–23 points worse, and Groq's free daily limit allows about 55 pages a day), Grok (no independent parsing scores, about 5 times Gemini's cost) and the commercial parsers Pulse and LlamaParse (charts about 90, but $35–130 for the corpus).
6. **Local model runs: one model at a time, with a memory cap and a watchdog.** Two models on the GPU at once froze the screen and logged Bex out on 29 Oct.

## Build

1. **Plain Python functions on top of libraries, no RAG framework.** Docling parses and chunks, LanceDB stores and searches, and the `openai` library calls every model through OpenRouter. Re-ranking is our own call to OpenRouter's rerank endpoint, because no framework supports it. Each step is one function, so each setup swaps one function. No LangChain (its versions break too often) and no LlamaIndex (hidden prompts, slowing maintenance).
2. **LangGraph is added on top later**, when a multi-step flow such as an agent needs it.
3. **Vector database: LanceDB, embedded.** It runs inside the app's own Python process and stores the index as files, so there is no server or account. Hybrid search (vectors plus keywords) is built in.
4. **Repo layout: flat folders, one uv project, no `src/`.** `app.py` at the root is the Streamlit entry; it lists the four pages with `st.navigation`, so file names stay lowercase (`pages/chat.py`, `documents.py`, `evaluations.py`, `about.py`). `rag/` holds the pipeline, one file per step (`parse`, `index`, `search`, `answer`, `guard`); `evals/` runs a setup and the judge; `results/` holds committed eval outputs as JSON, which the Evaluations page reads; `data/` holds the PDFs and labels; plus `tests/`, `docs/`, `Dockerfile` and `.env.example`. This matches the common pattern in public RAG repos: the pipeline in one package, imported by both the evals and the app.
5. **All code is written with Claude Code.** Bex writes no code by hand; he makes the decisions.
6. **The code is under the MIT licence** (`LICENSE`). The PDFs and the labels keep their own licences (see Data 1).
7. **The repo has a `CLAUDE.md`** that tells a coding agent the rules of this repo.
8. **No FastAPI backend: the Streamlit app calls `rag/` directly.** This is the common pattern when the UI is Python (Streamlit's example apps, Google's Streamlit-on-Cloud-Run sample, Second Brain); public RAG apps add an HTTP API when the UI is JavaScript, the model runs on a separate GPU service, or the API is the product. A second scale-to-zero Cloud Run service would add a cold start to the first answer. `rag/` stays free of Streamlit code, so the app, the evals and any later API are thin layers over it. When a second client appears, FastAPI routes mount next to the UI in the same process with `st.App("app.py", routes=[...])` (Streamlit 1.57 and later).

## App

1. **Streamlit on Google Cloud Run**, scaled to zero, with session affinity and a 1-hour request timeout, because each visitor holds a websocket and a reconnect to another instance loses the chat.
2. **Four pages, one job each:** Chat; Documents (browse and preview the 52 PDFs); Evaluations; About (dataset credit, method, limits). An interviewer reaches the evaluations in one click.
3. **The PDFs and the index ship inside the container image.** Streamlit serves the PDFs as static files and the app opens the LanceDB folder directly, so there is no bucket or access setup. Each deploy carries one index, so the image version is the index version. To re-index, run the ingest script and deploy again. A Cloud Storage bucket comes later if the data grows (for example, the visual index).
4. **Chat history: one conversation per browser session**, with a "New chat" button. Follow-up questions are rewritten into a full question before search. There is no saved-chat list, because the demo has no login.
5. **An Evaluations page** reads the saved eval results and shows the metrics table, a chart, and a drill-down to each question's answer, verdict and pages.
6. **Under each chat answer, "How this answer was made"** shows the pages found and their scores, the prompt, the model, the tokens, the cost and the time.
7. **Deploys run from GitHub Actions from day one.** Every push to `main` builds the image and deploys it to Cloud Run. GitHub signs in to Google Cloud through Workload Identity Federation, set up with the `gcloud` CLI, so no service-account key is stored anywhere. The OpenRouter key lives in Google Secret Manager, never in the image or the repo.
8. **Answers stream word by word** in the chat, and the answer stays strict JSON (`answer`, `cited_sources`, `refused`). The JSON streams; jiter reads the unfinished JSON (`partial_mode="trailing-strings"`) so the `answer` text grows on screen; the citations and the refusal flag are read at the end. Instructor and the Vercel AI SDK stream structured output the same way. Plain text with `[n]` markers was rejected because it gives up the strict JSON; each provider's own citation stream was rejected because it works with one provider only. The `openai` library's own `.stream()` helper hides the answer until its string is complete, so it is not used for the text. One `answer()` serves the chat and the evals, so the metrics describe what visitors see.
9. **No screenshots or video of the app** until Bex asks for them.
10. **Speed target: the pages found appear in under 1 second, and the first answer word in under 2 seconds** (median, on the deployed app, with the default model). A visitor must see progress within 1 second (Nielsen Norman Group's limit for keeping the flow of thought), and established apps such as Perplexity show the sources before the answer text. The first answer word cannot come in under 1 second: in a test on 31 Oct, luna alone needed about 1.07 s to start, and OpenRouter logged 0.73–0.83 s of that on its side. With every step in order, the first word came at about 2.7 s.
11. **Two speed changes in the chat.** The guard runs at the same time as the embedding of the question, and the search runs only after the guard passes, so a blocked question still gets no search. The chat shows a status line at once, then the pages found, then the answer as it streams. Neither change alters what the models see, so the eval results stay the same. The OpenAI Agents SDK runs its input guardrails in parallel by default, and Perplexity shows the sources before the answer text.
12. **Answer quality comes before the speed target.** The app's default setup and model are the ones that score best in the evals, even when they are slower. A live re-rank adds about 0.6 s and haiku about 0.4 s to the first word, so the app can miss the target in App 10. The metrics table shows the time per question for every setup and model.

## Guardrails

1. **No password; strict spending limits instead.** Anyone can open the link at once, which matters when an interviewer or a client clicks it. The limits: a daily cap on the OpenRouter key (about $2 a day), at most 1–2 Cloud Run instances, caps on question and answer length, and about 20 questions per browser session. A password can be added later if strangers abuse the chat. The evals use a separate OpenRouter key, so the app's cap cannot stop a setup halfway. A spent key returns HTTP 403, and the chat then shows a "daily budget used up" message.
2. **"Not in the documents" means refuse.** The model answers only from the pages it found. When those pages do not support an answer, it says it could not find this in the documents and lists the closest pages. It never falls back to its own knowledge, because a confident drug answer with no source is the worst failure. The ~20 unanswerable questions measure the refusal rate.
3. **Prompt injection: the system prompt plus a check before search.** The system prompt says to answer only about the documents, to treat page text as data, and never to reveal the prompt. Before any search, a small, cheap model labels each question as on-topic, off-topic or an injection attempt; blocked questions get a polite refusal. The 5–10 injection questions show what the check is worth. The check model is chosen later, after research. No check after the answer, for injection or for grounding, because it adds a call and latency to every question; the refusal rule and the unanswerable questions cover grounding.

## Tracking

1. **No MLflow for now.** Each eval run's `results/*.json` file holds its settings and scores, and the Evaluations page shows them publicly, so a local tracker adds a second record that nobody else can see.
2. **Langfuse** receives live traces from OpenRouter's Broadcast feature, with no code.

## Not decided yet

- The parser for the full run, after the 20-page test.
- The layout inside each page.
- The model for the pre-search check.
- How to reach the speed target (App 10).
