from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class BoundingBox:
    left: float
    top: float
    right: float
    bottom: float
    coord_origin: Literal["TOPLEFT", "BOTTOMLEFT"]

@dataclass(frozen=True, slots=True)
class SourceSpan:
    item_ref: str
    item_label: str
    page_number: int
    bbox: BoundingBox
    charspan: tuple[int, int] | None

@dataclass(frozen=True, slots=True)
class Chunk:
    chunk_id: str
    document_id: str
    chunk_index: int
    text: str
    embedding_text: str
    token_count: int
    headings: tuple[str, ...]
    captions: tuple[str, ...]
    sources: tuple[SourceSpan, ...]

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(
            sorted({source.page_number for source in self.sources})
        )