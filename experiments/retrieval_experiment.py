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
            collection_name="retrieval_long_experiment",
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
            "What is the maximum reimbursable accommodation cost "
            "for domestic business trips?",

            "U kom roku zaposleni mora da dostavi dokaz "
            "o završetku obuke?",

            "What is the maximum hotel reimbursement "
            "and how many weeks of parental leave are employees "
            "entitled to?",

            "What is the company's policy on employee travel to Mars?",
        ]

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



        # print("\n" + "=" * 80)
        # print("GENERATED ANSWER")
        # print("=" * 80)

        # print(f"Model: {response.model}")
        # print(f"Generation latency: {response.latency_seconds:.2f}s")
        # print(f"Usage: {response.usage}")

        # print(
        #     json.dumps(
        #         json.loads(response.content),
        #         indent=2,
        #         ensure_ascii=False,
        #     )
        # )


        # print("\n" + "=" * 80)
        # print("PREPARED CONTEXT")
        # print("=" * 80)

        # print(f"Retrieved results: {len(results)}")
        # print(f"Included sources: {len(context.sources)}")
        # print(f"Context tokens: {context.token_count}")
        # print(f"Empty context: {context.is_empty}")

        # print("\nContext text:")
        # print(context.text)

        # print("\nSource mapping:")

        # for source_id, source in context.source_map.items():
        #     chunk = source.chunk

        #     print(
        #         f"{source_id} | "
        #         f"Chunk: {chunk.chunk_index} | "
        #         f"Document: {chunk.document_id} | "
        #         f"Pages: {chunk.pages} | "
        #         f"Source spans: {len(chunk.sources)} | "
        #         f"BGE tokens: {chunk.token_count} | "
        #         f"GPT-OSS text tokens: "
        #         f"{builder.count_tokens(chunk.embedding_text)} | "
        #         f"Reranker: {source.result.reranker_score:.6f}"
        #     )


        # print(f"Query: {query}")
        # print(f"Total time: {perf_counter() - start:.2f}s")
        # print(f"Total results: {len(results)}")

        # for rank, result in enumerate(results, start=1):
        #     print(
        #         f"Rank: {rank} | "
        #         f"Chunk: {result.chunk.chunk_index} | "
        #         f"Pages: {result.chunk.pages} | "
        #         f"RRF: {result.retrieval_score:.6f} | "
        #         f"Reranker: {result.reranker_score:.6f}"
        #     )

    finally:
        client.close()


if __name__ == "__main__":
    main()