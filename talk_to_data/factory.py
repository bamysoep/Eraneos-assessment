"""Composition root: build services from config names (factory pattern).

Each registry maps a name to a builder. Adding a backend means writing one class
and registering one builder; nothing else changes. Builders import lazily so an
unused backend's dependencies are never loaded.
"""

from collections.abc import Callable
from typing import TypeVar

from talk_to_data import config
from talk_to_data.db.base import Database
from talk_to_data.llm.base import LLMClient
from talk_to_data.pipeline import Pipeline


def _anthropic() -> LLMClient:
    from talk_to_data.llm.anthropic_client import AnthropicClient

    return AnthropicClient()


def _zai() -> LLMClient:
    from talk_to_data.llm.zai_client import ZAIClient

    return ZAIClient()


def _duckdb() -> Database:
    from talk_to_data.db.duckdb_db import DuckDBDatabase

    return DuckDBDatabase()


T = TypeVar("T")

LLM_BACKENDS: dict[str, Callable[[], LLMClient]] = {
    "anthropic": _anthropic,
    "zai": _zai,
}
DB_BACKENDS: dict[str, Callable[[], Database]] = {"duckdb": _duckdb}


def _build(registry: dict[str, Callable[[], T]], name: str, kind: str) -> T:
    if name not in registry:
        raise ValueError(f"Unknown {kind} '{name}'. Available: {sorted(registry)}")
    return registry[name]()


def create_llm(name: str = config.LLM_PROVIDER) -> LLMClient:
    return _build(LLM_BACKENDS, name, "LLM provider")


def create_database(name: str = config.DB_BACKEND) -> Database:
    return _build(DB_BACKENDS, name, "database backend")


def create_pipeline(
    llm_name: str = config.LLM_PROVIDER, db_name: str = config.DB_BACKEND
) -> Pipeline:
    return Pipeline(create_llm(llm_name), create_database(db_name))
