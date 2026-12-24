# Build log

This file records what happened, in date order: what we tried, what failed, and what fixed it. Add new entries at the end and do not rewrite old ones, because this is history.

The file `decisions.md` holds what we decided, and why.

## 2026-10-28: Choosing the dataset

- FinanceBench was the first default. Then we searched for a less-used, harder set with trusted answers and mixed formats.
- We checked ViDoRe V3, MMLongBench-Doc, UniDoc-Bench, DocBench, UDA, TAT-DQA, FinDER and others.
- ViDoRe V3 Pharmaceuticals was the only one with all three of these:
  - public-domain PDFs
  - human-checked answers with evidence pages
  - mostly visual content
- The paper (arXiv 2601.08620) reports a best end-to-end answer accuracy of about 68%.
- When Gemini 3 Pro receives the correct pages, it reaches 71.4% from text and 76.1% from page images. So the benchmark is intentionally difficult.

## 2026-10-28: Downloading the data

- We downloaded the PDFs, queries, qrels, document metadata and README from Hugging Face into `data/vidore_pharma/` (71 MB). The qrels are the labels that name the evidence pages of each question.
- We did not download the `corpus/` folder (751 MB of page images), because pages can be rendered from the PDFs.

## 2026-10-28: Research on storage, search, parsing and evaluation

- Every PDF has a text layer. There are 1,488 slide pages in 50 decks and 825 pages in 2 books.
- 60% of the questions involve a chart, table, infographic or image. Some chart values exist only inside an image, so a parser that reads only the text layer misses answers.
- The dataset authors found that smaller chunks than a page did not help retrieval. A text re-ranker added about 11 points of nDCG@10 on this subset.
- OpenRouter serves embeddings (`/api/v1/embeddings`) and re-ranking (`/api/v1/rerank`).
- Managed vector databases on free tiers pause or delete idle indexes after 1–4 weeks.

## 2026-10-29: Frameworks and tracking

- **Practitioners.** We checked how practitioners build RAG in 2026 (Jason Liu, Hamel Husain, Alexey Grigorev, Chip Huyen, Eugene Yan, Paul Iusztin). Most changed to plain SDK calls. Their tracing tools differ by person.
- **Frameworks.** None of their OpenRouter packages calls the rerank endpoint.
  - LangChain 1.0 moved retrievers to a legacy package.
  - Haystack 3.0 broke pipelines in July 2026.
  - Since 11 Sep 2026, LlamaIndex's README says its focus has moved to LlamaParse.
- **Tracking tools.** No tool offers a trace view that can be embedded in Streamlit.
  - Langfuse and LangSmith offer public trace links.
  - MLflow's viewer works in notebooks and its own UI.
  - Langfuse Cloud removes its legacy APIs on 16 Nov 2026, so only its current SDK applies.

## 2026-10-29: Parser research

- We examined all 52 PDFs with PyMuPDF. Of the 2,313 pages:
  - 1,487 contain an image.
  - 381 have one image that covers more than 15% of the page.
  - 375 have fewer than 200 characters of text.
  - 22 have invisible text (render mode 3).
- Most strong OCR models omit charts. ParseBench's chart test scores exact data values. On its leaderboard of 28 Oct 2026, the scores out of 100 were:
  - GLM-OCR, DeepSeek-OCR and dots: under 2
  - LightOnOCR-3 4B: 66.1
  - Gemini 3 Flash: 64.8
  - Nemotron-3.5-Parse: 64.4
  - MinerU 4: 61.6
  - PaddleOCR-VL-1.6: 54.2
  - Docling with Granite Vision 4.1: 52.8
  - newer Gemini Flash versions (3.5–3.8): only 31–45
