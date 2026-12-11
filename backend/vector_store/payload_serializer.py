import json
from dataclasses import asdict
from backend.ingestion.chunk_models import (
    Chunk,
    SourceSpan,
    BoundingBox,
)


def chunk_to_payload(chunk: Chunk) -> dict:
    payload = asdict(chunk)
    payload.pop("chunk_id")
    payload["pages"] = chunk.pages
    return json.loads(json.dumps(payload))

def payload_to_chunk(chunk_id: str, payload: dict) -> Chunk:
    sources = []

    for source in payload["sources"]:
        bbox = BoundingBox(**source["bbox"])
        charspan = (
            tuple(source["charspan"])
            if source["charspan"] is not None
            else None
        )
        sources.append(
            SourceSpan(
                item_ref=source["item_ref"],
                item_label=source["item_label"],
                page_number=source["page_number"],
                bbox=bbox,
                charspan=charspan,
            )
        )

    return Chunk(
        chunk_id=chunk_id,
        document_id=payload["document_id"],
        chunk_index=payload["chunk_index"],
        text=payload["text"],
        embedding_text=payload["embedding_text"],
        token_count=payload["token_count"],
        headings=tuple(payload["headings"]),
        captions=tuple(payload["captions"]),
        sources=tuple(sources),
    )


    # chunk_id: str
    #     document_id: str
    #     chunk_index: int
    #     text: str
    #     embedding_text: str
    #     token_count: int
    #     headings: tuple[str, ...]
    #     captions: tuple[str, ...]
    #     sources: tuple[SourceSpan, ...]
    
    #     @property
    #     def pages(self) -> tuple[int, ...]:
    #         return tuple(
    #             sorted({source.page_number for source in self.sources})
    #         )