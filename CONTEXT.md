# Olist Talk-With-Your-Data — Domain Glossary

Shared vocabulary for code, prompts and docs. Use these terms consistently, including in LLM prompts.

## Data terms

- **Order** — one row in `orders`. Has a status and several timestamps. Dates in the dataset span roughly 2016–2018, so "now" is not today.
- **Customer** — ambiguous on purpose. `customer_id` is generated per order; `customer_unique_id` identifies a real person. "Repeat customer" must use `customer_unique_id`.
- **Review** — one row in `order_reviews`, score 1–5, optional free-text comment (Portuguese). An order can have more than one review.
- **Delivered order** — `order_status = 'delivered'`. Most metrics should filter on this; say so when they do.
- **Late order** — `order_delivered_customer_date > order_estimated_delivery_date`. Null delivery date means not late, just undelivered.
- **Revenue** — must be defined explicitly. Default: `SUM(order_items.price)` on delivered orders (excludes freight). State the definition in every revenue answer.
- **Category** — `product_category_name` is Portuguese; use `product_category_name_translation` for English.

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
