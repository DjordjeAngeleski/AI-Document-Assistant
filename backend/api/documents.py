
import logging
import sqlite3
from pathlib import PurePosixPath
from typing import Annotated
from uuid import uuid4, UUID


from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
    Response,
)

from backend.api.dependencies import AppServices, get_services
from backend.api.schemas import DocumentResponse
from backend.documents.storage import (
    FileTooLargeError,
    InvalidPDFError,
)

from backend.config import MAX_PDF_SIZE_BYTES

from fastapi import BackgroundTasks
from backend.documents.document_service import (
    index_document,
    delete_document,
    DocumentNotFoundError,
    DocumentBusyError,
    DocumentCleanupError,
)

from urllib.parse import quote

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
    max_body_size=MAX_PDF_SIZE_BYTES + 1024 * 1024,
)


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def upload_document(
    file: Annotated[UploadFile, File()],
    services: Annotated[AppServices, Depends(get_services)],
    background_tasks: BackgroundTasks,
) -> DocumentResponse:

    filename = PurePosixPath(
        (file.filename or "").replace("\\", "/")
    ).name

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=415,
            detail="Only PDF files are supported",
        )

    storage = services.pdf_storage

    if file.size is not None and file.size > storage.max_file_size:
        raise HTTPException(
            status_code=413,
            detail="PDF exceeds the maximum file size",
        )

    document_id = str(uuid4())

    try:
        file_size = storage.save(
            document_id=document_id,
            source=file.file,
        )

    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=413,
            detail=str(exc),
        ) from exc

    except InvalidPDFError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("PDF storage failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to store document",
        ) from exc

    try:
        document = services.document_registry.create(
            document_id=document_id,
            filename=filename,
            file_size=file_size,
        )

    except sqlite3.Error as exc:
        logger.exception("Document registration failed")

        try:
            storage.delete(document_id)
        except OSError:
            logger.exception("PDF cleanup failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to register document",
        ) from exc

    background_tasks.add_task(
        index_document,
        document_id,
        services,
    )
    return DocumentResponse.model_validate(document)

@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
def get_document(
    document_id: UUID,
    services: Annotated[AppServices, Depends(get_services)],
) -> DocumentResponse:

    try:
        document = services.document_registry.get(
            str(document_id)
        )
    except sqlite3.Error as exc:
        logger.exception("Unable to list documents")

        raise HTTPException(
            status_code=503,
            detail="Document registry unavailable",
        ) from exc

    if document is None or document.status == "deleted":
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return DocumentResponse.model_validate(document)

@router.get("", response_model=list[DocumentResponse])
def list_documents(
    services: Annotated[AppServices, Depends(get_services)],
) -> list[DocumentResponse]:

    try:
        documents = services.document_registry.list_documents()

    except sqlite3.Error as exc:
        logger.exception("Unable to list documents")

        raise HTTPException(
            status_code=503,
            detail="Document registry unavailable",
        ) from exc

    return [
        DocumentResponse.model_validate(document)
        for document in documents
    ]


@router.get(
    "/{document_id}/file",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/pdf": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                }
            },
            "description": "Original PDF document",
        }
    },
)
def get_document_file(
    document_id: UUID,
    services: Annotated[AppServices, Depends(get_services)],
) -> Response:

    with services.document_access_lock:
        try:
            document = services.document_registry.get(
                str(document_id)
            )

            if document is None or document.status == "deleted":
                raise HTTPException(
                    status_code=404,
                    detail="Document not found",
                )

            path = services.pdf_storage.path_for(
                str(document_id)
            )

            with path.open("rb") as file:
                content = file.read(
                    services.pdf_storage.max_file_size + 1
                )

            if len(content) != document.file_size:
                raise HTTPException(
                    status_code=500,
                    detail="Stored PDF size mismatch",
                )

            if len(content) > services.pdf_storage.max_file_size:
                raise HTTPException(
                    status_code=500,
                    detail="Stored PDF exceeds size limit",
                )

        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Original PDF not found",
            ) from exc

        except (sqlite3.Error, OSError) as exc:
            logger.exception("Unable to retrieve PDF")

            raise HTTPException(
                status_code=503,
                detail="Unable to retrieve PDF",
            ) from exc

    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f"inline; filename*=UTF-8''"
                f"{quote(document.filename, safe='')}"
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )




@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def remove_document(
    document_id: UUID,
    services: Annotated[AppServices, Depends(get_services)],
) -> Response:

    try:
        delete_document(
            document_id=str(document_id),
            services=services,
        )

    except DocumentNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except DocumentBusyError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except DocumentCleanupError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        logger.exception("Document registry unavailable")

        raise HTTPException(
            status_code=503,
            detail="Document registry unavailable",
        ) from exc

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )