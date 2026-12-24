# Definition of done

This file lists what the finished project does, as checks that a person can verify. The project is done when every box is ticked.

Each item names the plan that builds it:

- **Plan 1:** the repo, the deploy and the baseline setups.
- **Plan 2:** the parser test, the improvement setups and the guard.
- **Plan 3:** the app pages.
- **Plan 4:** the README and fixes.

A setup is one version of the system that the evals score.

## Who uses it

- **A visitor** (an interviewer, a client) opens the live link, asks questions and reads the results. No login.
- **A reader** (an engineer, a student) reads the repo to learn how to build and measure RAG, and runs it.
- **Bex** runs the evals, deploys, monitors the cost and explains every choice.

## Must-have by 6 Nov

- [x] The deployed chat answers with citations and page previews (Plans 1 and 3).
- [x] The metrics table shows at least the closed-book setup and the naive RAG setup (Plan 1).
- [x] The eval pipeline runs a setup with one command (Plan 1).

Everything else below can be finished after 6 Nov. If the work is late, the hybrid and re-ranker setups are the first to be postponed.

## Chat page (the visitor)

- [x] The link opens the Chat page with no login (Plan 3).
- [x] The visitor types a question, an instruction or a keyword phrase and receives an answer (Plan 3).
- [ ] Each fact in the answer has a citation. A citation shows the document title and the PDF page (Plan 3). Not met: 78% of the factual sentences cite a page. Bex accepts this as a known limit (24 Dec).
- [x] A citation shows an image of the cited page and a link that opens the PDF at that page in a new tab (Plan 3).
- [x] A follow-up question ("and in 2019?") works, because it is rewritten into a full question before search (Plan 3).
- [x] "How this answer was made" shows the pages found with their rank and scores, the prompt, the model, the tokens, the cost and the time (Plan 3).
- [x] A model picker offers the three answer models. The default is the one the evals chose (Plan 3).
- [x] "New chat" clears the conversation (Plan 3).
- [x] When the documents do not contain the answer, the chat says so and lists the closest pages. It never answers from the model's own knowledge (Plans 1 and 3).
- [x] An off-topic question or a prompt-injection attempt receives a polite refusal, and no search runs (Plans 2 and 3).
- [x] A question over the length limit receives a message, not an error (Plan 3).
- [x] After 20 questions in one browser session, the chat says the limit is reached (Plan 3).
- [x] When the day's budget is spent, the chat says "The demo's daily budget is used up. Try again tomorrow, or see the Evaluations page." (Plan 3).
- [x] A failed model call shows a short message and lets the visitor try again. The page never shows a stack trace (Plan 3).
- [x] The answer appears word by word as the model writes it (Plans 1 and 3).

## Speed (the visitor)

- [x] The app is fast enough for the visitor (`decisions.md`, App 10–15):
  - The pages found appear in under 1 second after the visitor presses Enter.
  - The first answer word appears in under 2 seconds.
  - Both are medians on the deployed app with the default model.
  - When a slower setup or model scores best in the evals, the app uses it, and the README reports the times it reaches.
- [x] The chat shows a status line immediately, then the pages found, then the answer as it streams (Plan 3).
- [x] "How this answer was made" shows the time of each step: guard, rewrite, search, first word, full answer (Plan 3).
- [x] The Evaluations page and the README report the median and the 95th-percentile time to the first word and to the full answer, measured on the deployed app (Plans 3 and 4).
- [ ] Page images and the Documents and Evaluations pages open without a visible wait (Plan 3). Not met: the first visit takes about 3 seconds. Bex accepts this (24 Dec).
- [x] The cold start is measured and recorded in the build log (Plan 3). The cold start is the time the page takes to open after the app has been idle.

## Documents page (the visitor)

- [x] It lists the 52 documents with their titles, type (slides or book) and page count (Plan 3).
- [x] The visitor selects a document and sees its pages as images (Plan 3).
- [x] Each document has a download link (Plan 3).

## Evaluations page (the visitor and the reader)

### Setups and scores

- [x] The metrics table shows one setup per change: closed-book, web search, naive RAG, dataset OCR, hybrid search, the re-ranker (Plans 1 and 2). Page images come later as one more setup. A new parser has no setup, because the chat keeps the PDF text layer (`decisions.md`, Parsing 3).
- [x] Each setup shows these values per answer model (Plans 1 and 3):
  - judge pass rate
  - citation match
  - refusal rate on the far unanswerable questions and on the near-miss ones (a covered topic, but a fact that no page contains)
  - errors
  - cost per question and time per question
