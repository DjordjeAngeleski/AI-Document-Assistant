from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from qdrant_client import QdrantClient, models

from backend.vector_store.qdrant_store import QdrantStore

from dataclasses import replace
from uuid import UUID

from backend.ingestion.chunk_models import (
    Chunk,
    SourceSpan,
    BoundingBox,
)
from backend.vector_store.payload_serializer import chunk_to_payload



@pytest.fixture
def client():
    client = QdrantClient(":memory:")

    try:
        yield client
    finally:
        client.close()


@pytest.fixture
def store(client, monkeypatch):
    store = QdrantStore(
        client=client,
        collection_name="test_document_chunks",
    )

    monkeypatch.setattr(
        store,
        "ensure_payload_indexes",
        Mock(),
    )

    return store


def test_empty_collection_name(client):
    with pytest.raises(ValueError):
        QdrantStore(client, collection_name=" ")


def test_collection_creation(store):
    store.ensure_collection()

    assert store.client.collection_exists(store.collection_name)


def test_collection_configuration(store):
    store.ensure_collection()

    info = store.client.get_collection(store.collection_name)
    vectors = info.config.params.vectors

    assert isinstance(vectors, dict)
    assert store.VECTOR_NAME in vectors
    assert vectors[store.VECTOR_NAME].size == 1024
    assert vectors[store.VECTOR_NAME].distance == models.Distance.COSINE


def test_collection_idempotency(store, monkeypatch):
    store.ensure_collection()

    create_collection = Mock(
        side_effect=AssertionError("Collection already exists")
    )

    monkeypatch.setattr(
        store.client,
        "create_collection",
        create_collection,
    )

    store.ensure_collection()

    create_collection.assert_not_called()


@pytest.mark.parametrize(
    "vectors_config",
    [
        models.VectorParams(
            size=1024,
            distance=models.Distance.COSINE,
        ),
        {
            "wrong_name": models.VectorParams(
                size=1024,
                distance=models.Distance.COSINE,
            )
        },
        {
            "dense": models.VectorParams(
                size=768,
                distance=models.Distance.COSINE,
            )
        },
        {
            "dense": models.VectorParams(
                size=1024,
                distance=models.Distance.EUCLID,
            )
        },
    ],
    ids=[
        "unnamed_vector",
        "missing_dense",
        "invalid_dimensions",
        "invalid_distance",
    ],
)
def test_incompatible_collection(store, vectors_config):
    store.client.create_collection(
        collection_name=store.collection_name,
        vectors_config=vectors_config,
    )

    with pytest.raises(RuntimeError):
        store.ensure_collection()

    assert store.client.collection_exists(store.collection_name)
    store.ensure_payload_indexes.assert_not_called()


def test_existing_points_preserved(store):
    store.ensure_collection()

    store.client.upsert(
        collection_name=store.collection_name,
        points=[
            models.PointStruct(
                id=1,
                vector={
                    store.VECTOR_NAME: [1.0] * store.DIMENSIONS
                },
                payload={"document_id": "doc_001"},
            )
        ],
        wait=True,
    )

    store.ensure_collection()

    points = store.client.retrieve(
        collection_name=store.collection_name,
        ids=[1],
    )

    assert len(points) == 1
    assert points[0].payload == {"document_id": "doc_001"}


def test_collection_initializes_payload_indexes(store):
    store.ensure_collection()

    store.ensure_payload_indexes.assert_called_once_with()


@pytest.fixture
def index_store():
    client = Mock(spec=QdrantClient)

    return QdrantStore(
        client=client,
        collection_name="test_document_chunks",
    )


def test_payload_index_creation(index_store):
    index_store.client.get_collection.return_value = SimpleNamespace(
        payload_schema={}
    )

    index_store.ensure_payload_indexes()

    index_store.client.create_payload_index.assert_called_once_with(
        collection_name=index_store.collection_name,
        field_name="document_id",
        field_schema=models.PayloadSchemaType.KEYWORD,
        wait=True,
    )


