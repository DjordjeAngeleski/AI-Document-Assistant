from unittest.mock import Mock

import pytest

from backend.embeddings.embedding_service import EmbeddingServiceError
from backend.ingestion.ingestion_pipeline import index_pdf


def test_no_chunks_stops_before_embedding():
    chunker, embeddings, store = Mock(), Mock(), Mock()
    chunker.chunk.return_value = []

    with pytest.raises(ValueError, match="No chunks"):
        index_pdf("blank.pdf", "blank", Mock(), chunker, embeddings, store)

    embeddings.embed_texts.assert_not_called()
    store.upsert_chunks.assert_not_called()


def test_embedding_failure_prevents_writes():
    chunker, embeddings, store = Mock(), Mock(), Mock()
    chunker.chunk.return_value = [Mock(embedding_text="Travel policy")]
    embeddings.embed_texts.side_effect = EmbeddingServiceError("Unavailable")

    with pytest.raises(EmbeddingServiceError):
        index_pdf("policy.pdf", "policy", Mock(), chunker, embeddings, store)

    store.upsert_chunks.assert_not_called()
