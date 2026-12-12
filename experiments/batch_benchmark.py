import time
from itertools import cycle, islice

from backend.config import PROJECT_ROOT
from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.embeddings.embedding_service import (
    EmbeddingService,
    EmbeddingServiceError,
)


BATCH_SIZES = [64]


def main() -> None:
    parser = PDFParser()
    chunker = DocumentChunker()
    service = EmbeddingService(timeout=30)

    document = parser.parse(
        PROJECT_ROOT / "tests/fixtures/long_mixed_topics.pdf"
    )

    chunks = chunker.chunk(
        document=document,
        document_id="batch-benchmark",
    )

    if not chunks:
        raise RuntimeError("No chunks generated")

    benchmark_chunks = list(
        islice(cycle(chunks), max(BATCH_SIZES))
    )

    print(f"Original chunks: {len(chunks)}")

    for batch_size in BATCH_SIZES:

        batch = benchmark_chunks[:batch_size]
        texts = [chunk.embedding_text for chunk in batch]
        total_tokens = sum(chunk.token_count for chunk in batch)
        max_tokens = max(chunk.token_count for chunk in batch)

        print(f"Longest chunk: {max_tokens}")
        print(f"Padded tokens: {batch_size * max_tokens}")
        print(f"Padded tokens with special tokens: {batch_size * (max_tokens + 2)}")


        print(f"\n{'=' * 60}")
        print(f"Batch size: {batch_size}")
        print(f"Estimated tokens: {total_tokens}")

        start = time.perf_counter()

        try:
            embeddings = service.embed_texts(texts)

        except EmbeddingServiceError as exc:
            elapsed = time.perf_counter() - start

            print("Status: FAILED")
            print(f"Error: {exc}")
            print(f"Execution time: {elapsed:.3f}s")

            cause_response = getattr(
                exc.__cause__, "response", None
            )

            if cause_response is not None:
                print(f"Response body: {cause_response.text}")
                if cause_response.status_code in (401, 403, 429):
                    break

            continue

        elapsed = time.perf_counter() - start

        print("Status: SUCCESS")
        print(f"Embeddings: {len(embeddings)}")
        print(f"Dimensions: {len(embeddings[0])}")
        print(f"Execution time: {elapsed:.3f}s")
        print(f"Throughput: {len(embeddings) / elapsed:.2f} embeddings/s")
        print(f"Time per embedding: {elapsed / len(embeddings) * 1000:.2f} ms")


if __name__ == "__main__":
    main()
