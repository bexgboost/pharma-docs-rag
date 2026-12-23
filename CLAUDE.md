# pharma-docs-rag

A RAG system over 52 FDA presentations and 2 open-access books, built and evaluated like a production system.

- What to build: `docs/specs/2026-10-29-pharma-docs-rag-design.md`
- The reason for each choice: `docs/decisions.md`
- The checks that define "done": `docs/definition-of-done.md`
- The current plan: `docs/plans/`

## Rules

### Work with Bex

- Bex makes every decision. Recommend, then wait for his answer. Claude Code writes all the code.
- Create no cloud resource without asking Bex.
- Check the cost of a 5-question smoke run before a full eval run. Show Bex any run that would cost over $2.

### Code and commands

- Run every command from the repo root with `uv run`. Run `uv run pytest -q` before every commit.
- Every model call goes through `rag/llm.py`. Never send `temperature` or `seed`: luna and haiku reject them.
- Every pypdfium2 call holds `rag.parse.PDFIUM_LOCK`. Parallel calls crash the whole process.
- Local GPU models: run one at a time, with a memory cap and a watchdog. The watchdog stops the run when free memory falls under 25%.

### Data and results

- Page numbers are PDF pages counted from 1. Map dataset pages only through `data/vidore_pharma/corpus_map.csv`.
- A failed call is an `error` in the results, never a pass or a fail.

### Secrets

- Never read `.env`; code loads it with python-dotenv.
- Never commit `.env`, keys, Google Cloud project IDs, or anything from a client engagement.

## Docs

- `docs/decisions.md` describes the present. When a decision changes, edit its entry in place.
- `docs/build-log.md` is history. Add dated entries at the end and never rewrite old ones.
- Write docs in Simplified Technical English: short sentences, one idea each, active voice.
- Never hard-wrap Markdown. Lint every changed `.md` file with `npx markdownlint-cli2`.
- No AI attribution in commit messages.
