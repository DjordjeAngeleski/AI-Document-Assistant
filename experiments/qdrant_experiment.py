import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.vector_store.qdrant_store import QdrantStore


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=10,
        prefer_grpc=False,
    )

    try:
        store = QdrantStore(client=client)
        store.ensure_collection()
        collection_info = client.get_collection(
            collection_name=store.collection_name
        )

        print(collection_info.payload_schema)
        print(client.get_collections())
    finally:
        client.close()

if __name__ == "__main__":
    main()