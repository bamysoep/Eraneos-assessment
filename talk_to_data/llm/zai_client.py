import json
import time
from typing import Any

import requests

from talk_to_data import config
from talk_to_data.llm.base import LLMClient, T
from talk_to_data.models import LLMError, Message

BASE_URL = "https://api.z.ai/api/paas/v4"
NO_CREDENTIALS = "No Z AI API key found. Set LLM_API_KEY in .env."
TIMEOUT_S = 120
# Free tiers answer 429/5xx when overloaded; waiting a little usually clears it.
RETRY_STATUSES = {429, 500, 502, 503, 504}
RETRY_DELAYS_S = (2, 5, 10)


class ZAIClient(LLMClient):
    """LLMClient for Z AI's chat-completions API, using JSON mode (D25).

    Z AI's free models do not reliably support schema-constrained output, so the
    schema goes into the system prompt and the reply is validated with Pydantic here.
    Every failure is reported as LLMError.
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        api_key: str = config.LLM_API_KEY,
        model: str = config.LLM_MODEL,
    ):
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._model = model

    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T:
        if not self._api_key:
            raise LLMError(NO_CREDENTIALS)
        choice = self._post(self._payload(system, messages, schema))
        if choice.get("finish_reason") == "length":
            raise LLMError("The model's reply was cut off before it finished.")
        try:
            return schema.model_validate_json(choice["message"]["content"])
        except (KeyError, TypeError, ValueError) as e:  # includes ValidationError
            raise LLMError("The model's reply did not match the schema.") from e

    def _payload(
        self, system: str, messages: list[Message], schema: type[T]
    ) -> dict[str, Any]:
        # Small models tend to echo the schema back, so show the expected shape.
        keys = dict.fromkeys(schema.model_json_schema()["properties"], "...")
        instructions = (
            f"{system}\n\nReply with a single JSON object and nothing else. This JSON "
            f"schema describes its fields:\n{json.dumps(schema.model_json_schema())}\n"
            f"Your reply holds the field values themselves, as in {json.dumps(keys)}. "
            "Do not repeat the schema or use keys like properties or required."
        )
        chat = [{"role": "system", "content": instructions}]
        chat += [{"role": m.role, "content": m.content} for m in messages]
        return {
            "model": self._model,
            "messages": chat,
            "max_tokens": config.LLM_MAX_TOKENS,
            "response_format": {"type": "json_object"},
        }

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._send_with_retries(payload)
            response.raise_for_status()
            return response.json()["choices"][0]
        except requests.RequestException as e:
            # Type name only: the message can contain the URL or response body.
            raise LLMError(f"LLM API error: {type(e).__name__}") from e
        except (KeyError, IndexError, ValueError) as e:
            raise LLMError("The model returned an unexpected response.") from e

    def _send_with_retries(self, payload: dict[str, Any]) -> requests.Response:
        for delay in (*RETRY_DELAYS_S, None):
            response = requests.post(
                self._url,
                json=payload,
                headers={"Authorization": f"Bearer {self._api_key}"},
                timeout=TIMEOUT_S,
            )
            if response.status_code not in RETRY_STATUSES or delay is None:
                return response
            time.sleep(delay)
        raise AssertionError("unreachable")  # the loop always returns
