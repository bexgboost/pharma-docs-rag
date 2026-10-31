# Definition of done

What the finished project does, as checks a person can verify. The project is done when every box is ticked. Each item names where it is built: Plan 1 (repo, deploy, baseline setups), Plan 2 (parser test, improvement setups, guard), Plan 3 (app pages), Plan 4 (README and fixes). Open questions are listed at the end.

## Who uses it

- **A visitor** (an interviewer, a client) opens the live link, asks questions and looks at the results. No login.
- **A reader** (an engineer, a student) reads the repo to learn how to build and measure RAG, and runs it.
- **Bex** runs the evals, deploys, watches the cost and explains every choice.

## Must-have by 6 Nov

- [ ] The deployed chat answers with citations and page previews (Plans 1 and 3).
- [ ] The metrics table shows at least the closed-book setup and the naive RAG setup (Plan 1).
- [ ] The eval pipeline runs a setup with one command (Plan 1).

Everything else below may land after 6 Nov. The hybrid and re-ranker setups are the first to move if the work falls behind.

## Chat page (the visitor)

- [ ] The link opens the Chat page with no login (Plan 3).
- [ ] The visitor types a question, an instruction or a keyword phrase and gets an answer (Plan 3).
- [ ] Each fact in the answer has a citation. A citation shows the document title and the PDF page (Plan 3).
- [ ] A citation shows an image of the cited page and a link that opens the PDF at that page in a new tab (Plan 3).
- [ ] A follow-up question ("and in 2019?") works, because it is rewritten into a full question before search (Plan 3).
- [ ] "How this answer was made" shows the pages found with their rank and scores, the prompt, the model, the tokens, the cost and the time (Plan 3).
- [ ] A model picker offers the three answer models. The default is the one the evals chose (Plan 3).
- [ ] "New chat" clears the conversation (Plan 3).
- [ ] When the documents do not hold the answer, the chat says so and lists the closest pages. It never answers from the model's own knowledge (Plans 1 and 3).
- [ ] An off-topic question or a prompt-injection attempt gets a polite refusal, and no search runs (Plans 2 and 3).
- [ ] A question over the length cap gets a message, not an error (Plan 3).
- [ ] After 20 questions in one browser session, the chat says the limit is reached (Plan 3).
- [ ] When the day's budget is used up, the chat says "The demo's daily budget is used up. Try again tomorrow, or see the Evaluations page." (Plan 3).
- [ ] A failed model call shows a short message and lets the visitor try again. The page never shows a stack trace (Plan 3).
- [ ] The answer appears word by word as the model writes it (Plans 1 and 3).

## Speed (the visitor)

- [ ] The pages found appear in under 1 second after the visitor presses Enter, and the first answer word in under 2 seconds (median, on the deployed app, with the default model). When a slower setup or model scores best in the evals, the app uses it, and the README reports the times it reaches. How to reach it is open question 1.
- [ ] The chat shows a status line at once, then the pages found, then the answer as it streams (Plan 3).
- [ ] "How this answer was made" shows the time of each step: guard, rewrite, search, first word, full answer (Plan 3).
- [ ] The Evaluations page and the README report the median and the 95th-percentile time to the first word and to the full answer, measured on the deployed app (Plans 3 and 4).
- [ ] Page images and the Documents and Evaluations pages open without a visible wait (Plan 3).
- [ ] The cold start (how long the page takes to open after the app has been idle) is measured and recorded in the build log (Plan 3).

## Documents page (the visitor)

- [ ] It lists the 52 documents with their titles, type (slides or book) and page count (Plan 3).
- [ ] The visitor picks a document and sees its pages as images (Plan 3).
- [ ] Each document has a download link (Plan 3).

## Evaluations page (the visitor and the reader)

