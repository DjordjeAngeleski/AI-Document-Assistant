import logging
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from backend.api.dependencies import AppServices, get_services
from backend.api.schemas import QueryRequest
from backend.documents.document_service import resolve_eligible_document_ids
from backend.generation.generation_models import RAGAnswer
from backend.generation.response_parser import ResponseValidationError
from backend.embeddings.embedding_service import EmbeddingServiceError
from backend.reranking.reranker_service import RerankerServiceError
from backend.llm.llm_service import LLMServiceError

from backend.api.schemas import QueryRequest, QueryResponse
from backend.api.serializers import serialize_answer

from qdrant_client.http.exceptions import (
    UnexpectedResponse,
    ResponseHandlingException,
)


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Query"])


@router.post("/query", response_model=QueryResponse)
def query_documents(
    body: QueryRequest,
    services: Annotated[AppServices, Depends(get_services)],
) -> QueryResponse:

    with services.document_access_lock:
        try:
            document_ids = resolve_eligible_document_ids(
                requested_ids=body.document_ids,
                services=services,
            )

        except (sqlite3.Error, OSError, ValueError) as exc:
            logger.exception("Document eligibility resolution failed")

            raise HTTPException(
                status_code=503,
                detail="Unable to establish document eligibility",
            ) from exc

        try:
            answer = services.rag_service.answer(
                question=body.question,
                document_ids=document_ids,
            )

            return serialize_answer(answer)

        except (
            EmbeddingServiceError,
            RerankerServiceError,
            LLMServiceError,
            ResponseValidationError,
        ) as exc:
            logger.error(
                "RAG request failed: %s",
                type(exc).__name__,
            )

            raise HTTPException(
                status_code=502,
                detail="Unable to generate an answer",
            ) from exc
        
        except (UnexpectedResponse, ResponseHandlingException) as exc:
            logger.error(
                "Vector database request failed: %s",
                type(exc).__name__,
            )

            raise HTTPException(
                status_code=503,
                detail="Vector database unavailable",
            ) from exc

        except Exception as exc:
            logger.exception("Unexpected query failure")

            raise HTTPException(
                status_code=500,
                detail="Internal query processing error",
            ) from exc