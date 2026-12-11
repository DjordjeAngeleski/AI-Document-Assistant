import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore

from backend.reranking.reranker_service import RerankerService
from time import perf_counter

from backend.retrieval.retrieval_service import RetrievalService


def main():
    load_dotenv(PROJECT_ROOT / ".env")

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=30,
    )

    try:
        store = QdrantStore(
            client=client,
            collection_name="retrieval_long_experiment",
        )

        store.ensure_collection()

        embedding_service = EmbeddingService()
        reranker_service = RerankerService()

        
        retrieval_service = RetrievalService(
        embedding_service=embedding_service,
        vector_store=store,
        reranker_service=reranker_service,
        )
        
        query = (
            "Who approves a training course costing EUR 750 "
            "and when must proof of completion be submitted?"
        )

        start = perf_counter()

        results = retrieval_service.retrieve(
            query=query,
            document_ids=["test-long-mixed-topics"],
        )

        print(f"Query: {query}")
        print(f"Total time: {perf_counter() - start:.2f}s")
        print(f"Total results: {len(results)}")

        for rank, result in enumerate(results, start=1):
            print(
                f"Rank: {rank} | "
                f"Chunk: {result.chunk.chunk_index} | "
                f"Pages: {result.chunk.pages} | "
                f"RRF: {result.retrieval_score:.6f} | "
                f"Reranker: {result.reranker_score:.6f}"
            )

    finally:
        client.close()


if __name__ == "__main__":
    main()