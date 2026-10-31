# pharma-docs-rag

A RAG system over 52 FDA presentations and 2 open-access books, built and evaluated like a production system. What to build: `docs/specs/2026-10-29-pharma-docs-rag-design.md`. Why: `docs/decisions.md`. What done means: `docs/definition-of-done.md`. The current plan: `docs/plans/`.

## Rules

- Bex makes every decision. Recommend, then wait for his answer. Claude Code writes all the code.
- Run every command from the repo root with `uv run`. Run `uv run pytest -q` before every commit.
- Every model call goes through `rag/llm.py`. Never send `temperature` or `seed`: luna and haiku reject them.
- Every pypdfium2 call holds `rag.parse.PDFIUM_LOCK`. Parallel calls crash the whole process.
- Page numbers are PDF pages counted from 1. Map dataset pages only through `data/vidore_pharma/corpus_map.csv`.
- A failed call is an `error` in the results, never a pass or a fail.
- Local GPU models: one at a time, with a memory cap and a watchdog that stops the run when free memory falls under 25%.
- Never read `.env`; code loads it with python-dotenv. Never commit `.env`, keys, Google Cloud project IDs, or anything from a client engagement.
- Create no cloud resource without asking Bex. Check the cost of a 5-question smoke run before a full eval run, and show Bex any run that would cost over $2.

## Docs

- `docs/decisions.md` is the present: when a decision changes, edit its entry in place.
- `docs/build-log.md` is history: add dated entries at the end and never rewrite old ones.
- Write docs in Simplified Technical English: short sentences, one idea each, active voice.
- Never hard-wrap Markdown. Lint every changed `.md` file with `npx markdownlint-cli2`.
- No AI attribution in commit messages.
