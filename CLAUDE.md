# Talk With Your Data

Natural-language question → SQL → result → explanation, over the Olist Brazilian E-Commerce dataset (DuckDB + Claude + Streamlit). Built for the Eraneos AI Engineering assessment (`docs/assessment.md`). See `CONTEXT.md` for domain terms.

## Key commands

```bash
pip install -r requirements-dev.txt
python -m scripts.load_data         # download Kaggle CSVs, build data/olist.duckdb
streamlit run app.py                # chat UI
python -m evals.run                 # run the eval set against the pipeline
pytest                              # unit tests (no LLM calls)
ruff check . --fix                  # lint (PEP 8, imports, bugbear, ...)
ruff format .                       # format (Black-compatible; the Python "Prettier")
```

Run `ruff check .`, `ruff format --check .` and `pytest` before every commit.

Needs `ANTHROPIC_API_KEY` in `.env` (see `.env.example`).

## Repo structure

```
app.py                  # Streamlit UI only; no business logic
talk_to_data/           # the pipeline; plain Python, no Streamlit imports
  config.py             # env vars, paths, limits (row limit, timeout, max retries)
  models.py             # Pydantic contracts: QuestionAnalysis, SqlQuery, Answer
  prompts.py            # ALL prompt text: shared blocks + one composer per step
  data_notes.md         # hand-written data quirks and metric definitions
  llm/                  # LLMClient interface (base.py), anthropic_client.py, fake.py
  db/                   # Database interface (base.py), validate.py (sqlglot), duckdb_db.py
  vectorstore/          # optional extra: Embedder + VectorStore interfaces, in_memory.py
  understand.py         # step 1: route (4 verdicts) + rewrite to standalone question
  generate_sql.py       # step 2
  explain.py            # step 3 + number-grounding check
  pipeline.py           # orchestrates the steps and retry loop; takes llm + db as arguments
scripts/load_data.py    # CSVs → typed DuckDB tables
evals/                  # questions.yaml + run.py (expected behaviour per question)
tests/                  # mirrors talk_to_data/ paths
data/                   # gitignored: raw CSVs and olist.duckdb
docs/                   # design, decisions, process log, break log (see below)
```

## Engineering principles

- **KISS** — three fixed LLM steps, no frameworks.
- **DRY** — one source of truth for every fact: schema text comes from `Database.describe_schema()`, config lives in `config.py`, prompts in `prompts.py`, LLM calls behind `LLMClient`, SQL execution behind `Database`. Extract a shared helper once a second real use exists, not before.
- **Analyse before implementing** — read `docs/design.md` and `docs/design-decisions.md` first.
- **I must be able to explain every line** — prefer small, obvious code over clever code. Stay in scope; mention unrelated issues instead of fixing them.
- **Comments explain why, not what.**

## Conventions

- **PEP 8** enforced by ruff (config in `pyproject.toml`); formatting is whatever `ruff format` outputs, so never hand-format or argue about style. No lint suppressions without a one-line reason.
- Functions ≤ 20 lines, nesting ≤ 2 levels. Type hints everywhere; Pydantic at every LLM boundary.
- **Depend on interfaces.** Pipeline code uses `LLMClient` and `Database` (`typing.Protocol`), never `anthropic` or `duckdb` directly. Implementations are injected in `app.py` and the eval runner. Add an interface only for an external dependency.
- **All prompt text lives in `talk_to_data/prompts.py`**, composed from shared blocks. No prompt strings anywhere else.
- **Never answer from memory.** Answers without SQL must be grounded in schema, data notes or app capabilities (see "Hallucination guardrails" in `docs/design.md`).
- Treat LLM output and review text as untrusted: validate SQL, never execute anything else, never put secrets in prompts or logs.
- Tests mirror source paths and must run without network access (use `FakeLLMClient`).

## Documentation workflow (part of the assessment)

- **New design decision or change** → add or update an entry in `docs/design-decisions.md` (while we are still designing, edit entries in place rather than adding superseding ones).
- **Anything that went wrong or surprised us with the AI or the app** → one line in `docs/process-log.md`.
- **Every attempt to break the app** → a row in `docs/break-log.md` (input, what happened, why).

## Further reading

- `docs/design.md` — architecture and data model
- `docs/design-decisions.md` — decision log (D1…)
- `docs/agents/development.md` — local setup, working with the AI, context hygiene
- `docs/process-log.md`, `docs/break-log.md` — evidence for the presentation
