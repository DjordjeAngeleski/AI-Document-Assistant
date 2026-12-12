from pathlib import Path
from uuid import UUID

import pytest

from backend.ingestion.pdf_parser import PDFParser
from backend.ingestion.document_chunker import DocumentChunker
from backend.ingestion.chunk_models import Chunk, SourceSpan, BoundingBox


FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def parser():
    return PDFParser()


@pytest.fixture(scope="module")
def chunker():
    return DocumentChunker()


@pytest.fixture(scope="module")
def multipage_document(parser):
    return parser.parse(FIXTURES_DIR / "multipage.pdf")


@pytest.fixture(scope="module")
def multipage_chunks(chunker, multipage_document):
    return chunker.chunk(
        document=multipage_document,
        document_id="test-multipage",
    )

def test_basic_chunking(multipage_chunks):
    assert len(multipage_chunks) > 0

    for chunk in multipage_chunks:
        assert isinstance(chunk, Chunk)
        assert chunk.text.strip()
        assert chunk.embedding_text.strip()
        assert chunk.document_id == "test-multipage"

def test_token_limit(chunker, multipage_chunks):
    for chunk in multipage_chunks:
        assert 0 < chunk.token_count <= chunker.max_tokens

        assert chunk.token_count == chunker.tokenizer.count_tokens(
            chunk.embedding_text
        )

def test_chunk_indexing(multipage_chunks):
    indices = [chunk.chunk_index for chunk in multipage_chunks]

    assert indices == list(range(len(multipage_chunks)))


def test_chunk_ids(multipage_chunks):
    ids = [chunk.chunk_id for chunk in multipage_chunks]

    assert len(ids) == len(set(ids))

    for chunk_id in ids:
        assert UUID(chunk_id).version == 5

def test_stable_chunk_ids(
    chunker,
    multipage_document,
    multipage_chunks,
):
    repeated_chunks = chunker.chunk(
        document=multipage_document,
        document_id="test-multipage",
    )

    original_ids = [chunk.chunk_id for chunk in multipage_chunks]
    repeated_ids = [chunk.chunk_id for chunk in repeated_chunks]

    assert original_ids == repeated_ids


def test_document_isolation(
    chunker,
    multipage_document,
    multipage_chunks,
):
    other_chunks = chunker.chunk(
        document=multipage_document,
        document_id="another-document",
    )

    original_ids = {chunk.chunk_id for chunk in multipage_chunks}
    other_ids = {chunk.chunk_id for chunk in other_chunks}

    assert original_ids.isdisjoint(other_ids)


def test_source_metadata(multipage_chunks):
    for chunk in multipage_chunks:
        assert chunk.sources

        for source in chunk.sources:
            assert isinstance(source, SourceSpan)
            assert isinstance(source.bbox, BoundingBox)

            assert source.item_ref
            assert source.item_label
            assert source.page_number >= 1

            bbox = source.bbox

            assert bbox.left < bbox.right
            assert bbox.coord_origin in ("TOPLEFT", "BOTTOMLEFT")

            if bbox.coord_origin == "TOPLEFT":
                assert bbox.top < bbox.bottom
            else:
                assert bbox.top > bbox.bottom

            if source.charspan is not None:
                start, end = source.charspan
                assert 0 <= start <= end

def test_page_metadata(multipage_chunks):
    all_pages = set()

    for chunk in multipage_chunks:
        expected_pages = tuple(
            sorted({source.page_number for source in chunk.sources})
        )

        assert chunk.pages == expected_pages
        all_pages.update(chunk.pages)

    assert all_pages == {1, 2, 3, 4, 5}


def test_table_chunking(parser, chunker):
    document = parser.parse(FIXTURES_DIR / "table.pdf")
    chunks = chunker.chunk(document, "test-table")

    table_chunks = [
        chunk
        for chunk in chunks
        if any(
            source.item_label == "table"
            for source in chunk.sources
        )
    ]

    assert table_chunks

    table_text = "\n".join(chunk.text for chunk in table_chunks)

    rows = {
        tuple(cell.strip() for cell in line.strip().strip("|").split("|"))
        for line in table_text.splitlines()
        if line.strip().startswith("|")
    }

    expected_rows = {
        ("EQ-101", "Laptop stand", "12", "35.00", "420.00"),
        ("EQ-102", "USB-C hub", "8", "49.50", "396.00"),
        ("EQ-103", "Office monitor", "5", "180.00", "900.00"),
        ("EQ-104", "Wireless mouse", "20", "18.00", "360.00"),
        ("EQ-105", "Headset", "10", "42.00", "420.00"),
        ("", "Grand total", "55", "", "2496.00"),
    }

    assert expected_rows.issubset(rows)


def test_multipage_chunk(parser, chunker):
    document = parser.parse(
        FIXTURES_DIR / "long_mixed_topics.pdf"
    )

    chunks = chunker.chunk(document, "test-long-document")

    title = document.texts[0]
    heading = chunks[0]
    assert "Internal Operations Handbook" in heading.text
    assert heading.text == heading.embedding_text == title.text
    assert heading.pages == (1,)
    assert heading.sources[0].item_ref == title.self_ref
    assert heading.sources[0].charspan == tuple(title.prov[0].charspan)
    assert heading.sources[0].bbox.left == title.prov[0].bbox.l
    assert any(
        chunk.pages == (4, 5)
        and "transferred between offices" in chunk.text
        for chunk in chunks
    )


def test_empty_page(parser, chunker):
    document = parser.parse(FIXTURES_DIR / "empty_page.pdf")

    chunks = chunker.chunk(document, "test-empty-page")

    pages = {
        page
        for chunk in chunks
        for page in chunk.pages
    }

    assert pages == {1, 3}


@pytest.mark.parametrize("max_tokens", [0, -1, -512])
def test_invalid_token_limit(max_tokens):
    with pytest.raises(ValueError, match="max_tokens must be positive"):
        DocumentChunker(max_tokens=max_tokens)

@pytest.mark.parametrize("document_id", ["", " ", "   "])
def test_invalid_document_id(
    chunker,
    multipage_document,
    document_id,
):
    with pytest.raises(ValueError, match="document_id must not be empty"):
        chunker.chunk(multipage_document, document_id)