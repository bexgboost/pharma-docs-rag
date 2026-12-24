# pharma-docs-rag

A chat that answers questions about 50 FDA presentations and 2 open-access books. Each answer cites the PDF pages it uses, and each citation opens the page.

**[Open the live app](https://pharma-docs-rag-mcsxaanepa-ew.a.run.app)**. It needs no login. If nobody used it recently, the first page can take about 17 seconds to appear.

This is a RAG (retrieval-augmented generation) system: it searches the documents first, then a language model answers only from the pages found.

It is a portfolio project, built and evaluated like a production system. It is not production experience with real users. Do not use the answers for real decisions about medicines.

## Results

The main test uses 182 held-out questions. No choice in this project was tuned on them. The answer model is Claude Haiku 5.5.

| System | Fully correct answers |
| --- | --- |
| Naive RAG, the simple baseline | 35.7% |
| The live chat | 51.1% |

The live chat is better by 15.4 points (95% range 9.3 to 22.0).

A second judge, from the paper that published the dataset, separates the live chat's answers on the same questions into four groups:

- **Correct:** 51.1%
- **Partly correct:** 36.3%
- **Refused, although the documents contain the answer:** 7.7%
- **Incorrect:** 4.9%

So most failures are incomplete answers or refusals, not false statements.

The chat also refused all 20 test questions that the documents do not answer.

### How much each change improves the score

A setup is one version of the system. This table uses 182 other questions, written by people. These questions guided the choices, so their scores are higher than the held-out scores.

Each cell is the pass rate: the share of answers that contain every point of the dataset's correct answer. The last column shows the change for Haiku, in points.

| Setup | GPT-6 Luna | Claude Haiku 5.5 | Qwen 3.8 Flash | Change for Haiku |
| --- | --- | --- | --- | --- |
| Closed-book: no documents | 20.3% | 20.9% | 20.3% | - |
| Web search | 26.9% | 32.4% | 52.2% | +11.5 against closed-book |
| Naive RAG: the 5 best pages as text | 44.0% | 45.6% | 48.4% | +24.7 against closed-book |
| Dataset OCR: other page text | 37.4% | 42.9% | 45.6% | -2.7 against naive RAG |
| Page images: the same 5 pages as images | 45.6% | 51.6% | 53.0% | +6.0 against naive RAG |
| Re-ranked page images: better search | 50.5% | 59.9% | 62.6% | +8.2 against page images |
| **Live chat:** 15 pages, no re-ranker | - | 57.7% | - | +12.1 against naive RAG |
| Correct pages given, no search | 57.1% | 70.3% | 72.0% | +10.4 against re-ranked page images |

- **A dash** means that the model did not run on that setup.
- **Small differences are not proof.** A gain of 1 to 3 points on these questions can be random. Three prompts gained 1.1 to 2.2 points here, then lost points on the held-out questions. The chat does not use them.
- **The last row shows the limit of search.** Even with every correct page, Haiku passes only 70.3% of the questions.
- **The live chat is not the setup with the highest score.** Re-ranked page images score 3.0 points higher over all 364 questions, but this lead is not proven (95% range -0.5 to 6.6). They also cost more and start the answer later.

The [Evaluations page](https://pharma-docs-rag-mcsxaanepa-ew.a.run.app/evaluations) shows all 15 setups, the search scores, the parser test, and each question with its answers.

### Speed

We measured the live app on 23 Dec 2026, with 20 questions in a browser in Tashkent. The server is in Belgium.

| Step | Median | 95% of answers are faster than |
| --- | --- | --- |
| Pages found | 0.64 s | 0.79 s |
| First answer word | 2.08 s | 2.95 s |
| Full answer | 3.23 s | 4.13 s |

The target for the first word is under 2 seconds, so the live app misses it by 0.08 s.

## How it works

1. **Parse.** The text of each PDF page becomes one record, with the document title and the page number.
2. **Index.** An embedding model converts each page into a vector. LanceDB stores the vectors and a keyword index as files.
3. **Check.** A small model reads the question. It blocks off-topic questions and attempts to change the chat's instructions, before any search.
4. **Search.** Vector search and keyword search run together. Their combined ranking gives the 15 best pages.
5. **Answer.** The model receives the 15 pages as text, and the first 5 also as images, so it can read charts.
6. **Cite or refuse.** The answer cites its source pages. When the pages do not contain the answer, the chat says so and lists the closest pages.

In a conversation, the chat first rewrites a follow-up question ("and in 2019?") into a full question.

All model calls go to OpenRouter, except Claude Sonnet 5.6 in two evaluation setups. The code uses plain Python functions and no RAG framework. The app uses Streamlit on Google Cloud Run.

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/), Git, and an [OpenRouter](https://openrouter.ai/) API key with credit. The repo already contains the PDFs, the parsed pages and the search index.

1. Get the code and install the packages. uv also installs Python 3.12 if you do not have it.

   ```bash
   git clone https://github.com/bexgboost/pharma-docs-rag.git
   cd pharma-docs-rag
   uv sync
   ```

2. Create your `.env` file. Then open it and set `OPENROUTER_API_KEY` to your key.

   ```bash
   cp .env.example .env
   ```

3. Copy the PDFs to the folder that the app serves. Without this step, the PDF links do not work.

   ```bash
   mkdir -p static && cp -r data/vidore_pharma/pdfs static/pdfs
   ```

4. Start the app. It opens at <http://localhost:8501>.

   ```bash
   uv run streamlit run app.py
   ```

The tests need no key:

```bash
uv run pytest -q
```

## Run the evaluations

One command runs one setup:

```bash
uv run python -m evals.run naive_rag
```

**The repo contains finished results.** A run continues from `results/<setup>.json` and asks only questions with no valid result. To run a setup from the start, first move its results file to another folder.

- **Check the cost first.** Add `--limit 5` to run only 5 questions. The full web-search setup cost $11.47.
- **Use the held-out questions.** Add `--held-out`. This runs Haiku only.
- **Continue a stopped run.** Use the same command again.

| Setup name | What the model receives |
| --- | --- |
| `closed_book` | The question only |
| `web_search` | Web search results |
| `naive_rag` | 5 pages as text, from vector search |
| `dataset_ocr` | The same, with the dataset's own OCR text |
| `page_images` | The pages of naive RAG as images |
| `reranked_page_images` | 5 pages as images, from vector and keyword search with a re-ranker |
| `reranked_10_page_images` | The same with 10 pages |
| `complete_page_images` | The same with 5 pages, and a prompt that asks for complete answers |
| `small_images_and_text` | The same 5 pages as small images and text |
| `hybrid_15_pages` | The live chat: 15 pages from vector and keyword search, no re-ranker |
| `keyword_15_pages` | 15 pages from keyword search only |
| `hybrid_15_combine` | The live chat with a prompt that lets the model combine sources |
| `hybrid_15_cited` | The live chat with a prompt that asks for a source on every sentence |
| `gold_pages` | Every correct page as text, no search |
| `gold_page_images` | Every correct page as images, no search |

`reranked_page_images` and `gold_page_images` also run Claude Sonnet 5.6. For that model, set `ANTHROPIC_API_KEY` in `.env`.

## Cost

- **To build:** about $57 for the evaluation model calls until 24 Dec 2026. This is $49.39 on OpenRouter and $7.41 on Anthropic. With Google Cloud and the live app's questions, the total is at most $64. Development tools are not included.
- **To run:** each answer in the live chat costs about $0.0012. The daily limit for model calls is about $2.
- **Hosting:** the app stops when nobody uses it. If one instance stays active to avoid the slow first page, it costs about $0.65 per day.

## Limits

- **The judges make errors.** We compared the main judge with labels from a stronger model, Claude Opus 5.5, not from a person. Of 100 labelled answers, 28 are borderline cases.
- **Some of the dataset's correct answers are wrong.** We found four and did not change them, so that our scores stay comparable with the paper.
- **Answers are not fully repeatable.** Two of the three models do not accept a fixed temperature.
- **Not every fact has a citation.** In the live chat, 78% of the factual sentences cite a page, and the page supports 89% of those. Both are true for every sentence in 47% of the answers (148 answers checked).
- **The check before the search is tested on few attacks.** It blocked all 8 prompt-injection questions and none of the 384 normal ones. Other attacks can still pass it.
- **The paper's best system scores 68.1% on these documents.** Our best score with the paper's judge is 62.6%, from Claude Sonnet 5.6. The comparison is not exact, because the paper uses more questions.

## Repo contents

| Path | Contents |
| --- | --- |
| `app.py`, `views/` | The Streamlit app and its four pages |
| `rag/` | Parsing, index, search, answers and the chat logic |
| `evals/` | The setups, the judges and the scores |
| `results/` | Every evaluation answer, verdict and score, as JSON |
| `data/` | The PDFs, questions, parsed pages and search index |
| [`docs/decisions.md`](docs/decisions.md) | Every current choice and its reason |
| [`docs/build-log.md`](docs/build-log.md) | What we tried, what failed and what fixed it |
| [`docs/explorations/`](docs/explorations/) | Ideas from an outside model to improve the chat, and which ones failed |

## Licences and credits

- **Code:** [MIT](LICENSE).
- **Questions, correct answers and page labels:** [ViDoRe V3 Pharmaceuticals](https://huggingface.co/datasets/vidore/vidore_v3_pharmaceuticals), CC BY 4.0. The paper is [arXiv 2601.08620](https://arxiv.org/abs/2601.08620).
- **FDA presentations:** US public domain.
- **Books:** Springer, open access, CC BY 4.0.
  - Euzebiusz Jamrozik and Michael Selgelid (eds.), *Ethics and Drug Resistance: Collective Responsibility for Global Public Health*, 2020. <https://doi.org/10.1007/978-3-030-27874-8>
  - Carlos M. Correa and Reto M. Hilty (eds.), *Access to Medicines and Vaccines: Implementing Flexibilities Under Intellectual Property Law*, 2022. <https://doi.org/10.1007/978-3-030-83114-1>