def test_existing_payload_index(index_store):
    index_store.client.get_collection.return_value = SimpleNamespace(
        payload_schema={
            "document_id": SimpleNamespace(
                data_type=models.PayloadSchemaType.KEYWORD
            )
        }
    )

    index_store.ensure_payload_indexes()

    index_store.client.create_payload_index.assert_not_called()


def test_invalid_payload_index_type(index_store):
    index_store.client.get_collection.return_value = SimpleNamespace(
        payload_schema={
            "document_id": SimpleNamespace(
                data_type=models.PayloadSchemaType.INTEGER
            )
        }
    )

    with pytest.raises(RuntimeError):
        index_store.ensure_payload_indexes()

    index_store.client.create_payload_index.assert_not_called()


@pytest.fixture
def upsert_data():
    chunks = [
        Chunk(
            chunk_id=str(UUID(int=i + 1)),
            document_id="doc_001",
            chunk_index=i,
            text=f"Travel policy section {i}",
            embedding_text=f"Travel Policy\nSection {i}",
            token_count=8,
            headings=("Travel Policy",),
            captions=(),
            sources=(
                SourceSpan(
                    item_ref=f"#/texts/{i}",
                    item_label="text",
                    page_number=i + 1,
                    bbox=BoundingBox(
                        left=10.0,
                        top=20.0,
                        right=200.0,
                        bottom=40.0,
                        coord_origin="TOPLEFT",
                    ),
                    charspan=None,
                ),
            ),
        )
        for i in range(5)
    ]

    embeddings = [
        [1.0] + [0.0] * (QdrantStore.DIMENSIONS - 1)
        for _ in chunks
    ]

    return chunks, embeddings


def test_batch_upsert(store, upsert_data, monkeypatch):
    chunks, embeddings = upsert_data
    store.ensure_collection()

    upsert_spy = Mock(wraps=store.client.upsert)
    monkeypatch.setattr(store.client, "upsert", upsert_spy)

    store.upsert_chunks(chunks, embeddings, batch_size=2)

    assert upsert_spy.call_count == 3

    batch_sizes = [
        len(call.kwargs["points"])
        for call in upsert_spy.call_args_list
    ]

    assert batch_sizes == [2, 2, 1]

    assert all(
        call.kwargs["wait"] is True
        for call in upsert_spy.call_args_list
    )

    records = store.client.retrieve(
        collection_name=store.collection_name,
        ids=[chunk.chunk_id for chunk in chunks],
        with_payload=True,
        with_vectors=True,
    )

    assert len(records) == len(chunks)

    records_by_id = {
        str(record.id): record for record in records
    }

    for chunk, embedding in zip(chunks, embeddings, strict=True):
        record = records_by_id[chunk.chunk_id]

        assert record.payload == chunk_to_payload(chunk)
        assert record.vector[store.VECTOR_NAME] == pytest.approx(
            embedding
        )

def test_upsert_replaces_existing_point(store, upsert_data):
    chunks, embeddings = upsert_data
    store.ensure_collection()

    original = chunks[0]

    store.upsert_chunks([original], [embeddings[0]])

    updated = replace(
        original,
        text="Updated travel policy",
        embedding_text="Updated travel policy",
    )

    updated_embedding = (
        [0.0, 1.0] + [0.0] * (store.DIMENSIONS - 2)
    )

    store.upsert_chunks([updated], [updated_embedding])

    count = store.client.count(
        collection_name=store.collection_name,
        exact=True,
    )

    assert count.count == 1

    records = store.client.retrieve(
        collection_name=store.collection_name,
        ids=[original.chunk_id],
        with_payload=True,
        with_vectors=True,
    )

    assert len(records) == 1
    assert records[0].payload == chunk_to_payload(updated)
    assert records[0].vector[store.VECTOR_NAME] == pytest.approx(
        updated_embedding
    )


