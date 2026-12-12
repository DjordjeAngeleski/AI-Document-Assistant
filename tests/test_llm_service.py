
from unittest.mock import Mock

import pytest
import requests

from backend.llm import llm_service
from backend.llm.llm_service import LLMService, LLMServiceError
from backend.llm.llm_models import LLMResponse, LLMUsage


@pytest.fixture(autouse=True)
def configure_environment(monkeypatch):
    monkeypatch.setattr(
        llm_service, "load_dotenv", lambda *args, **kwargs: None
    )

    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test-account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test-token")
    monkeypatch.setenv(
        "LLM_MODEL", "@cf/openai/gpt-oss-120b"
    )


@pytest.fixture
def api_data():
    return {
        "model": "@cf/openai/gpt-oss-120b",
        "choices": [
            {
                "message": {
                    "content": '{"status":"answered","claims":[]}',
                    "refusal": None,
                    "reasoning": "Example reasoning",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 343,
            "completion_tokens": 248,
            "total_tokens": 591,
            "neurons": 27.82,
        },
    }


@pytest.fixture(autouse=True)
def mock_post(monkeypatch, api_data):
    response = Mock(spec=requests.Response)
    response.ok = True
    response.status_code = 200
    response.json.return_value = api_data

    post = Mock(return_value=response)

    monkeypatch.setattr(llm_service.requests, "post", post)

    return post


@pytest.fixture
def service():
    return LLMService()


# Configuration


@pytest.mark.parametrize(
    "variable",
    ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"],
)
def test_missing_credentials(monkeypatch, variable):
    monkeypatch.delenv(variable)

    with pytest.raises(LLMServiceError, match="credentials"):
        LLMService()


def test_model_from_environment(monkeypatch):
    monkeypatch.setenv(
        "LLM_MODEL", "@cf/openai/gpt-oss-20b"
    )

    assert LLMService().model == "@cf/openai/gpt-oss-20b"


def test_default_model(monkeypatch):
    monkeypatch.delenv("LLM_MODEL")

    assert LLMService().model == LLMService.DEFAULT_MODEL


def test_model_override():
    service = LLMService(model="@cf/openai/gpt-oss-20b")

    assert service.model == "@cf/openai/gpt-oss-20b"


def test_empty_model():
    with pytest.raises(ValueError, match="Model"):
        LLMService(model="  ")


# Request construction


def test_request_payload(service, mock_post):
    service.generate(
        system_prompt="System instructions",
        user_prompt="User question",
    )

    mock_post.assert_called_once_with(
        "https://api.cloudflare.com/client/v4/"
        "accounts/test-account/ai/v1/chat/completions",
        headers={
            "Authorization": "Bearer test-token",
        },
        json={
            "model": "@cf/openai/gpt-oss-120b",
            "messages": [
                {
                    "role": "system",
                    "content": "System instructions",
                },
                {
                    "role": "user",
                    "content": "User question",
                },
            ],
            "temperature": 0.1,
            "max_tokens": 2048,
            "stream": False,
        },
        timeout=120,
    )


def test_custom_generation_parameters(service, mock_post):
    response_format = {
        "type": "json_schema",
        "json_schema": {
            "name": "test_response",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    }

    service.generate(
        "System",
        "Question",
        response_format=response_format,
        temperature=0.5,
        max_tokens=512,
    )

    payload = mock_post.call_args.kwargs["json"]

    assert payload["response_format"] == response_format
    assert payload["temperature"] == 0.5
    assert payload["max_tokens"] == 512


# Input validation


@pytest.mark.parametrize(
    "system_prompt,user_prompt",
    [
        ("", "Question"),
        ("   ", "Question"),
        ("System", ""),
        ("System", "   "),
    ],
)
def test_empty_prompts(
    service, mock_post, system_prompt, user_prompt
):
    with pytest.raises(ValueError):
        service.generate(system_prompt, user_prompt)

    mock_post.assert_not_called()


@pytest.mark.parametrize(
    "temperature", [-0.1, 2.1, float("nan")]
)
def test_invalid_temperature(service, mock_post, temperature):
    with pytest.raises(ValueError):
        service.generate(
            "System", "Question", temperature=temperature
        )

    mock_post.assert_not_called()


@pytest.mark.parametrize("max_tokens", [0, -1, 1.5, True])
def test_invalid_max_tokens(service, mock_post, max_tokens):
    with pytest.raises(ValueError):
        service.generate(
            "System", "Question", max_tokens=max_tokens
        )

    mock_post.assert_not_called()


# Response parsing


def test_successful_response(service, api_data):
    result = service.generate("System", "Question")

    assert isinstance(result, LLMResponse)
    assert result.model == "@cf/openai/gpt-oss-120b"
    assert result.finish_reason == "stop"

    assert result.content == (
        api_data["choices"][0]["message"]["content"]
    )

    assert result.usage == LLMUsage(
        prompt_tokens=343,
        completion_tokens=248,
        total_tokens=591,
        neurons=27.82,
    )

    assert result.latency_seconds >= 0


def test_missing_optional_neurons(service, api_data):
    del api_data["usage"]["neurons"]

    result = service.generate("System", "Question")

    assert result.usage.neurons is None


# API errors


@pytest.mark.parametrize(
    "status_code", [400, 401, 403, 429, 500, 503]
)
def test_http_error(service, mock_post, status_code):
    mock_post.return_value.ok = False
    mock_post.return_value.status_code = status_code

    with pytest.raises(
        LLMServiceError, match=f"HTTP {status_code}"
    ):
        service.generate("System", "Question")


def test_timeout(service, mock_post):
    mock_post.side_effect = requests.Timeout()

    with pytest.raises(LLMServiceError, match="timed out"):
        service.generate("System", "Question")


def test_connection_error(service, mock_post):
    mock_post.side_effect = requests.ConnectionError()

    with pytest.raises(LLMServiceError, match="request failed"):
        service.generate("System", "Question")


def test_invalid_api_json(service, mock_post):
    mock_post.return_value.json.side_effect = ValueError()

    with pytest.raises(LLMServiceError, match="invalid JSON"):
        service.generate("System", "Question")


# Malformed responses


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"choices": []},
        {"choices": [{}]},
        None,
        [],
    ],
)
def test_malformed_response(service, mock_post, data):
    mock_post.return_value.json.return_value = data

    with pytest.raises(
        LLMServiceError, match="response structure"
    ):
        service.generate("System", "Question")


