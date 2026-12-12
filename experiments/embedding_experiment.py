import os
import time

import requests
from dotenv import load_dotenv

from backend.config import PROJECT_ROOT
import numpy as np

from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.embeddings.embedding_service import EmbeddingService


def cosine_similarity(a, b):
    return float(
        np.dot(a, b) /
        (np.linalg.norm(a) * np.linalg.norm(b))
    )


def semantic_search(
    query_embedding: np.ndarray,
    document_embeddings: np.ndarray,
    top_k: int = 3,
) -> list[tuple[int, float]]:

    if top_k <= 0:
        raise ValueError("top_k must be positive")

    scores = [
        cosine_similarity(query_embedding, embedding)
        for embedding in document_embeddings
    ]

    ranked_indices = np.argsort(scores)[::-1][:top_k]

    return [
        (int(index), scores[index])
        for index in ranked_indices
    ]


def main() -> None:
    parser = PDFParser()
    chunker = DocumentChunker()

    document = parser.parse(
        PROJECT_ROOT / "tests/fixtures/multipage.pdf"
    )

    chunks = chunker.chunk(
        document=document,
        document_id="test-multipage",
    )

    queries = [
        "What is the maximum hotel reimbursement for employees?",
        "U kom roku zaposleni moraju prijaviti bezbednosni incident?",
        "Who approves purchases above 2500 euros?",
        "How long are supplier contracts retained?",
        "What is the capital of France?",
    ]

    texts = [chunk.embedding_text for chunk in chunks] + queries

    embedding_service = EmbeddingService()

    start = time.perf_counter()

    embeddings = np.asarray(
        embedding_service.embed_texts(texts),
        dtype=np.float64,
    )

    elapsed = time.perf_counter() - start

    document_embeddings = embeddings[:len(chunks)]
    query_embeddings = embeddings[len(chunks):]

    for query, query_embedding in zip(
        queries, query_embeddings, strict=True
    ):
        start = time.perf_counter()

        results = semantic_search(
            query_embedding,
            document_embeddings,
            top_k=3,
        )

        search_time = time.perf_counter() - start

        print(f"\n{'=' * 80}")
        print(f"Query: {query}")
        print(f"Search time: {search_time * 1000:.3f} ms")

        for rank, (index, score) in enumerate(results, start=1):
            chunk = chunks[index]

            print(f"\nRank: {rank}")
            print(f"Similarity: {score:.6f}")
            print(f"Chunk index: {chunk.chunk_index}")
            print(f"Pages: {chunk.pages}")
            print(f"Text:\n{chunk.embedding_text}")


if __name__ == "__main__":
    main()
