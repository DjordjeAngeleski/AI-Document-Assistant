from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.api import dependencies
from backend.documents.registry import DocumentRegistry
from backend.documents.storage import PDFStorage
from backend.main import app

from threading import Lock

from backend.documents import document_service

@pytest.fixture
def upload_api(tmp_path, monkeypatch):
    registry = DocumentRegistry(tmp_path / "documents.db")
    registry.initialize()

    storage = PDFStorage(
        upload_dir=tmp_path / "uploads",
        max_file_size=1024 * 1024,
        max_pages=500,
    )
    storage.initialize()

    monkeypatch.setattr(
        document_service,
        "index_pdf",
        lambda **kwargs: 78,
    )

    @contextmanager
    def fake_create_services():
        yield SimpleNamespace(
            document_registry=registry,
            pdf_storage=storage,
            parser=object(),
            chunker=object(),
            embedding_service=object(),
            vector_store=object(),
            indexing_lock=Lock(),
        )

    monkeypatch.setattr(
        dependencies,
        "create_services",
        fake_create_services,
    )

    with TestClient(app) as client:
        yield client, registry, storage


def test_successful_upload(upload_api):
    client, registry, storage = upload_api

    pdf_path = (
        Path(__file__).parent / "fixtures" / "simple.pdf"
    )
    content = pdf_path.read_bytes()

    response = client.post(
        "/documents",
        files={
            "file": ("sample.pdf", content, "application/pdf")
        },
    )

    assert response.status_code == 202

    data = response.json()
    document_id = data["document_id"]

    assert data["status"] == "processing"
    assert data["chunk_count"] is None
    assert data["file_size"] == len(content)

    assert storage.path_for(document_id).read_bytes() == content
    document = registry.get(document_id)

    assert document is not None
    assert document.status == "ready"
    assert document.chunk_count == 78
    assert registry.list_ready_ids() == [document_id]


@pytest.mark.parametrize(
    "filename, content, expected_status",
    [
        ("sample.txt", b"hello", 415),
        ("sample.pdf", b"not a PDF", 400),
        ("sample.pdf", b"", 400),
        ("sample.pdf", b"%PDF-1.7\ninvalid", 400),
        ("sample.pdf", b"x" * (1024 * 1024 + 1), 413),
    ],
)
def test_invalid_upload(
    upload_api,
    filename,
    content,
    expected_status,
):
    client, registry, storage = upload_api

    response = client.post(
        "/documents",
        files={
            "file": (filename, content, "application/pdf")
        },
    )

    assert response.status_code == expected_status
    assert registry.list_documents() == []
    assert list(storage.upload_dir.iterdir()) == []


def test_failed_indexing(upload_api, monkeypatch):
    client, registry, storage = upload_api

    def failing_index(**kwargs):
        raise RuntimeError(
            "Qdrant operation completion unconfirmed"
        )

    monkeypatch.setattr(
        document_service,
        "index_pdf",
        failing_index,
    )

    pdf_path = (
        Path(__file__).parent / "fixtures" / "simple.pdf"
    )

    response = client.post(
        "/documents",
        files={
            "file": (
                "sample.pdf",
                pdf_path.read_bytes(),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 202

    document_id = response.json()["document_id"]
    document = registry.get(document_id)

    assert document is not None
    assert document.status == "failed"
    assert document.chunk_count is None
    assert document.error_message is not None

    assert registry.list_ready_ids() == []
    assert storage.path_for(document_id).is_file()

    status_response = client.get(
        f"/documents/{document_id}"
    )

    assert status_response.status_code == 200
    assert status_response.json()["status"] == "failed"


