
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from qdrant_client import models

from backend.api import dependencies
from backend.documents.document_service import index_document
from backend.documents.registry import DocumentRegistry
from backend.documents.storage import PDFStorage
from backend.generation.context_builder import ContextBuilder
from backend.generation.rag_service import RAGService
from backend.ingestion.chunk_models import (
    BoundingBox,
    Chunk,
    SourceSpan,
)
from backend.retrieval.retrieval_service import RetrievalService
from backend.reranking.reranking_models import RerankedResult
from backend.vector_store.qdrant_store import QdrantStore
from backend.main import app

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import UUID

from backend.api.documents import remove_document
from backend.api.query import query_documents
from backend.api.schemas import QueryRequest


READY_ID = str(uuid4())
FAILED_ID = str(uuid4())
UNKNOWN_ID = str(uuid4())

VECTOR = [1.0] + [0.0] * 1023


def make_chunks(document_id: str, count: int) -> list[Chunk]:
    return [
        Chunk(
            chunk_id=str(uuid4()),
            document_id=document_id,
            chunk_index=i,
            text="Hotel reimbursement is EUR 85.",
            embedding_text="Hotel reimbursement is EUR 85.",
            token_count=10,
            headings=(),
            captions=(),
            sources=(
                SourceSpan(
                    item_ref=f"#/texts/{i}",
                    item_label="text",
                    page_number=1,
                    bbox=BoundingBox(
                        left=10,
                        top=20,
                        right=100,
                        bottom=40,
                        coord_origin="TOPLEFT",
                    ),
                    charspan=None,
                ),
            ),
        )
        for i in range(count)
    ]


@pytest.fixture
def query_api(tmp_path, monkeypatch):
    registry = DocumentRegistry(tmp_path / "documents.db")
    registry.initialize()

    storage = PDFStorage(
        upload_dir=tmp_path / "uploads",
        max_file_size=1024 * 1024,
        max_pages=500,
    )
    storage.initialize()

    qdrant = Mock()
    stored_points = []

    def fake_upsert(**kwargs):
        points = kwargs["points"]

        # Simulate an unconfirmed second batch.
        if qdrant.upsert.call_count == 3:
            return SimpleNamespace(
                status=models.UpdateStatus.ACKNOWLEDGED
            )

        stored_points.extend(points)

        return SimpleNamespace(
            status=models.UpdateStatus.COMPLETED
        )

    qdrant.upsert.side_effect = fake_upsert

    def fake_delete(**kwargs):
        document_id = (
            kwargs["points_selector"]
            .filter.must[0].match.value
        )

        stored_points[:] = [
            point
            for point in stored_points
            if point.payload["document_id"] != document_id
        ]

        return SimpleNamespace(
            status=models.UpdateStatus.COMPLETED
        )


    qdrant.delete.side_effect = fake_delete
    def fake_query_points(**kwargs):
        matched = {}

        for prefetch in kwargs["prefetch"]:
            query_filter = prefetch.filter

            allowed_ids = (
                None
                if query_filter is None
                else query_filter.must[0].match.any
            )

            for point in stored_points:
                if (
                    allowed_ids is None
                    or point.payload["document_id"] in allowed_ids
                ):
                    matched[point.id] = SimpleNamespace(
                        id=point.id,
                        payload=point.payload,
                        score=1.0,
                    )

        return SimpleNamespace(
            points=list(matched.values())[:kwargs["limit"]]
        )

    qdrant.query_points.side_effect = fake_query_points

    store = QdrantStore(
        client=qdrant,
        collection_name="test_documents",
    )

    parser = Mock()

    chunker = Mock()
    chunker.chunk.side_effect = lambda doc, document_id: (
        make_chunks(
            document_id,
            1 if document_id == READY_ID else 65,
        )
    )

    embedding = Mock()
    embedding.embed_text.return_value = VECTOR
    embedding.embed_texts.side_effect = (
        lambda texts: [VECTOR for _ in texts]
    )

    reranker = Mock()
    reranker.rerank.side_effect = (
        lambda query, candidates, top_k: [
            RerankedResult(
                chunk=result.chunk,
                retrieval_score=result.score,
                reranker_score=0.99,
            )
            for result in candidates[:top_k]
        ]
    )

    llm = Mock()
    llm.generate.return_value = SimpleNamespace(
        content=json.dumps({
            "status": "answered",
            "claims": [
                {
                    "text": "The maximum is EUR 85.",
                    "source_ids": ["S1"],
                }
            ],
            "unanswered_parts": [],
        })
    )

    rag_service = RAGService(
        retrieval_service=RetrievalService(
            embedding_service=embedding,
            vector_store=store,
            reranker_service=reranker,
        ),
        context_builder=ContextBuilder(),
        llm_service=llm,
    )

    services = SimpleNamespace(
        parser=parser,
        chunker=chunker,
        embedding_service=embedding,
        vector_store=store,
        document_registry=registry,
        pdf_storage=storage,
        indexing_lock=Lock(),
        rag_service=rag_service,
        document_access_lock=Lock(),
    )

    pdf_content = (
        Path(__file__).parent / "fixtures" / "simple.pdf"
    ).read_bytes()

    for document_id in (READY_ID, FAILED_ID):
        storage.path_for(document_id).write_bytes(pdf_content)

        registry.create(
            document_id,
            "sample.pdf",
            len(pdf_content),
        )

        index_document(document_id, services)

    assert registry.get(READY_ID).status == "ready"
    assert registry.get(FAILED_ID).status == "failed"

    assert sum(
        point.payload["document_id"] == FAILED_ID
        for point in stored_points
    ) == 64

    @contextmanager
    def fake_create_services():
        yield services

    monkeypatch.setattr(
        dependencies,
        "create_services",
        fake_create_services,
    )

    with TestClient(app) as client:
        yield SimpleNamespace(
            client=client,
            registry=registry,
            storage=storage,
            qdrant=qdrant,
            embedding=embedding,
            reranker=reranker,
            llm=llm,
        )


