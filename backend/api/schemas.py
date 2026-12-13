from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator
from backend.documents.models import DocumentStatus

from backend.retrieval.retrieval_service import validate_question
from uuid import UUID

class HealthResponse(BaseModel):
    status: Literal["ok"]

class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    filename: str
    file_size: int
    status: DocumentStatus
    chunk_count: int | None
    created_at: str
    updated_at: str
    error_message: str | None

class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    document_ids: list[UUID] | None = None

    @field_validator("question")
    @classmethod
    def validate_query_question(cls, value: str) -> str:
        return validate_question(value)


class BoundingBoxResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    left: float
    top: float
    right: float
    bottom: float
    coord_origin: Literal["TOPLEFT", "BOTTOMLEFT"]


class SourceSpanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_ref: str
    item_label: str
    page_number: int
    bbox: BoundingBoxResponse
    charspan: tuple[int, int] | None


class CitationResponse(BaseModel):
    source_id: str
    document_id: str
    chunk_id: str
    text: str
    pages: list[int]
    spans: list[SourceSpanResponse]


class ClaimResponse(BaseModel):
    text: str
    sources: list[CitationResponse]


class QueryResponse(BaseModel):
    status: Literal[
        "answered",
        "partially_answered",
        "insufficient_evidence",
        "conflicting_evidence",
    ]
    claims: list[ClaimResponse]
    unanswered_parts: list[str]