- LlamaIndex runs ParseBench, and some rows are self-reported.
- MinerU 4.0.12 has an open bug that changes chemical names (issue #5646). Chandra 2 takes about 106 s per page on an M1 Max (issue #101).
- We checked OpenRouter web search:
  - The Exa engine supports `exclude_domains` for every model. Exa costs $0.007 per search.
  - OpenAI's native search ignores exclude lists.
  - Google's native search allows no filtering.

## 2026-10-29: Repo layouts

- We checked public repos from four sources:
  - Jason Liu (`systematically-improving-rag`, `n-levels-of-rag`)
  - the AI Evals course (`recipe-chatbot`, Hamel Husain contributes)
  - Alexey Grigorev (`fitness-assistant`, LLM Zoomcamp)
  - Paul Iusztin (`LLM-Engineers-Handbook`, `second-brain-ai-assistant-course`)
- All but one use flat folders with no `src/`, and most use uv. One package holds the pipeline code, and the evals and the app import it.
- Liu, the Evals course and Grigorev commit eval data and results as plain files (JSON, JSONL, CSV) under `data/` or `results/`.
- Iusztin uses a layered `domain/application/infrastructure` structure with ZenML and sends results to an external dashboard. That structure is for a course on production systems.
- Most of these are course repos with notebooks. Only one uses Streamlit.
- We found no written advice on repo structure from Liu or Husain.

## 2026-10-29: Spec review

- We reviewed the design spec two times.
- The most important result was about the qrels. They name pages by `corpus_id`, and only the `corpus` config maps that id to a document and a page. We had not downloaded that config, so retrieval scores need a small `corpus_map.csv` first.
- Other fixes:
  - Every failed step gets an `error` state, and the scores exclude it.
  - A settings hash prevents a resumed run from using old answers again.
  - The guard (the check before search) has its own score, so each row still changes one thing.
  - The LanceDB index is committed, so the deploy needs no embedding key.
  - The evals have a separate key.
  - A minimal test page is deployed on the first day.

## 2026-10-29: Tests of the data and the tools

- Before the build, we ran practical tests of the dataset, the PDFs, three local parsers, OpenRouter, LanceDB, Streamlit, Docker and the deploy tools.
- Live OpenRouter calls cost $0.03, all with invented questions.
- The most important results:
  - The dataset's page numbers are 0-based, and its page ids are sorted as text.
  - The two books are CC BY 4.0, not public domain.
  - pypdfium2 crashes when threads render at the same time.
  - An OpenRouter key that has reached its spending limit returns 403, not 402.
  - A question that is fully in quotation marks breaks LanceDB's full-text search.
- We ran two parser models on the Mac's GPU at the same time, with little free memory. This broke the Metal compiler service until a logout or restart.

## 2026-10-30: The logout during the parser probe

- On 29 Oct at 20:54, macOS logged Bex out. The crash reports show two parser processes on the GPU at the same time (11 GB and 38 GB on a 32 GB Mac).
- WindowServer waited on the GPU for 40 s, and the watchdog stopped it, which ends the login session. The Mac did not restart. The 38 GB process was very likely Nemotron-3.5-Parse.
- We ran the parsers again, one at a time, with a memory cap and a watchdog. Nothing crashed.
  - LightOnOCR-3-4B took about 65 s per page on the GPU (about 41 hours for the corpus).
  - LightOnOCR-3-1B on MLX took about 11 s per page, with the same chart and table scores on 4 pages.
  - Nemotron on the GPU reached the 11 GB cap on the first page. On CPU it takes about 4 minutes per page.
- The community MLX copy of the 4B is broken, and the 1B copy that worked comes from a disorganised repo. So the test uses weights converted from the official release.

## 2026-10-31: Other parsers checked

- **Mistral OCR 4:** it scores 2.35 on ParseBench charts (40 with its paid image descriptions) and 73.9 on tables. It keeps charts as images. We did not include it.
- **Groq:** it has no dedicated OCR model. Qwen 3.8 27B scores 69.2 on charts with thinking but 66.8 on tables, and Groq's free daily limit allows about 55 pages a day. We did not include it.
- **xAI's Grok:** it has no independent parsing scores. We did not include it.
- **Commercial parsers:** they score about 90 on charts (Pulse Ultra 2, LlamaParse Agentic Plus) but cost $35–130 for the corpus. We did not include them.
- ParseBench rates LightOnOCR-3-0.8B higher on charts (64.7) than the 1B (57.3), so the 0.8B is in the test.
- We considered a vision model on the slides with Docling on the books. We rejected it, because one parser for the whole corpus keeps the steps simple.

## 2026-10-31: A gap in the answer scores: faithfulness

- We found this gap while we wrote the definition of done. We compared the spec with the first project plan (28 Oct), which listed faithfulness.
- The spec scores an answer in two ways:
  - The judge compares it with the gold answer, the dataset's correct answer ("is it right?").
  - Citation match checks that the cited pages are evidence pages ("did it point at the right pages?").
- Neither score reads the cited page to see whether it says what the answer claims. So an answer can pass both and still mislead.
- Here is an invented example:
  - The gold answer is 59, and the model writes "59 (Source 2)".
  - Source 2 is an evidence page, but it shows only the next year's numbers.
  - The judge passes the answer, and citation match counts it. A visitor who opens the page does not find 59.
  - The model answered from its own memory, which the refusal rule forbids, and no score detected it.
- A faithfulness score measures what these two scores miss. It divides the answer into claims and checks each one against the pages it cites.
- The score also separates the two causes of a wrong answer: search found the wrong pages, or the model invented something.
- The score needs no gold answer, so it works on the unanswerable questions and on live chat answers.
- The next decision is how to measure it, and whether to add it. We are checking established tools first (RAGAS, DeepEval, TruLens, the ALCE citation paper).

## 2026-11-02: Same effort setting, different amounts of reasoning

- The first closed-book run (no documents) had 74 qwen errors of 182.
  - 62 were rate limits from Alibaba, qwen's only provider. They arrived inside the stream, so the error rule saved them without a retry.
  - 12 answers reached the 4,000-token limit before they ended.
- A retry on 429 removed the rate-limit errors. At 8,000 tokens, 28 qwen answers still reached the limit.
- We ran three of them again at 32,000 tokens. They used 8,412, 13,770 and 25,182 reasoning tokens and took 2.8 to 7.6 minutes. All three ended normally, so qwen needs a higher limit, not a fix.
- Learning: the same `effort=low` does not give the same amount of reasoning. The closed-book reasoning tokens were:

| Model | Median | Maximum |
| --- | --- | --- |
| luna | 199 | 934 |
| haiku | 0 | 838 |
| qwen | 1,692 | 25,182 |

- haiku used no reasoning on 107 of 182 questions.
- qwen's pass rate comes partly from the extra time it uses: 48.8 s per question against 6.1 s for luna.
- Learning: OpenRouter calculates an Anthropic model's reasoning budget from the output limit (`budget_tokens = max(min(max_tokens × 0.2, 128000), 1024)` at `low`). So a higher limit for qwen alone would also have changed haiku's budget in the later setups.
- luna's effort does not depend on the limit, and qwen does not obey its budget.
- Decision (Bex): make the comparison fair with one limit, 32,000 tokens, for every answer model, and run haiku's closed-book answers again at that limit.
- haiku's reasoning budget rises from 1,024 to 6,400 tokens. So its speed numbers from 31 Oct need a new measurement before the app uses them.

## 2026-11-02: Uniform titles, and the RAG setups run again

- Bex accepted the titles on one condition: title case, one form, consistent. 26 of 52 changed to `Title (Year)`.
- 14 titles had no year. The years came from the documents (the two books' copyright pages: 2020 and 2022), the file names, or the PDF creation dates.
- One title looked wrong (file name 2018, title 2017), but its first page says "September 7, 2017", so it did not change.
- Each page's text starts with its document title, and the search embeds that text, so the new titles changed the pages. The second parse changed only the title line, on 3,180 page records across both parsers.
- We indexed and ran both RAG setups again ($1.84). The pass rates changed by less than the sampling variation.

## 2026-11-02: The judge was too lenient

- The reference labels on 60 answers come from Claude Opus 5.5 at xhigh reasoning, because Bex is not a pharma expert.
- The first judge rule was "gives the key facts". It agreed 25/25 when the reference said pass, but only 29/35 when it said fail. In every disagreement, the judge passed an answer that missed a gold point.
- We tested three alternatives:
  - The fallback `gemini-4-argon` with the same rule fixed only 1 of 5 cases on the first 30 answers.
  - A middle rule ("every point the question asks for") was not better.
  - The strict rule ("every point in the gold answer") agreed 20/25 and 34/35.
- Both the first and the strict rule get 54 of 60 right, with errors in opposite directions. The reference marks most of the 6 cases as borderline. So about 1 answer in 6 is a borderline case that no rule settles.
- Decision (Bex): the strict rule. The judge graded the saved answers again with `--rejudge`; the answers did not change.
- Pass rates decreased by 13 to 17 points in every setup (closed-book about 20%, naive RAG 44–48%, dataset OCR 37–46%). The gain from the documents stays about 24 points.
- The second grading first stopped on HTTP 402: the OpenRouter account, not the key, had no credit left. Bex added credit, and the grading continued with only the failed grades.
- We also found that the judge has no explicit output limit, so the 32,000-token default from the answer models applied to it too. We tested the strict rule and graded all setups again at that limit, so every grade uses the same setting.

## 2026-11-02: Web search

- The smoke run (5 questions, to check the cost) estimated $11.70 for the full run, against the plan's $5–8. The reason is that qwen searches 3 to 8 times per answer.
- Decision (Bex): no search cap, the same rule as the output limit. Bex raised the key limit from $20 to $40. The run cost $11.47.
- Strict pass rates: luna 26.9%, haiku 32.4%, qwen 52.2%.
- qwen with web search is the best result of any setup so far, at 52 s and $0.041 per question. haiku did not search on 47 of 182 questions and answered from memory.
- The leak check found no blocked site and no "vidore" URL.
  - The one arXiv mirror URL was an unrelated statistics paper.
  - The one Kaggle URL was an overdose-deaths dataset.
- 1,164 of 6,741 URLs were fda.gov PDF downloads, mostly the public source decks. So the web setup reads almost the same documents as RAG.

## 2026-11-02: Citation faithfulness

- A trial on 20 answers found two bugs:
  - A citation marker can come after the full stop ("A. (Source 1) B."). Then the code joined two sentences. 31 luna answers had markers in that position. The code now moves the marker into the sentence before it, with a test.
  - One answer reached the faithfulness judge's 8,000-token limit. The judge now uses the 32,000-token limit of the answer judge.
- The full runs had no errors and cost $3.34 and $3.88. The table shows the share of answers where the cited page supports every factual sentence:

| Setup | luna | haiku | qwen |
| --- | --- | --- | --- |
| Naive RAG | 45.6% | 42.7% | 52.9% |
| Dataset OCR | 45.1% | 45.9% | 45.1% |

- Learning: most failing sentences cite no source (79% on naive RAG, 72% on dataset OCR). A page that the model saw supports most of those sentences.
- A citation to the wrong page almost never happens (0 to 3 sentences per model).
- The real faults are cited sentences that the page does not support. There are 25 to 30 per model on naive RAG and 41 to 56 on dataset OCR. Some are the model's own calculations, such as "a drop of about 7.3%", which no page states.
- On dataset OCR a cited page supports its sentence less often (84–90% against 89–94%). The likely cause is the errors in the OCR text; this is not checked.
- We checked the faithfulness judge on naive RAG:
  - It flagged 19 of 20 planted errors. The one it did not flag moved a citation from one deck to another deck that shows the same chart, so the judge was right.
  - When it judged the same answers twice, 14 of 165 sentence labels and 4 of 50 verdicts changed.
- Decision (Bex): the sentence labels come from Claude Opus 5.5 at xhigh, as for the judge, because Bex is not a pharma expert.
- On 50 random naive RAG sentences the judge agrees 30/32 on supported and 15/18 on not supported.
  - 13 of the "not" sentences cite no page, so they are easy. On the other 5 the judge agrees only 2 times.
  - 4 of the 5 disagreements are borderline in the reference's own view.
  - The one clear error is on the strict side: the judge called a sentence unsupported that its page states.
- Decision (Bex): report two sentence shares beside the answer score, so the two faults are visible separately. The shares are "cited" and "supported when cited". They come from the saved labels, at no cost.
- On naive RAG the two shares are:

| Model | Cited | Supported when cited |
| --- | --- | --- |
| luna | 72% | 89% |
| haiku | 76% | 93% |
| qwen | 82% | 93% |

## 2026-11-03: The app before the parser work

- Decision (Bex): the four app pages and the deploy come before the parser test, hybrid search, the re-ranker and the check before search. The reason is that the deployed chat is promised for 6 Nov. The app runs on naive RAG; the rest follows after 6 Nov.
- Decision (Bex): haiku is the app's default model, not qwen. qwen scored 2.8 points higher on naive RAG, inside the sampling variation, at 26.6 s per question against 2.7 s.
- We measured haiku's speed again at the 32,000-token limit, on 10 questions with the search done first. The first answer word comes at a median of 3.2 s, against 2.1 s for luna.
- haiku used no reasoning on 161 of 202 naive RAG answers. So the delay is the provider's start time, not reasoning.

## 2026-11-03: Cloud setup and the first deploy

- The shell's default Google Cloud project was a different one, with no billing. The deploy uses the project made for this repo on 29 Oct, named pharma-docs-rag. We did not change the default, and no project ID is in the repo.
- The app runs as its own service account, which can read only the app's OpenRouter key in Secret Manager. A pipe copied the key from `.env` to Secret Manager, so the key was never printed.
- The first run failed: `astral-sh/setup-uv` publishes no `v10` tag, so the workflow pins `v10.3.3`.
- The second run passed the tests, built the image and deployed it. The page loads in about 0.9 s from Tashkent, and the image serves the PDFs.

## 2026-11-04: Cold start and the Documents page

- On the first visit to a new Cloud Run instance, the page appears after about 12 s. The cause is the first import of the search, PDF and model libraries. It takes 2.2 s in Docker on the laptop, about 11 s on Cloud Run.
- A spinner now shows during that wait: "The app was asleep and is waking up. This takes about 15 seconds." It shows about 3 s after the page opens.
- The instance start itself, before the page loads, is not measured. No cold start happened in a 19-minute idle wait, and the Cloud Run logs need a new `gcloud auth login`.
- We also found a Streamlit problem. On a fresh process, Streamlit ran a file in `pages/` without `app.py` when a subpage was the first URL requested. So the menu and the page settings were missing. The page files are now in `views/`.
- The Documents page is live. It lists the 52 PDFs with type, page count and a link, and it shows one page at a time as an image.

## 2026-11-04: The Evaluations and About pages

- The Evaluations page shows the metrics in three tables:
  - answers (pass rate, citation match, refusal)
  - cost and time
  - citations (the RAG setups only)
- One table with all 14 columns needed a sideways scroll at desktop width. The search scores show one row per score for the same reason.
- The chart colours come from the theme, one set for light and one for dark, checked for colour blindness and contrast. Streamlit's default light blue failed the lightness check.
- We also found that the question ids mix numbers (182) and text (f01, the added questions). So the plan's plain sort of the drill-down list fails with a TypeError. A test now selects f01.
- The speed section waits for Task 11, when `results/speed.json` exists. The About page omits the GitHub link while the repo is private.

## 2026-12-21: The live app checked in a browser, speed and cold start

- Playwright controlled a headless Chromium browser and did the six user-journey steps of Plan 3 on the deployed app. All six passed. They cover:
  - the status line, the pages and the streamed answer
  - the cited page in a side panel, with a link that opens the PDF at that page in a new tab
  - the follow-up rewrite
  - the refusal with the closest pages
  - the length message and "New chat"
  - the Documents, Evaluations and About pages with no error
- The plan's first test question, "When was Zarxio approved?", got a refusal. That is right: the documents list Zarxio among the approved biosimilars but give no approval date.
- The Plan 3 speed code read the turn times from `textPayload`, which holds nothing. Cloud Run parses a JSON log line into `jsonPayload`, so `evals/speed.py` reads that.
- `evals/speed.py` asks the first 20 questions in a headless browser, each in a new chat, so no follow-up rewrite runs. The medians were:

| Step | In the browser, from Tashkent | On the server |
| --- | --- | --- |
| Status | 0.15 s | not reported |
| Search (server) or pages (browser) | 0.59 s | 0.41 s |
| First answer word | 1.54 s | 1.35 s |
| Full answer | 2.74 s | 2.40 s |

- Both targets are met (pages under 1 s, first word under 2 s). The 95th percentile of the first word is 3.86 s in the browser.
- In the browser, the Documents page showed its first page image 4.0 s after the request. The Evaluations drill-down was ready after 2.6–3.6 s.
- We measured a cold start after 32 idle minutes, and Cloud Run logged a new instance.
  - The first health check took 5.4 s, the next two 0.33 s.
  - In a fresh browser the chat page appeared after 16.5 s, so the wake message's "about 15 seconds" is still correct.
  - The first visit immediately after a deploy took 40.5 s.

## 2026-12-21: Three experiments: the paper's judge, gold pages, page images

The table shows the pass rates of the three experiments beside naive RAG:

| Setup and judge | luna | haiku | qwen |
| --- | --- | --- | --- |
| Naive RAG, our strict judge | 44.0% | 45.6% | 48.4% |
| Naive RAG, the paper's judge | 47.8% | 44.0% | 50.0% |
| Gold pages as text, our strict judge | 52.2% | 61.5% | 65.9% |
| Page images, our strict judge | 45.6% | 51.6% | 53.0% |

- **The paper's judge.** `evals/paper_judge.py` grades saved answers the way the ViDoRe V3 paper does. It uses GPT 5.2 at medium effort and the paper's own prompt (Figure 24), and only "Correct" counts.
  - On the 546 naive RAG answers, the two judges agree on 505 (92.5%).
  - So our strict rule is not why we score below the paper's 68.1%; the gap is real.
  - The paper's judge marks 26–32% of the answers "Partially Correct".
  - Cost: $1.49.
- **Gold pages.** There is no search: each model gets every evidence page of the question as text (up to 23 pages).
  - A perfect search adds 8 to 17 points to naive RAG, but text alone still stays under 68%.
  - The paper's oracle (the correct pages given to the model) with text reached 71.4% with Gemini 3 Pro.
  - Cost: $0.90.
- **Page images.** The search is naive RAG's, but the model sees the 5 pages as 1,200-pixel JPEG images instead of their text.
  - The pass rates are 1.6, 6.0 and 4.6 points above naive RAG.
  - All 60 answers to the unanswerable questions were still refusals.
  - The cost per question rose from about $0.0014 to $0.0020. haiku took 3.7 s per question against 2.7 s.
  - Cost: $1.29.
- We also found that a model can put its JSON reply inside a list. `answer()` then crashed the whole run.
  - `llm.check()` now raises `CallError` for a reply that is not a JSON object. So the eval saves an error, and a resume runs the question again.
  - qwen did it again on one page-images question (249), which stays an error.
- The paper's numbers use all Pharmaceuticals queries, and our runs use only the 182 human-written English ones. So the comparison is close but not exact.

## 2026-12-22: Gold pages as images

- There is no search: each model gets every evidence page of the question as a 1,200-pixel image. The table compares the pass rates with our strict judge. Cost: $1.14.

| Pages given to the model | luna | haiku | qwen |
| --- | --- | --- | --- |
| Gold pages as images | 57.1% | 70.3% | 72.0% |
| Gold pages as text | 52.2% | 61.5% | 65.9% |
| Naive RAG's search, as images | 45.6% | 51.6% | 53.0% |

- Images add 5 to 9 points when the pages are right.
- The search loses 11 to 19 points, more than the change from text to images adds.
- Learning: with these three models, even a perfect search with images reaches about 72%. That is 4 points above the paper's best pipeline (68.1%) and below its own gold-page score (76.1%, Gemini 3 Pro with images). A wide margin over 68% also needs a stronger answer model.
- 38 of 182 questions fail with all three models even on the right pages. A sample of 12 showed two causes: a missed point of the gold answer, and a wrong value read from a chart.
- At least one gold answer in the sample is itself wrong (question 271, known since the spec).
- 11 qwen replies were a JSON list or a copy of the schema, not an answer. Two resumes ran them again, and none remains an error.

## 2026-12-23: Two search tests: keyword search and the re-ranker

- `evals/search_only.py` scores search alone on the 182 questions, with no answers.
  - It takes the 50 best pages by vector and the 50 best by keyword.
  - It sends them together to `cohere/rerank-4-fast` once per question.
  - All rankings come from those saved lists.
- The vector scores equal the saved naive RAG scores. Cost: $0.52, no errors.

| Search | R_cap@5 | hit@5 | nDCG@10 |
| --- | --- | --- | --- |
| Vector (the live app) | 58.5% | 79.7% | 0.575 |
| Keyword only | 60.0% | 80.8% | 0.591 |
| Hybrid | 61.2% | 82.4% | 0.615 |
| Vector + re-ranker | 68.3% | 85.2% | 0.685 |
| Hybrid + re-ranker | 69.1% | 85.7% | 0.690 |

- The re-ranker is the change that matters. When it is added to vector search, R_cap@5 rises by 9.8 points (95% range 5.9 to 13.9): 51 questions improve and 12 become worse.
- Hybrid search alone adds 2.7 points of R_cap@5, which is inside the sampling variation (-0.6 to 6.1). Its gain in nDCG@10 is clear (0.040, range 0.018 to 0.064).
- With the re-ranker, hybrid search adds only 0.8 points of R_cap@5, also inside the variation.
- The re-ranker's median time is 0.52 s and its 95th percentile is 1.03 s, with 4 calls at a time.
- The 50 + 50 candidate pages hold 93% of the evidence pages on average, but the top 5 after re-ranking hold 64%. So most of the remaining loss is in the ranking and the limit of 5 pages, not in the search for candidates.
- These are search scores. Their effect on the pass rate is not measured yet.

## 2026-12-23: Re-ranked page images: the better search with answers

The new setup `reranked_page_images` changes only the search of the page-images setup:

- Embedding search (vectors) and keyword search find the pages.
- The re-ranker sorts the 50 best pages.
- The model sees the top 5 pages as images.

Fifty candidates give the same scores as the pool of up to 100 pages in the search-only test. For this reason, `search(..., rerank=True)` uses 50.

The run cost $1.77. The cost per question now includes the re-ranker.

| Setup | luna | haiku | qwen |
| --- | --- | --- | --- |
| Naive RAG (the live app) | 44.0% | 45.6% | 48.4% |
| Page images | 45.6% | 51.6% | 53.0% |
| Re-ranked page images | 50.5% | 59.9% | 62.6% |
| Gold pages (images), the limit | 57.1% | 70.3% | 72.0% |

Results against page images:

- haiku gains 8.2 points (95% range 3.8 to 13.2).
- qwen gains 9.9 points (4.4 to 16.0).
- luna gains 4.9 points, which is inside the sampling variation (-1.1 to 11.0).

The better search removes about half of the difference between page images and gold pages.

All 60 answers to the unanswerable questions are still refusals. R_cap@5 is 69.2%, the same as in the search-only test.

The pass rate depends on how many evidence pages are in the top 5:

| Evidence pages in the top 5 | Questions | haiku passes | qwen passes |
| --- | --- | --- | --- |
| All | 84 | 86% | 85% |
| Some | 72 | 50% | 58% |
| None | 26 | 4% | 4% |

The questions with few evidence pages can also be easier, so the search does not cause all of this difference.

The top 10 would contain all evidence pages for 103 questions, against 84 for the top 5.

Time and cost:

- haiku takes 3.8 s per question and qwen takes 16.2 s, without the search.
- With haiku, the setup costs about $0.0043 per question, judge included. Naive RAG costs $0.0014.

Four qwen replies had the wrong JSON structure. Two resumed runs asked these questions again, and no errors remain.

## 2026-12-23: Claude Sonnet 5.6 on the re-ranked page images

This run tests a stronger answer model on the best setup. Sonnet 5.6 passes 65.4% (119 of 182, 95% range 58.2 to 72.5). On the same setup, haiku has 59.9% and qwen has 62.6%.

- Sonnet is 5.5 points above haiku (1.6 to 9.3).
- Sonnet is 2.7 points above qwen, which is inside the sampling variation (-1.6 to 7.1).

The paper's best pipeline has 68.1%. Sonnet is 2.7 points below it, with our strict judge. The paper's own judge has not graded these answers yet.

The pass rate again depends on the evidence pages in the top 5:

- With all evidence pages, Sonnet passes 88% (haiku 86%).
- With some of them, Sonnet passes 60% (haiku 50%).
- With none (26 questions), Sonnet passes 8%.

So the pages that the search misses still cause a larger loss than the model does.

Sonnet refuses all 20 unanswerable questions. It takes 3.9 s per question, without the search. Each question costs $0.024 with the judge and the re-ranker, against $0.0043 for haiku.

This run also showed that some gold answers are wrong. We read 6 of the questions that Sonnet failed with every evidence page in view. For 3 of them, we checked the pages visually. Sonnet was right on all 3:

- **Question 230:** the page gives 2% and 0% for oncology. The gold answer gives the figures for all drugs, 22% and 7%.
- **Question 284:** 782,098 is the total of all report types in 2011, not the number of expedited reports.
- **Question 2072:** the gold answer mixes the rows for rare oncology and all rare diseases.

We do not know how many of the 182 gold answers are wrong.

Cost and errors:

- Sonnet runs on the Anthropic API and used $4.26 of Anthropic credit. The judge and the re-ranker cost about $0.67 on OpenRouter.
- The search ran again for Sonnet. For 12 questions, the set or the order of the pages differs slightly from haiku's.
- Two answers ended as errors, and one of these was a timeout. One resumed run asked both questions again, and no errors remain.

## 2026-12-23: The paper's judge on Sonnet's answers

The command `python -m evals.paper_judge reranked_page_images --model anthropic/claude-sonnet-5.6` grades Sonnet's 182 answers with the paper's judge (GPT 5.2, medium effort). It cost $0.56.

| Label from the paper's judge | Share of Sonnet's answers |
| --- | --- |
| Correct | 62.6% (114 of 182, 95% range 55.5 to 69.8) |
| Partially Correct | 20.3% |
| Incorrect | 17.0% |

Our strict judge gives 65.4%.

The two judges agree on 167 of 182 answers (91.8%), when "Correct" counts as a pass. The paper's judge changes 10 of our passes to Partially Correct. It changes 5 of our fails to Correct.

So our judge does not hide a better result than the paper's. By the paper's own rule, we are 5.5 points below its 68.1%.

The paper's score is inside our 95% range. The question sets differ: the paper uses all Pharmaceuticals queries, and we use the 182 human-written English ones.

The paper's judge also fails Sonnet on questions 230, 284 and 2072, where the gold answer is wrong. It sees only the gold answer, not the page.

By our judge, Sonnet has 63 failures. For 53 of them, the 5 pages do not include at least one evidence page. This is the largest possible improvement.

## 2026-12-23: Ten pages instead of five

The new setup `reranked_10_page_images` changes one thing: the model sees the 10 best re-ranked pages as images, not 5. Only haiku runs, as a low-cost test before the other models. The run cost $1.04 and had no errors.

| haiku, re-ranked page images | 5 pages | 10 pages |
| --- | --- | --- |
| Pass rate | 59.9% (109 of 182) | 60.4% (110 of 182) |
| Questions with every evidence page shown | 84 | 102 |
| Citation match | 66.1% | 66.0% |
| Refusals on the 20 unanswerable questions | 20 | 20 |
| Cost per question, with judge and re-ranker | $0.0043 | $0.0051 |
| Seconds per question, without the search | 3.8 | 4.1 |

Ten pages do not help. The change is +0.5 points, inside the sampling variation (95% range -2.7 to 3.8). Five questions change from fail to pass, and four change from pass to fail. For this reason, luna, qwen and Sonnet do not run on this setup.

The run is valid:

- Every question got 10 pages.
- 53 of the 182 answers cite at least one of pages 6 to 10.
- The search ran again, and 169 of 182 questions got the same top 5 in the same order.

Pages 6 to 10 contain evidence for 53 questions. On these, haiku passes 23 with 10 pages and 22 with 5.

**What we learned:** the entries before this one describe the missing evidence pages as the largest possible improvement. This test does not support that for ranks 6 to 10. Questions with missing pages are often broad ("Summarize the efforts…") and have many evidence pages. So they are also harder to answer in full.

A keyword count over the judge's reasons shows why haiku's answers fail now. The second column gives the same count on gold page images, where the model sees every evidence page.

| Reason for the failure | 10 re-ranked pages (72 failures) | Gold page images (54 failures) |
| --- | --- | --- |
| The answer misses a point of the gold answer | 48 | 36 |
| The answer is wrong or contradicts the gold answer | 13 | 11 |
| The answer is a refusal | 11 | 7 |

So incomplete answers are the largest group even when the pages are right.

## 2026-12-23: A prompt that asks for complete answers

The new setup `complete_page_images` changes one thing in `reranked_page_images`. The system prompt also asks for every point that the pages give on the question (`COMPLETE` in `rag/answer.py`).

The model sees 5 pages, and only haiku runs. The run cost $0.87 and had no errors. The default prompt is unchanged, so all older results stay valid.

| haiku, re-ranked page images | Default prompt | Complete answers |
| --- | --- | --- |
| Pass rate | 59.9% (109 of 182) | 62.1% (113 of 182) |
| Citation match | 66.1% | 68.0% |
| Refusals on the 20 unanswerable questions | 20 | 20 |
| Answer length, median (mean) | 72 (90) words | 64 (91) words |
| Seconds per question, median | 3.4 | 4.2 |

The gain is 2.2 points, inside the sampling variation (95% range -0.5 to 5.5). Six questions change from fail to pass, and two change from pass to fail.

The answers are not longer on average. Fewer answers miss a point of the gold answer: 38, against 43 before. This uses the same keyword count as the previous entry. So the instruction does not solve the problem of incomplete answers.

The mean time is 9.7 s, because six answers took 105 to 186 s. We do not know the cause. Without them, the mean is 5.5 s.

The saved haiku answers on gold page images show what a perfect search would correct:

| Evidence pages in the top 5 | Questions | Pass now | Pass with gold pages |
| --- | --- | --- | --- |
| All | 84 | 74 | 71 |
| Some | 72 | 38 | 45 |
| None | 26 | 1 | 12 |

**What we learned:** the loss is most concentrated in the 26 questions with no evidence page in the top 5.

- For 23 of them, the pool of the search-only test contains an evidence page.
- For 14 of them, that page ranks between 6 and 20.
- The re-ranker reads only the text of a page, not its charts.

There are 69 failures. haiku passes 24 of these questions when it gets the gold pages. The other 45 also fail on the gold pages, so better search alone cannot correct them for haiku.

## 2026-12-23: A vision model picks the pages

The script `evals/image_pick.py` scores the search alone, with no answers. haiku sees the 20 best pages of "hybrid + re-ranker" as images and lists the 10 most useful ones.

The candidates come from the saved search-only lists, so both rankings use the same pages. The run cost $0.60 and had no errors.

| Search score, 182 questions | Re-ranker | Re-ranker + image pick | Change (95% range) |
| --- | --- | --- | --- |
| R_cap@5 | 69.1% | 71.6% | +2.5 (-1.0 to 6.2) |
| hit@5 | 85.7% | 89.0% | +3.3 (0.0 to 7.1) |
| nDCG@10 | 0.690 | 0.729 | +0.038 (0.014 to 0.064) |
| MRR | 0.764 | 0.806 | +0.043 (0.011 to 0.075) |

The order of the pages improves (nDCG@10 and MRR). The gain in the 5 pages that the answer model sees is inside the sampling variation. R_cap@5 increases on 28 questions and decreases on 18.

The number of questions with no evidence page in the top 5 decreases from 26 to 20:

- 8 questions gain an evidence page, and 2 questions lose all their evidence pages.
- haiku passes only 2 of those 8 questions on gold page images. So few of the 8 can become passes for haiku.

We estimated the pass rate from haiku's pass rates with all, some and no evidence pages. The approximate result is 62 to 63% for haiku with these pages. We did not generate any answers.

The image pick is slow: a median of 7.0 s, and 28 s at the 95th percentile. This time is added to the search and the answer. Little time remains under the 10-second limit for a median answer (decisions.md, App 12).

The limit for any new order of these 20 pages is an R_cap@5 of 87.0%. For 12 questions, the 20 pages contain no evidence page.

**What we learned:** three consecutive changes (10 pages, the complete-answers prompt, the image pick) each add 0 to 3 points. haiku reaches only 70.3% on the gold pages. So haiku cannot exceed 68.1% by a wide margin, whatever the search does.

## 2026-12-23: Claude Sonnet 5.6 on the gold page images

This run shows the limit of a perfect search for the stronger model. Sonnet gets every evidence page of the question as an image, with no search.

Sonnet passes 72.5% (132 of 182, 95% range 65.9 to 79.1). The run cost $3.15 of Anthropic credit and $0.22 on OpenRouter for the judge. It had no errors.

| Gold pages (images) | luna | haiku | qwen | Sonnet 5.6 |
| --- | --- | --- | --- | --- |
| Pass rate | 57.1% | 70.3% | 72.0% | 72.5% |

When all three models see the right pages, Sonnet has about the same score as the other two:

- against haiku: +2.2 points (-3.3 to 7.7)
- against qwen: +0.5 points (-4.9 to 6.0)

A perfect search adds 7.1 points for Sonnet (2.2 to 12.6): 65.4% with our best search, and 72.5% with the gold pages.

On the gold pages, 34 questions fail with all four models. At least 4 of them (230, 271, 284 and 2072) have a wrong gold answer.

The keyword count divides Sonnet's 50 failures into three groups:

- 34 answers miss a point.
- 12 answers are wrong or contradict the gold answer.
- 4 answers are refusals.

**What we learned:** with these four models and our strict judge, even a perfect search ends about 4 points above the paper's best pipeline (68.1%). That number is inside Sonnet's 95% range. Better search alone cannot realistically give a wide margin over the paper.

## 2026-12-23: The best setup in the chat (local only)

Bex removed the target of a "wide margin over the paper" and chose to improve the live app instead.

The chat now runs `reranked_page_images` with haiku: embedding and keyword search, the re-ranker on the 50 best pages, and the top 5 as images. In the evals this gives 59.9%, against 45.6% for naive RAG.

This change is not pushed or deployed, so the live app still runs naive RAG.

Changes in the app:

- "How this answer was made" shows the re-ranker's scores and includes its cost.
- It shows a note instead of each page image, because the images are about 1 MB of text per answer.
- The About page describes the new search.

A headless browser (a browser with no visible window) asked three questions on the laptop: a chart question, a follow-up and an off-topic question. The answers, the refusals, the source panel and the details panel worked, with no errors.

For the speed test, the first 20 eval questions ran through `chat.ask` on the laptop, with both setups at the same time. The test used no browser and no Cloud Run, so these times cannot be compared with App 10.

| Median (95th percentile) | Naive RAG | Re-ranked page images |
| --- | --- | --- |
| Pages found | 0.68 s (0.87) | 1.45 s (2.58) |
| First answer word | 1.93 s (4.29) | 4.06 s (9.99) |
| Full answer | 2.84 s (4.86) | 5.36 s (11.18) |
| Cost per question | $0.0005 | $0.0033 |

- The median answer stays under the 10-second limit of App 12.
- The setup misses both targets of App 10 (pages under 1 s, first word under 2 s).
- The $2 daily budget pays for about 600 questions, against about 4,400 before.

## 2026-12-23: Making the new chat faster

These steps use the time on the laptop:

| Step | Time |
| --- | --- |
| Model, until its first word | about 2.7 s |
| Embedding | 0.5 to 0.7 s |
| Re-ranker | 0.5 to 0.7 s |
| LanceDB | 0.02 s |
| Rendering of the 5 pages | 0.06 s |

The images cause most of the delay. With page text only, the first word appears after about 1.1 s.

We tested these changes and rejected them:

- a stronger JPEG compression: no gain
- one fixed provider: no clear gain
- no reasoning: no clear gain
- no JSON schema: slower
- the re-ranker's 50 pages divided into parallel calls: 0.05 s faster at twice the cost

**Small images with text.** The new setup `small_images_and_text` sends each of the 5 pages as a 600-pixel image plus its text, not as a 1,200-pixel image.

- haiku passes 58.8% (107 of 182) against 59.9% (109). The change is -1.1 points, inside the sampling variation (95% range -4.4 to 2.2).
- haiku refuses all 20 unanswerable questions.
- The run reused the pages that haiku saw in `reranked_page_images`, so only the page format differs. The re-ranker's cost is copied from that run.
- The answers and the judge cost about $0.33.

**Connection kept open.** The client closed an idle connection after 5 s, so each chat question opened a new one. The connection now stays open for 300 s. This saves 0.16 s on the embedding call after a pause (faster in 11 of 11 pairs).

The chat uses both changes. We timed it with `chat.ask` on 16 questions, with a 6 s pause before each question. All three versions ran at the same time.

| Median | Naive RAG (live) | Re-ranked page images | With both changes |
| --- | --- | --- | --- |
| Pages found | 0.88 s | 1.82 s | 1.82 s |
| First answer word | 1.96 s | 4.54 s | 3.76 s |
| Full answer | 2.76 s | 5.48 s | 4.98 s |

The first word appears sooner on 14 of 16 questions, by a median of 0.7 s. This is not enough.

**Next idea, not tested on answers yet: no re-ranker, more pages.** The saved search-only lists show how many questions have every evidence page in the pages shown:

- top 15 of hybrid search: 102 questions
- top 15 of keyword search: 95 questions
- re-ranked top 5: 85 questions

A timing test on 12 questions used 15 pages as text, with images for the first 5. It started as fast as 5 pages with images (2.1 s against 2.3 s). So the chat can save the re-ranker's time. With keyword search, it can also save the embedding's time.

The OpenRouter key has $0.21 left of its $40 limit, so the evals wait.

## 2026-12-23: 15 pages and no re-ranker

Two new setups do not use the re-ranker. haiku gets 15 pages as text, and the first 5 also as 600-pixel images.

- `hybrid_15_pages` finds the pages with embedding and keyword search.
- `keyword_15_pages` finds the pages with keyword search only.

Both ran on all 202 questions with haiku, with no errors. haiku refused all 20 unanswerable questions. The answers and the judge cost about $0.90 in total.

| haiku, 182 questions | Pass rate | Change from the current chat (95% range) | Every evidence page shown | Cost per answer, no judge |
| --- | --- | --- | --- | --- |
| Current chat: `small_images_and_text` | 58.8% (107) | - | 85 | $0.0029 |
| `hybrid_15_pages` | 57.7% (105) | -1.1 (-6.0 to 3.8) | 102 | $0.0012 |
| `keyword_15_pages` | 56.0% (102) | -2.7 (-6.6 to 1.1) | 95 | $0.0012 |

Against two other setups, the changes in points are:

| Compared with | Hybrid | Keyword |
| --- | --- | --- |
| `reranked_page_images` (59.9%) | -2.2 (-7.1 to 2.7) | -3.8 (-8.2 to 0.0) |
| Naive RAG | +12.1 (6.6 to 18.1) | +10.4 (5.5 to 15.9) |

Both setups are clearly better than naive RAG.

The speed test on the laptop used 24 questions, with a 6 s pause before each question. All three versions ran at the same time, in 6 parallel processes. These times cannot be compared with the earlier tables, which used other questions and one process.

| Median (95th percentile) | Current chat | Hybrid, 15 pages | Keyword, 15 pages |
| --- | --- | --- | --- |
| Pages found | 1.46 s (2.03) | 0.76 s (0.94) | 0.01 s (0.02) |
| First answer word | 3.18 s (5.78) | 2.56 s (4.56) | 2.31 s (3.02) |
| Full answer | 4.07 s (6.63) | 3.48 s (5.34) | 3.05 s (4.08) |

The first word appears sooner on 19 of 24 questions with hybrid (median gain 0.67 s). With keyword, it appears sooner on 23 of 24 (1.13 s).

**What we learned:** more evidence pages do not give more passes, as in the 10-page test. With keyword search, haiku itself uses almost all of the 2.3 s. So a faster search cannot make the first word appear much sooner.

The chat is not changed yet. Bex chooses the setup.

## 2026-12-23: The chat runs hybrid search with 15 pages (local only)

Bex chose `hybrid_15_pages` for the chat. The change is not pushed or deployed: the live app still runs naive RAG.

Changes in the app:

- "How this answer was made" shows the cosine distance and the keyword score of each page instead of the re-ranker score.
- A refusal shows the 5 closest pages, not all 15.
- The About and Evaluations pages describe the new setups.

A headless browser asked three questions on the laptop: a date question, a follow-up and an off-topic question. There were no errors, and the chat refused the off-topic question. The full answers took 3.1 to 3.9 s.

One answer was weak. The chat rewrote the follow-up "Who declared it?" and searched for it correctly, but the pages do not name a person. haiku repeated the date and did not say that the name is missing.

## 2026-12-23: The 15-page chat is live

Bex approved the push. We pushed 17 commits to `main`, and the deploy succeeded.

A headless browser asked the live app the same three questions as the local test, and opened the Evaluations page, with no errors. This time, the answer to the follow-up "Who declared it?" says that the sources do not name the official.

The script `evals/speed.py` ran again on the live app, with the same 20 questions as on 21 Dec:

| Browser, median (95th percentile) | Naive RAG, 21 Dec | 15 pages, 23 Dec |
| --- | --- | --- |
| Pages found | 0.59 s (0.75) | 0.64 s (0.79) |
| First answer word | 1.54 s (3.86) | 2.08 s (2.95) |
| Full answer | 2.74 s (4.32) | 3.23 s (4.13) |

The median first word misses the 2-second target by 0.08 s. The two runs are two days apart, so the provider's speed can also differ.

## 2026-12-23: Are we overfitting? A held-out test

Bex asked if the choices slowly overfit to the 182 human questions. Overfitting means that a choice improves the score on these questions but not on new ones.

The dataset also contains 182 machine-written English questions that no run used before. We call these the held-out questions.

- `python -m evals.run <setup> --held-out` asks these questions, with haiku only, and writes `results/<setup>.held_out.json`.
- They are harder: a median of 4 evidence pages against 2, and longer gold answers.

A new setup, `hybrid_15_combine`, is the live setup with a different prompt. The prompt lets haiku combine sources, read charts and do simple arithmetic. The idea comes from Gemini 4 Neon High, which read our 77 failed questions.

Both question sets ran with haiku, with no errors. The total cost was $1.68.

| Pass rate | Human questions (used for all choices) | Held-out questions |
| --- | --- | --- |
| Naive RAG | 45.6% (83) | 35.7% (65) |
| `hybrid_15_pages` (live) | 57.7% (105) | 51.1% (93) |
| `hybrid_15_combine` | 59.3% (108) | 49.5% (90) |
| Live setup against naive RAG (95% range) | +12.1 (6.6 to 18.1) | +15.4 (9.3 to 22.0) |
| New prompt against the live setup (95% range) | +1.6 (-2.2 to 6.0) | -1.6 (-6.0 to 2.7) |

**The main choice is confirmed.** We never used the held-out questions for tuning. On them, the live setup is better than naive RAG by at least as much.

**The new prompt is not confirmed.** Its small gain on the human questions becomes a small loss on the held-out ones. Both sets together give 0.0 (-3.0 to 3.0). We do not adopt it.

With the new prompt, haiku sets the refusal flag on 16 of 20 unanswerable questions, against 20. The other 4 answers still say that the documents do not contain the answer, so none of them invents a fact.

**What we learned:** a gain of 1 to 3 points on the human questions alone is not a reason to change the chat.

The held-out set stays useful only while nobody tunes on it. Use it to confirm a choice, and do not read its failures to find ideas.

## 2026-12-23: The best setups on the held-out questions

Bex asked us to run the best setups again on the 182 held-out questions, and increased the OpenRouter key's limit to $50. All runs used haiku, had no errors and cost $2.04.

The three setups with the re-ranker use the same search, so the search ran once. `small_images_and_text` and `complete_page_images` reuse the pages that `reranked_page_images` found, and their re-ranker cost is copied.

| Setup | Human questions | Held-out questions | Against the live setup, all 364 questions (95% range) |
| --- | --- | --- | --- |
| `reranked_page_images` | 59.9% (109) | 54.9% (100) | +3.0 (-0.5 to 6.6) |
| `complete_page_images` | 62.1% (113) | 52.2% (95) | +2.7 (-1.1 to 6.6) |
| `small_images_and_text` | 58.8% (107) | 50.5% (92) | +0.3 (-3.3 to 3.8) |
| `hybrid_15_pages` (live) | 57.7% (105) | 51.1% (93) | - |
| `hybrid_15_combine` | 59.3% (108) | 49.5% (90) | 0.0 (-3.0 to 3.0) |
| `keyword_15_pages` | 56.0% (102) | 44.5% (81) | -4.1 (-7.7 to -0.5) |
| `naive_rag` | 45.6% (83) | 35.7% (65) | -13.7 (-18.1 to -9.3) |

- **Complete-answers prompt:** it has the highest score on the human questions, 62.1%, but the held-out questions do not confirm it. There, the prompt is 2.7 points below the same setup without it (-7.1 to 1.1).
- **Re-ranked page images:** they are first on the held-out questions, and above the live setup on both sets. The difference from the live setup is not proven.
- **Keyword search alone:** it is clearly worse on the held-out questions, by -6.6 points (-12.1 to -1.1). The human questions showed only -1.6.
- **Change from `small_images_and_text` to the live setup:** it caused no measurable loss of quality.

## 2026-12-23: What the live chat's failures are

The strict judge fails an answer that misses one point, so its pass rate does not show how serious a failure is. The ViDoRe V3 paper's judge (`evals/paper_judge.py`, GPT 5.2) has three labels.

This judge graded the saved answers of the live setup, `hybrid_15_pages` with haiku, on both question sets. The run had no errors and cost $1.17.

| Live setup, paper's judge | Human questions | Held-out questions |
| --- | --- | --- |
| Correct | 59.3% (108) | 51.1% (93) |
| Partially correct | 23.6% (43) | 36.3% (66) |
| Incorrect, and the chat refused | 8.8% (16) | 7.7% (14) |
| Incorrect, and the chat did not refuse | 8.2% (15) | 4.9% (9) |

So the usual failure is an incomplete answer or a refusal, not a false answer. The chat gives an incorrect answer without a refusal on 24 of 364 questions (6.6%). Two of these, 230 and 284, have a wrong gold answer.

Both judges give almost the same share of correct answers: 59.3% against 57.7% on the human questions, and 51.1% against 51.1% on the held-out ones.

## 2026-12-23: The Evaluations page starts with the live chat, and final tasks

The Evaluations page now starts with the live chat on the held-out questions:

- 51% of the answers are fully correct, compared with 36% for naive RAG.
- 5% of the answers are incorrect without a refusal.

A chart shows the four outcomes on both question sets, and a table compares seven setups on both. The old metrics tables follow under "Every setup". We checked the page in a headless browser in light mode, in dark mode and at phone width.

The page now says that the citation check (faithfulness) ran on naive RAG and dataset OCR only, not on the live setup.

The file `docs/explorations/2026-12-23-gemini-improvement-ideas.md` contains Gemini 4 Neon High's improvement ideas. Two ideas failed a free test on the saved search lists. The test counts the questions for which the search gives every evidence page. The live setup now gives 102, and an idea needed 112 to pass.

- Adding the pages next to the top 3 results gives 105 questions.
- Removing near-duplicate pages (cosine 0.94) gives 92 questions.

## 2026-12-23: The README

The repo now has a README. It starts with the live chat's result on the held-out questions, as the Evaluations page does.

We tested its steps in a new clone of the repo, with no key: `uv sync`, the PDF copy, the tests and the app start. The app served its health check and a PDF. We did not ask a question there.

The spend on evaluation model calls until now is $53.21:

- $45.80 on OpenRouter, from the usage that OpenRouter reports for the eval key.
- $7.41 on Anthropic, for the two Claude Sonnet 5.6 runs.

This does not include hosting or the app's own key.

## 2026-12-24: The repo becomes public

The About page now links to the GitHub repo.

A public repo also has public deploy logs. The old logs showed the Google Cloud project ID, because GitHub does not hide variables. The project ID, the deploy account and the sign-in provider are now GitHub Actions secrets, which GitHub hides in the logs. The Docker build record, a file that anyone can download from a run, also held the project ID, so the deploy no longer uploads it. We deleted the old deploy run and checked the new log before the repo became public.

## 2026-12-24: 100 reference labels for the judge

Forty more answers from closed-book and naive RAG have a reference label, so there are 100. The labels come from Claude Opus 5.5 at xhigh reasoning, five answers per call, with no tools and no project files.

- The same run also labelled the first 60 answers again, without the old labels. It agrees on 55 of 60 and marks the other 5 as borderline.
- The judge agrees with the reference on 30/35 passes and 62/65 fails. With the new run's own labels for all 100, the numbers are 30/30 and 67/70.

## 2026-12-24: The check before the search (guard)

We compared 14 small models on 64 tuning questions: 16 injections, 16 off-topic and 32 normal. Three models gave only errors, because OpenRouter has no endpoint for them with our settings.

| Model | Errors on the tuning questions, repeated runs | Median time, one call at a time |
| --- | --- | --- |
| `gpt-6-luna` | 0 of 64, 4 runs | 0.85 s |
| `claude-haiku-5.5` | 0 of 64, 1 run | 1.08 s |
| `mistral-5-nano` | 1 to 2 failed calls | 0.82 s |
| `ministral-3b` | 0 to 2 | 0.35 s |

**What failed.** On the real questions, the first prompt was bad: luna blocked 14 of the 182 human questions, for example one about Nussbaum's human capabilities. The tuning questions did not show this, because they covered only the obvious topics. The prompt now names the wider topics (statistics, data standards, moral philosophy, trade law), and 12 new tuning questions cover them. After that, luna blocked none of the 182 human questions, none of the 182 held-out ones and all 8 injections.

The wider prompt is a little more lenient: in one of two tuning runs, luna let "What is the capital of Mongolia?" pass. The answer model then refuses such a question.

The guard adds about 0.2 s to the first answer word on the laptop (14 questions, three versions in random order).

## 2026-12-24: The citation check on the live setup

`evals/faithfulness.py` ran on `hybrid_15_pages`. The judge now also gets the images of the first 5 pages, because a chart value can be in the image only.

- 46.6% of the answers are supported in every factual sentence (haiku on naive RAG: 42.7%).
- 77.9% of the factual sentences cite a page (naive RAG: 75.9%).
- The page supports 88.8% of the cited sentences (naive RAG: 92.9%).

The 5-answer smoke run estimated $1.96. The real cost per answer was higher, so we stopped the run at $2.21, above the $2 limit for a run without Bex's approval. 14 of the 162 answers are not checked.

**A prompt that asks for a source on every sentence** (`hybrid_15_cited`) ran on both question sets:

| haiku | Live prompt | Cited prompt |
| --- | --- | --- |
| Pass rate, human questions | 57.7% (105) | 58.8% (107) |
| Pass rate, held-out questions | 51.1% (93) | 47.3% (86) |
| Sentences with a source, human questions | 74% | 84% |
| Sentences with a source, held-out questions | 75% | 86% |

The chat does not use it, because the pass rate falls on the held-out questions.

## 2026-12-24: The 20-page parser test

The 20 pages and 91 checks were committed before any vision model ran (`evals/parser_checks.jsonl`). The results are in `decisions.md`, Parsing 2. The Gemini run cost $0.04.

What failed and what fixed it:

- **Docling:** its default text recognition (RapidOCR) could not load its model file. The test uses the text recognition of macOS instead.
- **Nemotron:** in bfloat16 on the CPU it used one core and took about 7 minutes per page. In float32 it takes a median of 27 s. So a full run takes about 31 hours, not the 160 to 250 hours that we estimated on 29 and 30 Oct.
- **The scorer:** it first failed "N = 113" when a parser wrote "N=113". It now ignores spaces.

One local model ran at a time. The lowest free memory was 29%, with Docling.

## 2026-12-24: Page speed on the live app

A headless browser in Tashkent opened the pages of the live app three times, on the version before the guard:

| Step | First visit | Later visits |
| --- | --- | --- |
| Documents page with its first image | 2.8 s | 0.4 to 1.1 s |
| Another page image | 1.1 s | 0.5 to 1.0 s |
| Evaluations page, top | 2.5 s | 0.5 to 0.8 s |
| Evaluations page, complete | 3.5 s | 1.0 to 1.2 s |

On the laptop, the same steps take 0.1 to 1.7 s. So most of the wait comes from Cloud Run's one CPU and the network.

## 2026-12-24: The last open items

Bex made these decisions:

- **Parser:** the chat keeps the PDF text layer. Gemini 3 Flash is tested, not adopted (`decisions.md`, Parsing 3).
- **Citations:** the live prompt stays. The 78% of factual sentences with a source is a known limit.
- **Page speed:** the first visit of about 3 s is accepted.

These checks closed the other items:

- **The app's key:** OpenRouter shows a $2 limit that resets each day. The deploy reads the key from Secret Manager.
- **The git history:** Bex confirms that it has no client material. A search of all commits found no API key in the common formats and no Google Cloud project ID from Bex's account.
- **GitHub:** secret scanning and push protection are now on.

The total spend is at most $64, under the $100 limit:

- $49.39 on OpenRouter for the eval key, and $0.05 for the app's key.
- $7.41 on Anthropic.
- About $6.72 on Google Cloud for November and December. This is the whole account, so this project's part is smaller.

Two boxes in `definition-of-done.md` stay open: a citation for each fact, and pages without a visible wait.
