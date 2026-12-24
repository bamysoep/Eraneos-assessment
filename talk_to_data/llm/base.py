from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

from talk_to_data.models import Message

T = TypeVar("T", bound=BaseModel)


class LLMClient(ABC):
    """Model providers differ in how they return structured output (schema-constrained
    replies, tool calls). This interface lets the pipeline swap providers through
    config without touching any step. Implementations must return a validated instance
    of the requested schema or raise LLMError, never raw SDK exceptions or text."""

    @abstractmethod
    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T:
        """Return a validated `schema` object. How is up to the implementation."""