- [x] Each RAG setup shows the retrieval scores: Recall@5 and @10, R_cap@5 and @10, hit@5 and @10, MRR and nDCG@10 (Plans 1 and 3).
- [x] A short text explains each metric in simple words (Plan 3). It includes the best possible plain recall. It also says why plain recall cannot reach 1.0 on the 42 questions with more than 5 evidence pages.
- [x] A chart compares the setups (Plan 3).

### Single answers

- [x] The visitor opens a setup, then a question, then each model's answer (Plan 3). The page shows the gold answer, the verdict, the judge's reason, the evidence pages and the pages found.
- [x] Each RAG setup shows citation faithfulness per answer model: the share of answered questions where every factual sentence is supported by the page it cites (Plans 1 and 3).
- [x] In the view of one answer, each sentence is coloured by its label (supported, wrong citation, unsupported, no claim) and shows the quote from the page (Plan 3).

### Judge, guard and parser checks

- [x] The page shows how often the judges agree with the reference labels from Claude Opus 5.5 (Plans 1 and 3):
  - The answer judge's agreement is two numbers with 95% ranges. One is how often the judge agrees when the reference says pass. The other is the same for fail.
  - There are 100 answer labels.
  - The page also shows the faithfulness judge's agreement with ~50 sentence labels, and its planted-error test.
- [x] The page shows the guard's score: its block rate on the injection questions and its false-block rate on the 182 real questions (Plans 2 and 3).
- [x] The page shows the 20-page parser test: checks passed, seconds per page and cost per parser (Plans 2 and 3).

## About page (the visitor)

- [x] It credits the dataset (ViDoRe V3, CC BY 4.0) and the two Springer books by author, title and link (Plan 3).
- [x] It explains how the system works: parse, index, search, answer, guard (Plan 3).
- [x] It says page numbers are PDF pages, not the printed numbers in the books (Plan 3).
- [x] It states the limits (Plan 3):
  - The project is not production experience with real users.
  - Answers are not fully repeatable.
  - Some gold answers are wrong.
  - The judge makes errors.
- [x] It links to the GitHub repo (Plan 3).

## The repo (the reader)

- [x] The README says what the project is, links the live app, and shows the metrics table with how much each change improved the score (Plan 4).
- [x] The README states honestly what the project is and is not, and its limits, as on the About page (Plan 4).
- [x] The README gives the total cost to build it and the cost to run it per day (Plan 4).
- [x] The README tells a reader how to run it: `uv sync`, `.env` from `.env.example`, the app command, and one command per setup (Plan 4).
- [x] These two docs are complete (Plans 1–4):
  - `docs/decisions.md` holds every current choice with its reason.
  - `docs/build-log.md` holds what failed and how it was fixed.
- [x] `results/*.json` holds every eval answer, verdict, page list and score, so a reader can check any number in the table (Plans 1 and 2).
- [x] `evals/hand_labels.csv` and `evals/added_questions.jsonl` are in the repo (Plan 1).
- [x] The tests pass in CI on every push (Plan 1).
- [x] No secret, project ID or client material is anywhere in the history (Plans 1–4).
- [x] The repo is public (Bex decides when).
- [x] The code is under the MIT licence (`LICENSE`). The PDFs and the labels keep their own licences, and the README says which (Plan 1).
- [x] The repo has a `CLAUDE.md` that tells a coding agent how to work in it (Plan 1).

## The eval pipeline (Bex and the reader)

- [x] `uv run python -m evals.run <setup>` runs one setup; `--limit 5` runs the smoke test (Plan 1).
- [x] A stopped run resumes with the same command and runs only unfinished and failed pairs again. If the settings changed, the run refuses to resume (Plan 1).
- [x] Every failed call is recorded as `error`, never as a pass or a fail (Plan 1).
- [x] The parser test, the full parse and the index build each run with one command (Plans 1 and 2).

## Running it (Bex)

- [x] A push to `main` runs the tests, builds the image and deploys to Cloud Run, with no stored key (Plan 1).
- [x] The app's OpenRouter key comes from Secret Manager and has a daily limit of about $2 (Plan 3).
- [x] Cloud Run has these settings (Plan 1):
  - It scales to zero, except on the days when Bex chooses to keep one instance active.
  - It runs at most 2 instances.
  - It has session affinity and a 1-hour timeout.
- [x] The total spend stays under $100, and the build log records it (Plans 1–4).