- [ ] The metrics table shows one setup per change: closed-book, web search, naive RAG, dataset OCR, the chosen parser, hybrid search, the re-ranker (Plans 1 and 2). Page images come later as one more setup.
- [ ] Each setup shows, per answer model: judge pass rate, citation match, refusal rate on the unanswerable questions, errors, cost per question and time per question (Plans 1 and 3).
- [ ] Each RAG setup shows the retrieval scores: Recall@5 and @10, R_cap@5 and @10, hit@5 and @10, MRR and nDCG@10 (Plans 1 and 3).
- [ ] A short text explains each metric in plain words, including why plain recall cannot reach 1.0 on the 42 questions with more than 5 evidence pages, and the best possible plain recall (Plan 3).
- [ ] A chart compares the setups (Plan 3).
- [ ] The visitor drills down from a setup to a question, then to each model's answer, the gold answer, the verdict, the judge's reason, the evidence pages and the pages found (Plan 3).
- [ ] Each RAG setup shows citation faithfulness per answer model: the share of answered questions where every factual sentence is supported by the page it cites (Plans 1 and 3).
- [ ] In the drill-down, each answer sentence is coloured by its label (supported, wrong citation, unsupported, no claim) and shows the quote from the page (Plan 3).
- [ ] The page shows the judge's agreement with Bex's 30 hand labels, and the faithfulness judge's agreement with his ~50 sentence labels and its planted-error test (Plans 1 and 3).
- [ ] The page shows the guard's score: its block rate on the injection questions and its false-block rate on the 182 real questions (Plans 2 and 3).
- [ ] The page shows the 20-page parser test: checks passed, seconds per page and cost per parser (Plans 2 and 3; where it is shown is not decided yet).

## About page (the visitor)

- [ ] It credits the dataset (ViDoRe V3, CC BY 4.0) and the two Springer books by author, title and link (Plan 3).
- [ ] It explains how the system works: parse, index, search, answer, guard (Plan 3).
- [ ] It says page numbers are PDF pages, not the printed numbers in the books (Plan 3).
- [ ] It states the limits: not production experience with real users; answers are not fully repeatable; some gold answers are wrong; the judge makes errors (Plan 3).
- [ ] It links to the GitHub repo (Plan 3).

## The repo (the reader)

- [ ] The README says what the project is, links the live app, and shows the metrics table with what each change was worth (Plan 4).
- [ ] The README states the honest framing and the limits, as on the About page (Plan 4).
- [ ] The README gives the total cost of building it and the cost of running it per day (Plan 4).
- [ ] The README tells a reader how to run it: `uv sync`, `.env` from `.env.example`, the app command, and one command per setup (Plan 4).
- [ ] `docs/decisions.md` holds every current choice with its reason; `docs/build-log.md` holds what broke and how it was fixed; `docs/explorations/` holds the measured facts behind the spec (Plans 1–4).
- [ ] `results/*.json` holds every eval answer, verdict, page list and score, so a reader can check any number in the table (Plans 1 and 2).
- [ ] `evals/hand_labels.csv` and `evals/added_questions.jsonl` are in the repo (Plan 1).
- [ ] The tests pass in CI on every push (Plan 1).
- [ ] No secret, project ID or client material is anywhere in the history (Plans 1–4).
- [ ] The repo is public (Bex decides when).
- [ ] The code is under the MIT licence (`LICENSE`). The PDFs and the labels keep their own licences, and the README says which (Plan 1).
- [ ] The repo has a `CLAUDE.md` that tells a coding agent how to work in it (Plan 1).

## The eval pipeline (Bex and the reader)

- [ ] `uv run python -m evals.run <setup>` runs one setup; `--limit 5` runs the smoke test (Plan 1).
- [ ] A stopped run resumes with the same command and re-runs only unfinished and failed pairs; changed settings refuse to resume (Plan 1).
- [ ] Every failed call is recorded as `error`, never as a pass or a fail (Plan 1).
- [ ] The parser test, the full parse and the index build each run with one command (Plans 1 and 2).

## Running it (Bex)

- [ ] A push to `main` runs the tests, builds the image and deploys to Cloud Run, with no stored key (Plan 1).
- [ ] The app's OpenRouter key comes from Secret Manager and has a daily cap of about $2 (Plan 3).
- [ ] Cloud Run scales to zero, except on the days Bex picks to keep one instance running, and runs at most 2 instances, with session affinity and a 1-hour timeout (Plan 1).
- [ ] Langfuse shows a trace of every live chat call through OpenRouter Broadcast; the eval key is left out (Plan 3).
- [ ] The total spend stays under $100, and the build log records it (Plans 1–4).

## Open questions

Bex decides each one; the answer moves to `decisions.md` and the plans.

1. **How to reach the speed target.** Which changes get the pages found under 1 second and the first answer word under 2 seconds, and which of them change the eval results.
