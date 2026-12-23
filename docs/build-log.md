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

## 2026-10-30: The logout during the parser probe

- On 29 Oct at 20:54, Bex was logged out. The crash reports show two parser processes running on the GPU at once (11 GB and 38 GB on a 32 GB Mac). WindowServer waited on the GPU for 40 s, and the watchdog killed it, which ends the login session. The Mac did not restart. The 38 GB process was very likely Nemotron-3.5-Parse.
- Re-ran the parsers one at a time, with a memory cap and a watchdog: no crash. LightOnOCR-3-4B took about 65 s per page on the GPU (about 41 hours for the corpus). LightOnOCR-3-1B on MLX took about 11 s per page with the same chart and table scores on 4 pages. Nemotron on the GPU hit the 11 GB cap on the first page; on CPU it takes about 4 minutes per page.
- The community MLX copy of the 4B is broken, and the 1B copy that worked comes from an untidy repo, so the test uses weights converted from the official release.

## 2026-10-31: Other parsers checked

- Mistral OCR 4: ParseBench charts 2.35 (40 with its paid image descriptions), tables 73.9. It keeps charts as images. Left out.
- Groq: no dedicated OCR model. Qwen 3.8 27B scores 69.2 on charts with thinking but 66.8 on tables, and Groq's free daily limit allows about 55 pages a day. xAI's Grok has no independent parsing scores. Both left out.
- Commercial parsers score about 90 on charts (Pulse Ultra 2, LlamaParse Agentic Plus) but cost $35–130 for the corpus. Left out.
- ParseBench rates LightOnOCR-3-0.8B higher on charts (64.7) than the 1B (57.3), so the 0.8B goes into the test.
- Considered a vision model on the slides with Docling on the books. Rejected: one parser for the whole corpus keeps the steps simple.

## 2026-10-31: A gap in the answer scores: faithfulness

- Found while writing the definition of done, by comparing the spec with the first project plan (28 Oct), which listed faithfulness.
- The spec scores an answer two ways. The judge compares it with the gold answer ("is it right?"). Citation match checks that the cited pages are evidence pages ("did it point at the right pages?"). Neither reads the cited page to see whether it says what the answer claims.
- So an answer can pass both and still mislead. Example, made up: the gold answer is 59; the model writes "59 (Source 2)"; Source 2 is an evidence page but shows only the next year's numbers. The judge passes it, citation match counts it, and a visitor who opens the page does not find 59. The model answered from its own memory, which the refusal rule forbids, and no score caught it.
- A faithfulness score closes the gap: split the answer into claims and check each one against the pages it cites. It also separates the two causes of a wrong answer (search found the wrong pages, or the model made something up), and it needs no gold answer, so it works on the unanswerable questions and on live chat answers.
- How to measure it, and whether to add it, is the next decision; established tools (RAGAS, DeepEval, TruLens, the ALCE citation paper) are being checked first.

## 2026-11-02: Same effort setting, different amounts of reasoning

- The first closed-book run had 74 qwen errors of 182. 62 were rate limits from Alibaba, qwen's only provider, sent inside the stream, so the error rule saved them without a retry. 12 ran out of the 4,000-token limit.
- A retry on 429 cleared the rate limits. At 8,000 tokens, 28 qwen answers still ran out. Three of them re-run at 32,000 tokens used 8,412, 13,770 and 25,182 reasoning tokens and took 2.8 to 7.6 minutes. All three ended normally, so qwen needs room, not a fix.
- Learning: the same `effort=low` does not give the same amount of reasoning. Closed-book median reasoning tokens: luna 199 (max 934), haiku 0 (max 838; no reasoning on 107 of 182), qwen 1,692 (max 25,182). qwen's pass rate partly buys accuracy with time: 48.8 s per question against 6.1 s for luna.
- Learning: OpenRouter sets an Anthropic model's reasoning budget from the output limit (`budget_tokens = max(min(max_tokens × 0.2, 128000), 1024)` at `low`). So raising the limit for qwen alone would also have changed haiku's budget in the later setups. luna's effort does not depend on the limit, and qwen does not keep to its budget.
- Decision (Bex): make the comparison fair with one limit, 32,000 tokens, for every answer model, and re-run haiku's closed-book answers at it. haiku's reasoning budget rises from 1,024 to 6,400 tokens, so its speed numbers from 31 Oct need measuring again before the app relies on them.

## 2026-11-02: Uniform titles, and the RAG setups run again

