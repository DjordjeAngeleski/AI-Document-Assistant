
import logging

from backend.api.dependencies import AppServices
from backend.ingestion.ingestion_pipeline import index_pdf
from uuid import UUID

logger = logging.getLogger(__name__)


def index_document(
    document_id: str,
    services: AppServices,
) -> None:

    registry = services.document_registry

    with services.indexing_lock:
        try:
            document = registry.get(document_id)

            if document is None or document.status != "processing":
                return

            pdf_path = services.pdf_storage.path_for(document_id)

            if not pdf_path.is_file():
                raise FileNotFoundError("Original PDF is missing")

            chunk_count = index_pdf(
                file_path=pdf_path,
                document_id=document_id,
                parser=services.parser,
                chunker=services.chunker,
                embedding_service=services.embedding_service,
                store=services.vector_store,
            )

            if not pdf_path.is_file():
                raise FileNotFoundError("Original PDF is missing")

            registry.mark_ready(
                document_id=document_id,
                chunk_count=chunk_count,
            )

            logger.info(
                "Document %s indexed successfully: %d chunks",
                document_id,
                chunk_count,
            )

        except Exception as exc:
            logger.error(
                "Indexing failed for document %s: %s",
                document_id,
                type(exc).__name__,
            )

            try:
                registry.mark_failed(
                    document_id=document_id,
                    error_message="Document indexing failed",
                )
            except Exception as registry_exc:
                logger.error(
                    "Unable to update document %s: %s",
                    document_id,
                    type(registry_exc).__name__,
                )
def resolve_eligible_document_ids(
    requested_ids: list[UUID] | None,
    services: AppServices,
) -> list[str]:

    ready_ids = services.document_registry.list_ready_ids()

    if requested_ids is not None:
        selected_ids = {
            str(document_id)
            for document_id in requested_ids
        }

        ready_ids = [
            document_id
            for document_id in ready_ids
            if document_id in selected_ids
        ]

    return [
        document_id
        for document_id in ready_ids
        if services.pdf_storage.path_for(document_id).is_file()
    ]


class DocumentNotFoundError(LookupError):
    pass


class DocumentBusyError(RuntimeError):
    pass


class DocumentCleanupError(RuntimeError):
    pass


def delete_document(
    document_id: str,
    services: AppServices,
) -> None:

    registry = services.document_registry

    with services.document_access_lock:
        document = registry.get(document_id)

        if document is None:
            raise DocumentNotFoundError(
                "Document not found"
            )

        if document.status == "processing":
            raise DocumentBusyError(
                "Document is currently being indexed"
            )

        registry.mark_deleted(document_id)

        try:
            services.vector_store.delete_document(
                document_id
            )

            services.pdf_storage.delete(document_id)

        except Exception as exc:
            logger.exception(
                "Document cleanup failed for %s",
                document_id,
            )

            raise DocumentCleanupError(
                "Document excluded from search, "
                "but cleanup is incomplete. Retry deletion."
            ) from exc