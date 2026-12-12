from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker


def main() -> None:
    parser = PDFParser()
    chunker = DocumentChunker()

    document = parser.parse("tests/fixtures/multipage.pdf")

    chunks = chunker.chunk(
        document=document,
        document_id="test-multipage",
    )

    for chunk in chunks:
        print(f"\n{'=' * 60}")
        print(f"ID: {chunk.chunk_id}")
        print(f"Index: {chunk.chunk_index}")
        print(f"Pages: {chunk.pages}")
        print(f"Tokens: {chunk.token_count}")
        print(f"Text:\n{chunk.embedding_text}")
        print(f"Sources: {chunk.sources}")

    print(f"\nTotal chunks: {len(chunks)}")


if __name__ == "__main__":
    main()
