from dataclasses import dataclass

from backend.ingestion.chunk_models import Chunk


@dataclass(frozen=True, slots=True)
class RerankedResult:
    chunk: Chunk
    retrieval_score: float | None
    reranker_score: float | None