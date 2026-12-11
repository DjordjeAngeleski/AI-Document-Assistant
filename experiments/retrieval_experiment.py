import os
import time

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.ingestion.ingestion_pipeline import index_pdf
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=30,
        prefer_grpc=False,
    )

    try:
        store = QdrantStore(
            client=client,
            collection_name="retrieval_long_experiment",
        )

        store.ensure_collection()

        embedding_service = EmbeddingService()
        document_id = "test-long-mixed-topics"

        if store.count_chunks(document_id) == 0:
            start = time.perf_counter()

            count = index_pdf(
                file_path=PROJECT_ROOT / "tests/fixtures/long_mixed_topics.pdf",
                document_id=document_id,
                parser=PDFParser(),
                chunker=DocumentChunker(),
                embedding_service=embedding_service,
                store=store,
            )

            elapsed = time.perf_counter() - start

            print(f"Indexed chunks: {count}")
            print(f"Indexing time: {elapsed:.2f} s")
        else:
            print("Document already indexed. Skipping ingestion.")

        print(f"Stored chunks: {store.count_chunks(document_id)}")

        queries = [
        # 1. Semantic paraphrasing
        "A vendor emails us new payment details. "
        "How can we verify that the request is genuine, "
        "and what happens if we cannot contact them?",

        # 2. Exception handling
        "An employee needs to visit a customer tomorrow "
        "because a machine unexpectedly stopped working. "
        "Can the normal travel notice period be waived?",

        # 3. Numerical reasoning
        "An employee drives 240 kilometers in their own vehicle "
        "and pays EUR 12 for parking. "
        "How much can they claim if they have the parking receipt?",

        # 4. Conditional retrieval
        "A supplier agreement expired eight years ago "
        "but is subject to an ongoing legal hold. "
        "Can the company destroy the document?",

        # 5. Similar topics
        "A customer declines a repair estimate after "
        "an out-of-warranty device has been inspected. "
        "Does the customer still owe any money?",

        # 6. Multilingual retrieval
        "Sta zaposleni treba da uradi ako od kuce "
        "ne moze da uspostavi bezbednu vezu sa internim sistemom?",

        # 7. Numerical and conditional retrieval
        "A company vehicle was serviced eight months ago "
        "but has since traveled 16000 kilometers. "
        "Is another service already required?",

        # 8. Contextual retrieval
        "A failed overnight backup succeeds on the second attempt. "
        "Can the engineer omit the initial failure from the records?",

        # 9. Long paragraph retrieval
        "An employee completes a professional course costing EUR 750. "
        "Whose approval is required and when must proof "
        "of completion be submitted?",

        # 10. Multi-hop retrieval
        "Compare the reporting deadline for a cybersecurity incident "
        "with the acknowledgement deadline and update frequency "
        "for a critical customer service outage.",

        # 11. Multi-hop retrieval
        "How does the verification procedure for changing a supplier's "
        "bank account differ from changing an employee's payroll account?",

        # 12. Multi-hop retrieval and exception handling
        "An employee attends an approved training course "
        "and books domestic accommodation costing EUR 110 per night. "
        "Is accommodation automatically covered by the training allowance, "
        "and who must approve the additional accommodation cost?",
        ]
        
        query_embeddings = embedding_service.embed_texts(queries)

        for query, query_embedding in zip(
            queries, query_embeddings, strict=True
        ):
            start = time.perf_counter()

            results = store.search(
                query_embedding=query_embedding,
                top_k=5,
            )

            elapsed = time.perf_counter() - start

            print(f"\n{'=' * 80}")
            print(f"Query: {query}")
            print(f"Search time: {elapsed * 1000:.2f} ms")

            for rank, result in enumerate(results, start=1):
                print(f"\nRank: {rank}")
                print(f"Similarity: {result.score:.6f}")
                print(f"Chunk index: {result.chunk.chunk_index}")
                print(f"Pages: {result.chunk.pages}")
                print(f"Text:\n{result.chunk.embedding_text}")

    finally:
        client.close()


if __name__ == "__main__":
    main()