from typing import cast

import anthropic
from anthropic.types import MessageParam, ParsedMessage

from talk_to_data import config
from talk_to_data.llm.base import LLMClient, T
from talk_to_data.models import LLMError, Message

NO_CREDENTIALS = (
    "No Anthropic credentials found. Set ANTHROPIC_API_KEY in .env or run "
    "`ant auth login`."
)


class AnthropicClient(LLMClient):
    """LLMClient backed by the Anthropic SDK, using structured outputs (D7, D8).

    The SDK validates the reply against the Pydantic schema, so a step never sees
    free text. Every failure is reported as LLMError.
    """

    def __init__(
        self,
        client: anthropic.Anthropic | None = None,
        model: str = config.LLM_MODEL,
    ):
        # Zero-arg client reads ANTHROPIC_API_KEY (or an `ant auth login` profile).
        self._client = client or anthropic.Anthropic()
        self._model = model

    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T:
        response = self._parse(system, messages, schema)
        if response.stop_reason == "refusal":
            raise LLMError("The model declined this request.")
        if response.stop_reason == "max_tokens":
            raise LLMError("The model's reply was cut off before it finished.")
        if response.parsed_output is None:
            raise LLMError("The model returned no structured output.")
        return response.parsed_output

    def _parse(
        self, system: str, messages: list[Message], schema: type[T]
    ) -> ParsedMessage[T]:
        # Message.role is already limited to user/assistant, so the cast is safe.
        params = cast(
            list[MessageParam],
            [{"role": m.role, "content": m.content} for m in messages],
        )
        try:
            return self._client.messages.parse(
                model=self._model,
                max_tokens=config.LLM_MAX_TOKENS,
                system=system,
                messages=params,
                output_format=schema,
            )
        except TypeError as e:
            # The SDK raises a bare TypeError when no credential can be found.
            if "authentication" not in str(e):
                raise
            raise LLMError(NO_CREDENTIALS) from e
        except anthropic.APIError as e:
            raise LLMError(f"Anthropic API error: {type(e).__name__}") from e
        except ValueError as e:  # includes pydantic.ValidationError
            raise LLMError("The model's reply did not match the schema.") from e
