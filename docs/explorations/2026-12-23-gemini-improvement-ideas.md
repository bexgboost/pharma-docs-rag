# Gemini 4 Neon High: improvement ideas, 23 Dec 2026 (its answer is unedited)

These are the project's notes on Gemini's answer. Everything after them is Gemini's answer, then the brief it received.

- **Idea 2, neighbour pages:** it failed a free test on the saved search lists on the same day. 105 questions had all evidence, and Gemini's own pass mark was 112.
- **Idea 6, duplicate removal:** it failed the same free test. 92 questions had all evidence, down from 102.
- **Idea 4, the prompt:** it was tested and not adopted. The build log has the prompt's results.
- **Quoted questions:** Gemini claims that they crash the search. This claim is outdated.

## Failure causes

Of 77 failures on `hybrid_15_pages` (`FAILURES.md`), **33 pass** with `gold_page_images` and **44 fail even with gold pages**—so Haiku’s realistic gain from fixing search, routing, and refusal is mainly the ~23-question gap to its 70.3% gold ceiling (`docs/build-log.md`, 22–23 Dec).

| Cause | Count (of 77) | Question numbers |
| --- | --- | --- |
| Search missed pages (`none`: 14, `some`: 31; **24 pass** on gold pages, 21 also fail on gold pages from multi-page omission) | 45 | `none`: 235, 238, 241, 246, 250, 257, 259, 263, 270, 274, 303, 307, 314, 326; `some`: 182, 188, 191, 195, 199, 205, 206, 208, 209, 214, 217, 232, 243, 260, 267, 273, 282, 289, 290, 316, 319, 320, 324, 325, 339, 2052, 2053, 2057, 2058, 2063, 2067 |
| Model had all pages, left out points (2 pass on gold) | 8 | 186, 189, 229, 249, 264, 286, 287, 333 |
| Wrong refusal—4 hard (`refused: True`) + 4 soft ("documents do not state") despite evidence (3 pass on gold) | 8 | Hard: 187, 204, 212, 223; Soft: 222, 275, 300, 310 |
| Misread chart or table / 600px illegible (3 pass on 1200px gold) | 6 | 185, 207, 236, 288, 308, 313 |
| Over-strict judge or bad gold answer (4 confirmed wrong in `docs/decisions.md` Approach 15; 0 pass on gold) | 7 | Confirmed: 230, 271, 284, 2072; Flawed/strict: 228, 252, 262 |
| Wrong or contradictory (1 passes on gold) | 3 | 293, 312, 334 |

*Note: `rag/answer.py:107+`, `rag/index.py`, `rag/chat.py`, and `evals/run.py` were truncated in the prompt, so line numbers are omitted for those files.*

## Ideas, best expected value first

