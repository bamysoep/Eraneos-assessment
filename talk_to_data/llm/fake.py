from collections import deque

from pydantic import BaseModel

from talk_to_data.llm.base import LLMClient, T
from talk_to_data.models import Message


class FakeLLMClient(LLMClient):
    """LLMClient for tests and evals: returns queued responses, records calls."""

    def __init__(self, responses: list[BaseModel]):
        self._responses = deque(responses)
        self.calls: list[tuple[str, list[Message], type[BaseModel]]] = []

    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T:
        self.calls.append((system, messages, schema))
        response = self._responses.popleft()
        assert isinstance(response, schema), f"queued {type(response)}, asked {schema}"
        return response
