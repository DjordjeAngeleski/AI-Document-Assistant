
import os
from time import perf_counter

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.ingestion.ingestion_pipeline import index_pdf
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore


COLLECTION_NAME = "retrieval_long_experiment_v2"
DOCUMENT_ID = "test-long-mixed-topics"

PDF_PATH = (
    PROJECT_ROOT
    / "tests"
    / "fixtures"
    / "long_mixed_topics.pdf"
)


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=30,
    )

    try:
        if client.collection_exists(COLLECTION_NAME):
            raise RuntimeError(
                f"Collection {COLLECTION_NAME} already exists. "
                "Inspect it before running migration again."
            )

        store = QdrantStore(
            client=client,
            collection_name=COLLECTION_NAME,
        )

        store.ensure_collection()

        start = perf_counter()

        indexed_count = index_pdf(
            file_path=PDF_PATH,
            document_id=DOCUMENT_ID,
            parser=PDFParser(),
            chunker=DocumentChunker(),
            embedding_service=EmbeddingService(),
            store=store,
        )

        stored_count = client.count(
            collection_name=COLLECTION_NAME,
            exact=True,
        ).count

        print(f"Collection: {COLLECTION_NAME}")
        print(f"Indexed chunks: {indexed_count}")
        print(f"Stored points: {stored_count}")
        print(f"Elapsed: {perf_counter() - start:.2f}s")

        if indexed_count != 78 or stored_count != 78:
            raise RuntimeError("Unexpected chunk or point count")

        print("Migration: PASS")

    finally:
        client.close()


if __name__ == "__main__":
    main()
