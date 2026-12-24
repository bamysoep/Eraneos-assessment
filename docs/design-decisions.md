# Design Decisions Log

Running log of choices, with reasons and alternatives. Add an entry whenever a decision is made or changed.

Format: **Decision** — Why — Alternatives considered — Status.

## D1: DuckDB for storage
- **Why:** No server, single file, reads CSVs directly, fast analytics SQL, easy for reviewers to run. New tool for me (counts toward the "new skill" criterion).
- **Alternatives:** Postgres (familiar, but needs Docker; ORM such as Prisma/SQLAlchemy is not useful when the LLM writes raw SQL), SQLite.
- **Status:** Accepted.

## D2: Text-to-SQL as the core approach
- **Why:** It's the expected baseline in the assignment and fits aggregate questions over relational data.
- **Alternatives:** Pandas-code generation, RAG only (poor for aggregates).
- **Status:** Accepted.

## D3: Pydantic models for all LLM responses
- **Why:** Structured, validated output; failures are caught at the boundary; each step has a clear contract.
- **Alternatives:** Free-text parsing, regex.
- **Status:** Accepted.

## D4: Three separate steps (understand, generate SQL, explain)
- **Why:** Single responsibility, each prompt is small and testable on its own, and clarification/refusal can happen before any SQL is run. The explain step only sees real query results, which limits hallucinated numbers.
- **Alternatives:** One agent with a `run_sql` tool loop (fewer calls, less control), single prompt.
- **Trade-off:** More LLM calls (latency, cost).
- **Note:** A fourth verdict answers without SQL (D17) using its own prompt and no explain step, and each verdict is handled by its own strategy class (D22).
- **Status:** Accepted; revisit if latency is a problem.

## D5: Read-only execution with validation
- **Why:** Protects against destructive SQL and prompt injection. Row limit and timeout bound cost.
- **Values:** `ROW_LIMIT = 1000` rows returned; the explain step sees at most `RESULT_ROWS_FOR_EXPLAIN = 50` (D23).
- **Status:** Accepted.

## D6: Streamlit for the frontend
- **Why:** One Python file and one command (`streamlit run app.py`). Built-in chat, code and dataframe components cover everything we need: chat, generated SQL, result table. UI polish isn't evaluated, so the time saved goes into edge cases and evaluation. Chat history lives in `st.session_state`, so multi-question sessions and follow-ups work.
- **Alternatives:** Gradio (faster for plain chat, less flexible for custom output); FastAPI + React (a frontend I already know, but more setup and code to maintain).
- **Constraint:** keep the pipeline in a plain Python module with no Streamlit imports, so a FastAPI/React layer could be added later.
- **Status:** Accepted.

## D7: Anthropic SDK directly (no LangChain)
- **Why:** The pipeline is three fixed LLM calls with Pydantic outputs, so the plain SDK is enough. Every prompt and the control flow stay visible in our own code, which makes them easy to debug, test and explain. The SDK also handles retries, rate limits and typed responses. Claude Sonnet key is provided by Eraneos.
- **Why not LangChain:**
  - Its value is in provider switching, ready-made RAG parts (loaders, splitters, vector stores) and complex agent graphs (LangGraph); we need none of these.
  - Prebuilt SQL agents hide the prompts and control flow, which works against owning and explaining the code.
  - The API has changed repeatedly, and it adds heavy dependencies for roughly 50 lines of SDK code.
- **Alternatives:** PydanticAI (typed outputs, multi-provider, light; good second choice and a possible new skill), Instructor, LiteLLM, local models via Ollama (free, but weaker at SQL).
- **Constraint:** all LLM calls go through the `LLMClient` interface (D18), so the provider or library can be swapped later.
- **Revisit if:** semantic search over reviews needs ready-made embedding integrations (see D21).
- **Status:** Accepted.

## D8: Structured output via the SDK's `messages.parse` (structured outputs)
- **Why:** Pass the Pydantic model as `output_format`; the API constrains the reply to its JSON schema and the SDK returns a validated instance (`parsed_output`). No parsing of free text. Refusals, truncation (`max_tokens`), API errors and schema failures all become `LLMError`.
- **Changed from the first plan (forced tool call):** forced `tool_choice` (`any`/`tool`) returns a 400 on Claude Sonnet 5.5 and Opus 5.5, our target models. Structured outputs are also the better fit for an answer-shaped result. No repair retry: the schema is enforced by the API, and the SDK already retries transient failures.
- **Trade-offs:** The model's thinking tokens count towards `max_tokens` (set to 16000). Effort is left at the model default; tune it with the eval set.
- **No refusal fallback:** Anthropic offers server-side fallbacks for refusals on these models. We skip them on purpose: a refusal on an e-commerce analytics question is unlikely, and it already becomes an `LLMError` with a friendly message (D24). Add them if the evals show refusals.
- **Alternatives:** Ask for JSON in the prompt and `json.loads` (brittle), Instructor/PydanticAI (extra dependency, less visible).
- **Status:** Accepted.

