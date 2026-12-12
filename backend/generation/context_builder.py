
import json
from collections.abc import Sequence

import tiktoken

from backend.generation.generation_models import (
    ContextSource,
    PreparedContext,
)
from backend.reranking.reranking_models import RerankedResult


def serialize_sources(records: Sequence[tuple[str, str]]) -> str:
    return json.dumps(
        [{"id": source_id, "text": text} for source_id, text in records],
        ensure_ascii=False,
        separators=(",", ":"),
    )


class ContextBuilder:
    DEFAULT_MAX_SOURCES = 5
    DEFAULT_MAX_CONTEXT_TOKENS = 4096
    DEFAULT_ENCODING = "o200k_harmony"

    def __init__(
        self,
        max_sources: int = DEFAULT_MAX_SOURCES,
        max_context_tokens: int = DEFAULT_MAX_CONTEXT_TOKENS,
        encoding_name: str = DEFAULT_ENCODING,
    ) -> None:
        if type(max_sources) is not int or max_sources < 1:
            raise ValueError(
                "max_sources must be a positive integer"
            )

        if (
            type(max_context_tokens) is not int
            or max_context_tokens < 1
        ):
            raise ValueError(
                "max_context_tokens must be a positive integer"
            )

        self.max_sources = max_sources
        self.max_context_tokens = max_context_tokens
        self.tokenizer = tiktoken.get_encoding(encoding_name)

    def count_tokens(self, text: str) -> int:
        return len(self.tokenizer.encode_ordinary(text))

    def build(
        self,
        results: Sequence[RerankedResult],
    ) -> PreparedContext:
        sources: list[ContextSource] = []
        records: list[tuple[str, str]] = []
        evidence = ""
        seen_chunk_ids: set[str] = set()

        token_count = 0

        for result in results:
            if len(sources) >= self.max_sources:
                break

            chunk = result.chunk

            if chunk.chunk_id in seen_chunk_ids:
                continue

            seen_chunk_ids.add(chunk.chunk_id)

            text = chunk.embedding_text.strip()

            if not text or not chunk.sources:
                continue

            source_id = f"S{len(sources) + 1}"
            record = (source_id, text)
            candidate_text = serialize_sources([*records, record])

            candidate_token_count = self.count_tokens(
                candidate_text
            )

            if candidate_token_count > self.max_context_tokens:
                continue

            records.append(record)
            evidence = candidate_text

            sources.append(
                ContextSource(
                    source_id=source_id,
                    result=result,
                )
            )

            token_count = candidate_token_count

        return PreparedContext(
            text=evidence,
            sources=tuple(sources),
            token_count=token_count,
        )