| # | Idea | Cause & max questions | Expected gain (est.) | Effort | One-off cost (est.) | Per-answer Δ | Likelihood | What most likely kills it |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Prepend an offline LLM-generated 1–2 sentence deck/section context to each page before embedding and FTS indexing (Contextual Retrieval). | Search misses (45; 24 gold-pass) | +4 to +10 q | 4 h | ~$1.50–$2.00 | $0 / 0 s | 65% | Generic prefixes flatten BM25 IDF across slides in the same deck; 375 low-text image slides still lack text until the planned parser runs. |
| 2 | Expand top 3–5 hybrid hits to `page ± 1` in the same `doc_id` (capped at 15) and sort final pages by `(doc_id, page)`. | Search misses + order (32; 14 gold-pass) | +3 to +8 q | 2 h | $0 gate / $0.45 eval | $0 / +0.01 s | 60% | Displacing global ranks 11–15 drops cross-deck facts, or a false-positive rank-1 hit pulls two irrelevant neighbors. |
| 3 | Route the ≤5 image slots by index-time PyMuPDF visual density across ranks 1–15 instead of blindly imaging ranks 1–5; skip pure-text pages. | Chart/visual rank >5 (10) + TTFT | +1 to +4 q; **-0.4 to -1.0 s** TTFT | 3 h | ~$0.50 | -$0.0003 / -0.4 to -1.0 s | 75% speed / 35% acc | Slide logos/borders fool the drawing detector so every slide looks visual; text-only book tables (312) may lose layout cues. |
| 4 | Update `RAG_SYSTEM` to explicitly allow arithmetic/date subtraction, reading diagram arrows, and cross-slide synthesis while keeping strict refusal for missing facts. | Wrong refusal (8–9; 3 gold-pass) | +3 to +6 q | 1 h | ~$0.45–$1.55 | $0 / 0 s | 55% | Loosens refusal on the 10 near-miss unanswerable questions (`docs/decisions.md` Guardrails 2) or increases unsupported claims. |
| 5 | Selectively decompose compound ("and"/"vs") or acronym-only queries into 2–3 sub-queries via a fast call (`reasoning: off`), batch-embed once, and fuse with RRF. | Search misses (45; ~18 compound/acronym) | +3 to +7 q | 4 h | ~$0.50 | +$0.0001 / +0.4 s triggered (0 s simple) | 50% | Wrong expansion of niche FDA acronyms drifts search off-topic; pixel-only charts (246, 250) remain unfindable via text. |
| 6 | Suppress near-duplicate recycled FDA slides (cosine ≥0.94 / MMR) from a top-30 hybrid pool before cutting to 15 pages. | Search misses via crowding (45; ~10 crowded) | +2 to +5 q | 2 h | $0 gate / $0.45 eval | $0 / +0.005 s | 45% | Drops a nearly identical slide from a different year that holds the requested year’s numbers (e.g., 2017 vs 2018). |
| 7 | Lazy-import heavy libraries (`lancedb`, PDF renderer, `openai`) on first turn and warm them in a background thread after the chat UI draws. | Visitor cold start (16.5 s) | **-7 to -10 s** cold start | 2 h | $0 | $0 / 0 s warm | 85% | Streamlit page registration still imports `rag/` eagerly unless imports move inside call paths. |
| 8 | Sanitize FTS queries against quoted strings (`rag/search.py:20,24`), add a hard stream-hang timeout/retry, and run faithfulness + follow-up + held-out evals with 3× repeats. | Reliability + eval validity | 0 crashes/hangs; stops ±2-pt winner’s curse | 4 h | ~$2.50 | $0 / 0 s | 90% | Held-out non-human ViDoRe queries may have noisier gold answers unless spot-checked. |

