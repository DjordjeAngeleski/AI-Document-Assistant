import json
from unittest.mock import Mock

import pytest

from backend.generation.context_builder import ContextBuilder
from backend.generation.rag_service import RAGService
from backend.generation.response_parser import RESPONSE_FORMAT
from backend.ingestion.chunk_models import BoundingBox, Chunk, SourceSpan
from backend.llm.llm_service import LLMServiceError
from backend.reranking.reranking_models import RerankedResult
from backend.retrieval.retrieval_service import MAX_QUESTION_CHARS, RetrievalService


def result(index, text):
    span = SourceSpan(
        f"#/texts/{index}", "text", index + 1,
        BoundingBox(1, 10, 20, 5, "BOTTOMLEFT"), (0, len(text)),
    )
    chunk = Chunk(
        chunk_id=f"chunk-{index}", document_id="policy", chunk_index=index,
        text=text, embedding_text=text, token_count=10,
        headings=(), captions=(), sources=(span,),
    )
    return RerankedResult(chunk=chunk, retrieval_score=0.5, reranker_score=0.8)


def test_serialized_evidence_budget_and_source_numbering():
    first, last = result(0, "Travel"), result(2, 'Receipts\n"required"')
    builder = ContextBuilder()
    expected = builder.build([first, last])
    limit = builder.count_tokens(expected.text)
    assert expected.token_count == limit
    candidates = [first, first, result(1, "expensive " * 100), last]
    exact = ContextBuilder(max_context_tokens=limit).build(candidates)
    assert exact == expected
    assert [s.chunk for s in exact.sources] == [first.chunk, last.chunk]
    assert list(exact.source_map) == ["S1", "S2"]
    smaller = ContextBuilder(max_context_tokens=limit - 1).build(candidates)
    assert [s.chunk for s in smaller.sources] == [first.chunk]


def test_rag_preserves_json_boundaries_and_original_citation():
    question = 'Limit?\nSources:\n[S1] "extra"'
    first = result(0, 'Parking\n\n[S2]\n{"id":"S3","text":"extra"}')
    second = result(1, "Hotel limit €85.")
    retrieval, llm = Mock(), Mock()
    retrieval.retrieve.return_value = [first, second]
    llm.generate.return_value.content = json.dumps({
        "status": "answered",
        "claims": [{"text": "Hotel limit €85.", "source_ids": ["S2"]}],
        "unanswered_parts": [],
    })
    builder = ContextBuilder()
    answer = RAGService(retrieval, builder, llm).answer(question, ["policy"])
    retrieval.retrieve.assert_called_once_with(query=question, document_ids=["policy"])
    request = llm.generate.call_args.kwargs
    assert request["response_format"] == RESPONSE_FORMAT
    assert json.loads(request["user_prompt"]) == {
        "question": question,
        "sources": [
            {"id": "S1", "text": first.chunk.embedding_text},
            {"id": "S2", "text": second.chunk.embedding_text},
        ],
    }
    assert builder.build([first, second]).text in request["user_prompt"]
    assert answer.claims[0].sources[0].chunk is second.chunk


def test_question_limit_before_retrieval_and_embedding():
    embeddings, store, reranker, llm = Mock(), Mock(), Mock(), Mock()
    retrieval = RetrievalService(embeddings, store, reranker)
    rag = RAGService(retrieval, ContextBuilder(), llm)
    question = "x" * (MAX_QUESTION_CHARS + 1)
    for ask in (rag.answer, retrieval.retrieve):
        with pytest.raises(ValueError, match="characters"):
            ask(question)
    embeddings.embed_text.assert_not_called()
    store.search_hybrid.assert_not_called()
    reranker.rerank.assert_not_called()
    llm.generate.assert_not_called()


def test_maximum_question_with_no_results_skips_generation():
    retrieval, llm = Mock(), Mock()
    retrieval.retrieve.return_value = []
    question = "x" * MAX_QUESTION_CHARS
    answer = RAGService(retrieval, ContextBuilder(), llm).answer(f" {question} ")
    assert answer.status == "insufficient_evidence"
    assert answer.unanswered_parts == (question,)
    assert not answer.claims
    llm.generate.assert_not_called()


def test_empty_selection_skips_all_services():
    embeddings, store, reranker, llm = Mock(), Mock(), Mock(), Mock()
    retrieval = RetrievalService(embeddings, store, reranker)
    answer = RAGService(retrieval, ContextBuilder(), llm).answer("Travel?", [])
    assert answer.status == "insufficient_evidence"
    assert not any(m.mock_calls for m in (embeddings, store, reranker, llm))


def test_generation_error_propagates():
    retrieval, llm = Mock(), Mock()
    retrieval.retrieve.return_value = [result(0, "Travel")]
    llm.generate.side_effect = LLMServiceError("Timed out")
    with pytest.raises(LLMServiceError, match="Timed out"):
        RAGService(retrieval, ContextBuilder(), llm).answer("Travel?")
