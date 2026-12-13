
from backend.api.schemas import (
    CitationResponse,
    ClaimResponse,
    QueryResponse,
    SourceSpanResponse,
)
from backend.generation.generation_models import (
    ContextSource,
    CitedClaim,
    RAGAnswer,
)


def serialize_citation(
    source: ContextSource,
) -> CitationResponse:

    chunk = source.chunk

    return CitationResponse(
        source_id=source.source_id,
        document_id=chunk.document_id,
        chunk_id=chunk.chunk_id,
        text=chunk.text,
        pages=list(chunk.pages),
        spans=[
            SourceSpanResponse.model_validate(span)
            for span in chunk.sources
        ],
    )


def serialize_claim(
    claim: CitedClaim,
) -> ClaimResponse:

    return ClaimResponse(
        text=claim.text,
        sources=[
            serialize_citation(source)
            for source in claim.sources
        ],
    )


def serialize_answer(
    answer: RAGAnswer,
) -> QueryResponse:

    return QueryResponse.model_validate({
        "status": answer.status,
        "claims": [
            serialize_claim(claim)
            for claim in answer.claims
        ],
        "unanswered_parts": list(answer.unanswered_parts),
    })
