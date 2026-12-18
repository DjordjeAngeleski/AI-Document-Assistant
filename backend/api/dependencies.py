import os
from collections.abc import AsyncGenerator, Generator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore
from backend.retrieval.retrieval_service import RetrievalService
from backend.reranking.reranker_service import RerankerService
from backend.generation.context_builder import ContextBuilder
from backend.generation.rag_service import RAGService
from backend.llm.llm_service import LLMService

from backend.config import DATABASE_PATH
from backend.documents.registry import DocumentRegistry

from backend.config import (
    UPLOAD_DIR,
    MAX_PDF_SIZE_BYTES,
    MAX_PDF_PAGES,
)
from backend.documents.storage import PDFStorage

from threading import Lock

@dataclass(frozen=True, slots=True)
class AppServices:
    parser: PDFParser
    chunker: DocumentChunker
    embedding_service: EmbeddingService
    vector_store: QdrantStore
    rag_service: RAGService
    document_registry: DocumentRegistry
    pdf_storage: PDFStorage
    indexing_lock: Lock
    document_access_lock: Lock

@contextmanager
def create_services() -> Generator[AppServices, None, None]:
    load_dotenv(PROJECT_ROOT / ".env")

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=30,
        check_compatibility=False,
    )

    try:
        vector_store = QdrantStore(
            client=client,
            collection_name=os.getenv(
                "QDRANT_COLLECTION", "rag_documents"
            ),
        )
        vector_store.ensure_collection()

        embedding_service = EmbeddingService()

        retrieval_service = RetrievalService(
            embedding_service=embedding_service,
            vector_store=vector_store,
            reranker_service=RerankerService(),
        )

        llm = LLMService()
        planned = os.getenv("RAG_PLANNING") == "1"
        rag_service = RAGService(
            retrieval_service=retrieval_service,
            context_builder=ContextBuilder(max_sources=256) if planned else ContextBuilder(),
            llm_service=llm,
            planner=llm if planned else None,
        )
        
        document_registry = DocumentRegistry(DATABASE_PATH)
        document_registry.initialize()
        document_registry.mark_interrupted_as_failed()

        pdf_storage = PDFStorage(
            upload_dir=UPLOAD_DIR,
            max_file_size=MAX_PDF_SIZE_BYTES,
            max_pages=MAX_PDF_PAGES,
        )
        pdf_storage.initialize()

        yield AppServices(
            parser=PDFParser(),
            chunker=DocumentChunker(),
            embedding_service=embedding_service,
            vector_store=vector_store,
            rag_service=rag_service,
            document_registry=document_registry,
            pdf_storage=pdf_storage,
            indexing_lock=Lock(),
            document_access_lock=Lock(),
        )

    finally:
        client.close()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    with create_services() as services:
        app.state.services = services

        try:
            yield
        finally:
            del app.state.services


def get_services(request: Request) -> AppServices:
    return request.app.state.services