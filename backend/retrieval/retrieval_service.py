from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore
from backend.reranking.reranker_service import RerankerService
from backend.reranking.reranking_models import RerankedResult


MAX_QUESTION_CHARS = 1000


def validate_question(question: str) -> str:
    question = question.strip() if isinstance(question, str) else ""
    if not question:
        raise ValueError("Question cannot be empty")
    if len(question) > MAX_QUESTION_CHARS:
        raise ValueError(f"Question exceeds {MAX_QUESTION_CHARS} characters")
    return question


class RetrievalService:

    DENSE_TOP_K = 20
    BM25_TOP_K = 20
    FUSION_TOP_K = 20
    FINAL_TOP_K = 5

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: QdrantStore,
        reranker_service: RerankerService,
    ):
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.reranker_service = reranker_service

    def retrieve(
        self,
        query: str,
        document_ids: list[str] | None = None,
        top_k: int = FINAL_TOP_K,
    ) -> list[RerankedResult]:

        query = validate_question(query)

        if type(top_k) is not int or not 1 <= top_k <= self.FUSION_TOP_K:
            raise ValueError(
                f"Top k must be between 1 and {self.FUSION_TOP_K}"
            )

        if document_ids == []:
            return []

        query_embedding = self.embedding_service.embed_text(query)

        candidates = self.vector_store.search_hybrid(
            query=query,
            query_embedding=query_embedding,
            dense_top_k=self.DENSE_TOP_K,
            bm25_top_k=self.BM25_TOP_K,
            top_k=self.FUSION_TOP_K,
            document_ids=document_ids,
        )

        if not candidates:
            return []

        return self.reranker_service.rerank(
            query=query,
            candidates=candidates,
            top_k=top_k,
        )