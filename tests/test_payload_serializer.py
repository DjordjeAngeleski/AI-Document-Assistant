import json

import pytest
from dataclasses import replace
from backend.ingestion.chunk_models import (
    Chunk,
    SourceSpan,
    BoundingBox,
)
from backend.vector_store.payload_serializer import (
    chunk_to_payload,
    payload_to_chunk,
)


@pytest.fixture
def sample_chunk() -> Chunk:
    return Chunk(
        chunk_id="550e8400-e29b-41d4-a716-446655440000",
        document_id="doc_001",
        chunk_index=0,
        text="Employees must submit travel expenses.",
        embedding_text="Travel Policy\nEmployees must submit travel expenses.",
        token_count=12,
        headings=("Travel Policy",),
        captions=(),
        sources=(
            SourceSpan(
                item_ref="#/texts/0",
                item_label="text",
                page_number=1,
                bbox=BoundingBox(
                    left=10.0,
                    top=100.0,
                    right=200.0,
                    bottom=80.0,
                    coord_origin="BOTTOMLEFT",
                ),
                charspan=(0, 38),
            ),
            SourceSpan(
                item_ref="#/texts/1",
                item_label="text",
                page_number=2,
                bbox=BoundingBox(
                    left=20.0,
                    top=150.0,
                    right=250.0,
                    bottom=120.0,
                    coord_origin="BOTTOMLEFT",
                ),
                charspan=None,
            ),
        ),
    )


def test_round_trip(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    restored_chunk = payload_to_chunk(
        sample_chunk.chunk_id,
        payload,
    )

    assert restored_chunk == sample_chunk


def test_chunk_id_excluded(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    assert "chunk_id" not in payload


def test_pages_preserved(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    assert payload["pages"] == [1, 2]


def test_json_compatibility(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    encoded = json.dumps(payload, allow_nan=False)
    decoded = json.loads(encoded)

    assert decoded == payload
    assert isinstance(payload["headings"], list)
    assert isinstance(payload["captions"], list)
    assert isinstance(payload["sources"], list)
    assert isinstance(payload["pages"], list)
    assert isinstance(payload["sources"][0]["charspan"], list)


def test_nested_sources(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    assert len(payload["sources"]) == 2

    for source, original in zip(
        payload["sources"], sample_chunk.sources, strict=True
    ):
        assert isinstance(source, dict)
        assert isinstance(source["bbox"], dict)

        assert source["item_ref"] == original.item_ref
        assert source["item_label"] == original.item_label
        assert source["page_number"] == original.page_number

        assert source["bbox"] == {
            "left": original.bbox.left,
            "top": original.bbox.top,
            "right": original.bbox.right,
            "bottom": original.bbox.bottom,
            "coord_origin": original.bbox.coord_origin,
        }


def test_missing_charspan(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    assert payload["sources"][1]["charspan"] is None

    restored = payload_to_chunk(
        sample_chunk.chunk_id,
        payload,
    )

    assert restored.sources[0].charspan == (0, 38)
    assert restored.sources[1].charspan is None


def test_empty_headings_and_captions(sample_chunk):
    chunk = replace(
        sample_chunk,
        headings=(),
        captions=(),
    )

    payload = chunk_to_payload(chunk)

    assert payload["headings"] == []
    assert payload["captions"] == []

    restored = payload_to_chunk(chunk.chunk_id, payload)

    assert restored.headings == ()
    assert restored.captions == ()
    assert restored == chunk


def test_original_chunk_unchanged(sample_chunk):
    payload = chunk_to_payload(sample_chunk)

    payload["text"] = "Modified text"
    payload["headings"].append("Modified heading")
    payload["sources"][0]["bbox"]["left"] = 999.0
    payload["sources"][0]["charspan"][0] = 999

    assert sample_chunk.text == "Employees must submit travel expenses."
    assert sample_chunk.headings == ("Travel Policy",)
    assert sample_chunk.sources[0].bbox.left == 10.0
    assert sample_chunk.sources[0].charspan == (0, 38)