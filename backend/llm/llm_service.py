
import os
from math import isfinite
from time import perf_counter
from typing import Any

import requests
from dotenv import load_dotenv

from backend.config import PROJECT_ROOT
from backend.llm.llm_models import LLMResponse, LLMUsage


class LLMServiceError(RuntimeError):
    pass


class LLMService:
    DEFAULT_MODEL = "@cf/openai/gpt-oss-120b"
    DEFAULT_TEMPERATURE = 0.1
    DEFAULT_MAX_TOKENS = 2048
    DEFAULT_TIMEOUT = 120

    def __init__(self, model: str | None = None) -> None:
        load_dotenv(PROJECT_ROOT / ".env")

        account_id = os.getenv(
            "CLOUDFLARE_ACCOUNT_ID", ""
        ).strip()

        api_token = os.getenv(
            "CLOUDFLARE_API_TOKEN", ""
        ).strip()

        if not account_id or not api_token:
            raise LLMServiceError(
                "Missing Cloudflare credentials"
            )

        self.model = (
            model if model is not None
            else os.getenv("LLM_MODEL", self.DEFAULT_MODEL)
        ).strip()

        if not self.model:
            raise ValueError("Model cannot be empty")

        self.url = (
            "https://api.cloudflare.com/client/v4/"
            f"accounts/{account_id}/ai/v1/chat/completions"
        )

        self.headers = {
            "Authorization": f"Bearer {api_token}",
        }

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        response_format: dict[str, Any] | None = None,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> LLMResponse:

        if not system_prompt.strip():
            raise ValueError("System prompt cannot be empty")

        if not user_prompt.strip():
            raise ValueError("User prompt cannot be empty")

        if not 0 <= temperature <= 2:
            raise ValueError("Temperature must be between 0 and 2")

        if type(max_tokens) is not int or max_tokens < 1:
            raise ValueError("max_tokens must be a positive integer")

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        if response_format is not None:
            payload["response_format"] = response_format

        start = perf_counter()

        try:
            response = requests.post(
                self.url,
                headers=self.headers,
                json=payload,
                timeout=self.DEFAULT_TIMEOUT,
            )
        except requests.Timeout:
            raise LLMServiceError(
                "LLM request timed out"
            ) from None
        except requests.RequestException:
            raise LLMServiceError(
                "LLM request failed"
            ) from None

        elapsed = perf_counter() - start

        if not response.ok:
            raise LLMServiceError(
                f"LLM API returned HTTP {response.status_code}"
            )

        try:
            data = response.json()
        except ValueError:
            raise LLMServiceError(
                "LLM API returned invalid JSON"
            ) from None

        return self._parse_response(data, elapsed)

    @staticmethod
    def _parse_response(
        data: dict[str, Any],
        latency_seconds: float,
    ) -> LLMResponse:

        try:
            choice = data["choices"][0]
            message = choice["message"]

            content = message["content"]
            model = data["model"]
            finish_reason = choice["finish_reason"]
            usage = data["usage"]

            prompt_tokens = usage["prompt_tokens"]
            completion_tokens = usage["completion_tokens"]
            total_tokens = usage["total_tokens"]
            neurons = usage.get("neurons")

            refusal = message.get("refusal")

        except (KeyError, IndexError, TypeError, AttributeError):
            raise LLMServiceError(
                "Unexpected LLM API response structure"
            ) from None

        if refusal:
            raise LLMServiceError("Model refused the request")

        if finish_reason != "stop":
            raise LLMServiceError(
                f"Incomplete LLM response: {finish_reason}"
            )

        if not isinstance(content, str) or not content.strip():
            raise LLMServiceError("Empty or invalid LLM content")

        if not isinstance(model, str) or not model.strip():
            raise LLMServiceError("Invalid model identifier")

        token_counts = (
            prompt_tokens,
            completion_tokens,
            total_tokens,
        )

        if any(
            type(value) is not int or value < 0
            for value in token_counts
        ):
            raise LLMServiceError("Invalid token usage")

        if neurons is not None and (
            type(neurons) not in (int, float)
            or not isfinite(neurons)
            or neurons < 0
        ):
            raise LLMServiceError("Invalid neuron usage")

        return LLMResponse(
            content=content,
            model=model,
            finish_reason=finish_reason,
            usage=LLMUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                neurons=neurons,
            ),
            latency_seconds=latency_seconds,
        )