1. **How:** Add an offline deck-context pass before `rag/index.py` builds vectors/FTS (read each PDF’s text per deck, prepend 1–2 sentences situating each page; est. ~2M in / ~100k out light-model tokens ≈ $1.00–$1.50 + ~$0.05 re-embed + $0.45 eval). **Evidence:** 1,488/2,313 pages are slides (`docs/build-log.md`, 28 Oct) that omit section framing (188, 206, 232, 243, 263, 303, 314, 326); distinct from the planned single-page parser (`docs/decisions.md` Parsing 1–4); gate on $0.05 search-only `none shown` / `all shown` before full eval.
2. **How:** In `rag/search.py:search()` (after line 28), fetch `page ± 1` for top 3–5 hits via local LanceDB filter up to 15 unique pages, then sort by `(doc_id, page)` while keeping original rank for image routing. **Evidence:** `6-99 evidence pages` pass only 12/42 (`FAILURES.md`); Q310 splits consecutive slides across Sources 1 and 12 (passes on gold), and 195, 260, 290, 2067 miss adjacent pages; test free on 182 qrels, then bundle with Idea 1/6 to clear the ~5-pt noise bar.
3. **How:** Store a PyMuPDF `has_visual` flag (image area >15%, vector-path count, or <200 chars, excluding header/footer margins) in `rag/index.py`; in `rag/answer.py:_image_sources()` (lines 82–88), image only the top ≤5 visual hits across all 15 and update `TEXT_ONLY` (line 54). **Evidence:** Only 381/2,313 pages have >15% image area and 825 are book pages (`docs/build-log.md`, 29 Oct, 28 Oct), yet images drive TTFT (1.1 s text-only vs 2.6 s, 23 Dec) and ranks 6–15 lose images (187, 212, 308, 310); distinct from the 7 s vision picker (`evals/image_pick.py`); measure TTFT on 24 paired queries + full eval.
4. **How:** Edit `RAG_SYSTEM` (`rag/answer.py:33-40`) and bump `PROMPT_VERSION` (`rag/answer.py:11`) to permit basic calculations, diagram-arrow reading, and multi-slide synthesis; keep strict refusal when underlying facts are absent. **Evidence:** Directly targets Q187 (diagram arrows), Q212 (listed all 3 gold formulations yet refused), Q223 (found both dates yet refused subtraction), Q275, Q300, Q310; distinct from rejected `COMPLETE` (`rag/answer.py:47-48`); must pass 20/20 unanswerable + Haiku faithfulness (~$1.10 est., 1/3 of $3.34 3-model run in `docs/build-log.md`, 2 Nov).
5. **How:** In `rag/search.py:search()` (before line 22), trigger a `reasoning.enabled: false` rewrite when regex detects compound clauses or all-caps acronyms, batch-embed via `llm.embed(queries)` (line 22), and RRF-fuse per-subquery hits. **Evidence:** Acronym/compound/mismatch misses in 204, 235, 241, 250, 263, 319, 325, 2057, 2067; `ministral-3b` takes 0.39 s (`docs/decisions.md` App 13); gate on ~$0.05 search-only `none shown` before full eval.
6. **How:** In `rag/search.py:search()` (line 28), fetch `limit(30)` with stored embeddings and greedily keep 15 pages whose cosine similarity to prior picks is <0.94 (preserving distinct years). **Evidence:** Recycled FDA slides fill multiple slots in 228 (5 copies), 320 (duplicate opioid REMS), 209, 232, 286, 2058, and `docs/build-log.md` 2 Nov; gate free on search-only `all shown` before eval.
7. **How:** Move `lancedb`, PDF renderer, and `openai` imports inside functions in `rag/search.py` and `rag/answer.py` (and `views/chat.py`), and start a daemon warm-up thread after `st.chat_input` renders. **Evidence:** 11 s of the 16.5 s Cloud Run cold start is initial library imports (`docs/build-log.md`, 4 Nov & 21 Dec); measure with Playwright cold-start timing after 35 idle minutes.
8. **How:** Strip/escape quotes in `rag/search.py:20,24`; add a 20 s TTFT timeout + 1 retry in the OpenRouter stream helper; run Haiku faithfulness (~$1.10 est.) on `hybrid_15_pages`, add 20 multi-turn follow-ups, and score finalists 3× on a held-out non-human ViDoRe Pharma split (~$1.35 est.). **Evidence:** Quoted queries crash LanceDB FTS (`docs/build-log.md`, 29 Oct; e.g., 2057), 6 answers hung 105–186 s (`build-log.md`, 23 Dec), `"Who declared it?"` failed live (`build-log.md`, 23 Dec), and all 9 setups were tuned on the same 182 queries with ±4–5 pt noise.

## Do first

Start with **Idea 2 (Adjacent-page `±1` expansion + `(doc_id, page)` ordering)**.

**Cheapest kill test ($0, ~20 minutes):** Run a search-only script over the existing LanceDB index on the 182 qrels comparing `hybrid_15_pages` against `±1` expansion of top 3–5 hits (capped at 15). No API calls. If `all evidence shown` does not rise from 102 to at least **112/182** without increasing `none shown` (17), drop it immediately and move to **Idea 1** (tested first on the ~20 decks behind the 45 search misses, ~$0.50 est.).

## Considered and dropped

- **Raise Haiku `effort` to `medium` (`rag/answer.py:92`):** On `gold_page_images`, Qwen (~1,692 reasoning tokens) and Sonnet 5.6 beat Haiku by only +1.7 and +2.2 pts (`docs/build-log.md`, 23 Dec), below the ~5-pt noise floor, while adding seconds to TTFT.
- **Two-pass extract-then-answer on Haiku:** Attacks multi-page omissions, but doubles cost and adds ~2 s TTFT while capped by the same 72.5% gold-page ceiling.
- **Adaptive 1200px zoom for numeric queries:** Targets only 3–6 chart failures (185, 207, 288)—unprovable on 182 queries—and will be largely superseded by the planned chart-aware parser (`docs/decisions.md` Parsing 1–2).
- **BM25-first short-circuit (skip embedding on high keyword score):** `keyword_15_pages` saved only 0.25 s TTFT (2.31 s vs 2.56 s, `docs/build-log.md`, 23 Dec) while losing 1.7 pts—poor speed-for-recall trade.
- **JSON scratchpad field before `"answer"`:** Breaks word-by-word streaming (`rag/answer.py:19`), pushing TTFT past 4 s for a sub-noise accuracy gain.

## The brief it got (lightly trimmed; the project files followed)

I built this system, I know every number in it, and I will check every claim you make against the files. I want an expert's judgement, not a list of RAG buzzwords.

### Brief: Your job

