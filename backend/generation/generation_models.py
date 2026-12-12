
from dataclasses import dataclass

from backend.ingestion.chunk_models import Chunk
from backend.reranking.reranking_models import RerankedResult


@dataclass(frozen=True, slots=True)
class ContextSource:
    source_id: str
    result: RerankedResult

    @property
    def chunk(self) -> Chunk:
        return self.result.chunk


@dataclass(frozen=True, slots=True)
class PreparedContext:
    text: str
    sources: tuple[ContextSource, ...]
    token_count: int

    @property
    def source_map(self) -> dict[str, ContextSource]:
        return {
            source.source_id: source
            for source in self.sources
        }

    @property
    def is_empty(self) -> bool:
        return not self.sources


@dataclass(frozen=True, slots=True)
class CitedClaim:
    text: str
    sources: tuple[ContextSource, ...]


@dataclass(frozen=True, slots=True)
class RAGAnswer:
    status: str
    claims: tuple[CitedClaim, ...]
    unanswered_parts: tuple[str, ...]