## D9: sqlglot plus DuckDB lockdown for SQL safety
- **Why:** Regexes on "SELECT-only" are easy to bypass. Parse with sqlglot to enforce a single read statement, and independently open DuckDB `read_only=True` with `enable_external_access=false` so file-reading functions and `COPY` fail regardless. Two independent layers.
- **Alternatives:** Regex/keyword blocklist (weak), DB user permissions (not available in DuckDB).
- **Status:** Accepted.

## D10: Query timeout via timer thread plus `interrupt()`
- **Why:** DuckDB has no built-in statement timeout.
- **Value:** `QUERY_TIMEOUT_S = 10`. A triple cross join of `geolocation` failed after 2 s in a test with a clear message and the database stayed usable (break log row 10; the model's retry behaviour is still untested).
- **Status:** Accepted and verified at the database layer.

## D11: Understand step rewrites to a standalone question
- **Why:** Chat history only reaches step 1. Step 2 then needs no history, stays small and is easier to eval.
- **Alternatives:** Pass full history to every step (more tokens, more confusion).
- **Status:** Accepted.

## D12: Explicit metric definitions and data date range in the schema prompt
- **Why:** Most wrong answers on this dataset come from ambiguous terms (revenue, late, customer, "last month"), not from SQL syntax. Definitions live in `data_notes.md` and the data's min/max dates are injected at prompt build time.
- **Status:** Accepted.

## D13: Eval set is in scope; semantic review search is the next extra
- **Why:** An eval set measures quality and supports the reflection part of the assessment; it is cheap. Semantic search adds an embedding pipeline and prompt-injection surface (see D21); do it after the core loop and evals work, and only if time remains.
- **Status:** Accepted.

## D14: Documentation and context files as part of the deliverable
- **Why:** The assessment grades process and reflection. `CLAUDE.md` / `AGENTS.md`, `CONTEXT.md`, this log, `process-log.md` and `break-log.md` keep AI sessions consistent and are the evidence for the presentation. Structure inspired by the baseui-monorepo conventions (CLAUDE.md + CONTEXT.md glossary + decision records), scaled down.
- **Alternatives:** Reconstruct the story at the end (loses detail).
- **Status:** Accepted.

## D15: Flat Python package, no `src/` layout
- **Why:** Matches the "no `src/`" convention from baseui-monorepo and keeps imports short. `app.py` stays at the root for `streamlit run app.py`.
- **Status:** Accepted.

## D16: ruff for linting and formatting, pyright for types, PEP 8, DRY
- **Why:** One fast tool replaces flake8, isort and Black, and gives AI-written code an objective style check. `pyright` (the engine behind Pylance) runs the editor's type checks from the command line; it caught real bugs (an unchecked `None`, a wrong `dialect` type) that ruff and the tests missed. DRY is a stated principle; the module boundaries (`LLMClient`, `Database`, `config.py`, `prompts.py`) are the single sources of truth. DRY is applied once a second real use exists, which avoids premature abstraction and keeps KISS.
- **Alternatives:** flake8 + Black + isort (three tools), pylint (slow, noisy), mypy (pyright matches what the editor shows). Prettier does not handle Python.
- **Status:** Accepted.

## D17: Four verdicts in the understand step
- **Why:** Questions about the dataset or app ("what tables exist?", "how is *late* defined?") need an answer but no SQL. Without a dedicated verdict they get forced into SQL generation (wasted calls, odd queries) or refused wrongly. Keeping `out_of_scope` separate also lets us refuse data the dataset lacks (customer age) with a helpful message.
- **Alternatives:** Three verdicts (everything non-SQL becomes out of scope: unhelpful); let the SQL step decide (puts routing in the wrong place).
- **Trade-off:** The understand prompt must see the schema prompt and data notes, so it is larger.
- **Status:** Accepted.

## D18: Interfaces for the LLM and the database (strategy pattern)

- **Why:** The pipeline depends on small abstract base classes (`abc.ABC`: `LLMClient`, `Database`), not on `anthropic` or `duckdb`. Shows extensibility (swap Claude for another model, DuckDB for Postgres by adding one class), and enables tests and evals with a fake LLM and no network. Builds on the "keep LLM calls in one module" constraint of D7.
- **Why ABC, not Protocol:** the contract is explicit and enforced at runtime. A class that forgets an abstract method cannot be instantiated, and `isinstance` works. The cost is inheritance, which is acceptable for a handful of small interfaces. Protocol (structural typing) would also work and needs no inheritance.
- **Details:** `Database` exposes `dialect` (a `Dialect` enum whose values are sqlglot dialect names, so a typo fails a test, not the first query), so sqlglot validation is not hard-wired to DuckDB; DuckDB-specific hardening (D9, D10) lives in its implementation. Dependencies are injected via the pipeline constructor and wired in one place.
- **Alternatives:** Concrete classes only (simpler, but harder to test and swap); `typing.Protocol` (no inheritance, but conformance is only checked by a type checker).
- **Risk:** Over-engineering. Mitigation: one interface per external dependency, each with 1–3 methods.
- **Status:** Accepted.

## D19: All prompts in one module, composed from shared blocks

- **Why:** Scattered prompt files make it hard to see what the model is told and let rules drift (the same grounding rule copied three times). One `prompts.py` with reusable blocks and one composer per step keeps a single source of truth (DRY) and makes prompt review and eval-driven iteration easier.
- **Note:** `data_notes.md` stays as data knowledge that `prompts.py` embeds, and is the single source for metric definitions (the glossary only points to it). Verdict names and the allowed `grounded_in` sources are read from the models, so prompts cannot drift from the code.
- **Alternatives:** Markdown prompt files (nicer to edit long text, but scattered); a prompt template library (extra dependency).
- **Status:** Accepted.

## D20: Grounding rules and checks against hallucination

- **Why:** The typical failure is routing to "answer without a query" and then letting the answering step make something up. Defences: grounded context only, a mandatory `grounded_in` citation field, router bias towards SQL, a programmatic check that numbers in an answer appear in the result rows, and dedicated eval cases. Full list in `design.md`.
- **Alternatives:** Trust the prompt alone (not enough); a second LLM as verifier (more cost and latency; fallback if the programmatic check proves too weak).
- **Trade-off:** Some valid no-SQL answers will be rejected in favour of a safe fallback. Accepted: a refusal is cheaper than a wrong claim.
- **How the number check works (`grounding.py`):** a number in an answer is allowed only if it appears in something we gave the model: result rows as the model saw them, the question, the SQL and the row count (answers with data), or schema, data notes, app capabilities and question (answers without SQL). Rounded forms are accepted at the written precision (4.0864 allows 4.09, 4.1 and 4, not 4.5 or 97 for 96.478). Digits inside strings count too (dates, ids).
- **When the check fails:** with data, the answer is regenerated once with the bad numbers named, then replaced by "please check the table below" (the UI still shows the rows). Without SQL there is no retry: an answer with no source, a claimed `query_result` or an invented number becomes a fixed fallback message.
- **What it does not do:**
  - It checks that a number exists somewhere in the data, not that it is used correctly: two real numbers swapped in a sentence both pass.
  - A figure the model derives itself (a percentage, a sum) is flagged even when correct; the prompt tells it to use only numbers from the rows.
  - It reads digits only: "three", "half" or "a dozen" slip through.
  - It is permissive on purpose: digits inside dates, ids and the SQL are allowed, so a coincidence can pass (an answer saying "10 orders" because a date contains 10).
  - It says nothing about claims without numbers (causes, trends in words). The prompt forbids them and the evals check for them.
- **Revisit if:** the evals show many false alarms (allow derived numbers, e.g. percentages from two rows) or missed errors (allow only numeric cells, or add an LLM verifier).
- **Status:** Accepted.

## D21: Semantic review search, if built, uses an in-memory vector store behind interfaces

- **Why:** Embedding the reviews at startup and searching with numpy cosine similarity needs no extra service, which is the simplest thing that works for a prototype; `Embedder` and `VectorStore` interfaces make swapping in a hosted store a one-class change. Cache embeddings to disk to limit the startup cost.
- **Open detail:** embedding model. Anthropic has no embeddings API, and reviews are Portuguese, so a local multilingual model (e.g. via sentence-transformers) is the likely choice; it adds a heavy dependency and is a new skill.
- **Status:** Accepted as a design; implementation optional.

## D22: Factories compose the services; strategies handle the verdicts

- **Why:** Extensibility needs more than interfaces: they still leave "who builds what" scattered. A factory module is the single composition root: backends are chosen by name from config, so swapping needs no code change in the app. Verdict handling as strategies replaces a `match` in the pipeline, keeps each behaviour small and separately testable, and a new behaviour is a new class.
- **Alternatives:** Build objects directly in `app.py` (simpler, but every entry point repeats the wiring); a dependency-injection framework (overkill); keep the `match` on verdict (fine for four cases, but it grows).
- **Risk:** Over-engineering for a prototype. Mitigation: registries are plain dicts, strategies are tiny classes, no framework.
- **Status:** Accepted.

## D23: Result values are converted once, in the explain layer

- **Why:** `QueryResult.rows` holds raw DuckDB values (`Decimal`, `datetime`, `None`). The explain prompt and the number-grounding check (D20) both read these rows. If each formats values on its own, a correct answer can fail the check ("58.90" in the rows, "58.9" in the answer).
- **Decision:** One function in `explain.py` turns rows into plain JSON-safe values and is the only place rows are formatted for an LLM or for the check: `Decimal` and `float` become numbers rounded to 2 decimals, `datetime`/`date` become ISO strings, `None` stays null. The grounding check compares numbers after the same rounding, so it tolerates the model rounding further (e.g. 58.9 vs 58.90, 4.09 vs 4.1).
- **Not in the database layer:** `Database` keeps returning real types. The UI table displays them as they are, and another backend may return different types.
- **Alternatives:** Convert inside `run_select` (loses type information for the UI and hides the rule in the database); let the model format values (error-prone, hard to check).
- **Status:** Accepted; implemented together with `explain.py`.

## D24: The pipeline never raises; failures become results

- **Why:** The UI should always show something sensible, and a stack trace or an API error message must never reach the user. `Pipeline.ask` catches everything and returns a `PipelineResult` with `failed=True`.
- **Details:**
  - `LLMClient` implementations wrap SDK errors, refusals, truncation and schema failures in `LLMError`, so the pipeline never sees SDK exception types.
  - `LLMError` and any other exception are logged with the traceback and shown as a short generic message ("language model unavailable", "something went wrong"). No details leak to the user.
  - SQL failures are not exceptions at this level: `SqlStrategy` retries up to `MAX_SQL_RETRIES = 2`, feeding the failed SQL and the error (timeouts included) back to the SQL step, then returns "couldn't get a working query" with the last SQL.
- **Alternatives:** Let exceptions reach the UI (simple, but leaks internals and crashes the chat); catch only known errors (misses surprises, so a bug becomes a crash).
- **Trade-off:** A broad `except Exception` at one boundary can hide bugs. Mitigation: it logs the full traceback, and a test checks that secrets in the exception do not reach the message.
- **Status:** Accepted.

## D25: Z AI as the free provider, behind `LLMClient`, in JSON mode

- **Why:** The Anthropic key from Eraneos had not arrived, so nothing had run against a real model. Z AI offers free models without a credit card and has no stated daily cap.
- **Details:**
  - `ZAIClient` posts to Z AI's chat-completions endpoint (`BASE_URL` in the client) with `requests` (already a dependency; no new SDK) and `response_format: json_object`.
  - Z AI's free models do not reliably support schema-constrained output, so the JSON schema goes into the system prompt and the reply is validated with Pydantic. A bad reply becomes `LLMError`, like every other failure (D24).
  - Selected with `LLM_PROVIDER=zai` and `LLM_API_KEY`. The model is whatever `LLM_MODEL` says, default `glm-4.7-flash` (`config.DEFAULT_MODELS`).
  - The client retries 429/5xx with backoff, because the free tier answers "temporarily overloaded" under load.
- **Alternatives:** One generic OpenAI-compatible client so Groq or Gemini could be swapped in by config (more flexible, but we only want Z AI for now; can be generalised later by making the base URL a setting); the `openai` SDK (extra dependency for one POST).
- **Trade-off:** Small free models route and write SQL worse than Sonnet, and JSON mode only guarantees valid JSON, not the right shape. Goal for now is that the whole pipeline runs end to end, not answer quality.
- **Status:** Accepted. Verified by a real run: 5 of 10 evals passed, the rest hit provider overload.

## Open questions

- Which extra beyond the eval set (semantic review search, chart)?
- Embedding model for the optional review search.
- "Last month": the prompts currently ask the user which period they mean (`RELATIVE_DATE_POLICY`). Try interpreting it relative to the data's last date and let the evals and break log row 1 decide.
- Effort level for the model calls (left at the default, `high` on Sonnet 5.5). Tune with the evals for cost and latency.
- Retry and timeout values (2 and 10 s) are starting points; revisit once real runs show how often retries help.
- Whether the number-grounding check (D20) is too strict or too loose; see its "Revisit if".