@pytest.mark.parametrize(
    "invalid_case",
    [
        "count_mismatch",
        "invalid_dimensions",
        "nan",
        "inf",
        "zero_vector",
        "duplicate_id",
    ],
)
def test_invalid_upsert(
    store,
    upsert_data,
    monkeypatch,
    invalid_case,
):
    chunks, embeddings = upsert_data
    store.ensure_collection()

    if invalid_case == "count_mismatch":
        embeddings.pop()

    elif invalid_case == "invalid_dimensions":
        embeddings[-1] = [1.0]

    elif invalid_case == "nan":
        embeddings[-1][0] = float("nan")

    elif invalid_case == "inf":
        embeddings[-1][0] = float("inf")

    elif invalid_case == "zero_vector":
        embeddings[-1] = [0.0] * store.DIMENSIONS

    elif invalid_case == "duplicate_id":
        chunks[-1] = replace(
            chunks[-1],
            chunk_id=chunks[0].chunk_id,
        )

    upsert_mock = Mock()
    monkeypatch.setattr(store.client, "upsert", upsert_mock)

    with pytest.raises(ValueError):
        store.upsert_chunks(
            chunks,
            embeddings,
            batch_size=2,
        )

    upsert_mock.assert_not_called()

@pytest.mark.parametrize("batch_size", [0, -1, 2.5, True])
def test_invalid_batch_size(store, upsert_data, batch_size):
    chunks, embeddings = upsert_data

    with pytest.raises(ValueError):
        store.upsert_chunks(
            chunks,
            embeddings,
            batch_size=batch_size,
        )


def test_empty_upsert(store, monkeypatch):
    upsert_mock = Mock()
    monkeypatch.setattr(store.client, "upsert", upsert_mock)

    store.upsert_chunks([], [])

    upsert_mock.assert_not_called()



def test_document_crud_lifecycle(store, upsert_data):
    chunks, embeddings = upsert_data
    store.ensure_collection()

    chunks[-1] = replace(
        chunks[-1],
        document_id="doc_002",
    )

    # CREATE
    store.upsert_chunks(chunks, embeddings)

    assert store.count_chunks() == 5
    assert store.count_chunks("doc_001") == 4
    assert store.count_chunks("doc_002") == 1

    # READ
    restored = store.get_chunk(chunks[0].chunk_id)
    assert restored == chunks[0]

    # UPDATE
    updated = replace(
        chunks[0],
        text="Updated document content",
        embedding_text="Updated document content",
    )

    store.upsert_chunks([updated], [embeddings[0]])

    assert store.get_chunk(updated.chunk_id) == updated
    assert store.count_chunks() == 5

    # DELETE
    store.delete_document("doc_001")

    assert store.count_chunks("doc_001") == 0
    assert store.get_chunk(updated.chunk_id) is None

    # Other documents must remain untouched
    assert store.count_chunks() == 1
    assert store.get_chunk(chunks[-1].chunk_id) == chunks[-1]


def test_semantic_search(store, upsert_data):
    chunks, _ = upsert_data
    store.ensure_collection()

    chunks = chunks[:3]

    chunks[2] = replace(
        chunks[2],
        document_id="doc_002",
    )

    padding = [0.0] * (store.DIMENSIONS - 2)

    embeddings = [
        [1.0, 0.0] + padding,
        [0.8, 0.6] + padding,
        [0.0, 1.0] + padding,
    ]

    store.upsert_chunks(chunks, embeddings)

    query_embedding = [1.0, 0.0] + padding

    # Ranking and reconstruction
    results = store.search(query_embedding, top_k=3)

    assert len(results) == 3
    assert [result.chunk for result in results] == chunks

    assert [result.score for result in results] == pytest.approx(
        [1.0, 0.8, 0.0],
        abs=1e-6,
    )

    # Top K
    results = store.search(query_embedding, top_k=1)

    assert len(results) == 1
    assert results[0].chunk == chunks[0]

    # Document filtering
    results = store.search(
        query_embedding,
        document_ids=["doc_002"],
    )

    assert len(results) == 1
    assert results[0].chunk == chunks[2]

    # Multiple documents
    results = store.search(
        query_embedding,
        document_ids=["doc_001", "doc_002"],
    )

    assert len(results) == 3

    # Score threshold
    results = store.search(
        query_embedding,
        score_threshold=0.9,
    )

    assert len(results) == 1
    assert results[0].chunk == chunks[0]

    # Empty document selection
    assert store.search(
        query_embedding,
        document_ids=[],
    ) == []