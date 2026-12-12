import os
import json

from backend.generation.prompt_builder import build_prompts
from backend.llm.llm_service import LLMService
from backend.generation.response_parser import (
    RESPONSE_FORMAT,
    parse_response,
)

from dotenv import load_dotenv
from qdrant_client import QdrantClient

from backend.config import PROJECT_ROOT
from backend.embeddings.embedding_service import EmbeddingService
from backend.vector_store.qdrant_store import QdrantStore

from backend.reranking.reranker_service import RerankerService
from time import perf_counter

from backend.retrieval.retrieval_service import RetrievalService
from backend.generation.context_builder import ContextBuilder

from backend.generation.rag_service import RAGService
from qdrant_client import models

def main():
    load_dotenv(PROJECT_ROOT / ".env")

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=30,
    )

    try:
        store = QdrantStore(
            client=client,
            collection_name="retrieval_long_experiment_v2",
        )

        store.ensure_collection()

        embedding_service = EmbeddingService()
        reranker_service = RerankerService()

        
        retrieval_service = RetrievalService(
        embedding_service=embedding_service,
        vector_store=store,
        reranker_service=reranker_service,
        )
                
        rag_service = RAGService(
            retrieval_service=retrieval_service,
            context_builder=ContextBuilder(),
            llm_service=LLMService(),
        )

        questions = [
            "What is the full title of the handbook?",

            "Who approves a training course costing EUR 750 "
            "and when must proof of completion be submitted?",

            "What is the maximum reimbursable accommodation cost "
            "for domestic business trips?",

            "U kom roku zaposleni mora da dostavi dokaz "
            "o završetku obuke?",

            "What is the maximum hotel reimbursement "
            "and how many weeks of parental leave are employees "
            "entitled to?",

            "What is the company's policy on employee travel to Mars?",
        ]
        
        points, _ = client.scroll(
            collection_name=store.collection_name,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(
                            value="test-long-mixed-topics"
                        ),
                    ),
                    models.FieldCondition(
                        key="chunk_index",
                        match=models.MatchValue(value=0),
                    ),
                ]
            ),
            limit=2,
            with_payload=True,
            with_vectors=False,
        )

        print("\nCHUNK 0 IN QDRANT:")

        for point in points:
            print(point.payload)

        question = "What is the full title of the handbook?"

        results = store.search_hybrid(
            query=question,
            query_embedding=embedding_service.embed_text(question),
            document_ids=["test-long-mixed-topics"],
            top_k=20,
        )

        print("\nHYBRID RETRIEVAL:")

        for rank, result in enumerate(results, start=1):
            print(
                f"Rank: {rank} | "
                f"Chunk: {result.chunk.chunk_index} | "
                f"Score: {result.score:.6f}"
                + (" <-- TITLE" if result.chunk.chunk_index == 0 else "")
            )

        return


        for question in questions:
            start = perf_counter()
            answer = rag_service.answer(question)

            print("\n" + "=" * 80)
            print(f"Question: {question}")
            print(f"Latency: {perf_counter() - start:.2f}s")
            print(f"Status: {answer.status}")

            for claim in answer.claims:
                print(f"\nClaim: {claim.text}")

                for source in claim.sources:
                    print(
                        f"  [{source.source_id}] "
                        f"Pages: {source.chunk.pages} | "
                        f"Chunk: {source.chunk.chunk_index}"
                    )

            print(f"Unanswered parts: {answer.unanswered_parts}")


        # Empty document selection
        answer = rag_service.answer(
            questions[0],
            document_ids=[],
        )

        assert answer.status == "insufficient_evidence"
        assert not answer.claims

        print("\nEmpty document selection: PASS")

    finally:
        client.close()


if __name__ == "__main__":
    main()