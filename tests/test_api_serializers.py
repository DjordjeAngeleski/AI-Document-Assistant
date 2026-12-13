
import pytest

from backend.api.serializers import serialize_answer
from backend.generation.generation_models import (
    CitedClaim,
    ContextSource,
    RAGAnswer,
)
from backend.ingestion.chunk_models import (
    BoundingBox,
    Chunk,
    SourceSpan,
)
from backend.reranking.reranking_models import RerankedResult


def make_source() -> ContextSource:
    chunk = Chunk(
        chunk_id="chunk_1",
        document_id="doc_1",
        chunk_index=0,
        text="Example evidence.",
        embedding_text="Heading\nExample evidence.",
        token_count=5,
        headings=("Heading",),
        captions=(),
        sources=(
            SourceSpan(
                item_ref="#/texts/0",
                item_label="text",
                page_number=2,
                bbox=BoundingBox(
                    left=10,
                    top=100,
                    right=200,
                    bottom=50,
                    coord_origin="BOTTOMLEFT",
                ),
                charspan=(0, 17),
            ),
            SourceSpan(
                item_ref="#/texts/1",
                item_label="text",
                page_number=3,
                bbox=BoundingBox(
                    left=20,
                    top=30,
                    right=200,
                    bottom=50,
                    coord_origin="TOPLEFT",
                ),
                charspan=None,
            ),
        ),
    )

    return ContextSource(
        source_id="S1",
        result=RerankedResult(
            chunk=chunk,
            retrieval_score=0.8,
            reranker_score=0.95,
        ),
    )


def test_citation_serialization():
    source = make_source()

    answer = RAGAnswer(
        status="answered",
        claims=(
            CitedClaim(
                text="Example answer.",
                sources=(source,),
            ),
        ),
        unanswered_parts=(),
    )

    data = serialize_answer(answer).model_dump(mode="json")

    citation = data["claims"][0]["sources"][0]

    assert citation["source_id"] == "S1"
    assert citation["document_id"] == "doc_1"
    assert citation["chunk_id"] == "chunk_1"
    assert citation["text"] == "Example evidence."
    assert citation["pages"] == [2, 3]

    assert len(citation["spans"]) == 2

    first, second = citation["spans"]

    assert first["page_number"] == 2
    assert first["charspan"] == [0, 17]

    assert first["bbox"] == {
        "left": 10.0,
        "top": 100.0,
        "right": 200.0,
        "bottom": 50.0,
        "coord_origin": "BOTTOMLEFT",
    }

    assert second["page_number"] == 3
    assert second["charspan"] is None
    assert second["bbox"]["coord_origin"] == "TOPLEFT"

    assert set(citation) == {
        "source_id",
        "document_id",
        "chunk_id",
        "text",
        "pages",
        "spans",
    }


@pytest.mark.parametrize(
    "status, claim_texts, unanswered_parts",
    [
        ("answered", ("Answer",), ()),
        (
            "partially_answered",
            ("Answer",),
            ("Unanswered question",),
        ),
        (
            "insufficient_evidence",
            (),
            ("Original question",),
        ),
        (
            "conflicting_evidence",
            ("First claim", "Conflicting claim"),
            (),
        ),
    ],
)
def test_answer_status_serialization(
    status,
    claim_texts,
    unanswered_parts,
):
    source = make_source()

    answer = RAGAnswer(
        status=status,
        claims=tuple(
            CitedClaim(
                text=text,
                sources=(source,),
            )
            for text in claim_texts
        ),
        unanswered_parts=unanswered_parts,
    )

    data = serialize_answer(answer).model_dump(mode="json")

    assert data["status"] == status

    assert [
        claim["text"] for claim in data["claims"]
    ] == list(claim_texts)

    assert data["unanswered_parts"] == list(unanswered_parts)
