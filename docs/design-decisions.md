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
- **Status:** Accepted; revisit if latency is a problem.

## D5: Read-only execution with validation
- **Why:** Protects against destructive SQL and prompt injection. Row limit and timeout bound cost.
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
- **Constraint:** keep all LLM calls in one small module, so the provider or library can be swapped later.
- **Revisit if:** we add semantic search over reviews and want ready-made embedding/vector-store integrations (DuckDB vector search is the first thing to try).
- **Status:** Accepted.

## D8: Structured output via forced tool call
- **Why:** Define each Pydantic model's JSON schema as a tool and force `tool_choice` to it; the SDK returns already-structured input, so no parsing of free text. Validate with Pydantic anyway; one repair retry on validation failure.
- **Alternatives:** Ask for JSON in the prompt and `json.loads` (brittle), Instructor/PydanticAI (extra dependency, less visible).
- **Status:** Accepted.

## D9: sqlglot plus DuckDB lockdown for SQL safety
- **Why:** Regexes on "SELECT-only" are easy to bypass. Parse with sqlglot to enforce a single read statement, and independently open DuckDB `read_only=True` with `enable_external_access=false` so file-reading functions and `COPY` fail regardless. Two independent layers.
- **Alternatives:** Regex/keyword blocklist (weak), DB user permissions (not available in DuckDB).
- **Status:** Accepted.

## D10: Query timeout via thread plus `interrupt()`
- **Why:** DuckDB has no built-in statement timeout.
- **Status:** Accepted; verify with a deliberate cross join in the break log.

## D11: Understand step rewrites to a standalone question
- **Why:** Chat history only reaches step 1. Step 2 then needs no history, stays small and is easier to eval.
- **Alternatives:** Pass full history to every step (more tokens, more confusion).
- **Status:** Accepted.

## D12: Explicit metric definitions and data date range in the schema prompt
- **Why:** Most wrong answers on this dataset come from ambiguous terms (revenue, late, customer, "last month"), not from SQL syntax. Definitions live in `data_notes.md` and the data's min/max dates are injected at prompt build time.
- **Status:** Accepted.

## D13: Eval set is in scope; semantic review search is not (yet)
- **Why:** An eval set measures quality and supports the reflection part of the assessment; it is cheap. Semantic search adds an embedding pipeline and prompt-injection surface; do it only if time remains.
- **Status:** Accepted; revisit after core loop and evals work.

## D14: Documentation and context files as part of the deliverable
- **Why:** The assessment grades process and reflection. `CLAUDE.md` / `AGENTS.md`, `CONTEXT.md`, this log, `process-log.md` and `break-log.md` keep AI sessions consistent and are the evidence for the presentation. Structure inspired by the baseui-monorepo conventions (CLAUDE.md + CONTEXT.md glossary + decision records), scaled down.
- **Alternatives:** Reconstruct the story at the end (loses detail).
- **Status:** Accepted.

## D15: Flat Python package, no `src/` layout
- **Why:** Matches the "no `src/`" convention from baseui-monorepo and keeps imports short. `app.py` stays at the root for `streamlit run app.py`.
- **Status:** Accepted.

## D16: ruff for linting and formatting, PEP 8, DRY
- **Why:** One fast tool replaces flake8, isort and Black, and gives AI-written code an objective style check. DRY is a stated principle; the module boundaries (`llm.py`, `executor.py`, `config.py`, `prompts/`) are the single sources of truth. DRY is applied once a second real use exists, which avoids premature abstraction and keeps KISS.
- **Alternatives:** flake8 + Black + isort (three tools), pylint (slow, noisy). Prettier does not handle Python.
- **Status:** Accepted.

## D17: Four verdicts in the understand step
- **Why:** Questions about the dataset or app ("what tables exist?", "how is *late* defined?") need an answer but no SQL. Without a dedicated verdict they get forced into SQL generation (wasted calls, odd queries) or refused wrongly. Keeping `out_of_scope` separate also lets us refuse data the dataset lacks (customer age) with a helpful message.
- **Alternatives:** Three verdicts (everything non-SQL becomes out of scope: unhelpful); let the SQL step decide (puts routing in the wrong place).
- **Trade-off:** The understand prompt must see the schema prompt and data notes, so it is larger.
- **Status:** Accepted.

## Open questions
- Which extra beyond the eval set (semantic review search, chart)?
- Exact value of `MAX_SQL_RETRIES` (start at 2).
- Interpret "last month" relative to the data's last date, or always clarify? (Try both; record in the break log.)
