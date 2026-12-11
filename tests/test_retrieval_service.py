from unittest.mock import Mock

import pytest

from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore
from backend.reranking.reranker_service import RerankerService
from backend.retrieval.retrieval_service import RetrievalService


@pytest.fixture
def service():
    return RetrievalService(
        embedding_service=Mock(spec=EmbeddingService),
        vector_store=Mock(spec=QdrantStore),
        reranker_service=Mock(spec=RerankerService),
    )

def test_retrieve(service):
    query = "Who approves training expenses?"
    document_ids = ["doc_001"]

    embedding = [0.1] * EmbeddingService.DIMENSIONS
    candidates = [Mock(), Mock()]
    reranked_results = [Mock()]

    service.embedding_service.embed_text.return_value = embedding

    service.vector_store.search_hybrid.return_value = candidates

    service.reranker_service.rerank.return_value = reranked_results

    results = service.retrieve(
        query=query,
        document_ids=document_ids,
    )

    assert results == reranked_results

    service.embedding_service.embed_text.assert_called_once_with(
        query
    )

    service.vector_store.search_hybrid.assert_called_once_with(
        query=query,
        query_embedding=embedding,
        dense_top_k=20,
        bm25_top_k=20,
        top_k=20,
        document_ids=document_ids,
    )

    service.reranker_service.rerank.assert_called_once_with(
        query=query,
        candidates=candidates,
        top_k=5,
    )


def test_retrieve_no_candidates(service):
    service.embedding_service.embed_text.return_value = (
        [0.1] * EmbeddingService.DIMENSIONS
    )

    service.vector_store.search_hybrid.return_value = []

    assert service.retrieve("test query") == []

    service.reranker_service.rerank.assert_not_called()

def test_retrieve_empty_document_selection(service):
    assert service.retrieve(
        query="test query",
        document_ids=[],
    ) == []

    service.embedding_service.embed_text.assert_not_called()
    service.vector_store.search_hybrid.assert_not_called()
    service.reranker_service.rerank.assert_not_called()