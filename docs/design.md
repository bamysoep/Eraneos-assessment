# Design: Talk With Your Data

Natural-language question → SQL → result → natural-language answer, over the Olist Brazilian E-Commerce dataset.

## Goals

- Working NL → answer loop using text-to-SQL.
- Handle ambiguous or broken questions gracefully, and document how we tried to break it (`break-log.md`).
- Small eval set (8–10 questions) that measures the app and drives prompt iteration.
- Lean, runnable repo with a short README.
- Non-goals: deployment, auth, polished UI.

## Story / framing

"Ask the data, but never trust the first answer": the app shows its SQL and assumptions, asks when a question is ambiguous, and refuses what the data can't answer. The interesting part is *how it fails*, not only how it succeeds.

## Technical highlight (candidates)

1. Understand step that routes (answer / clarify / refuse) and rewrites follow-ups into standalone questions, before any SQL exists.
2. Locked-down executor: sqlglot validation + DuckDB with external access disabled + timeout.
3. Eval harness that checks behaviour (answer, clarify, refuse), not just SQL text.

## Stack

| Concern | Choice |
|---|---|
| Storage | DuckDB (single file `data/olist.duckdb`, built from the Kaggle CSVs with explicit column types) |
| Data download | `kagglehub.dataset_download` |
| LLM | Anthropic Claude via the Anthropic SDK directly (D7) |
| LLM I/O contracts | Pydantic models; structured output via forced tool call (D8) |
| SQL validation | sqlglot (D9) |
| Frontend | Streamlit (chat UI + result table) |

New skills claimed: DuckDB, sqlglot, structured output / forced tool use, eval-driven prompt iteration, agentic workflow with context files (CLAUDE.md, CONTEXT.md, decision log).

## Folder structure

See `CLAUDE.md` for the canonical tree. Summary: `app.py` (UI), `talk_to_data/` (pipeline, `llm.py` is the only anthropic import, `executor.py` the only SQL runner, prompts in `prompts/*.md`), `scripts/load_data.py`, `evals/`, `tests/`, `docs/`.

## Data

All nine Olist CSVs are loaded as tables (`orders`, `order_reviews`, `customers`, `order_items`, `order_payments`, `products`, `sellers`, `geolocation`, `product_category_name_translation`). The assignment names the customers table `order_customers`; in the dataset it is `customers`.

Loading uses `read_csv` with explicit types (timestamps as `TIMESTAMP`, scores as integers), not casting strings at query time.

Join keys: `orders.customer_id = customers.customer_id`, `order_reviews.order_id = orders.order_id`, `order_items.order_id = orders.order_id`.

### Data quirks (go into `talk_to_data/data_notes.md`, which feeds the schema prompt)

- `customer_id` is per order; `customer_unique_id` identifies a person.
- Data covers roughly 2016–2018. Include the actual min/max order date in the prompt so "last month / this year" can be handled (clarify, or interpret relative to the data's last date and say so).
- Orders can have several reviews; `review_id` is not unique. Review scores are 1–5; comments are Portuguese and often null.
- `order_status` includes non-delivered values (canceled, unavailable, …); delivery dates are null for undelivered orders.
- Metric definitions are explicit: *revenue* = `SUM(order_items.price)` on delivered orders (freight excluded unless asked; payments table is a different total); *late* = delivered date > estimated date.
- Product category names are Portuguese; join the translation table for English.

## Architecture

Three single-purpose LLM steps, each with a Pydantic request/response model, plus a non-LLM executor:

1. **Understand** (`understand.py`)
   Input: user question + chat history.
   Output: `QuestionAnalysis` — verdict, a **standalone question** (history resolved, so step 2 needs no history), a clarifying question or direct answer when needed, and stated assumptions. Verdicts:
   - `answerable_with_sql` — needs the data; continues to step 2.
   - `answerable_without_sql` — about the dataset or app itself (tables, columns, metric definitions, what the app can do, greetings). Answered directly from the schema prompt and `data_notes.md`; steps 2–3 are skipped.
   - `needs_clarification` — ambiguous; returns a clarifying question.
   - `out_of_scope` — unrelated to the data (weather) or data the dataset doesn't contain (customer age); refuses and, where possible, says what the data does offer.
2. **Generate SQL** (`generate_sql.py`)
   Input: standalone question, schema prompt, optional previous SQL + error.
   Output: `SqlQuery` — SQL and short rationale.
3. **Explain** (`explain.py`)
   Input: standalone question, executed SQL, truncated result rows.
   Output: `Answer` — answer text, assumptions, caveats. Trivial single-value results may use a template instead of an LLM call (optimisation, only if latency hurts).

**Executor** (`executor.py`, no LLM):

- Parse with sqlglot; reject anything that is not a single `SELECT` (or `WITH … SELECT`).
- Open DuckDB `read_only=True` with `enable_external_access=false`, so `read_csv('/etc/passwd')` and `COPY` fail even if validation misses them.
- Use `conn.cursor()` per query (a shared connection is not thread-safe under Streamlit reruns).
- Row limit (wrap or append `LIMIT`) and timeout: DuckDB has no native query timeout, so run in a worker thread and call `conn.interrupt()` from a timer.
- Return rows or a typed error.

On error, step 2 is retried with the error message, up to `MAX_SQL_RETRIES` (default 2).

```bash
question + history ─► understand ─► [direct answer / clarify / refuse → UI]
                          │ standalone question
                          ▼
                     generate_sql ─► executor ─► error? ─► retry generate_sql (bounded)
                                          │
                                          ▼
                                    explain ─► UI (answer + SQL + table + assumptions)
```

## Frontend

- Chat on one side; each answer shows the SQL, the result table and the stated assumptions.
- History in `st.session_state`, passed to the understand step.
- Read-only DuckDB connection created once with `@st.cache_resource`; queries use cursors.
- Pipeline in a plain module with no Streamlit imports.

## Safety and robustness

- Executor protections above; row limit; timeout.
- Clarifying questions for ambiguity; stated assumptions otherwise.
- Bounded retries on SQL errors; a final failure produces an honest "couldn't answer" message, never a made-up number.
- Explain step sees only real result rows. If review text is ever passed to an LLM (semantic search extra), treat it as untrusted (prompt injection).
- Secrets only in `.env`; no keys or full prompts in logs.

## Evaluation

`evals/questions.yaml`, 8–10 questions, each with an expected *behaviour*:

- `answer` (with SQL) with a check (value or SQL property, e.g. "uses `customer_unique_id`", "filters delivered"),
- `answer_no_sql` (schema and definition questions; assert no SQL was run),
- `clarify` (ambiguous or date-relative questions),
- `refuse` (out of scope, destructive).

`python -m evals.run` prints a pass/fail table. Failures found while breaking the app (`break-log.md`) are added as new cases. Use it to compare prompt versions.
