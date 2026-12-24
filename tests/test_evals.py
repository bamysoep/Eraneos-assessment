import pytest

from evals.run import (
    Behaviour,
    EvalCase,
    check_case,
    format_report,
    load_cases,
    run_evals,
)
from talk_to_data.llm.fake import FakeLLMClient
from talk_to_data.models import (
    Answer,
    PipelineResult,
    QueryResult,
    QuestionAnalysis,
    SqlQuery,
    Verdict,
)
from talk_to_data.pipeline import Pipeline
from tests.test_pipeline import StubDatabase


def case(**kwargs) -> EvalCase:
    defaults = {"id": "c", "question": "q", "behaviour": Behaviour.ANSWER}
    return EvalCase(**{**defaults, **kwargs})


def sql_result(sql="SELECT count(*) FROM orders", rows=((99441,),), **kwargs):
    result = QueryResult(columns=["n"], rows=[list(r) for r in rows])
    return PipelineResult(
        Verdict.ANSWERABLE_WITH_SQL, "text", sql=sql, result=result, **kwargs
    )


def test_the_real_eval_file_is_valid_and_within_the_assignment_size():
    cases = load_cases()
    assert 5 <= len(cases) <= 10
    assert len({c.id for c in cases}) == len(cases)


def test_a_typo_in_a_case_field_is_rejected():
    with pytest.raises(ValueError):
        EvalCase.model_validate(
            {"id": "x", "question": "q", "behaviour": "answer", "sql_contain": ["a"]}
        )


def test_a_matching_answer_passes_every_check():
    c = case(
        sql_contains=["COUNT"],
        sql_not_contains=["delete"],
        answer_contains=["TEXT"],
        result_contains=[99441],
    )
    assert check_case(c, sql_result()) == []


@pytest.mark.parametrize(
    ("kwargs", "fragment"),
    [
        ({"sql_contains": ["customer_unique_id"]}, "SQL lacks 'customer_unique_id'"),
        ({"sql_not_contains": ["count"]}, "SQL contains 'count'"),
        ({"answer_contains": ["orders"]}, "reply lacks 'orders'"),
        ({"result_contains": [5]}, "result lacks 5"),
        ({"behaviour": Behaviour.CLARIFY}, "expected needs_clarification"),
        ({"behaviour": Behaviour.ANSWER_NO_SQL}, "ran SQL but should not have"),
    ],
)
def test_each_kind_of_miss_is_reported(kwargs, fragment):
    failures = check_case(case(**kwargs), sql_result())
    assert any(fragment in f for f in failures), failures


def test_values_are_compared_at_the_precision_written():
    c = case(result_contains=[4.09])
    assert check_case(c, sql_result(rows=[[4.08642062404257]])) == []


def test_a_failed_pipeline_result_fails_the_case_with_its_message():
    failed = PipelineResult(Verdict.OUT_OF_SCOPE, "boom", failed=True)
    assert check_case(case(), failed) == ["pipeline failed: boom"]


def test_run_evals_runs_each_case_through_the_pipeline_and_reports():
    llm = FakeLLMClient(
        [
            QuestionAnalysis(
                verdict=Verdict.ANSWERABLE_WITH_SQL, standalone_question="how many"
            ),
            SqlQuery(sql="SELECT count(*) FROM orders", rationale="count"),
            Answer(text="There is 1 order.", grounded_in=["query_result"]),
            QuestionAnalysis(
                verdict=Verdict.OUT_OF_SCOPE,
                standalone_question="weather",
                refusal="no",
            ),
        ]
    )
    cases = [
        case(id="count", sql_contains=["count"], result_contains=[1]),
        case(id="weather", behaviour=Behaviour.CLARIFY, note="a note"),
    ]
    outcomes = run_evals(Pipeline(llm, StubDatabase()), cases)
    assert [o.passed for o in outcomes] == [True, False]
    report = format_report(outcomes)
    assert "PASS count" in report
    assert "FAIL weather" in report
    assert "1/2 passed" in report
    assert report.count("why this case exists: a note") == 1  # failures only
