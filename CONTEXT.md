# Olist Talk-With-Your-Data — Domain Glossary

Shared vocabulary for code, prompts and docs. Use these terms consistently, including in LLM prompts.

## Data terms

Exact definitions, column names and data quirks live in `talk_to_data/data_notes.md`. It is the single source and is also fed to the prompts. This glossary only names the concepts.

- **Order** — one row in `orders`, with a status and several timestamps. The data covers roughly 2016–2018, so "now" is not today.
- **Customer** — ambiguous on purpose: a customer id is per order, a person has a separate unique id.
- **Review** — one row in `order_reviews`, with a 1–5 score and an optional Portuguese comment. An order can have several.
- **Delivered order** — an order whose status is `delivered`. Most metrics filter on this and say so.
- **Late order** — delivered after the estimated delivery date.
- **Revenue** — must be defined explicitly in every answer that uses it.
- **Category** — a product category, stored in Portuguese with an English translation table.

## App terms

- **Question analysis** — output of step 1: verdict (`answerable_with_sql`, `answerable_without_sql`, `needs_clarification`, `out_of_scope`), a standalone rewritten question, and stated assumptions.
- **Standalone question** — the user's question rewritten so it needs no chat history (resolves "and for 2017?").
- **Schema prompt** — table/column/join-key text plus `data_notes.md`, given to the SQL step.
- **Database (interface)** — the only way the pipeline runs SQL; implementations validate, run read-only, enforce row limit and timeout (`DuckDBDatabase`).
- **LLMClient (interface)** — the only way the pipeline calls a model; returns validated Pydantic objects (`AnthropicClient`, `FakeLLMClient`).
- **Grounded answer** — an answer whose claims come from the schema, data notes, app capabilities or query rows, and which says so (`grounded_in`).
- **Factory** — `factory.py`: builds the LLM, database and pipeline from names in config (`LLM_PROVIDER`, `DB_BACKEND`).
- **Answer strategy** — the class that handles one verdict (`SqlStrategy`, `NoSqlStrategy`, `ClarifyStrategy`, `RefuseStrategy`).
- **Embedder / VectorStore (interfaces)** — optional review search; in-memory implementation first.
- **Retry** — re-running the SQL step with the previous error message; bounded by `MAX_SQL_RETRIES`.
- **Eval set** — `evals/questions.yaml`: questions with expected behaviour (answer, clarify or refuse).
- **Break attempt** — a deliberate attempt to make the app fail, recorded in `docs/break-log.md`.
