
import pytest

from backend.documents.registry import DocumentRegistry


@pytest.fixture
def registry(tmp_path):
    registry = DocumentRegistry(tmp_path / "documents.db")
    registry.initialize()
    return registry


def test_create_and_persistence(registry):
    document = registry.create(
        document_id="doc_a",
        filename="handbook.pdf",
        file_size=1024,
    )

    assert document.status == "processing"
    assert document.chunk_count is None
    assert registry.get("doc_a") == document
    assert registry.get("unknown") is None
    assert registry.list_ready_ids() == []

    reopened = DocumentRegistry(registry.database_path)
    reopened.initialize()

    assert reopened.get("doc_a") == document


def test_ready_document_eligibility(registry):
    for document_id in (
        "ready_doc",
        "processing_doc",
        "failed_doc",
        "deleted_doc",
        "unconfirmed_doc",
    ):
        registry.create(
            document_id,
            f"{document_id}.pdf",
            1024,
        )

    registry.mark_ready("ready_doc", 78)
    registry.mark_failed("failed_doc", "Indexing failed")

    registry.mark_ready("deleted_doc", 10)
    registry.mark_deleted("deleted_doc")

    registry.mark_failed(
        "unconfirmed_doc",
        "Qdrant operation unconfirmed",
    )

    assert registry.list_ready_ids() == ["ready_doc"]
    assert registry.get("ready_doc").chunk_count == 78

    assert len(registry.list_documents()) == 4

    registry.mark_deleted("ready_doc")

    assert registry.list_ready_ids() == []


def test_invalid_status_transitions(registry):
    registry.create("doc_a", "sample.pdf", 1024)

    with pytest.raises(ValueError):
        registry.mark_ready("doc_a", 0)

    with pytest.raises(ValueError):
        registry.mark_deleted("doc_a")

    registry.mark_failed("doc_a", "Indexing failed")

    with pytest.raises(ValueError):
        registry.mark_ready("doc_a", 10)

    registry.mark_deleted("doc_a")

    with pytest.raises(ValueError):
        registry.mark_ready("doc_a", 10)

    assert registry.get("doc_a").status == "deleted"
    assert registry.list_ready_ids() == []


def test_unknown_document_transition(registry):
    with pytest.raises(ValueError):
        registry.mark_ready("unknown", 10)


def test_interrupted_indexing(registry):
    registry.create("doc_a", "sample.pdf", 1024)
    registry.create("doc_b", "handbook.pdf", 2048)

    registry.mark_ready("doc_b", 78)

    assert registry.mark_interrupted_as_failed() == 1

    assert registry.get("doc_a").status == "failed"
    assert registry.get("doc_b").status == "ready"
    assert registry.list_ready_ids() == ["doc_b"]

    assert registry.mark_interrupted_as_failed() == 0