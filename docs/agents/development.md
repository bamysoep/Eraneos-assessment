# Development & working with the AI

## Setup
1. `python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
2. Copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`.
3. `python scripts/load_data.py` (needs Kaggle access via `kagglehub`).
4. `streamlit run app.py`

## Code quality
- Lint and format with **ruff** (`pip install -r requirements-dev.txt`): `ruff check . --fix` and `ruff format .`. Config in `pyproject.toml` (PEP 8 via `E`/`W`, plus `F`, `I`, `B`, `UP`, `SIM`, `N`, `C90`).
- Prettier is a JS/TS tool and this repo has no JS; `ruff format` fills that role. Prettier could format the markdown docs, but is optional.
- Optional: a pre-commit hook running `ruff check`, `ruff format --check` and `pytest`, so AI-written code can't be committed unformatted.
- DRY and KISS are review criteria: when reviewing an AI diff, look for duplicated prompts, SQL snippets or config values.

## Context management for AI sessions
Goal: every session starts with the right context and nothing more.

| File | Purpose | Loaded |
|---|---|---|
| `CLAUDE.md` (`AGENTS.md` symlinks to it) | Commands, structure, conventions. Kept short. | Always |
| `CONTEXT.md` | Glossary, so prompts and code use the same words | On demand |
| `docs/design.md` | Architecture | Before any implementation |
| `docs/design-decisions.md` | Why choices were made; stops the AI re-litigating them | Before changing a decision |
| `talk_to_data/data_notes.md` | Data quirks and metric definitions (also fed to the SQL prompt) | Edit when the data surprises us |
| `docs/process-log.md` | What worked / failed with the AI | Append as we go |

Working rules:
- **Plan first, then implement.** Use plan mode for each module; I review the plan, then the diff.
- **One module per session/task**, then commit. Use `/clear` between unrelated tasks.
- **Subagents** for read-heavy or independent work (e.g. reviewing a module, exploring Kaggle schema) so the main context stays clean.
- **Tests and the eval set are the feedback loop**, so the AI can check its own work instead of me eyeballing it.
- **Review every diff** and be able to explain it; note anything I didn't understand in the process log.
- Update docs in the same change as the code they describe.
