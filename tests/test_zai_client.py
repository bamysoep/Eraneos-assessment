import pytest
import requests
from pydantic import BaseModel

from talk_to_data.llm.zai_client import ZAIClient
from talk_to_data.models import LLMError, Message


class Reply(BaseModel):
    text: str


class FakeResponse:
    def __init__(self, body=None, status: int = 200):
        self._body = body
        self._status = status
        self.status_code = status

    def raise_for_status(self):
        if self._status >= 400:
            raise requests.HTTPError(f"{self._status} secret-url")

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


def body(content: str, finish_reason: str = "stop"):
    message = {"content": content}
    return {"choices": [{"message": message, "finish_reason": finish_reason}]}


@pytest.fixture
def sent(monkeypatch):
    """Captures the request; set sent.response to control the reply."""

    class Sent:
        response = FakeResponse(body('{"text": "hi"}'))
        kwargs: dict = {}
        url = ""

    def fake_post(url, **kwargs):
        Sent.url, Sent.kwargs = url, kwargs
        if isinstance(Sent.response, Exception):
            raise Sent.response
        return Sent.response

    monkeypatch.setattr(requests, "post", fake_post)
    return Sent


def make_client(api_key: str = "k"):
    return ZAIClient("https://api.example.com/v1/", api_key, "m")


def ask(client):
    return client.complete("sys", [Message(role="user", content="q")], Reply)


def test_returns_validated_object_and_sends_schema_and_messages(sent):
    assert ask(make_client()) == Reply(text="hi")
    payload = sent.kwargs["json"]
    assert sent.url == "https://api.example.com/v1/chat/completions"
    assert sent.kwargs["headers"] == {"Authorization": "Bearer k"}
    assert payload["model"] == "m"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"][0]["role"] == "system"
    assert "sys" in payload["messages"][0]["content"]
    assert '"text"' in payload["messages"][0]["content"]  # the schema
    assert payload["messages"][1] == {"role": "user", "content": "q"}


def test_missing_key_is_an_llm_error_without_a_request(sent):
    with pytest.raises(LLMError, match="LLM_API_KEY"):
        ask(make_client(api_key=""))
    assert sent.kwargs == {}


@pytest.mark.parametrize(
    ("response", "fragment"),
    [
        (FakeResponse(body('{"text": "hi"', "length")), "cut off"),
        (FakeResponse(body("not json")), "schema"),
        (FakeResponse(body('{"text": 1}')), "schema"),
        (FakeResponse({"choices": []}), "unexpected"),
        (FakeResponse(None), "unexpected"),
    ],
)
def test_unusable_responses_become_llm_errors(sent, response, fragment):
    sent.response = response
    with pytest.raises(LLMError, match=fragment):
        ask(make_client())


def test_http_errors_become_llm_errors_without_leaking_details(sent):
    sent.response = FakeResponse(status=401)
    with pytest.raises(LLMError, match="HTTPError") as info:
        ask(make_client())
    assert "secret-url" not in str(info.value)


def test_network_errors_become_llm_errors(sent):
    sent.response = requests.ConnectionError("boom")
    with pytest.raises(LLMError, match="ConnectionError"):
        ask(make_client())


def test_overload_is_retried_then_succeeds(sent, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    replies = [FakeResponse(status=429), FakeResponse(body('{"text": "hi"}'))]
    sent.response = None
    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        return replies[len(calls) - 1]

    monkeypatch.setattr(requests, "post", fake_post)
    assert ask(make_client()) == Reply(text="hi")
    assert len(calls) == 2


def test_persistent_overload_gives_up_after_the_retries(sent, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    sent.response = FakeResponse(status=429)
    with pytest.raises(LLMError, match="HTTPError"):
        ask(make_client())
