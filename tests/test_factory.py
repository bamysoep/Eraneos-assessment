import pytest

from talk_to_data import factory
from talk_to_data.answering import default_strategies
from talk_to_data.llm.fake import FakeLLMClient
from talk_to_data.models import Verdict
from tests.test_pipeline import StubDatabase


def test_unknown_backend_lists_available_options():
    with pytest.raises(ValueError, match="Available"):
        factory.create_llm("nope")


def test_registered_backend_is_built(monkeypatch):
    monkeypatch.setitem(factory.DB_BACKENDS, "stub", StubDatabase)
    assert isinstance(factory.create_database("stub"), StubDatabase)


def test_every_verdict_has_a_strategy():
    strategies = default_strategies(FakeLLMClient([]), StubDatabase())
    assert set(strategies) == set(Verdict)


def test_zai_provider_is_registered():
    from talk_to_data.llm.zai_client import ZAIClient

    assert isinstance(factory.create_llm("zai"), ZAIClient)
