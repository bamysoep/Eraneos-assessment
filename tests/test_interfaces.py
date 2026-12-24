"""Implementations subclass their interface; missing methods fail at instantiation."""

import pytest

from talk_to_data.db.base import Database
from talk_to_data.db.duckdb_db import DuckDBDatabase
from talk_to_data.llm.anthropic_client import AnthropicClient
from talk_to_data.llm.base import LLMClient
from talk_to_data.llm.fake import FakeLLMClient
from talk_to_data.vectorstore.base import VectorStore
from talk_to_data.vectorstore.in_memory import InMemoryVectorStore


@pytest.mark.parametrize(
    ("interface", "impl"),
    [
        (LLMClient, AnthropicClient),
        (LLMClient, FakeLLMClient),
        (Database, DuckDBDatabase),
        (VectorStore, InMemoryVectorStore),
    ],
)
def test_implementation_is_concrete_subclass(interface, impl):
    assert issubclass(impl, interface)
    assert not impl.__abstractmethods__


def test_interface_cannot_be_instantiated():
    def instantiate(class_: type[object]) -> object:
        return class_()

    with pytest.raises(TypeError):
        instantiate(LLMClient)