@pytest.mark.parametrize(
    "selection, expected_ids",
    [
        ({}, [READY_ID]),
        ({"document_ids": None}, [READY_ID]),
        (
            {"document_ids": [READY_ID, FAILED_ID]},
            [READY_ID],
        ),
        ({"document_ids": [FAILED_ID]}, []),
        ({"document_ids": []}, []),
        ({"document_ids": [UNKNOWN_ID]}, []),
    ],
)
def test_query_eligibility(
    query_api,
    selection,
    expected_ids,
):
    response = query_api.client.post(
        "/query",
        json={
            "question": "What is the hotel reimbursement?",
            **selection,
        },
    )

    assert response.status_code == 200

    data = response.json()

    if expected_ids:
        assert data["status"] == "answered"

        query_api.qdrant.query_points.assert_called_once()

        prefetches = (
            query_api.qdrant.query_points.call_args
            .kwargs["prefetch"]
        )

        # Verify both dense and BM25 retrieval filters.
        assert len(prefetches) == 2

        for prefetch in prefetches:
            condition = prefetch.filter.must[0]

            assert condition.key == "document_id"
            assert condition.match.any == expected_ids

        for claim in data["claims"]:
            for source in claim["sources"]:
                assert source["document_id"] in expected_ids

                assert set(source) == {
                    "source_id",
                    "document_id",
                    "chunk_id",
                    "text",
                    "pages",
                    "spans",
                }

                assert source["pages"] == [1]

                assert source["spans"] == [
                    {
                        "item_ref": "#/texts/0",
                        "item_label": "text",
                        "page_number": 1,
                        "bbox": {
                            "left": 10.0,
                            "top": 20.0,
                            "right": 100.0,
                            "bottom": 40.0,
                            "coord_origin": "TOPLEFT",
                        },
                        "charspan": None,
                    }
                ]

        query_api.llm.generate.assert_called_once()

    else:
        assert data["status"] == "insufficient_evidence"
        assert data["claims"] == []

        query_api.embedding.embed_text.assert_not_called()
        query_api.qdrant.query_points.assert_not_called()
        query_api.reranker.rerank.assert_not_called()
        query_api.llm.generate.assert_not_called()


@pytest.mark.parametrize(
    "body",
    [
        {"question": ""},
        {"question": "   "},
        {"question": "x" * 1001},
        {
            "question": "Example question",
            "document_ids": ["invalid-uuid"],
        },
    ],
)
def test_invalid_query(query_api, body):
    response = query_api.client.post(
        "/query",
        json=body,
    )

    assert response.status_code == 422

    query_api.embedding.embed_text.assert_not_called()
    query_api.qdrant.query_points.assert_not_called()
    query_api.llm.generate.assert_not_called()


