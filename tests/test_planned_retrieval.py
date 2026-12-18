import json
from dataclasses import replace
from unittest.mock import Mock

import pytest

from backend.generation.context_builder import ContextBuilder
from backend.generation.rag_service import RAGService
from backend.ingestion.chunk_models import BoundingBox, Chunk, SourceSpan
from backend.llm.llm_models import LLMResponse, LLMUsage
from backend.llm.llm_service import LLMServiceError
from backend.reranking.reranking_models import RerankedResult
from backend.retrieval.planning import Plan, plan_query
from backend.retrieval.selection import global_order, select
from backend.vector_store.payload_serializer import chunk_to_payload
from backend.vector_store.qdrant_store import QdrantStore, SearchResult
from evaluation.runner import citation_counts, execute_case


def chunk(i, heading="Expenses"):
    text = f"Rule {i}."
    span = SourceSpan(str(i), "text", i+1, BoundingBox(1, 20, 10, 5, "BOTTOMLEFT"), None)
    return Chunk(str(i), "doc", i, text, text, 4, (heading,), (), (span,))


def response(content):
    return LLMResponse(json.dumps(content), "test", "stop", LLMUsage(5, 5, 10, 1), 0.1)


@pytest.mark.parametrize("invalid", [
    "garbage", "[]", "null",
    '{"route":"direct","parts":[],"section":"","ids":["other"]}',
    '{"route":"multi_part","parts":["a"," A "],"section":""}',
    '{"route":"multi_part","parts":["a",null],"section":""}',
    '{"route":"global","parts":[],"section":"unrelated"}',
    '{"route":"direct","parts":["x"],"section":""}',
    json.dumps(dict(route="multi_part", parts=list("abcdefghi"), section="")),
])
def test_bad_plan_falls_back(invalid):
    llm = Mock()
    llm.generate.return_value.content = invalid
    assert plan_query(llm, "Summary of expenses") is None


def test_planning_failure_uses_existing_retrieval_and_empty_scope_skips_planning():
    planner, retrieval = Mock(), Mock()
    planner.generate.side_effect = LLMServiceError("unavailable")
    retrieval.retrieve.return_value = []
    rag = RAGService(retrieval, ContextBuilder(), Mock(), planner=planner)
    assert rag.answer("Tax?", ["doc"]).status == "insufficient_evidence"
    retrieval.retrieve.assert_called_once_with(query="Tax?", document_ids=["doc"])
    assert rag.answer("Tax?", []).status == "insufficient_evidence"
    with pytest.raises(ValueError):
        rag.answer("x" * 1001, ["doc"])
    planner.generate.assert_called_once()


def test_multipart_scoped_batch_original_prompt_citations_and_traces():
    question = "What are the rules for travel and parking in 2026?"
    parts = ["travel in 2026", "parking in 2026"]
    llm, store, embedding, reranker = Mock(), Mock(), Mock(), Mock()
    llm.generate.side_effect = [
        response(dict(route="multi_part", parts=parts, section="")),
        response(dict(status="answered", claims=[dict(text="Rule 2.", source_ids=["S2"])],
                      unanswered_parts=[])),
    ]
    embedding.embed_texts.return_value = [[1.], [2.], [3.]]
    store.search_hybrid.side_effect = [
        [SearchResult(chunk(i), .3) for i in indices] for indices in ([0, 1], [1, 0], [2, 0])
    ]
    reranker.rerank.return_value = [RerankedResult(chunk(0), .3, .4)]
    case = dict(question_id="fixture", document_scope=["chosen"], question=question,
                expected_route="SECRET_LABEL")
    row = execute_case(case, {"chosen": "doc"}, store, embedding, reranker,
                       ContextBuilder(max_sources=256), llm, planned=True)
    assert row["error"] is None
    embedding.embed_texts.assert_called_once_with([question, *parts])
    assert [call.kwargs["query"] for call in store.search_hybrid.call_args_list] == [question, *parts]
    assert all(call.kwargs["document_ids"] == ["doc"] for call in store.search_hybrid.call_args_list)
    assert reranker.rerank.call_count == 1
    assert len(row["trace"]["branches"]) == 2
    assert row["trace"]["hybrid"][0]["chunk_id"] == "0"
    assert row["trace"]["planning"]["usage"]["neurons"] == 1
    planning, final = [json.loads(c.kwargs["user_prompt"]) for c in llm.generate.call_args_list]
    assert planning == {"question": question}
    assert final["question"] == question
    assert [r["text"] for r in final["sources"]] == ["Rule 1.", "Rule 2.", "Rule 0."]
    citation = row["answer"]["claims"][0]["sources"][0]
    assert citation["chunk_id"] == "2" and citation["spans"][0]["page_number"] == 3
    catalog = {"2": dict(chunk_id="2", **chunk_to_payload(chunk(2)))}
    args = (row["answer"], row["trace"]["context"], catalog, {"doc"})
    assert citation_counts(*args)["verified"] == 1
    citation["spans"][0]["page_number"] = 42
    assert citation_counts(*args)["verified"] == 0


def test_global_section_and_document_coverage():
    a, b, c = chunk(0), chunk(1), chunk(2, "2. Travel")
    assert global_order([a], [a, b], [b, c, a]) == [a, c, b]
    assert global_order([a], [a, b], [b, c, a], "Travel") == [c]
    assert global_order([a], [a, b, c], []) == [a, c, b]
    assert select(Plan("multi_hop"), [a], [b], [], []) == [a]
    assert select(Plan("direct"), [a], [a, b, c], [], []) == [a, b]


def test_scroll_never_uses_partial_or_unselected_scope():
    client = Mock()
    store = QdrantStore(client)
    assert store.scope_chunks([]) == []
    client.scroll.assert_not_called()
    points = [Mock(id=c.chunk_id, payload=chunk_to_payload(c))
              for c in [chunk(1), replace(chunk(2), document_id="other")]]
    client.scroll.return_value = (points, None)
    assert store.scope_chunks(["doc"]) == [chunk(1)]
    assert client.scroll.call_args.kwargs["scroll_filter"].must[0].match.any == ["doc"]
    client.scroll.return_value = (points, 0)
    assert store.scope_chunks(["doc"]) == []
