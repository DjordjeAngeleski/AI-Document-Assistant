from unittest.mock import Mock

import pytest

from backend.ingestion.chunk_models import Chunk
from backend.vector_store.qdrant_store import SearchResult
from backend.reranking.reranker_service import (
    RerankerService,
    RerankerServiceError,
)


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test-account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test-token")

    return RerankerService()


@pytest.fixture
def candidates():
    return [
        SearchResult(
            chunk=Mock(
                spec=Chunk,
                embedding_text="First document chunk",
            ),
            score=0.8,
        ),
        SearchResult(
            chunk=Mock(
                spec=Chunk,
                embedding_text="Second document chunk",
            ),
            score=0.4,
        ),
    ]



def test_rerank(service, candidates, monkeypatch):
    post = Mock()

    post.return_value.json.return_value = {
        "success": True,
        "result": {
            "response": [
                {"id": 0, "score": 0.2},
                {"id": 1, "score": 0.9},
            ]
        },
    }

    monkeypatch.setattr(
        "backend.reranking.reranker_service.requests.post",
        post,
    )

    results = service.rerank(
        query="test query",
        candidates=candidates,
        top_k=5,
    )

    assert len(results) == 2

    assert results[0].chunk is candidates[1].chunk
    assert results[1].chunk is candidates[0].chunk

    assert results[0].retrieval_score == 0.4
    assert results[1].retrieval_score == 0.8

    assert results[0].reranker_score == 0.9
    assert results[1].reranker_score == 0.2

    post.assert_called_once_with(
        service.url,
        headers=service._headers,
        json={
            "query": "test query",
            "contexts": [
                {"text": "First document chunk"},
                {"text": "Second document chunk"},
            ],
            "top_k": 2,
        },
        timeout=service.timeout,
    )


def test_rerank_empty_candidates(service, monkeypatch):
    post = Mock()

    monkeypatch.setattr(
        "backend.reranking.reranker_service.requests.post",
        post,
    )

    assert service.rerank(
        query="test query",
        candidates=[],
    ) == []

    post.assert_not_called()



def test_rerank_invalid_index(service, candidates, monkeypatch):
    request = Mock(
        return_value={
            "response": [
                {"id": 99, "score": 0.9},
            ]
        }
    )

    monkeypatch.setattr(
        service,
        "_request_reranking",
        request,
    )

    with pytest.raises(
        RerankerServiceError,
        match="Invalid candidate index",
    ):
        service.rerank(
            query="test query",
            candidates=candidates,
            top_k=1,
        )