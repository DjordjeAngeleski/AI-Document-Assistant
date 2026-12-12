import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore

from backend.reranking.reranker_service import RerankerService
from time import perf_counter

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

        queries = [
            "custodian",
            "EUR 600",
            (
                "Who approves a training course costing EUR 750 "
                "and when must proof of completion be submitted?"
            ),
            "Who authorizes professional development expenses?",
            "Ko odobrava troškove obuke zaposlenih?",
            "zzqnonexistentxyz",
        ]

        document_ids = ["test-long-mixed-topics"]

        for query in queries:
            query_embedding = embedding_service.embed_text(query)

            hybrid_results = store.search_hybrid(
                query=query,
                query_embedding=query_embedding,
                document_ids=document_ids,
            )

            start = perf_counter()

            reranked_results = reranker_service.rerank(
                query=query,
                candidates=hybrid_results,
                top_k=5,
            )

            elapsed = perf_counter() - start

            print(f"\n{'=' * 80}")
            print(f"Query: {query}")
            print(f"Reranking time: {elapsed:.2f}s")

            print("\nHybrid Search")

            for rank, result in enumerate(
                hybrid_results[:5], start=1
            ):
                chunk = result.chunk

                marker = (
                    " <-- TARGET"
                    if "The standard training allowance is EUR 600" in chunk.text
                    and query != "zzqnonexistentxyz"
                    else ""
                )

                print(
                    f"Rank: {rank} | "
                    f"RRF: {result.score:.6f} | "
                    f"Pages: {chunk.pages} | "
                    f"Chunk: {chunk.chunk_index}"
                    f"{marker}"
                )

            print("\nHybrid + Reranking")

            for rank, result in enumerate(
                reranked_results, start=1
            ):
                chunk = result.chunk

                marker = (
                    " <-- TARGET"
                    if "The standard training allowance is EUR 600" in chunk.text
                    and query != "zzqnonexistentxyz"
                    else ""
                )

                print(
                    f"Rank: {rank} | "
                    f"RRF: {result.retrieval_score:.6f} | "
                    f"Reranker: {result.reranker_score:.6f} | "
                    f"Pages: {chunk.pages} | "
                    f"Chunk: {chunk.chunk_index}"
                    f"{marker}"
                )

    finally:
        client.close()


if __name__ == "__main__":
    main()