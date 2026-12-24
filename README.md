# Talk with your data: Olist

Ask questions about the Olist Brazilian e-commerce data in plain English. The app decides what kind of question it is, writes SQL, runs it read-only on DuckDB, and explains the result. It shows the result table next to every answer (the SQL is kept in the pipeline result but not shown), asks when a question is ambiguous, and refuses what the data cannot answer.

Built for the Eraneos AI engineering assignment (`docs/assessment.md`).

## Run it

Needs Python 3.11+ (developed on 3.12) and an Anthropic API key.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env                 # then put your key after ANTHROPIC_API_KEY=
python -m scripts.load_data          # downloads the Kaggle CSVs, builds data/olist.duckdb
streamlit run app.py                 # chat UI at http://localhost:8501
```

Instead of a key in `.env` you can sign in with `ant auth login`. With no Anthropic key, the free Z AI provider works too (see the commented example in `.env.example` and D25). The dataset downloads through `kagglehub` and needs no Kaggle login.

Other commands:

```bash
python -m evals.run                  # 10 eval cases against the real model (costs a little)
python -m evals.run --only count-orders follow-up
pytest                               # 111 tests, offline, no key needed
ruff check . && ruff format --check . && pyright
```

## How it works

```
question + chat history
  └─ understand ─► answerable_with_sql ─► generate SQL ─► run (read-only, limits) ─► explain
                 ├ answerable_without_sql ─► answer from schema/notes only
                 ├ needs_clarification ─► ask back
                 └ out_of_scope ─► refuse politely
```

- **Understand** routes the question into one of four verdicts and rewrites follow-ups ("and for 2017?") into standalone questions.
- **SQL** is checked with sqlglot (one `SELECT` only), then run on a read-only DuckDB connection with external file access off, a row limit and a timeout. Errors and timeouts go back to the model for up to two retries.
- **Explain** only sees the real result rows. Every number in an answer must appear in what the model was shown, otherwise it is regenerated once, then replaced by "check the table below". Answers without SQL must cite their source.
- **Design patterns:** the LLM and the database sit behind interfaces (`LLMClient`, `Database`), built by a factory from config, and each verdict has its own strategy class. All prompts live in `talk_to_data/prompts.py`.

## Where to look

| | |
|---|---|
| `docs/design.md` | architecture, data quirks, guardrails |
| `docs/design-decisions.md` | every design decision with alternatives (D1 to D24) |
| `docs/process-log.md` | how it was built with AI, and what went wrong |
| `docs/break-log.md` | attempts to break it and what happened |
| `CLAUDE.md`, `CONTEXT.md` | context files for the AI sessions: conventions and glossary |
| `talk_to_data/` | the pipeline; `app.py` is the UI only |

## Status and limits

- **Built without a live model.** I did not have an API key while building, so all 111 tests use a fake LLM or fake HTTP. The model's real routing, SQL quality and grounding false alarms are not measured yet; the eval set exists to measure them. Treat the break log rows marked TBD as untested.
- The database layer is verified against the real data: read-only, file access blocked, timeout, row limit.
- Semantic search over review text and a prediction model are not built. The vector-store interfaces are designed (D21) but only stubbed.
- The number check is a safety net, not proof: it catches invented figures, not wrong use of real ones (D20 lists what it does not do).