Find the best improvements to this RAG system that we have NOT already tried, rejected or planned. For each one give a clear cost and a calibrated likelihood that it works.

You are the most senior retrieval and evaluation engineer in the room. Commit to numbers. If an idea is weak, leave it out.

### Brief: The system today

A public chat over 52 PDFs (50 FDA slide decks, 2 books; 2,313 pages, many charts and tables). The live setup is `hybrid_15_pages`: text-embedding-3-small vectors plus LanceDB keyword search, joined by RRF; the top 15 pages go to claude-haiku-5.5 as text, the first 5 also as 600-pixel images. No re-ranker. One chunk per page.

- Pass rate 57.7% (105 of 182) under a strict judge: pass only when the answer gives EVERY point of the gold answer.
- The best setup so far with the same model is 59.9% (109; re-ranker plus 5 large images). Haiku with perfect pages: 70.3%. Sonnet 5.6 with perfect pages: 72.5%.
- Median first answer word on a laptop: 2.6 s. Search takes 0.76 s of it, almost all of that the embedding call. Haiku itself takes most of the rest.
- Cost: $0.0012 per answer. A full eval of one setup with haiku costs about $0.45 (202 questions, judge included) and takes about 5 minutes.
- All 20 unanswerable questions are refused.

### Brief: Read these first, in this order

1. `FAILURES.md`: every one of the 77 failed questions, with the gold answer, our answer, the judge's reason, and whether it also fails with perfect pages. This is your main evidence. Read all of it.
2. `docs/decisions.md`: what we chose, what we rejected, and why.
3. `docs/build-log.md`: every experiment and its result.
4. `rag/` and `evals/`: the real code. `rag/search.py`, `rag/answer.py`, `rag/index.py`, `rag/chat.py`, `evals/run.py`.

### Brief: Already tried, rejected or planned: do not propose these

- A re-ranker; 10 re-ranked pages; a vision model that picks pages; a "give a complete answer" prompt; larger or smaller page images; page text plus images; keyword-only search; the dataset's OCR text; a stronger answer model (Sonnet 5.6).
- Planned: a better parser for the corpus (5-parser test); a search over page images; a guard model before search.
- Rejected for speed: prompt caching, provider pinning, latency sort, reasoning off, a semantic cache, answers made in advance, a local embedding model.
- Rejected: fixing the wrong gold answers, loosening the judge.

A variant counts as new only if you name the exact mechanism that makes it different from the item above, and why our result for that item does not already predict yours.

### Brief: Method

1. Sort the 77 failures into causes from the evidence: search missed pages, the model had the pages but left out points, misread a chart or table, wrong or contradictory, wrong refusal, over-strict judge or bad gold answer. Count each. Give question numbers.
2. Derive ideas from the largest causes. Also consider latency, cost, reliability, evaluation validity (sampling noise, overfitting to 182 questions) and the experience of a real visitor.
3. For each idea, search the two docs for it. If it is there, drop it.
4. Try to kill each idea: what is the strongest reason it fails here? Keep only the ones that survive.
5. Check the arithmetic. No idea can gain more questions than its cause has failures. Noise: a paired change under about 5 points on 182 questions is not provable, so say how the idea would be measured.

### Brief: Rules

- Every file you need is pasted below, with line numbers for the code. Use NO tools and run NO shell commands: they are blocked, and one attempt ends your run with no output. Answer in one reply.
- Never invent a number, a paper, a price or a file line. Mark every estimate as an estimate and give its basis. If you do not know a price, write "unknown".
- Cite question numbers from FAILURES.md or `file:line` for every claim about this system.
- Be honest about low odds. A 25% idea that costs $1 is worth listing. A 90% claim with no evidence is not.

### Brief: Output, in this exact shape, Markdown, under 1,100 words

### Brief: Failure causes

A table: cause | count of 77 | example question numbers.

### Brief: Ideas, best expected value first (6 to 9)

A table: # | idea in one plain sentence | cause it attacks and the maximum questions it could win | expected gain (range, in questions or seconds) | build effort in hours | one-off eval/index cost in $ | change per answer in $ and seconds | likelihood it gives a real gain (%) | what most likely kills it.

Then for each idea, 2 lines: exactly how to do it in this code (file and function), and the evidence.

### Brief: Do first

The one idea to start with and the cheapest test that would prove it wrong.

### Brief: Considered and dropped

Up to 5 ideas you killed, one line each, with the reason.