@pytest.mark.parametrize("field", ["model", "choices", "usage"])
def test_missing_response_field(service, api_data, field):
    del api_data[field]

    with pytest.raises(LLMServiceError):
        service.generate("System", "Question")


@pytest.mark.parametrize("content", ["", "   ", None, {}])
def test_invalid_content(service, api_data, content):
    api_data["choices"][0]["message"]["content"] = content

    with pytest.raises(
        LLMServiceError, match="Empty or invalid LLM content"
    ):
        service.generate("System", "Question")


@pytest.mark.parametrize("model", ["", "   ", None])
def test_invalid_response_model(service, api_data, model):
    api_data["model"] = model

    with pytest.raises(LLMServiceError, match="model identifier"):
        service.generate("System", "Question")


@pytest.mark.parametrize(
    "finish_reason",
    ["length", "content_filter", "tool_calls", None],
)
def test_incomplete_response(service, api_data, finish_reason):
    api_data["choices"][0]["finish_reason"] = finish_reason

    with pytest.raises(
        LLMServiceError, match="Incomplete LLM response"
    ):
        service.generate("System", "Question")


def test_model_refusal(service, api_data):
    api_data["choices"][0]["message"]["refusal"] = (
        "Request refused"
    )

    with pytest.raises(LLMServiceError, match="refused"):
        service.generate("System", "Question")


# Usage validation


@pytest.mark.parametrize(
    "field",
    ["prompt_tokens", "completion_tokens", "total_tokens"],
)
@pytest.mark.parametrize("value", [-1, 1.5, True, None])
def test_invalid_token_usage(service, api_data, field, value):
    api_data["usage"][field] = value

    with pytest.raises(LLMServiceError, match="Invalid token usage"):
        service.generate("System", "Question")


@pytest.mark.parametrize(
    "neurons",
    [-1, float("nan"), float("inf"), "27.82", True],
)
def test_invalid_neurons(service, api_data, neurons):
    api_data["usage"]["neurons"] = neurons

    with pytest.raises(LLMServiceError, match="Invalid neuron usage"):
        service.generate("System", "Question")
