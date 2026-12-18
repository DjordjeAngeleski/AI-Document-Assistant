"""Exercise real RAG orchestration and serializers with fake external services."""
from __future__ import annotations

import json
import unittest

from evaluation.runner import execute_case

try:
    from backend.generation.context_builder import ContextBuilder
    from backend.ingestion.chunk_models import BoundingBox, Chunk, SourceSpan
    from backend.llm.llm_models import LLMResponse, LLMUsage
    from backend.reranking.reranking_models import RerankedResult
    from backend.vector_store.qdrant_store import SearchResult
except ModuleNotFoundError:
    ContextBuilder = None


@unittest.skipIf(ContextBuilder is None, "Backend dependencies not installed")
class RagWiringTests(unittest.TestCase):
    def test_real_pipeline_with_mocked_external_services(self):
        class Tokenizer:
            def encode_ordinary(self, text):
                return list(text.encode())

        context = ContextBuilder.__new__(ContextBuilder)
        context.max_sources = 5
        context.max_context_tokens = 4096
        context.tokenizer = Tokenizer()
        chunk = Chunk(
            chunk_id="chunk-one", document_id="doc-one", chunk_index=0,
            text="The limit is EUR 85.", embedding_text="The limit is EUR 85.",
            token_count=7, headings=(), captions=(),
            sources=(SourceSpan("item-1", "text", 2, BoundingBox(1, 10, 10, 1, "BOTTOMLEFT"), (0, 20)),),
        )

        class FakeEmbedding:
            def embed_text(self, text):
                assert text == "What is the limit?"
                return [0.5] * 1024

        class FakeStore:
            def search_hybrid(self, **kwargs):
                assert kwargs["document_ids"] == ["doc-one"]
                assert (kwargs["dense_top_k"], kwargs["bm25_top_k"], kwargs["top_k"]) == (20, 20, 20)
                return [SearchResult(chunk, 0.5)]

        class FakeReranker:
            def rerank(self, *, query, candidates, top_k):
                assert top_k == 5
                assert candidates[0].chunk == chunk
                return [RerankedResult(chunk, 0.5, 0.9)]

        class FakeLLM:
            def generate(self, *, system_prompt, user_prompt, response_format):
                parsed = json.loads(user_prompt)
                assert parsed["question"] == "What is the limit?"
                assert parsed["sources"][0]["id"] == "S1"
                assert "MUST_NOT_LEAK" not in user_prompt
                return LLMResponse(
                    content=json.dumps({"status": "answered", "claims": [{"text": "EUR 85", "source_ids": ["S1"]}], "unanswered_parts": []}),
                    model="fake", finish_reason="stop",
                    usage=LLMUsage(10, 5, 15, 0.5), latency_seconds=0.1,
                )

        case = {"question_id": "Q001", "document_scope": ["handbook"], "question": "What is the limit?", "expected_facts": ["MUST_NOT_LEAK"]}
        row = execute_case(case, {"handbook": "doc-one"}, FakeStore(), FakeEmbedding(), FakeReranker(), context, FakeLLM())
        self.assertIsNone(row["error"])
        self.assertEqual(row["answer"]["status"], "answered")
        self.assertEqual(row["answer"]["claims"][0]["sources"][0]["pages"], [2])
        self.assertEqual(row["trace"]["hybrid"][0]["chunk_id"], "chunk-one")
        self.assertEqual(row["trace"]["reranked"][0]["reranker_score"], 0.9)
        self.assertEqual(row["trace"]["context"]["sources"][0]["source_id"], "S1")
        self.assertEqual(row["trace"]["generation"]["usage"]["neurons"], 0.5)
        self.assertEqual(set(row["trace"]["stage_seconds"]), {"query_embedding", "hybrid", "reranked", "context", "generation"})

        class BrokenLLM:
            def generate(self, **kwargs):
                raise RuntimeError("provider failure")

        error = execute_case(case, {"handbook": "doc-one"}, FakeStore(), FakeEmbedding(), FakeReranker(), context, BrokenLLM())
        self.assertEqual(error["error"]["type"], "RuntimeError")
        self.assertIsNone(error["answer"])
        self.assertEqual(error["trace"]["context"]["sources"][0]["chunk_id"], "chunk-one")
