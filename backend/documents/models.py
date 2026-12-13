from dataclasses import dataclass
from typing import Literal


DocumentStatus = Literal[
    "processing",
    "ready",
    "failed",
    "deleted",
]


@dataclass(frozen=True, slots=True)
class DocumentRecord:
    document_id: str
    filename: str
    file_size: int
    status: DocumentStatus
    chunk_count: int | None
    created_at: str
    updated_at: str
    error_message: str | None