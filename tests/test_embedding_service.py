import json
import math
import os

import pytest
import requests

from backend.embeddings import embedding_service as embedding_module
from backend.embeddings.embedding_service import (
    EmbeddingService,
    EmbeddingServiceError,
)


def make_vector(value: float = 1.0) -> list[float]:
    return [value] + [0.0] * 1023


def make_response(
    status_code: int,
    payload: dict,
) -> requests.Response:

    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(payload).encode("utf-8")
    response.encoding = "utf-8"
    response.url = "https://api.cloudflare.com/test"

    return response


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(
        embedding_module,
        "load_dotenv",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setenv(
        "CLOUDFLARE_ACCOUNT_ID", "test-account"
    )
    monkeypatch.setenv(
        "CLOUDFLARE_API_TOKEN", "test-token"
    )

    return EmbeddingService()


@pytest.fixture
def fake_api(monkeypatch):
    calls = []

    def fake_post(url, *, headers, json, timeout):
        texts = json["text"]

        calls.append(texts.copy())

        return make_response(
            200,
            {
                "success": True,
                "errors": [],
                "result": {
                    "data": [
                        make_vector(float(text) + 1)
                        for text in texts
                    ]
                },
            },
        )

    monkeypatch.setattr(requests, "post", fake_post)

    return calls

def test_embed_text(service, fake_api):
    embedding = service.embed_text("7")

    assert len(embedding) == 1024
    assert embedding == make_vector(8.0)

    assert fake_api == [["7"]]


@pytest.mark.parametrize(
    "text_count, expected_batch_sizes",
    [
        (1, [1]),
        (64, [64]),
        (65, [64, 1]),
        (150, [64, 64, 22]),
    ],
)
def test_batch_splitting(
    service,
    fake_api,
    text_count,
    expected_batch_sizes,
):
    texts = [str(i) for i in range(text_count)]

    embeddings = service.embed_texts(texts)

    assert len(embeddings) == text_count

    actual_batch_sizes = [
        len(batch) for batch in fake_api
    ]

    assert actual_batch_sizes == expected_batch_sizes

    sent_texts = [
        text
        for batch in fake_api
        for text in batch
    ]

    assert sent_texts == texts

    for index, embedding in enumerate(embeddings):
        assert embedding == make_vector(float(index) + 1)


def test_empty_texts(service, fake_api):
    assert service.embed_texts([]) == []

    assert fake_api == []

@pytest.mark.parametrize(
    "invalid_text",
    ["", "   ", None, 123],
)
def test_invalid_text(service, fake_api, invalid_text):
    with pytest.raises(ValueError, match="Invalid text"):
        service.embed_texts(["valid text", invalid_text])

    assert fake_api == []


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(None, id="missing-data"),
        pytest.param([], id="wrong-count"),
        pytest.param(["invalid"], id="wrong-vector-type"),
        pytest.param([[1.0, 2.0]], id="wrong-dimensions"),
        pytest.param(
            [["invalid"] + [0.0] * 1023],
            id="non-numeric",
        ),
        pytest.param(
            [make_vector(math.nan)],
            id="nan",
        ),
        pytest.param(
            [make_vector(math.inf)],
            id="infinity",
        ),
        pytest.param(
            [[0.0] * 1024],
            id="zero-vector",
        ),
    ],
)
def test_invalid_embeddings(data):
    with pytest.raises(EmbeddingServiceError):
        EmbeddingService._validate_embeddings(
            result={"data": data},
            expected_count=1,
        )


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 429, 503],
)
def test_http_error(service, monkeypatch, status_code):

    def fake_post(*args, **kwargs):
        return make_response(
            status_code,
            {"success": False, "errors": []},
        )

    monkeypatch.setattr(requests, "post", fake_post)

    with pytest.raises(
        EmbeddingServiceError,
        match=f"Cloudflare HTTP error: {status_code}",
    ):
        service.embed_text("test")


@pytest.mark.parametrize(
    "exception_type",
    [
        requests.Timeout,
        requests.ConnectionError,
    ],
)
def test_network_error(
    service,
    monkeypatch,
    exception_type,
):
    def fake_post(*args, **kwargs):
        raise exception_type("Simulated network error")

    monkeypatch.setattr(requests, "post", fake_post)

    with pytest.raises(
        EmbeddingServiceError,
        match="Embedding API request failed",
    ) as exc_info:
        service.embed_text("test")

    assert isinstance(
        exc_info.value.__cause__,
        exception_type,
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"success": False},
        {"success": True, "result": None},
        {"success": True},
    ],
)
def test_invalid_api_response(
    service,
    monkeypatch,
    payload,
):
    monkeypatch.setattr(
        requests,
        "post",
        lambda *args, **kwargs: make_response(200, payload),
    )

    with pytest.raises(EmbeddingServiceError):
        service.embed_text("test")


def test_invalid_json(service, monkeypatch):
    response = make_response(200, {})
    response._content = b"This is not JSON"

    monkeypatch.setattr(
        requests,
        "post",
        lambda *args, **kwargs: response,
    )

    with pytest.raises(
        EmbeddingServiceError,
        match="Invalid JSON response",
    ):
        service.embed_text("test")



@pytest.mark.parametrize(
    "missing_variable",
    [
        "CLOUDFLARE_ACCOUNT_ID",
        "CLOUDFLARE_API_TOKEN",
    ],
)
def test_missing_credentials(
    service,
    monkeypatch,
    missing_variable,
):
    monkeypatch.delenv(missing_variable)

    with pytest.raises(
        RuntimeError,
        match="Missing Cloudflare credentials",
    ):
        EmbeddingService()


@pytest.mark.skipif(
    os.getenv("RUN_EMBEDDING_INTEGRATION") != "1",
    reason="Live Cloudflare API testing is disabled",
)
def test_live_embedding():
    service = EmbeddingService()

    texts = [
        f"Supplier invoice number {i}."
        for i in range(65)
    ]

    embeddings = service.embed_texts(texts)

    assert len(embeddings) == len(texts)

    for embedding in embeddings:
        assert len(embedding) == 1024
        assert all(
            math.isfinite(value)
            for value in embedding
        )
        assert any(value != 0 for value in embedding)