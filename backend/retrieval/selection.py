"""Query-time evidence selection, before the existing serialized token limit."""
import re
from itertools import zip_longest

from backend.ingestion.chunk_models import Chunk
from backend.reranking.reranking_models import RerankedResult
from backend.retrieval.planning import Plan
from backend.retrieval.retrieval_service import RetrievalService


def unique(chunks: list[Chunk]) -> list[Chunk]:
    seen = {}
    for chunk in chunks:
        seen.setdefault(chunk.chunk_id, chunk)
    return list(seen.values())


def interleave(groups: list[list[Chunk]]) -> list[Chunk]:
    return [c for row in zip_longest(*groups) for c in row if c is not None]


def global_order(ranked: list[Chunk], hybrid: list[Chunk], scope: list[Chunk],
                 section: str = "") -> list[Chunk]:
    """Prefer ranked anchors and section leads, then fill in breadth-first order."""
    def normalize(text):
        title = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s+", "", text)
        return " ".join(re.findall(r"\w+", title.casefold()))

    ordered = sorted(scope, key=lambda c: (c.document_id, c.chunk_index))
    focus = normalize(section)
    matches = [c for c in ordered if focus and any(normalize(h) == focus for h in c.headings)]
    if matches:
        ordered = matches
        ids = {c.chunk_id for c in matches}
        ranked = [c for c in ranked if c.chunk_id in ids]
        hybrid = [c for c in hybrid if c.chunk_id in ids]
    groups = {}
    for chunk in ordered or hybrid:
        key = (chunk.document_id, chunk.headings[:1] or chunk.pages[:1])
        groups.setdefault(key, []).append(chunk)
    leads = [group[0] for group in groups.values()]
    return unique(ranked + leads + hybrid + interleave(list(groups.values())))


def select(plan: Plan, ranked: list[Chunk], hybrid: list[Chunk],
           branches: list[list[Chunk]], scope: list[Chunk]) -> list[Chunk]:
    if plan.route == "global":
        return global_order(ranked, hybrid, scope, plan.section)
    if plan.route == "multi_part":
        anchors = unique(ranked + hybrid)[:8]
        # Give each part one chance before any part gets its second hit.
        first = [b[0] for b in branches if b]
        second = [b[1] for b in branches if len(b) > 1]
        return unique(first + anchors + second)
    if plan.route == "direct":
        return unique(ranked + hybrid[:2])
    return ranked


def planned_retrieval(service: RetrievalService, question: str, ids: list[str],
                      plan: Plan) -> list[RerankedResult]:
    if not ids:
        return []
    queries = [question, *plan.parts]
    vectors = service.embedding_service.embed_texts(queries)
    searches = [
        service.vector_store.search_hybrid(
            query=query, query_embedding=vector, document_ids=ids,
            dense_top_k=service.DENSE_TOP_K, bm25_top_k=service.BM25_TOP_K,
            top_k=service.FUSION_TOP_K if query == question else 2,
        )
        for query, vector in zip(queries, vectors, strict=True)
    ]
    original = searches[0]
    ranked = service.reranker_service.rerank(
        query=question, candidates=original, top_k=service.FINAL_TOP_K,
    ) if original else []
    scope = service.vector_store.scope_chunks(ids) if plan.route == "global" else []
    chunks = select(plan, [r.chunk for r in ranked], [r.chunk for r in original],
                    [[r.chunk for r in hits] for hits in searches[1:]], scope)
    known = {r.chunk.chunk_id: r for r in ranked}
    scores = {r.chunk.chunk_id: r.score for r in original}
    return [known.get(c.chunk_id) or RerankedResult(c, scores.get(c.chunk_id), None)
            for c in chunks if c.document_id in ids]
