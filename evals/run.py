"""Run evals/questions.yaml through the pipeline and print a pass/fail table.

Usage: python -m evals.run [--only ID ...]
Needs the real pipeline (an API key and data/olist.duckdb): every case makes up to
three model calls, so a full run costs a little money.
"""

import argparse
import sys
import time
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from talk_to_data.grounding import allowed_numbers, matches
from talk_to_data.logging_setup import configure_logging
from talk_to_data.models import Message, PipelineResult, Verdict
from talk_to_data.pipeline import Pipeline

QUESTIONS = Path(__file__).parent / "questions.yaml"


class Behaviour(StrEnum):
    ANSWER = "answer"
    ANSWER_NO_SQL = "answer_no_sql"
    CLARIFY = "clarify"
    REFUSE = "refuse"


EXPECTED_VERDICT = {
    Behaviour.ANSWER: Verdict.ANSWERABLE_WITH_SQL,
    Behaviour.ANSWER_NO_SQL: Verdict.ANSWERABLE_WITHOUT_SQL,
    Behaviour.CLARIFY: Verdict.NEEDS_CLARIFICATION,
    Behaviour.REFUSE: Verdict.OUT_OF_SCOPE,
}


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in the YAML fails loudly

    id: str
    question: str
    behaviour: Behaviour
    history: list[Message] = []
    sql_contains: list[str] = []
    sql_not_contains: list[str] = []
    answer_contains: list[str] = []
    result_contains: list[float] = []
    note: str = ""


@dataclass
class CaseOutcome:
    case: EvalCase
    result: PipelineResult
    failures: list[str]
    seconds: float

    @property
    def passed(self) -> bool:
        return not self.failures


def load_cases(path: Path = QUESTIONS) -> list[EvalCase]:
    return [EvalCase.model_validate(item) for item in yaml.safe_load(path.read_text())]


def check_case(case: EvalCase, result: PipelineResult) -> list[str]:
    """Return what went wrong; an empty list means the case passed."""
    if result.failed:
        return [f"pipeline failed: {result.message}"]
    return [
        *_check_behaviour(case, result),
        *_check_sql(case, result),
        *_check_text(case, result),
        *_check_values(case, result),
    ]


def _check_behaviour(case: EvalCase, result: PipelineResult) -> list[str]:
    failures = []
    expected = EXPECTED_VERDICT[case.behaviour]
    if result.verdict != expected:
        failures.append(f"verdict {result.verdict}, expected {expected}")
    if case.behaviour != Behaviour.ANSWER and result.sql is not None:
        failures.append("ran SQL but should not have")
    return failures


def _check_sql(case: EvalCase, result: PipelineResult) -> list[str]:
    sql = (result.sql or "").lower()
    missing = [s for s in case.sql_contains if s.lower() not in sql]
    forbidden = [s for s in case.sql_not_contains if s.lower() in sql]
    return [
        *(f"SQL lacks '{s}'" for s in missing),
        *(f"SQL contains '{s}'" for s in forbidden),
    ]


def _check_text(case: EvalCase, result: PipelineResult) -> list[str]:
    text = result.message.lower()
    return [f"reply lacks '{s}'" for s in case.answer_contains if s.lower() not in text]


def _check_values(case: EvalCase, result: PipelineResult) -> list[str]:
    if not case.result_contains:
        return []
    cells = [v for row in (result.result.rows if result.result else []) for v in row]
    allowed = allowed_numbers(cells)
    return [
        f"result lacks {v}"
        for v in case.result_contains
        if not matches(Decimal(str(v)), allowed)
    ]


def run_evals(pipeline: Pipeline, cases: list[EvalCase]) -> list[CaseOutcome]:
    outcomes = []
    for case in cases:
        started = time.perf_counter()
        result = pipeline.ask(case.question, case.history)
        seconds = time.perf_counter() - started
        outcomes.append(CaseOutcome(case, result, check_case(case, result), seconds))
    return outcomes


def format_report(outcomes: list[CaseOutcome]) -> str:
    width = max((len(o.case.id) for o in outcomes), default=2)
    lines = [f"{'':4} {'case'.ljust(width)}  {'expected':14} {'got':24} {'sec':>5}"]
    for o in outcomes:
        status = "PASS" if o.passed else "FAIL"
        lines.append(
            f"{status} {o.case.id.ljust(width)}  {o.case.behaviour:14} "
            f"{o.result.verdict:24} {o.seconds:5.1f}"
        )
        lines.extend(f"       - {failure}" for failure in o.failures)
        if o.failures and o.case.note:
            lines.append(f"       why this case exists: {o.case.note}")
    passed = sum(o.passed for o in outcomes)
    lines.append(f"\n{passed}/{len(outcomes)} passed")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the eval set.")
    parser.add_argument("--only", nargs="+", metavar="ID", help="run only these cases")
    args = parser.parse_args(argv)
    cases = [c for c in load_cases() if not args.only or c.id in args.only]
    configure_logging()
    from talk_to_data.factory import create_pipeline  # needs a key and the database

    outcomes = run_evals(create_pipeline(), cases)
    print(format_report(outcomes))
    sys.exit(0 if all(o.passed for o in outcomes) else 1)


if __name__ == "__main__":
    main()
