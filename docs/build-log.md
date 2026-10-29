# Build log

What happened, in date order: what we tried, what broke, and what fixed it. Add new entries at the end and do not rewrite old ones, because this is history. What we decided, and why, lives in `decisions.md`.

## 2026-10-28: Choosing the dataset

- Started from FinanceBench as the default, then looked for a less-used, harder set with trusted answers and mixed formats.
- A research pass checked ViDoRe V3, MMLongBench-Doc, UniDoc-Bench, DocBench, UDA, TAT-DQA, FinDER and others. ViDoRe V3 Pharmaceuticals was the only one with public-domain PDFs, human-checked answers with evidence pages, and mostly visual content.
- The paper (arXiv 2601.08620) reports a best end-to-end answer accuracy of about 68%. With the correct pages handed to the model, Gemini 3 Pro reaches 71.4% from text and 76.1% from page images, so the benchmark is hard by design.

## 2026-10-28: Downloading the data

- Downloaded the PDFs, queries, qrels, document metadata and README from Hugging Face into `data/vidore_pharma/` (71 MB). Skipped the `corpus/` folder (751 MB of page images), because pages can be rendered from the PDFs.

## 2026-10-28: Research on storage, search, parsing and evaluation

- Every PDF has a text layer. There are 1,488 slide pages in 50 decks and 825 pages in 2 books.
- 60% of the questions involve a chart, table, infographic or image. Some chart values exist only inside an image, so text-layer-only parsing misses answers.
- The dataset authors found that splitting pages into smaller chunks did not help retrieval. A text re-ranker added about 11 points of nDCG@10 on this subset.
- OpenRouter serves embeddings (`/api/v1/embeddings`) and re-ranking (`/api/v1/rerank`).
- Managed vector databases on free tiers pause or delete idle indexes after 1–4 weeks.

## 2026-10-29: Frameworks and tracking

- Checked how practitioners build RAG in 2026 (Jason Liu, Hamel Husain, Alexey Grigorev, Chip Huyen, Eugene Yan, Paul Iusztin). Most moved to plain SDK calls; tracing tools differ by person.
- Checked frameworks. LangChain 1.0 moved retrievers to a legacy package. Haystack 3.0 broke pipelines in July 2026. Since 11 Sep 2026, LlamaIndex's README says its focus has moved to LlamaParse. None of their OpenRouter packages calls the rerank endpoint.
- Checked tracking tools. No tool offers a trace view that can be embedded in Streamlit. Langfuse and LangSmith offer public trace links; MLflow's viewer works in notebooks and its own UI. Langfuse Cloud removes its legacy APIs on 16 Nov 2026, so only its current SDK applies.

## 2026-10-29: Parser research

- Probed all 52 PDFs with PyMuPDF. 1,487 of 2,313 pages contain an image, 381 pages have one image covering more than 15% of the page, 375 pages have fewer than 200 characters of text, and 22 pages have invisible text (render mode 3).
- Most strong OCR models skip charts. On ParseBench's chart test (exact data values, leaderboard of 28 Oct 2026), GLM-OCR, DeepSeek-OCR and dots score under 2 out of 100. LightOnOCR-3 4B scores 66.1, Gemini 3 Flash 64.8, Nemotron-3.5-Parse 64.4, MinerU 4 61.6, PaddleOCR-VL-1.6 54.2, and Docling with Granite Vision 4.1 52.8. Newer Gemini Flash versions (3.5–3.8) score only 31–45. ParseBench is run by LlamaIndex, and some rows are self-reported.
- MinerU 4.0.12 has an open bug that changes chemical names (issue #5646). Chandra 2 takes about 106 s per page on an M1 Max (issue #101).
- OpenRouter web search: the Exa engine supports `exclude_domains` for every model; OpenAI's native search ignores exclude lists, and Google's allows no filtering. Exa costs $0.007 per search.

## 2026-10-29: Repo layouts

- Checked public repos by Jason Liu (`systematically-improving-rag`, `n-levels-of-rag`), the AI Evals course (`recipe-chatbot`, Hamel Husain contributes), Alexey Grigorev (`fitness-assistant`, LLM Zoomcamp) and Paul Iusztin (`LLM-Engineers-Handbook`, `second-brain-ai-assistant-course`).
- All but one use flat folders with no `src/`, mostly managed with uv. Pipeline code sits in one package; evals and the app import it. Liu, the Evals course and Grigorev commit eval data and results as plain files (JSON, JSONL, CSV) under `data/` or `results/`. Iusztin uses a layered `domain/application/infrastructure` structure with ZenML and sends results to an external dashboard; it is built for a course on production systems.
- Most of these are course repos with notebooks. Only one uses Streamlit. Neither Liu nor Husain has written advice on repo structure that we found.

## 2026-10-29: Spec review

- Two review passes on the design spec. The biggest find: the qrels name pages by `corpus_id`, and the map to document and page lives only in the `corpus` config we skipped, so retrieval scores need a small `corpus_map.csv` first.
- Other fixes: an `error` state for every failed step, kept out of the scores; a settings hash so a resumed run cannot reuse stale answers; the guard scored on its own so each row still changes one thing; the LanceDB index committed so the deploy needs no embedding key; a separate eval key; a hello-world deploy on day one.

## 2026-10-29: Dirty exploration

- Ran hands-on probes of the dataset, the PDFs, three local parsers, OpenRouter, LanceDB, Streamlit, Docker and the deploy tools before the build. Report: `explorations/2026-10-29-dirty-exploration.md`. Live OpenRouter calls cost $0.03, all with made-up questions.
- Biggest finds: the dataset's page numbers are 0-based and its page ids are sorted as text; the two books are CC BY 4.0, not public domain; pypdfium2 crashes when threads render at once; a spent OpenRouter key returns 403, not 402; a fully quoted question breaks LanceDB's full-text search.
- Running two parser models on the Mac's GPU at once, under memory pressure, broke the Metal compiler service until a logout or restart.
