from dataclasses import dataclass

from backend.ingestion.chunk_models import Chunk


@dataclass(frozen=True, slots=True)
class RerankedResult:
    chunk: Chunk
    retrieval_score: float
    reranker_score: float