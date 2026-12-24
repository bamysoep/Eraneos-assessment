from anthropic import Anthropic

from talk_to_data import config
from talk_to_data.llm.base import LLMClient, T
from talk_to_data.models import Message


class AnthropicClient(LLMClient):
    """LLMClient backed by the Anthropic SDK (D7, D8)."""

    def __init__(
        self, api_key: str = config.ANTHROPIC_API_KEY, model: str = config.LLM_MODEL
    ):
        self._client = Anthropic(api_key=api_key)
        self._model = model

    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T:
        # TODO: forced tool call with schema.model_json_schema(), validate with
        # Pydantic, one repair retry on validation failure (D8). Wrap
        # anthropic.APIError and validation failures in LLMError.
        raise NotImplementedError
