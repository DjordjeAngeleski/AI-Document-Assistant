from pathlib import Path

from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore


def index_pdf(
    file_path: str | Path,
    document_id: str,
    parser: PDFParser,
    chunker: DocumentChunker,
    embedding_service: EmbeddingService,
    store: QdrantStore,
) -> int:
    
    doc = parser.parse(file_path)
    chunks = chunker.chunk(doc, document_id)
    if chunks is None:
        raise ValueError("No chunks in document")
    
    to_embed = [chunk.embedding_text for chunk in chunks]
    
    embeddings = embedding_service.embed_texts(to_embed)

    store.upsert_chunks(chunks, embeddings)

    return len(chunks)