import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.vector_store.qdrant_store import QdrantStore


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

        print("Chunks before:", store.count_chunks())

        store.ensure_collection()

        print("Chunks after:", store.count_chunks())

        info = client.get_collection(store.collection_name)

        print("\nPayload indexes:")

        for field, index in info.payload_schema.items():
            print(f"\n{field}:")
            print(index.model_dump_json(indent=4))

        query = "EUR"

        results = store.search_bm25(
            query=query,
            top_k=5,
            document_ids=["test-long-mixed-topics"],
        )

        print(f"\nQuery: {query}")

        for rank, result in enumerate(results, start=1):
            print(f"\nRank: {rank}")
            print(f"Score: {result.score:.6f}")
            print(f"Pages: {result.chunk.pages}")
            print(f"Headings: {result.chunk.headings}")
            print(f"Text:\n{result.chunk.embedding_text}")
    finally:
        client.close()


if __name__ == "__main__":
    main()