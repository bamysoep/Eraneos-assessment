"""ALL prompt text lives here (D19): shared blocks plus one composer per step."""

from talk_to_data import config

ROLE = "You are a careful data analyst for the Olist Brazilian e-commerce dataset."

GROUNDING_RULES = """\
Use only the provided context (schema, data notes, app capabilities, query results).
If the context does not contain the answer, say you don't know
and offer to query the data.
Never state a number, date, count or trend that did not come from a query result.
List where each claim comes from in `grounded_in`."""

APP_CAPABILITIES = (
    "This app answers questions about orders, customers, reviews, items, payments, "
    "products and sellers by writing and running read-only SQL, "
    "and explains the result."
)

OUTPUT_RULES = "Respond only with the requested structured output."


def data_notes() -> str:
    return config.DATA_NOTES_PATH.read_text()


def understand_prompt(schema: str) -> str:
    """Router: four verdicts, rewrite to a standalone question."""
    return "\n\n".join(
        [
            ROLE,
            f"## Schema\n{schema}",
            f"## Data notes\n{data_notes()}",
            f"## App capabilities\n{APP_CAPABILITIES}",
            # TODO: verdict definitions, bias towards SQL for quantities, rankings,
            # trends,
            # standalone-question rewrite, clarification and refusal guidance.
            OUTPUT_RULES,
        ]
    )


def sql_prompt(
    schema: str, previous_sql: str | None = None, error: str | None = None
) -> str:
    parts = [ROLE, f"## Schema\n{schema}", f"## Data notes\n{data_notes()}"]
    # TODO: SQL rules (dialect, single SELECT, no guessing columns).
    if previous_sql and error:
        parts.append(
            f"## Previous attempt failed\nSQL:\n{previous_sql}\nError: {error}"
        )
    parts.append(OUTPUT_RULES)
    return "\n\n".join(parts)


def explain_prompt() -> str:
    return "\n\n".join([ROLE, GROUNDING_RULES, OUTPUT_RULES])  # TODO: answer style


def no_sql_answer_prompt(schema: str) -> str:
    return "\n\n".join(
        [
            ROLE,
            f"## Schema\n{schema}",
            f"## Data notes\n{data_notes()}",
            f"## App capabilities\n{APP_CAPABILITIES}",
            GROUNDING_RULES,
            OUTPUT_RULES,
        ]
    )