def test_missing_original_pdf(query_api):
    query_api.storage.delete(READY_ID)

    response = query_api.client.post(
        "/query",
        json={"question": "What is the hotel reimbursement?"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_evidence"

    query_api.embedding.embed_text.assert_not_called()
    query_api.qdrant.query_points.assert_not_called()
    query_api.llm.generate.assert_not_called()


def test_registry_unavailable(query_api, monkeypatch):
    def unavailable_registry():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(
        query_api.registry,
        "list_ready_ids",
        unavailable_registry,
    )

    response = query_api.client.post(
        "/query",
        json={"question": "What is the hotel reimbursement?"},
    )

    assert response.status_code == 503

    query_api.embedding.embed_text.assert_not_called()
    query_api.qdrant.query_points.assert_not_called()
    query_api.llm.generate.assert_not_called()



def test_list_documents(query_api):
    response = query_api.client.get("/documents")

    assert response.status_code == 200

    documents = {
        item["document_id"]: item["status"]
        for item in response.json()
    }

    assert documents == {
        READY_ID: "ready",
        FAILED_ID: "failed",
    }


def test_get_original_pdf(query_api):
    response = query_api.client.get(
        f"/documents/{READY_ID}/file"
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"

    assert response.content == (
        query_api.storage.path_for(READY_ID).read_bytes()
    )


def test_delete_document(query_api):
    response = query_api.client.delete(
        f"/documents/{READY_ID}"
    )

    assert response.status_code == 204
    assert response.content == b""

    assert query_api.registry.get(READY_ID).status == "deleted"
    assert not query_api.storage.path_for(READY_ID).exists()

    query_api.qdrant.delete.assert_called_once()

    condition = (
        query_api.qdrant.delete.call_args.kwargs
        ["points_selector"].filter.must[0]
    )

    assert condition.key == "document_id"
    assert condition.match.value == READY_ID

    assert query_api.client.get(
        f"/documents/{READY_ID}"
    ).status_code == 404

    assert query_api.client.get(
        f"/documents/{READY_ID}/file"
    ).status_code == 404

    documents = query_api.client.get("/documents").json()

    assert all(
        item["document_id"] != READY_ID
        for item in documents
    )

    answer = query_api.client.post(
        "/query",
        json={"question": "What is the hotel reimbursement?"},
    )

    assert answer.status_code == 200
    assert answer.json()["status"] == "insufficient_evidence"

    query_api.embedding.embed_text.assert_not_called()
    query_api.qdrant.query_points.assert_not_called()
    query_api.llm.generate.assert_not_called()


def test_unconfirmed_deletion(query_api):
    original_delete = query_api.qdrant.delete.side_effect

    query_api.qdrant.delete.side_effect = lambda **kwargs: (
        SimpleNamespace(
            status=models.UpdateStatus.ACKNOWLEDGED
        )
    )

    response = query_api.client.delete(
        f"/documents/{READY_ID}"
    )

    assert response.status_code == 503
    assert query_api.registry.get(READY_ID).status == "deleted"
    assert query_api.storage.path_for(READY_ID).exists()

    answer = query_api.client.post(
        "/query",
        json={
            "question": "What is the hotel reimbursement?",
            "document_ids": [READY_ID],
        },
    )

    assert answer.status_code == 200
    assert answer.json()["status"] == "insufficient_evidence"

    query_api.qdrant.query_points.assert_not_called()
    query_api.llm.generate.assert_not_called()

    # Retry deletion after Qdrant becomes available.
    query_api.qdrant.delete.side_effect = original_delete

    retry = query_api.client.delete(
        f"/documents/{READY_ID}"
    )

    assert retry.status_code == 204
    assert not query_api.storage.path_for(READY_ID).exists()


def test_delete_processing_document(query_api):
    document_id = str(uuid4())

    query_api.registry.create(
        document_id,
        "processing.pdf",
        1024,
    )

    response = query_api.client.delete(
        f"/documents/{document_id}"
    )

    assert response.status_code == 409

    assert (
        query_api.registry.get(document_id).status
        == "processing"
    )

    query_api.qdrant.delete.assert_not_called()


def test_unknown_document(query_api):
    assert query_api.client.delete(
        f"/documents/{UNKNOWN_ID}"
    ).status_code == 404

    assert query_api.client.get(
        f"/documents/{UNKNOWN_ID}/file"
    ).status_code == 404


@pytest.mark.parametrize(
    "origin, expected_status",
    [
        ("http://localhost:5173", 200),
        ("http://127.0.0.1:5173", 200),
        ("https://untrusted.example", 400),
    ],
)
def test_cors(query_api, origin, expected_status):
    response = query_api.client.options(
        "/query",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )

    assert response.status_code == expected_status

    if expected_status == 200:
        assert (
            response.headers["access-control-allow-origin"]
            == origin
        )
    else:
        assert "access-control-allow-origin" not in response.headers

def test_query_delete_synchronization(query_api, monkeypatch):
    services = app.state.services

    generation_started = Event()
    generation_release = Event()
    delete_waiting = Event()

    original_lock = services.document_access_lock

    class ObservedLock:
        def __enter__(self):
            if original_lock.locked():
                delete_waiting.set()

            original_lock.acquire()
            return self

        def __exit__(self, *exc):
            original_lock.release()

    monkeypatch.setattr(
        services,
        "document_access_lock",
        ObservedLock(),
    )

    def delayed_generation(**kwargs):
        generation_started.set()

        if not generation_release.wait(timeout=10):
            raise TimeoutError("Generation was not released")

        return query_api.llm.generate.return_value

    query_api.llm.generate.side_effect = delayed_generation

    with ThreadPoolExecutor(max_workers=2) as executor:
        query_future = executor.submit(
            query_documents,
            QueryRequest(
                question="What is the hotel reimbursement?"
            ),
            services,
        )

        try:
            assert generation_started.wait(timeout=10)

            delete_future = executor.submit(
                remove_document,
                UUID(READY_ID),
                services,
            )

            assert delete_waiting.wait(timeout=10)

            query_api.qdrant.delete.assert_not_called()

            assert not delete_future.done()

            assert (
                query_api.registry.get(READY_ID).status
                == "ready"
            )

        finally:
            generation_release.set()

        assert query_future.result(timeout=10).status == "answered"

        assert (
            delete_future.result(timeout=10).status_code
            == 204
        )

    assert query_api.registry.get(READY_ID).status == "deleted"
    assert query_api.registry.list_ready_ids() == []
    assert not query_api.storage.path_for(READY_ID).exists()

    query_api.qdrant.delete.assert_called_once()