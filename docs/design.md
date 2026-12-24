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
2. Locked-down SQL execution: sqlglot validation + DuckDB with external access disabled + timeout.
3. Eval harness that checks behaviour (answer, clarify, refuse), not just SQL text.

## Stack

| Concern | Choice |
| --- | --- |
| Storage | DuckDB (single file `data/olist.duckdb`, built from the Kaggle CSVs with explicit column types) |
| Data download | `kagglehub.dataset_download` |
| LLM | Behind an `LLMClient` interface; first implementation: Anthropic SDK directly (D7, D18) |
| LLM I/O contracts | Pydantic models; structured output via `messages.parse` (D8) |
| Database | Behind a `Database` interface; first implementation: DuckDB (D18) |
| SQL validation | sqlglot, dialect taken from the `Database` (D9) |
| Vector search (optional extra) | `Embedder` + `VectorStore` interfaces; in-memory implementation first (D21) |
| Frontend | Streamlit (chat UI + result table) |

New skills claimed: DuckDB, sqlglot, structured outputs (`messages.parse`), eval-driven prompt iteration, agentic workflow with context files (CLAUDE.md, CONTEXT.md, decision log).

## Folder structure

See `CLAUDE.md` for the canonical tree. Summary: `app.py` (UI and wiring), `talk_to_data/` (pipeline steps depend only on interfaces), `talk_to_data/llm/`, `db/` and `vectorstore/` (one interface plus implementations each), `talk_to_data/prompts.py` (every prompt, in one place), `scripts/load_data.py`, `evals/`, `tests/`, `docs/`.

## Interfaces (strategy pattern)

The pipeline never imports `anthropic` or `duckdb`. It receives objects that implement small abstract base classes (`abc.ABC`): an implementation subclasses the interface and Python refuses to instantiate it until every `@abstractmethod` is implemented. They are passed in through the pipeline's constructor (dependency injection) and wired up in one place, the factory (see Composition below).

Each interface carries a class docstring stating why it exists and what contract implementations must honour (rule in `CLAUDE.md`); the sketch below omits them.

```python
class LLMClient(ABC):
    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T: ...

    # returns a validated Pydantic object; how (structured outputs, tool call, JSON mode) is up to the implementation


class Database(ABC):
    dialect: Dialect  # enum, e.g. Dialect.DUCKDB; values are sqlglot dialect names

    def describe_schema(self) -> str: ...  # tables, columns, types, date range
    def run_select(
        self, sql: str, *, row_limit: int, timeout_s: float
    ) -> QueryResult: ...

    # raises QueryError (syntax, timeout, ...) with a message safe to feed back to the LLM


class Embedder(ABC):  # optional extra: semantic review search
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class VectorStore(ABC):  # optional extra
    def add(self, ids: list[str], vectors: list[list[float]]) -> None: ...
    def search(self, vector: list[float], k: int) -> list[Hit]: ...
```

Implementations: `AnthropicClient`, `DuckDBDatabase`, `InMemoryVectorStore` (numpy cosine similarity, index built at startup and cached to disk). Tests and evals use `FakeLLMClient` (canned responses, no network) and a small in-memory DuckDB. Swapping to another LLM, Postgres or Pinecone means adding one class, not touching the pipeline. That is the extensibility story for the presentation.

Semantic search over the (Portuguese) review text is an optional extra: hybrid with SQL, a multilingual embedding model behind `Embedder`, and a new route in the pipeline. Review text reaching the LLM is untrusted input (D21).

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

Three single-purpose LLM steps, each with a Pydantic request/response model, plus non-LLM SQL execution:

1. **Understand** (`understand.py`)
   Input: user question + chat history + schema prompt and data notes (so it can tell schema questions from data questions).
   Output: `QuestionAnalysis` — verdict, a **standalone question** (history resolved, so step 2 needs no history), a clarifying question or direct answer when needed, and stated assumptions. Verdicts:
   - `answerable_with_sql` — needs the data; continues to step 2.
   - `answerable_without_sql` — chit-chat, or a question about the dataset or app itself (tables, columns, metric definitions, what the app can do). Never queries. Answered under the grounding rules below; steps 2–3 are skipped.
   - `needs_clarification` — ambiguous; returns a clarifying question.
   - `out_of_scope` — unrelated to the data (weather) or data the dataset doesn't contain (customer age); refuses and, where possible, says what the data does offer.
2. **Generate SQL** (`generate_sql.py`)
   Input: standalone question, schema prompt, optional previous SQL + error.
   Output: `SqlQuery` — SQL and short rationale.
3. **Explain** (`explain.py`)
   Input: standalone question, executed SQL, truncated result rows.
   Output: `Answer` — answer text, assumptions, caveats. Trivial single-value results may use a template instead of an LLM call (optimisation, only if latency hurts).

**SQL execution** (the `Database` interface, no LLM). Shared code in `db/validate.py`, DuckDB specifics in `db/duckdb_db.py`:

- Parse with sqlglot (using `Database.dialect`); reject anything that is not a single `SELECT` (or `WITH … SELECT`).
- DuckDB: open `read_only=True` with `enable_external_access=false`, so `read_csv('/etc/passwd')` and `COPY` fail even if validation misses them.
- DuckDB: use `conn.cursor()` per query (a shared connection is not thread-safe under Streamlit reruns).
- Row limit: fetch `row_limit + 1` rows, so `QueryResult.truncated` is known without rewriting the SQL.
- **Timeout**: DuckDB has no native query timeout, so a `threading.Timer` calls `cursor.interrupt()` after `timeout_s`; the interrupted query raises `QueryError` with advice on simplifying. The cursor is per query, so the connection stays usable afterwards.
- Settings are locked with `SET lock_configuration = true`, so SQL cannot re-enable external access.
- Failures raise `QueryError` with a clear message (syntax error, unknown column, "query exceeded 10 s").

**Retry loop:** on any `QueryError`, including a timeout, step 2 is called again with the failed SQL and the error text, up to `MAX_SQL_RETRIES` (default 2). A timeout message tells the model to simplify: add filters, avoid cross joins, aggregate earlier.

```bash
question + history ─► understand ─► [direct answer / clarify / refuse → UI]
                          │ standalone question
                          ▼
                     generate_sql ─► Database.run_select ─► error/timeout? ─► retry generate_sql with the error (bounded)
                                          │
                                          ▼
                                    explain ─► UI (answer + SQL + table + assumptions)
```

## Composition: factories and strategies

Two patterns, each used where behaviour varies:

- **Factory (`factory.py`, the composition root).** `create_llm()`, `create_database()` and `create_pipeline()` read `LLM_PROVIDER` and `DB_BACKEND` from config, look the name up in a registry (`LLM_BACKENDS`, `DB_BACKENDS`) and build the implementation. Builders import lazily, so an unused backend's dependencies are never loaded. An unknown name fails fast with the list of available names. `app.py` and the eval runner call `create_pipeline()` and nothing else. Adding Postgres or another model means one new class plus one registry entry.
- **Strategy (`answering.py`).** The four verdicts are four interchangeable `AnswerStrategy` classes: `SqlStrategy` (generate, run with bounded retries, explain), `NoSqlStrategy`, `ClarifyStrategy`, `RefuseStrategy`. The pipeline understands the question, then looks up the strategy for the verdict and calls `handle()`. No `if/elif` chain on verdicts, and a test asserts every verdict has a strategy. The interfaces (`LLMClient`, `Database`, `VectorStore`) are the same pattern one level down: interchangeable backends behind one contract.

```bash
create_pipeline() ──► Pipeline(llm, db, strategies)
                          │ understand(question) ─► verdict
                          └─► strategies[verdict].handle(analysis) ─► PipelineResult
```

## Prompts

All prompt text lives in one module, `talk_to_data/prompts.py`, as shared building blocks plus one composition function per step:

- Blocks: `ROLE`, `APP_CAPABILITIES`, the schema (from `Database.describe_schema()`) and data notes (from `data_notes.md`), `VERDICT_RULES`, `RELATIVE_DATE_POLICY`, `SQL_RULES`, `EXPLAIN_RULES`, `NO_SQL_RULES`, `GROUNDING_RULES`, `UNTRUSTED_INPUT` (the question is data, not instructions) and `OUTPUT_RULES`. The verdict names and the allowed `grounded_in` sources are read from the models, so the prompts cannot drift from the code.
- Composers: `understand_prompt(...)`, `sql_prompt(...)`, `explain_prompt(...)`, `explain_input(...)` (the explain step's user message), `no_sql_answer_prompt(...)`, each assembled from the blocks, so a rule such as the grounding rules is written once (DRY) and changed in one place.
- No prompt strings anywhere else; the step modules only call these functions.

## Hallucination guardrails

The main failure mode is routing to `answerable_without_sql` and then letting the answering code invent something. Defences:

1. **Grounded answers only.** The no-SQL answer is generated from a fixed context (schema, data notes, app capabilities) and the `GROUNDING_RULES`: use only the provided context; if it isn't there, say you don't know and offer to query the data; never state a number, date, count or trend without a query.
2. **Cite the source.** `Answer` has a `grounded_in` field (`schema`, `data_notes`, `app_capabilities`, `query_result`). A no-SQL answer with an empty `grounded_in` is rejected and replaced by a safe fallback.
3. **Bias the router towards SQL.** In the understand prompt: anything asking about quantities, rankings, trends or specific records is `answerable_with_sql`, even if it sounds simple. Chit-chat gets a short reply that makes no claims about the data.
4. **Numbers must come from rows.** After the explain step, a cheap programmatic check extracts numbers from the answer and verifies each appears in the result rows (allowing rounding); otherwise flag the answer or re-run explain once.
5. **Eval cases** for this: "how many orders are there?" must route to SQL; "what's the average review score?" must not be answered from memory; chit-chat must not include data claims; "which column holds customer age?" must say it doesn't exist.

## Frontend

- Chat on one side; each answer shows the result table and the stated assumptions (the SQL is kept in the pipeline result but hidden in the UI).
- History in `st.session_state`, passed to the understand step.
- Read-only DuckDB connection created once with `@st.cache_resource`; queries use cursors.
- Pipeline in a plain module with no Streamlit imports.

## Safety and robustness

- SQL protections above; row limit; timeout with the error fed back into the retry.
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