- Bex accepted the titles on one condition: title case, one form, consistent. 26 of 52 changed to `Title (Year)`. 14 titles had no year; the years came from the documents (the two books' copyright pages: 2020 and 2022), the file names, or the PDF creation dates. One title looked wrong (file name 2018, title 2017), but its first page says "September 7, 2017", so it stayed.
- Each page's text starts with its document title, and the search embeds that text, so the titles changed the pages. Re-parsing changed only the title line, on 3,180 page records across both parsers. Both RAG setups were re-indexed and re-run ($1.84). The pass rates moved within the sampling variation.

## 2026-11-02: The judge was too lenient

- The reference labels on 60 answers come from Claude Opus 5.5 at xhigh reasoning, because Bex is not a pharma expert. On them the first judge rule ("gives the key facts") agreed 25/25 when the reference said pass, but only 29/35 when it said fail. Every disagreement was the judge passing an answer that missed a gold point.
- The fallback `gemini-4-argon` with the same rule fixed only 1 of 5 cases on the first 30 answers. A middle rule ("every point the question asks for") did no better. The strict rule ("every point in the gold answer") agreed 20/25 and 34/35. Both the first and the strict rule get 54 of 60 right, in opposite directions. The reference marks most of the 6 cases as borderline, so about 1 answer in 6 is a close call that no rule settles.
- Decision (Bex): the strict rule. The saved answers were re-graded with `--rejudge`; the answers did not change. Pass rates fell 13 to 17 points in every setup (closed-book about 20%, naive RAG 44–48%, dataset OCR 37–46%). The gain from the documents stays about 24 points.
- The re-grade first stopped on HTTP 402: the OpenRouter account, not the key, had run out of credit. Bex added credit, and the re-grade continued with only the failed grades.
- Found on the way: the judge has no explicit output limit, so the 32,000-token default from the answer models reached it too. The strict rule was tested and all setups were re-graded at that limit, so every grade uses the same setting.

## 2026-11-02: Web search

- The smoke run estimated $11.70 for the full run, against the plan's $5–8, because qwen searches 3 to 8 times per answer. Decision (Bex): no search cap, the same rule as the output limit; Bex raised the key limit from $20 to $40. The run cost $11.47.
- Strict pass rates: luna 26.9%, haiku 32.4%, qwen 52.2%. qwen with web search is the best result of any setup so far, at 52 s and $0.041 per question. haiku did not search on 47 of 182 questions and answered from memory.
- Leak check: no blocked site and no "vidore" URL. The one arXiv mirror hit was an unrelated statistics paper; the one Kaggle hit was an overdose-deaths dataset. 1,164 of 6,741 URLs were fda.gov PDF downloads, mostly the public source decks, so the web setup reads much the same documents as RAG.

## 2026-11-02: Citation faithfulness

- A trial on 20 answers found two bugs. When a marker came after the full stop ("A. (Source 1) B."), the split joined two sentences; 31 luna answers wrote markers that way. The split now moves the marker into the sentence before it, with a test. One answer ran out of the faithfulness judge's 8,000-token limit, so it now uses the 32,000-token limit of the answer judge.
- Full runs, share of answers where every factual sentence is supported by its cited page: naive RAG luna 45.6%, haiku 42.7%, qwen 52.9%; dataset OCR luna 45.1%, haiku 45.9%, qwen 45.1%. No errors. Cost $3.34 and $3.88.
- Learning: most failing sentences cite no source (79% on naive RAG, 72% on dataset OCR), and most of those are supported by a page the model saw. A citation to the wrong page almost never happens (0 to 3 sentences per model). The real faults are cited sentences that the page does not support: 25 to 30 per model on naive RAG, 41 to 56 on dataset OCR. Some are the model's own sums, such as "a drop of about 7.3%", which no page states.
- On dataset OCR a cited page supports its sentence less often (84–90% against 89–94%). The likely cause is the garbled OCR text; this is not checked.
- Checks on naive RAG: the judge flagged 19 of 20 planted errors. The miss moved a citation from one deck to another deck that shows the same chart, so the judge was right. Judged twice, 14 of 165 sentence labels and 4 of 50 verdicts changed.
- Decision (Bex): the sentence labels come from Claude Opus 5.5 at xhigh, as for the judge, because Bex is not a pharma expert. On 50 random naive RAG sentences the judge agrees 30/32 on supported and 15/18 on not. 13 of the "not" sentences cite no page, so they are easy; on the other 5 the judge agrees only 2 times. 4 of the 5 disagreements are borderline in the reference's own view. The one clear miss goes the strict way: the judge called a sentence unsupported that its page states.
- Decision (Bex): report two sentence shares beside the answer score, cited and supported when cited, so the two faults show apart. They come from the saved labels, at no cost. Naive RAG: luna 72% and 89%, haiku 76% and 93%, qwen 82% and 93%.

## 2026-11-03: The app before the parser work

- Decision (Bex): the four app pages and the deploy come before the parser test, hybrid search, the re-ranker and the check before search, because the deployed chat is a 6 Nov promise. The app runs on naive RAG; the rest follows after 6 Nov.
- Decision (Bex): haiku is the app's default model, not qwen. qwen scored 2.8 points higher on naive RAG, inside the sampling variation, at 26.6 s per question against 2.7 s.
- haiku's speed, measured again at the 32,000-token limit on 10 questions with the search done first: the first answer word comes at a median of 3.2 s, against 2.1 s for luna. haiku used no reasoning on 161 of 202 naive RAG answers, so the delay is the provider's start time, not reasoning.

## 2026-11-03: Cloud setup and the first deploy

- The shell's default Google Cloud project was another one, with no billing. The deploy uses the project made for this repo on 29 Oct, named pharma-docs-rag; the default was not changed, and no project ID is in the repo.
- The app runs as its own service account, which can read only the app's OpenRouter key in Secret Manager. The key went from `.env` to Secret Manager through a pipe, so it was never printed.
- The first run failed: `astral-sh/setup-uv` publishes no `v10` tag, so the workflow pins `v10.3.3`. The second run passed the tests, built the image and deployed it. The page loads in about 0.9 s from Tashkent, and the PDFs are served from the image.

## 2026-11-04: Cold start and the Documents page

- On the first visit to a new Cloud Run instance, the page draws after about 12 s. The time goes to the first import of the search, PDF and model libraries: 2.2 s in Docker on the laptop, about 11 s on Cloud Run. A spinner now shows during that wait: "The app was asleep and is waking up. This takes about 15 seconds." It shows about 3 s after the page opens.
- The instance start itself, before the page loads, is not measured. No cold start happened in a 19-minute idle wait, and the Cloud Run logs need a new `gcloud auth login`.
- Found on the way: on a fresh process, Streamlit ran a file in `pages/` without `app.py` when a subpage was the first URL asked for, so the menu and the page settings were missing. The page files moved to `views/`.
- The Documents page is live: the 52 PDFs with type, page count and a link, and one page at a time as an image.

## 2026-11-04: The Evaluations and About pages

- The Evaluations page shows the metrics in three tables: answers (pass rate, citation match, refusal), cost and time, and citations (the RAG setups only). One table with all 14 columns needed a sideways scroll at desktop width. The search scores show one row per score for the same reason.
- The chart colours come from the theme, one set for light and one for dark, checked for colour blindness and contrast. Streamlit's default light blue failed the lightness check.
- Found on the way: the question ids mix numbers (182) and text (f01, the added questions), so the plan's plain sort of the drill-down list fails with a TypeError. A test now picks f01.
- The speed section waits for Task 11, when `results/speed.json` exists. The About page leaves out the GitHub link while the repo is private.

## 2026-12-21: The live app checked in a browser, speed and cold start

- A headless Chromium driven by Playwright walked the six user-journey steps of Plan 3 on the deployed app. All six passed: the status line, the pages, the streamed answer, the cited page in a side panel with a link that opens the PDF at that page in a new tab, the follow-up rewrite, the refusal with the closest pages, the length message, "New chat", and the Documents, Evaluations and About pages with no error.
- The plan's first test question, "When was Zarxio approved?", got a refusal. That is right: the documents list Zarxio among the approved biosimilars but give no approval date.
- The Plan 3 speed code read the turn times from `textPayload`, which holds nothing. Cloud Run parses a JSON log line into `jsonPayload`, so `evals/speed.py` reads that.
- `evals/speed.py` asks the first 20 questions in a headless browser, each in a new chat, so no follow-up rewrite runs. Medians in the browser, from Tashkent: status 0.15 s, pages 0.59 s, first answer word 1.54 s, full answer 2.74 s. On the server: search 0.41 s, first word 1.35 s, full answer 2.40 s. Both targets are met (pages under 1 s, first word under 2 s). The 95th percentile of the first word is 3.86 s in the browser.
- In the browser, the Documents page drew its first page image 4.0 s after the page was asked for, and the Evaluations drill-down was ready after 2.6–3.6 s.
- Cold start, after 32 idle minutes: Cloud Run logged a new instance. The first health check took 5.4 s, the next two 0.33 s. In a fresh browser the chat page drew after 16.5 s, so the wake message's "about 15 seconds" holds. The first visit right after a deploy took 40.5 s.

## 2026-12-21: Three experiments: the paper's judge, gold pages, page images

- **The paper's judge.** `evals/paper_judge.py` grades saved answers the way the ViDoRe V3 paper does: GPT 5.2 at medium effort, the paper's own prompt (Figure 24), and only "Correct" counts. On the 546 naive RAG answers it gives luna 47.8%, haiku 44.0% and qwen 50.0%, against 44.0%, 45.6% and 48.4% from our strict judge. The two judges agree on 505 of 546 answers (92.5%). So our strict rule is not why we score below the paper's 68.1%; the gap is real. The paper's judge marks 26–32% of the answers "Partially Correct". Cost: $1.49.
- **Gold pages.** No search: each model gets every evidence page of the question as text (up to 23 pages). Pass rates: luna 52.2%, haiku 61.5%, qwen 65.9%, against 44.0%, 45.6% and 48.4% with naive RAG's search. A perfect search is worth 8 to 17 points, but text alone still stays under 68%. The paper's oracle with text reached 71.4% with Gemini 3 Pro. Cost: $0.90.
- **Page images.** Naive RAG's search, but the model sees the 5 pages as 1,200-pixel JPEG images instead of their text. Pass rates: luna 45.6%, haiku 51.6%, qwen 53.0%: 1.6, 6.0 and 4.6 points above naive RAG. All 40 unanswerable answers were still refused. Cost per question rose from about $0.0014 to $0.0020; haiku took 3.7 s per question against 2.7 s. Cost: $1.29.
- Found on the way: a model can wrap its JSON reply in a list. `answer()` then crashed the whole run. `llm.check()` now raises `CallError` for a reply that is not a JSON object, so the eval saves an error and a resume re-runs it. qwen did it again on one page-images question (249), which stays an error.
- The paper's numbers use all Pharmaceuticals queries, and our runs use only the 182 human-written English ones, so the comparison is close but not exact.

## 2026-12-22: Gold pages as images

- No search: each model gets every evidence page of the question as a 1,200-pixel image. Pass rates with our strict judge: luna 57.1%, haiku 70.3%, qwen 72.0%. The same pages as text gave 52.2%, 61.5% and 65.9%, so images are worth 5 to 9 points when the pages are right. Cost: $1.14.
- With the search of naive RAG, images gave 45.6%, 51.6% and 53.0%. So the search costs 11 to 19 points, more than the change from text to images brings.
- Learning: with these three models, even a perfect search with images reaches about 72%, 4 points above the paper's best pipeline (68.1%) and below its own gold-page score (76.1%, Gemini 3 Pro with images). A wide margin over 68% also needs a stronger answer model.
- 38 of 182 questions fail with all three models even on the right pages. The two causes seen in a sample of 12 are a missed point of the gold answer and a wrong value read from a chart. At least one gold answer in the sample is itself wrong (question 271, known since the spec).
- 11 qwen replies came back as a JSON list or a copy of the schema, not an answer. Two resumes re-ran them, and none is left as an error.

## 2026-12-23: Two search tests: keyword search and the re-ranker

- `evals/search_only.py` scores search alone on the 182 questions, with no answers. It takes the 50 best pages by vector and the 50 best by keyword, and sends them together to `cohere/rerank-4-fast` once per question. All rankings come from those saved lists. The vector scores equal the saved naive RAG scores. Cost: $0.52, no errors.

| Search | R_cap@5 | hit@5 | nDCG@10 |
| --- | --- | --- | --- |
| Vector (the live app) | 58.5% | 79.7% | 0.575 |
| Keyword only | 60.0% | 80.8% | 0.591 |
| Hybrid | 61.2% | 82.4% | 0.615 |
| Vector + re-ranker | 68.3% | 85.2% | 0.685 |
| Hybrid + re-ranker | 69.1% | 85.7% | 0.690 |

- The re-ranker is the change that matters. On top of vector search it adds 9.8 points of R_cap@5 (95% range 5.9 to 13.9): 51 questions get better and 12 get worse.
- Hybrid search alone adds 2.7 points of R_cap@5, which is inside the sampling variation (-0.6 to 6.1). Its gain in nDCG@10 is clear (0.040, range 0.018 to 0.064). Under the re-ranker it adds only 0.8 points of R_cap@5, also inside the variation.
- The re-ranker's median time is 0.52 s and its 95th percentile is 1.03 s, with 4 calls at a time.
- The 50 + 50 candidate pages hold 93% of the evidence pages on average, but the top 5 after re-ranking hold 64%. So most of the remaining loss is in the ranking and the cut at 5 pages, not in finding the pages.
- These are search scores. What they are worth in pass rate is not measured yet.

## 2026-12-23: Re-ranked page images: the better search with answers

- The new setup `reranked_page_images` changes only the search of the page-images setup: vectors plus keywords, then the re-ranker sorts the 50 best pages, and the model sees the top 5 as images. Fifty candidates give the same scores as the pool of up to 100 pages in the search-only test, so `search(..., rerank=True)` uses 50. Cost: $1.77. The cost per question now includes the re-ranker.

| Setup | luna | haiku | qwen |
| --- | --- | --- | --- |
| Naive RAG (the live app) | 44.0% | 45.6% | 48.4% |
| Page images | 45.6% | 51.6% | 53.0% |
| Re-ranked page images | 50.5% | 59.9% | 62.6% |
| Gold pages (images), the limit | 57.1% | 70.3% | 72.0% |

- Against page images, haiku gains 8.2 points (95% range 3.8 to 13.2) and qwen 9.9 (4.4 to 16.0). luna gains 4.9, which is inside the sampling variation (-1.1 to 11.0). The better search closes about half of the gap to gold pages.
- All 60 answers to the unanswerable questions are still refusals. R_cap@5 is 69.2%, the same as in the search-only test.
- With all evidence pages in the top 5 (84 questions), haiku passes 86% and qwen 85%. With only some of them (72 questions), 50% and 58%. With none (26 questions), 4%. The questions with few evidence pages can also be easier, so not all of this difference comes from the search.
- The top 10 would hold all evidence pages for 103 questions, against 84 for the top 5.
- haiku takes 3.8 s per question and qwen 16.2 s, without the search. The setup costs about $0.0043 per question with haiku, judge included, against $0.0014 for naive RAG.
- 4 qwen replies came back in the wrong JSON shape. Two resumes re-ran them, and none is left as an error.

## 2026-12-23: Claude Sonnet 5.6 on the re-ranked page images

- A stronger answer model on the best setup: Sonnet 5.6 passes 65.4% (119 of 182, 95% range 58.2 to 72.5). haiku has 59.9% and qwen 62.6% on the same setup. Sonnet beats haiku by 5.5 points (1.6 to 9.3). Its 2.7 points over qwen are inside the sampling variation (-1.6 to 7.1).
- The paper's best pipeline has 68.1%. Sonnet is 2.7 points under it, with our strict judge. The paper's own judge has not graded these answers yet.
- With all evidence pages in the top 5, Sonnet passes 88% (haiku 86%). With some of them, 60% (haiku 50%). With none (26 questions), 8%. So the pages the search misses still cost more than the model does.
- All 20 unanswerable questions are refused. Time: 3.9 s per question, without the search. Cost per question: $0.024 with the judge and the re-ranker, against $0.0043 for haiku.
- Found on the way: some gold answers are wrong. From the questions Sonnet failed with every evidence page in view, 6 were read, and the pages of 3 were checked by eye. Sonnet was right on all 3. Question 230: the page gives 2% and 0% for oncology; the gold answer gives the figures for all drugs, 22% and 7%. Question 284: 782,098 is the total of all report types in 2011, not the expedited reports. Question 2072: the gold answer mixes the rows for rare oncology and all rare diseases. The number of wrong gold answers in the 182 is not known.
- Sonnet runs on the Anthropic API: $4.26 of Anthropic credit. The judge and the re-ranker cost about $0.67 on OpenRouter. The search ran again for Sonnet, and 12 questions got a slightly different set or order of pages than haiku's.
- Two answers ended as errors (one was a timeout). One resume re-ran them, and none is left.

## 2026-12-23: The paper's judge on Sonnet's answers

- `python -m evals.paper_judge reranked_page_images --model anthropic/claude-sonnet-5.6` grades Sonnet's 182 answers with the paper's judge (GPT 5.2, medium effort). It marks 62.6% Correct (114 of 182, 95% range 55.5 to 69.8), 20.3% Partially Correct and 17.0% Incorrect. Our strict judge gives 65.4%. Cost: $0.56.
- The two judges agree on 167 of 182 answers (91.8%), when "Correct" counts as a pass. The paper's judge lowers 10 of our passes to Partially Correct and raises 5 of our fails to Correct.
- So our judge does not hide a win: by the paper's own rule we are 5.5 points under its 68.1%. The paper's score is inside our 95% range, and the question sets differ (all Pharmaceuticals queries there, 182 human-written English ones here).
- The paper's judge also fails Sonnet on questions 230, 284 and 2072, where the gold answer is wrong. It sees only the gold answer, not the page.
- 53 of Sonnet's 63 failures (our judge) are on questions where the 5 pages miss at least one evidence page. This is the largest place to gain.

## 2026-12-23: Ten pages instead of five

- The new setup `reranked_10_page_images` changes one thing: the model sees the 10 best re-ranked pages as images, not 5. Only haiku runs, as a cheap test before the other models. Cost: $1.04, no errors.

| haiku, re-ranked page images | 5 pages | 10 pages |
| --- | --- | --- |
| Pass rate | 59.9% (109 of 182) | 60.4% (110 of 182) |
| Questions with every evidence page shown | 84 | 102 |
| Citation match | 66.1% | 66.0% |
| Refusals on the 20 unanswerable questions | 20 | 20 |
| Cost per question, with judge and re-ranker | $0.0043 | $0.0051 |
| Seconds per question, without the search | 3.8 | 4.1 |

- Ten pages do not help: +0.5 points, inside the sampling variation (95% range -2.7 to 3.8). Five questions turn from fail to pass, and four from pass to fail. So luna, qwen and Sonnet do not run on this setup.
- The run is valid. Every question got 10 pages, and 53 of the 182 answers cite at least one of pages 6 to 10. The search ran again, and 169 of 182 questions got the same top 5 in the same order.
- Pages 6 to 10 hold evidence for 53 questions. On these, haiku passes 23 with 10 pages and 22 with 5.
- Learning: the entries before this one read the missing evidence pages as the largest place to gain. This test does not support that for ranks 6 to 10. Questions with missing pages are often broad ("Summarize the efforts…") and have many evidence pages, so they are also harder to answer in full.
- What fails now, from a keyword count over the judge's reasons for haiku's 72 failures: 48 answers miss a point of the gold answer, 13 give a wrong or contrary answer, and 11 are refusals. The same count on gold page images, where every evidence page is shown, gives 36, 11 and 7 of 54. So incomplete answers are the largest group even when the pages are right.

## 2026-12-23: A prompt that asks for complete answers

- The new setup `complete_page_images` changes one thing in `reranked_page_images`: the system prompt also asks for every point the pages give on the question (`COMPLETE` in `rag/answer.py`). The model sees 5 pages. Only haiku runs. Cost: $0.87, no errors. The default prompt is unchanged, so all older results stay valid.

| haiku, re-ranked page images | Default prompt | Complete answers |
| --- | --- | --- |
| Pass rate | 59.9% (109 of 182) | 62.1% (113 of 182) |
| Citation match | 66.1% | 68.0% |
| Refusals on the 20 unanswerable questions | 20 | 20 |
| Answer length, median (mean) | 72 (90) words | 64 (91) words |
| Seconds per question, median | 3.4 | 4.2 |

- The gain is 2.2 points, inside the sampling variation (95% range -0.5 to 5.5). Six questions turn from fail to pass, and two from pass to fail.
- The answers did not get longer on average. Answers that miss a point of the gold answer fall from 43 to 38, by the same keyword count as in the entry before. So the instruction does not solve the incomplete answers.
- The mean time is 9.7 s, because six answers took 105 to 186 s. The cause is not known. Without them the mean is 5.5 s.
- What a perfect search would fix, from the saved haiku answers on gold page images:

| Evidence pages in the top 5 | Questions | Pass now | Pass with gold pages |
| --- | --- | --- | --- |
| All | 84 | 74 | 71 |
| Some | 72 | 38 | 45 |
| None | 26 | 1 | 12 |

- Learning: the 26 questions with no evidence page in the top 5 are the most concentrated loss. For 23 of them, the pool of the search-only test holds an evidence page, and for 14 it ranks between 6 and 20. The re-ranker reads only the text of a page, not its charts.
- Of the 69 failures, haiku passes 24 when it gets the gold pages. The other 45 fail on the gold pages too, so search alone cannot fix them for haiku.

## 2026-12-23: A vision model picks the pages

- `evals/image_pick.py` scores search alone, with no answers. haiku sees the 20 best pages of "hybrid + re-ranker" as images and lists the 10 most useful ones. The candidates come from the saved search-only lists, so both rankings use the same pages. Cost: $0.60, no errors.

| Search score, 182 questions | Re-ranker | Re-ranker + image pick | Change (95% range) |
| --- | --- | --- | --- |
| R_cap@5 | 69.1% | 71.6% | +2.5 (-1.0 to 6.2) |
| hit@5 | 85.7% | 89.0% | +3.3 (0.0 to 7.1) |
| nDCG@10 | 0.690 | 0.729 | +0.038 (0.014 to 0.064) |
| MRR | 0.764 | 0.806 | +0.043 (0.011 to 0.075) |

- The order of the pages gets better (nDCG@10 and MRR). The gain in the 5 pages the answer model sees is inside the sampling variation: R_cap@5 rises on 28 questions and falls on 18.
- Questions with no evidence page in the top 5 fall from 26 to 20: 8 are rescued, and 2 lose all their evidence. haiku passes only 2 of the 8 rescued questions on gold page images, so few of them can become passes for haiku.
- A rough estimate gives haiku 62 to 63% with these pages, from its pass rates with all, some and no evidence pages. No answers were run.
- The pick is slow: a median of 7.0 s, and 28 s at the 95th percentile, on top of the search and the answer. This leaves little room under the 10-second limit for a median answer (decisions.md, App 12).
- The limit for any re-ordering of these 20 pages is an R_cap@5 of 87.0%. For 12 questions, the 20 pages hold no evidence page.
- Learning: three changes in a row (10 pages, the complete-answers prompt, the image pick) are worth 0 to 3 points each. haiku reaches only 70.3% on the gold pages, so a wide margin over 68.1% is not possible with haiku, whatever the search does.

## 2026-12-23: Claude Sonnet 5.6 on the gold page images

- This run shows the limit of a perfect search for the stronger model. Sonnet gets every evidence page of the question as an image, with no search. It passes 72.5% (132 of 182, 95% range 65.9 to 79.1). Cost: $3.15 of Anthropic credit and $0.22 on OpenRouter for the judge. No errors.

| Gold pages (images) | luna | haiku | qwen | Sonnet 5.6 |
| --- | --- | --- | --- | --- |
| Pass rate | 57.1% | 70.3% | 72.0% | 72.5% |

- Sonnet is level with haiku (+2.2 points, -3.3 to 7.7) and qwen (+0.5, -4.9 to 6.0) when all three see the right pages.
- A perfect search is worth 7.1 points to Sonnet (2.2 to 12.6): 65.4% with our best search, 72.5% with the gold pages.
- 34 questions fail with all four models on the gold pages. At least 4 of them, 230, 271, 284 and 2072, have a wrong gold answer. In Sonnet's 50 failures, the keyword count gives 34 answers that miss a point, 12 wrong or contrary answers and 4 refusals.
- Learning: with these four models and our strict judge, even a perfect search ends about 4 points above the paper's best pipeline (68.1%), and that number is inside Sonnet's 95% range. A wide margin over the paper is not realistic by better search alone.

## 2026-12-23: The best setup in the chat (local only)

- Bex drops the "wide margin over the paper" target and chooses the live app instead. The chat now runs `reranked_page_images` with haiku: embedding and keyword search, the re-ranker on the 50 best pages, and the top 5 as images. In the evals this gives 59.9%, against 45.6% for naive RAG. It is not pushed or deployed, so the live app still runs naive RAG.
- "How this answer was made" shows the re-ranker's scores and counts its cost. It shows a note in place of each page image, because the images are about 1 MB of text per answer. The About page describes the new search.
- A headless browser asked three questions on the laptop: a chart question, a follow-up and an off-topic question. The answers, the refusals, the source panel and the details panel worked, with no errors.
- Speed: the first 20 eval questions through `chat.ask` on the laptop, both setups at the same time. No browser and no Cloud Run, so these times cannot be compared with App 10.

| Median (95th percentile) | Naive RAG | Re-ranked page images |
| --- | --- | --- |
| Pages found | 0.68 s (0.87) | 1.45 s (2.58) |
| First answer word | 1.93 s (4.29) | 4.06 s (9.99) |
| Full answer | 2.84 s (4.86) | 5.36 s (11.18) |
| Cost per question | $0.0005 | $0.0033 |

- The median answer stays under the 10-second limit of App 12. Both targets of App 10 (pages under 1 s, first word under 2 s) are missed. The $2 daily budget covers about 600 questions, against about 4,400 before.

## 2026-12-23: Making the new chat faster

- Where the time goes, on the laptop: the model takes about 2.7 s to its first word, the embedding 0.5 to 0.7 s and the re-ranker 0.5 to 0.7 s. LanceDB takes 0.02 s, and drawing the 5 pages 0.06 s. The images are the main cost: with page text only, the first word comes after about 1.1 s.
- Tried and dropped: a stronger JPEG compression (no gain), one fixed provider (no clear gain), reasoning off (no clear gain), no JSON schema (slower), and the re-ranker's 50 pages split into parallel calls (0.05 s faster at twice the cost).
- **Small images with text.** The new setup `small_images_and_text` sends each of the 5 pages as a 600-pixel image plus its text, not as a 1,200-pixel image. haiku passes 58.8% (107 of 182) against 59.9% (109). The change is -1.1 points, inside the sampling variation (95% range -4.4 to 2.2). All 20 unanswerable questions are refused. The run reused the pages haiku saw in `reranked_page_images`, so only the page format differs, and the re-ranker's cost is copied from that run. Answers and judge cost about $0.33.
- **Connection kept open.** The client closed an idle connection after 5 s, so each chat question opened a new one. It now stays open for 300 s. This saves 0.16 s on the embedding call after a pause (faster in 11 of 11 pairs).
- The chat uses both. Timed with `chat.ask` on 16 questions, with a 6 s pause before each, all three versions at the same time:

| Median | Naive RAG (live) | Re-ranked page images | With both changes |
| --- | --- | --- | --- |
| Pages found | 0.88 s | 1.82 s | 1.82 s |
| First answer word | 1.96 s | 4.54 s | 3.76 s |
| Full answer | 2.76 s | 5.48 s | 4.98 s |

- The first word comes sooner on 14 of 16 questions, by a median of 0.7 s. This is not enough.
- **Next idea, not tested on answers yet: no re-ranker, more pages.** From the saved search-only lists, the top 15 of hybrid search hold every evidence page for 102 questions, and the top 15 of keyword search for 95, against 85 for the re-ranked top 5. In a timing test on 12 questions, 15 pages as text with images for the first 5 started as fast as 5 pages with images (2.1 s against 2.3 s). So the chat can save the re-ranker's time, and with keyword search the embedding's time too. The OpenRouter key has $0.21 left of its $40 limit, so the evals wait.

## 2026-12-23: 15 pages and no re-ranker

- Two new setups drop the re-ranker. haiku gets 15 pages as text, and the first 5 also as 600-pixel images. `hybrid_15_pages` finds the pages with embedding and keyword search, `keyword_15_pages` with keyword search only. Both ran on all 202 questions with haiku, with no errors. All 20 unanswerable questions are refused. Answers and judge cost about $0.90 in total.

| haiku, 182 questions | Pass rate | Change from the current chat (95% range) | Every evidence page shown | Cost per answer, no judge |
| --- | --- | --- | --- | --- |
| Current chat: `small_images_and_text` | 58.8% (107) | - | 85 | $0.0029 |
| `hybrid_15_pages` | 57.7% (105) | -1.1 (-6.0 to 3.8) | 102 | $0.0012 |
| `keyword_15_pages` | 56.0% (102) | -2.7 (-6.6 to 1.1) | 95 | $0.0012 |

- Against `reranked_page_images` (59.9%), hybrid changes by -2.2 points (-7.1 to 2.7) and keyword by -3.8 (-8.2 to 0.0). Against naive RAG, both are clearly better: +12.1 (6.6 to 18.1) and +10.4 (5.5 to 15.9).
- Speed on the laptop: 24 questions, a 6 s pause before each, all three versions at the same time, in 6 parallel processes. These times cannot be compared with the earlier tables, which used other questions and one process.

| Median (95th percentile) | Current chat | Hybrid, 15 pages | Keyword, 15 pages |
| --- | --- | --- | --- |
| Pages found | 1.46 s (2.03) | 0.76 s (0.94) | 0.01 s (0.02) |
| First answer word | 3.18 s (5.78) | 2.56 s (4.56) | 2.31 s (3.02) |
| Full answer | 4.07 s (6.63) | 3.48 s (5.34) | 3.05 s (4.08) |

- The first word comes sooner on 19 of 24 questions with hybrid (median gain 0.67 s) and on 23 of 24 with keyword (1.13 s).
- Learning: more evidence pages do not give more passes, as in the 10-page test. With keyword search, almost all of the 2.3 s is haiku itself, so a faster search cannot make the first word come much sooner.
- The chat is not changed yet. Bex chooses the setup.

## 2026-12-23: The chat runs hybrid search with 15 pages (local only)

- Bex chooses `hybrid_15_pages` for the chat. It is not pushed or deployed: the live app still runs naive RAG.
- "How this answer was made" shows the cosine distance and the keyword score of each page in place of the re-ranker score. A refusal shows the 5 closest pages, not all 15. The About and Evaluations pages describe the new setups.
- A headless browser asked three questions on the laptop: a date question, a follow-up and an off-topic question. There were no errors, the off-topic question was refused, and the full answers took 3.1 to 3.9 s.
- One weak answer: the follow-up "Who declared it?" was rewritten and searched correctly, but the pages do not name a person. haiku repeated the date and did not say that the name is missing.

## 2026-12-23: The 15-page chat is live

- Bex approves the push. 17 commits go to `main`, and the deploy succeeds. A headless browser asked the live app the same three questions as the local test, and opened the Evaluations page, with no errors. This time the follow-up "Who declared it?" says that the sources do not name the official.
- `evals/speed.py` ran again on the live app, with the same 20 questions as on 21 Dec:

| Browser, median (95th percentile) | Naive RAG, 21 Dec | 15 pages, 23 Dec |
| --- | --- | --- |
| Pages found | 0.59 s (0.75) | 0.64 s (0.79) |
| First answer word | 1.54 s (3.86) | 2.08 s (2.95) |
| Full answer | 2.74 s (4.32) | 3.23 s (4.13) |

- The median first word misses the 2-second target by 0.08 s. The two runs are two days apart, so provider speed can also differ.

## 2026-12-23: Are we overfitting? A held-out test

- Bex asks if the choices slowly overfit to the 182 human questions. The dataset also holds 182 machine-written English questions that no run used before. `python -m evals.run <setup> --held-out` asks these, with haiku only, and writes `results/<setup>.held_out.json`. They are harder: a median of 4 evidence pages against 2, and longer gold answers.
- A new setup, `hybrid_15_combine`, is the live setup plus a prompt that lets haiku combine sources, read charts and do simple arithmetic. The idea comes from Gemini 4 Neon High, which read our 77 failed questions. Both question sets, haiku, no errors, $1.68 in total:

| Pass rate | Human questions (used for all choices) | Held-out questions |
| --- | --- | --- |
| Naive RAG | 45.6% (83) | 35.7% (65) |
| `hybrid_15_pages` (live) | 57.7% (105) | 51.1% (93) |
| `hybrid_15_combine` | 59.3% (108) | 49.5% (90) |
| Live setup against naive RAG (95% range) | +12.1 (6.6 to 18.1) | +15.4 (9.3 to 22.0) |
| New prompt against the live setup (95% range) | +1.6 (-2.2 to 6.0) | -1.6 (-6.0 to 2.7) |

- The big choice holds: the live setup beats naive RAG by at least as much on questions it was never tuned on.
- The new prompt does not hold: its small gain on the human questions becomes a small loss on the held-out ones, and both sets together give 0.0 (-3.0 to 3.0). It is not adopted.
- With the new prompt, haiku sets the refusal flag on 16 of 20 unanswerable questions, against 20. The other 4 answers still say that the documents do not hold the answer, so none of them invents a fact.
- Learning: a gain of 1 to 3 points on the human questions alone is not a reason to change the chat.
- The held-out set stays useful only while nobody tunes on it: use it to confirm a choice, and do not read its failures to find ideas.

## 2026-12-23: The best setups on the held-out questions

- Bex asks to run the best setups again on the 182 held-out questions, and raises the OpenRouter key's limit to $50. All with haiku, no errors, $2.04. The three setups with the re-ranker use the same search, so it ran once: `small_images_and_text` and `complete_page_images` reuse the pages that `reranked_page_images` found, and their re-ranker cost is copied.

| Setup | Human questions | Held-out questions | Against the live setup, all 364 questions (95% range) |
| --- | --- | --- | --- |
| `reranked_page_images` | 59.9% (109) | 54.9% (100) | +3.0 (-0.5 to 6.6) |
| `complete_page_images` | 62.1% (113) | 52.2% (95) | +2.7 (-1.1 to 6.6) |
| `small_images_and_text` | 58.8% (107) | 50.5% (92) | +0.3 (-3.3 to 3.8) |
| `hybrid_15_pages` (live) | 57.7% (105) | 51.1% (93) | - |
| `hybrid_15_combine` | 59.3% (108) | 49.5% (90) | 0.0 (-3.0 to 3.0) |
| `keyword_15_pages` | 56.0% (102) | 44.5% (81) | -4.1 (-7.7 to -0.5) |
| `naive_rag` | 45.6% (83) | 35.7% (65) | -13.7 (-18.1 to -9.3) |

- The highest score on the human questions, 62.1% for the complete-answers prompt, does not hold. On the held-out questions the prompt is 2.7 points below the same setup without it (-7.1 to 1.1).
- The re-ranked page images are first on the held-out questions and ahead of the live setup on both sets. The lead over the live setup is not proven.
- Keyword search alone is clearly worse on the held-out questions: -6.6 points (-12.1 to -1.1). The human questions showed only -1.6.
- The switch from `small_images_and_text` to the live setup cost no measurable quality.

## 2026-12-23: What the live chat's failures are

- The strict judge fails an answer that misses one point, so its pass rate hides how bad a failure is. The ViDoRe V3 paper's judge (`evals/paper_judge.py`, GPT 5.2) has three labels. It graded the saved answers of the live setup, `hybrid_15_pages` with haiku, on both question sets. No errors, $1.17.

| Live setup, paper's judge | Human questions | Held-out questions |
| --- | --- | --- |
| Correct | 59.3% (108) | 51.1% (93) |
| Partially correct | 23.6% (43) | 36.3% (66) |
| Incorrect, and the chat refused | 8.8% (16) | 7.7% (14) |
| Incorrect, and the chat did not refuse | 8.2% (15) | 4.9% (9) |

- So the usual failure is an incomplete answer or a refusal, not a false one. The chat gives an incorrect answer without a refusal on 24 of 364 questions (6.6%). Two of these, 230 and 284, have a wrong gold answer.
- Both judges give almost the same share of correct answers: 59.3% against 57.7%, and 51.1% against 51.1%.

## 2026-12-23: The Evaluations page leads with the live chat, and wrap-up

- The Evaluations page now starts with the live chat on the held-out questions: 51% fully correct, up from 36% for naive RAG, and 5% incorrect without a refusal. A chart shows the four outcomes on both question sets, and a table compares seven setups on both. The old metrics tables follow under "Every setup". Checked in a headless browser in light, dark and phone widths.
- The page now says that the citation check (faithfulness) ran on naive RAG and dataset OCR only, not on the live setup.
- `docs/explorations/2026-12-23-gemini-improvement-ideas.md` holds Gemini 4 Neon High's improvement ideas. Two failed a free test on the saved search lists. Adding the pages next to the top 3 hits gives every evidence page for 105 questions, against 102 now and a pass mark of 112. Removing near-duplicate pages (cosine 0.94) gives 92.
