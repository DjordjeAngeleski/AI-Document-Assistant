import sqlite3
from collections.abc import Generator
from contextlib import contextmanager, closing
from datetime import UTC, datetime
from pathlib import Path

from backend.documents.models import (
    DocumentRecord,
    DocumentStatus,
)


class DocumentRegistry:

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        with closing(
            sqlite3.connect(
                self.database_path,
                autocommit=False,
                timeout=10.0,
            )
        ) as connection:
            connection.row_factory = sqlite3.Row

            with connection:
                yield connection

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    def initialize(self) -> None:
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY NOT NULL,
                    filename TEXT NOT NULL,
                    file_size INTEGER NOT NULL CHECK (file_size > 0),
                    status TEXT NOT NULL CHECK (
                        status IN (
                            'processing', 'ready', 'failed', 'deleted'
                        )
                    ),
                    chunk_count INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error_message TEXT,

                    CHECK (
                        (
                            status = 'ready'
                            AND chunk_count IS NOT NULL
                            AND chunk_count > 0
                        )
                        OR (
                            status != 'ready'
                            AND chunk_count IS NULL
                        )
                    )
                )
            """)

    def create(
        self,
        document_id: str,
        filename: str,
        file_size: int,
    ) -> DocumentRecord:

        now = self._now()

        document = DocumentRecord(
            document_id=document_id,
            filename=filename,
            file_size=file_size,
            status="processing",
            chunk_count=None,
            created_at=now,
            updated_at=now,
            error_message=None,
        )

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO documents (
                    document_id, filename, file_size,
                    status, chunk_count, created_at,
                    updated_at, error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document.document_id,
                    document.filename,
                    document.file_size,
                    document.status,
                    document.chunk_count,
                    document.created_at,
                    document.updated_at,
                    document.error_message,
                ),
            )

        return document

    def get(self, document_id: str) -> DocumentRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM documents
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()

        return DocumentRecord(**dict(row)) if row else None

    def list_documents(self) -> list[DocumentRecord]:
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT * FROM documents
                WHERE status != 'deleted'
                ORDER BY created_at DESC, document_id
            """).fetchall()

        return [
            DocumentRecord(**dict(row))
            for row in rows
        ]

    def list_ready_ids(self) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT document_id FROM documents
                WHERE status = 'ready'
                ORDER BY document_id
            """).fetchall()

        return [row["document_id"] for row in rows]

    def _transition(
        self,
        document_id: str,
        status: DocumentStatus,
        allowed_statuses: tuple[DocumentStatus, ...],
        *,
        chunk_count: int | None = None,
        error_message: str | None = None,
    ) -> None:

        placeholders = ", ".join(
            "?" for _ in allowed_statuses
        )

        with self._connect() as connection:
            cursor = connection.execute(
                f"""
                UPDATE documents
                SET status = ?,
                    chunk_count = ?,
                    error_message = ?,
                    updated_at = ?
                WHERE document_id = ?
                AND status IN ({placeholders})
                """,
                (
                    status,
                    chunk_count,
                    error_message,
                    self._now(),
                    document_id,
                    *allowed_statuses,
                ),
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "Document does not exist or "
                    "status transition is not allowed"
                )

    def mark_ready(
        self,
        document_id: str,
        chunk_count: int,
    ) -> None:

        if type(chunk_count) is not int or chunk_count <= 0:
            raise ValueError(
                "Chunk count must be a positive integer"
            )

        self._transition(
            document_id,
            "ready",
            ("processing",),
            chunk_count=chunk_count,
        )

    def mark_failed(
        self,
        document_id: str,
        error_message: str,
    ) -> None:

        self._transition(
            document_id,
            "failed",
            ("processing",),
            error_message=error_message,
        )

    def mark_deleted(self, document_id: str) -> None:
        self._transition(
            document_id,
            "deleted",
            ("ready", "failed", "deleted"),
        )
        
    def mark_interrupted_as_failed(self) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE documents
                SET status = 'failed',
                    chunk_count = NULL,
                    error_message = ?,
                    updated_at = ?
                WHERE status = 'processing'
                """,
                (
                    "Indexing interrupted by server restart",
                    self._now(),
                ),
            )

            return cursor.rowcount