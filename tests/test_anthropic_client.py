from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from pydantic import BaseModel, ValidationError

from talk_to_data.llm.anthropic_client import AnthropicClient
from talk_to_data.models import LLMError, Message


class Reply(BaseModel):
    text: str


class FakeMessages:
    def __init__(self, response=None, error: Exception | None = None):
        self._response = response
        self._error = error
        self.kwargs: dict = {}

    def parse(self, **kwargs):
        self.kwargs = kwargs
        if self._error:
            raise self._error
        return self._response


def make_client(response=None, error=None):
    messages = FakeMessages(response, error)
    sdk = SimpleNamespace(messages=messages)
    return AnthropicClient(client=sdk, model="test-model"), messages  # type: ignore[arg-type]


OK = Reply(text="hi")


def reply(stop_reason: str = "end_turn", parsed: Reply | None = OK):
    return SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed)


def ask(client):
    return client.complete("sys", [Message(role="user", content="q")], Reply)


def test_returns_parsed_output_and_sends_schema_and_messages():
    client, messages = make_client(reply())
    assert ask(client) == Reply(text="hi")
    assert messages.kwargs["model"] == "test-model"
    assert messages.kwargs["system"] == "sys"
    assert messages.kwargs["output_format"] is Reply
    assert messages.kwargs["messages"] == [{"role": "user", "content": "q"}]


@pytest.mark.parametrize(
    ("response", "fragment"),
    [
        (reply(stop_reason="refusal", parsed=None), "declined"),
        (reply(stop_reason="max_tokens", parsed=None), "cut off"),
        (reply(parsed=None), "no structured output"),
    ],
)
def test_unusable_responses_become_llm_errors(response, fragment):
    client, _ = make_client(response)
    with pytest.raises(LLMError, match=fragment):
        ask(client)


def test_api_errors_become_llm_errors_without_leaking_details():
    request = httpx2.Request("POST", "https://api.example.com")
    error = anthropic.APIConnectionError(request=request)
    client, _ = make_client(error=error)
    with pytest.raises(LLMError, match="APIConnectionError") as info:
        ask(client)
    assert info.value.__cause__ is error


def test_missing_credentials_become_an_llm_error_with_a_hint():
    error = TypeError("Could not resolve authentication method. Expected api_key")
    client, _ = make_client(error=error)
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        ask(client)


def test_other_type_errors_are_not_hidden():
    client, _ = make_client(error=TypeError("unsupported operand"))
    with pytest.raises(TypeError):
        ask(client)


def test_schema_validation_failures_become_llm_errors():
    with pytest.raises(ValidationError) as invalid:
        Reply.model_validate({"text": 1})
    client, _ = make_client(error=invalid.value)
    with pytest.raises(LLMError, match="schema"):
        ask(client)
