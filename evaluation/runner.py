"""Phase 08 evaluation CLI. Never import live services until a live command runs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from time import perf_counter
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from evaluation.metrics import evidence_metrics, percentile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "evaluation" / "phase08_evaluation.json"
DEFAULT_INDEX = ROOT / "evaluation" / "artifacts" / "baseline_index"
STATUSES = {"answered", "partially_answered", "insufficient_evidence", "conflicting_evidence"}
ROUTES = {"factual", "multi_part", "multi_hop", "global"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_new_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def digest_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest_json(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def backend_fingerprint() -> str:
    return digest_json({str(path.relative_to(ROOT)): digest_file(path) for path in sorted((ROOT / "backend").rglob("*.py"))})


def git_revision() -> dict[str, Any]:
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True))
        return {"commit": commit, "tracked_files_dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "tracked_files_dirty": None}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load_dataset(path: Path) -> dict:
    dataset = read_json(path)
    require(dataset.get("schema_version") == "1.0", "Unsupported dataset schema")
    docs = dataset["documents"]
    require(set(docs) == {"handbook", "tracemonkey", "field_reference"}, "Unexpected document keys")
    seen = set()
    for case in dataset["questions"]:
        qid = case["question_id"]
        require(qid not in seen, f"Duplicate question ID {qid}")
        seen.add(qid)
        question = case["question"]
        require(isinstance(question, str) and 0 < len(question.strip()) <= 1000, f"Invalid question {qid}")
        scope = case["document_scope"]
        require(bool(scope) and len(scope) == len(set(scope)) and set(scope) <= set(docs), f"Invalid scope {qid}")
        require(case["split"] in {"development", "holdout"}, f"Invalid split {qid}")
        require(case["expected_status"] in STATUSES and case["expected_route"] in ROUTES, f"Invalid labels {qid}")
        facts = case["expected_facts"]
        require(bool(facts) == (case["expected_status"] != "insufficient_evidence"), f"Invalid facts {qid}")
        require(len({f["fact_id"] for f in facts}) == len(facts), f"Duplicate facts {qid}")
        for fact in facts:
            require(bool(fact["evidence"]), f"Missing reference for {qid}/{fact['fact_id']}")
            for ref in fact["evidence"]:
                key = ref["document_key"]
                page = ref["page"]
                require(key in scope and type(page) is int and 1 <= page <= docs[key]["pages"], f"Invalid evidence page {qid}")
    require(bool(seen), "Empty dataset")
    return dataset


def source_paths(dataset: dict, path: Path) -> dict[str, Path]:
    docs = dataset["documents"]
    paths = {
        "handbook": ROOT / "tests" / "fixtures" / docs["handbook"]["filename"],
        "tracemonkey": path.parent / "documents" / docs["tracemonkey"]["filename"],
        "field_reference": path.parent / "documents" / docs["field_reference"]["filename"],
    }
    for key, pdf in paths.items():
        require(pdf.is_file(), f"Missing PDF: {pdf}")
        require(digest_file(pdf) == docs[key]["sha256"], f"SHA-256 mismatch: {pdf.name}")
    return paths


def guard_collection(name: str) -> None:
    production = os.getenv("QDRANT_COLLECTION", "rag_documents").strip() or "rag_documents"
    require(bool(re.fullmatch(r"rag_eval_[a-z0-9_]{1,64}", name)), "Use a dedicated collection named rag_eval_<name>")
    require(name != production, "Evaluation collection must not equal application collection")


def connect():
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient

    load_dotenv(ROOT / ".env")
    return QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=30,
        check_compatibility=False,
    )


def catalog_from_store(store) -> list[dict]:
    from backend.vector_store.payload_serializer import payload_to_chunk, chunk_to_payload

    output = []
    offset = None
    while True:
        records, offset = store.client.scroll(
            collection_name=store.collection_name,
            limit=128,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for record in records:
            require(record.payload is not None, "Missing Qdrant payload")
            chunk = payload_to_chunk(str(record.id), record.payload)
            output.append({"chunk_id": chunk.chunk_id, **chunk_to_payload(chunk)})
        if offset is None:
            break
    output.sort(key=lambda chunk: (chunk["document_id"], chunk["chunk_index"], chunk["chunk_id"]))
    require(len({row["chunk_id"] for row in output}) == len(output), "Duplicate index chunks")
    return output


def annotation_template(dataset: dict, catalog: list[dict], manifest: dict) -> dict:
    """Suggestions only: shared page does not imply relevance."""
    document_ids = manifest["document_ids"]
    annotations = {}
    for case in dataset["questions"]:
        facts = {}
        for fact in case["expected_facts"]:
            wanted = {(document_ids[ref["document_key"]], ref["page"]) for ref in fact["evidence"]}
            candidates = [
                {"chunk_id": c["chunk_id"], "document_id": c["document_id"], "chunk_index": c["chunk_index"], "pages": c["pages"]}
                for c in catalog
                if any((c["document_id"], page) in wanted for page in c["pages"])
            ]
            facts[fact["fact_id"]] = {
                "expected_fact": fact["answer"],
                "references": fact["evidence"],
                "support_sets": [],
                "candidate_chunks": candidates,
            }
        annotations[case["question_id"]] = facts
    return {"dataset_sha256": manifest["dataset_sha256"], "catalog_sha256": manifest["catalog_sha256"], "questions": annotations}


def prepare(args) -> None:
    from backend.embeddings.embedding_service import EmbeddingService
    from backend.ingestion.document_chunker import DocumentChunker
    from backend.ingestion.ingestion_pipeline import index_pdf
    from backend.ingestion.pdf_parser import PDFParser
    from backend.vector_store.qdrant_store import QdrantStore
    from dotenv import load_dotenv

    dataset = load_dataset(args.dataset)
    paths = source_paths(dataset, args.dataset)
    load_dotenv(ROOT / ".env")
    guard_collection(args.collection)
    require(not args.index_dir.exists(), f"Index directory already exists: {args.index_dir}")
    ids = {
        key: str(uuid5(NAMESPACE_URL, f"{dataset['dataset_id']}:{key}:{meta['sha256']}"))
        for key, meta in dataset["documents"].items()
    }
    client = connect()
    try:
        require(not client.collection_exists(args.collection), "Collection already exists; choose a new unique name. No existing collection will be changed.")
        parser, chunker, embedding = PDFParser(), DocumentChunker(), EmbeddingService()
        args.index_dir.mkdir(parents=True, exist_ok=False)
        store = QdrantStore(client=client, collection_name=args.collection)
        store.ensure_collection()
        counts = {}
        for key, pdf in paths.items():
            start = perf_counter()
            count = index_pdf(pdf, ids[key], parser, chunker, embedding, store)
            require(count > 0 and store.count_chunks(ids[key]) == count, f"Unconfirmed document {key}")
            counts[key] = count
            print(f"{key}: {count} chunks, {perf_counter() - start:.2f}s")

        catalog = catalog_from_store(store)
        actual = Counter(row["document_id"] for row in catalog)
        require(actual == Counter({ids[key]: count for key, count in counts.items()}), "Unexpected point contents")
        require(store.count_chunks() == len(catalog), "Collection count mismatch")
        manifest = {
            "prepared_at": now(),
            "collection": args.collection,
            "dataset_id": dataset["dataset_id"],
            "dataset_sha256": digest_file(args.dataset),
            "document_ids": ids,
            "document_hashes": {key: meta["sha256"] for key, meta in dataset["documents"].items()},
            "chunk_counts": counts,
            "catalog_sha256": digest_json(catalog),
            "embedding_model": EmbeddingService.MODEL,
            "chunk_max_tokens": chunker.max_tokens,
            "git": git_revision(),
            "backend_sha256": backend_fingerprint(),
        }
        write_new_json(args.index_dir / "chunk_catalog.json", catalog)
        write_new_json(args.index_dir / "evidence_map.json", annotation_template(dataset, catalog, manifest))
        # Written last: no manifest => failed/unconfirmed index must not be queried.
        write_new_json(args.index_dir / "index_manifest.json", manifest)
        print(f"Prepared isolated index: {args.index_dir}")
    finally:
        client.close()


class Observer:
    """Transparent synchronous decorator: records outputs without extra API calls."""
    def __init__(self, service: Any, hooks: dict[str, tuple[str, Callable[[Any], Any]]], trace: dict):
        self.service = service
        self.hooks = hooks
        self.trace = trace

    def __getattr__(self, name: str) -> Any:
        target = getattr(self.service, name)
        if name not in self.hooks:
            return target
        stage, encode = self.hooks[name]

        def observed(*args, **kwargs):
            start = perf_counter()
            try:
                result = target(*args, **kwargs)
            finally:
                times = self.trace["stage_seconds"]
                times[stage] = times.get(stage, 0) + perf_counter() - start
            if stage == "hybrid" and "branches" in self.trace and self.trace.get("primary_recorded"):
                self.trace["branches"].append(encode(result))
            else:
                self.trace[stage] = encode(result)
                if stage == "hybrid" and "branches" in self.trace:
                    self.trace["primary_recorded"] = True
            return result

        return observed


def rank_rows(results) -> list[dict]:
    rows = []
    for rank, result in enumerate(results, 1):
        row = {
            "rank": rank,
            "chunk_id": result.chunk.chunk_id,
            "document_id": result.chunk.document_id,
            "chunk_index": result.chunk.chunk_index,
            "pages": list(result.chunk.pages),
        }
        if hasattr(result, "score"):
            row["score"] = result.score
        if hasattr(result, "reranker_score"):
            row["reranker_score"] = result.reranker_score
            row["retrieval_score"] = result.retrieval_score
        rows.append(row)
    return rows


def context_row(context) -> dict:
    return {
        "token_count": context.token_count,
        "serialized_evidence": context.text,
        "sources": [
            {"source_id": source.source_id, "chunk_id": source.chunk.chunk_id, "document_id": source.chunk.document_id, "pages": list(source.chunk.pages)}
            for source in context.sources
        ],
    }


def execute_case(case: dict, document_ids: dict[str, str], store, embedding, reranker, context, llm, *, planned=False) -> dict:
    from backend.api.serializers import serialize_answer
    from backend.generation.rag_service import RAGService
    from backend.retrieval.retrieval_service import RetrievalService

    trace = {"stage_seconds": {}, "hybrid": [], "reranked": [], "context": None, "generation": None}
    result = {"kind": "case", "question_id": case["question_id"], "trace": trace, "answer": None, "error": None}
    ids = [document_ids[key] for key in case["document_scope"]]
    planner = None
    if planned:
        trace.update(branches=[], planning=None)
        planner = Observer(llm, {"generate": ("planning", asdict)}, trace)
    retrieval = RetrievalService(
        embedding_service=Observer(embedding, {
            "embed_text": ("query_embedding", lambda v: {"dimensions": len(v)}),
            "embed_texts": ("query_embedding", lambda vs: {"count": len(vs)}),
        }, trace),
        vector_store=Observer(store, {
            "search_hybrid": ("hybrid", rank_rows),
            "scope_chunks": ("scope", lambda chunks: {"count": len(chunks)}),
        }, trace),
        reranker_service=Observer(reranker, {"rerank": ("reranked", rank_rows)}, trace),
    )
    service = RAGService(
        retrieval_service=retrieval,
        context_builder=Observer(context, {"build": ("context", context_row)}, trace),
        llm_service=Observer(llm, {"generate": ("generation", asdict)}, trace),
        planner=planner,
    )
    start = perf_counter()
    try:
        # No labels, expected facts, or document keys are given to the LLM.
        answer = service.answer(question=case["question"], document_ids=ids)
        result["answer"] = serialize_answer(answer).model_dump(mode="json")
    except Exception as exc:
        # Do not log provider response bodies, secrets, or convert failure to abstention.
        result["error"] = {"type": type(exc).__name__}
    result["elapsed_seconds"] = perf_counter() - start
    return result


def append_record(stream, value: dict) -> None:
    stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n")
    stream.flush()


def run(args) -> int:
    from backend.embeddings.embedding_service import EmbeddingService
    from backend.generation.context_builder import ContextBuilder
    from backend.llm.llm_service import LLMService
    from backend.reranking.reranker_service import RerankerService
    from backend.retrieval.retrieval_service import RetrievalService
    from backend.vector_store.qdrant_store import QdrantStore
    from dotenv import load_dotenv

    dataset = load_dataset(args.dataset)
    source_paths(dataset, args.dataset)
    manifest = read_json(args.index_dir / "index_manifest.json")
    require(manifest["dataset_sha256"] == digest_file(args.dataset), "Dataset differs from prepared index")
    load_dotenv(ROOT / ".env")
    guard_collection(manifest["collection"])
    cases = [case for case in dataset["questions"] if case["split"] == args.split]
    if args.question_id:
        cases = [case for case in cases if case["question_id"] in args.question_id]
        require(len(cases) == len(set(args.question_id)), "Unknown case or wrong split")
    if args.limit is not None:
        require(args.limit > 0, "Limit must be positive")
        cases = cases[:args.limit]
    require(bool(cases), "No selected questions")
    require(not args.output.exists(), "Output already exists; choose another filename")
    client = connect()
    try:
        require(client.collection_exists(manifest["collection"]), "Prepared collection missing")
        store = QdrantStore(client=client, collection_name=manifest["collection"])
        catalog = catalog_from_store(store)
        require(digest_json(catalog) == manifest["catalog_sha256"], "Index payload changed; refuse comparison")
        require(store.count_chunks() == len(catalog), "Index count changed")
        counts = Counter(c["document_id"] for c in catalog)
        require(counts == Counter({manifest["document_ids"][key]: n for key, n in manifest["chunk_counts"].items()}), "Document counts changed")
        embedding, reranker, context = EmbeddingService(), RerankerService(), ContextBuilder()
        llm = LLMService(model=LLMService.DEFAULT_MODEL)
        settings = {
            "dense_top_k": RetrievalService.DENSE_TOP_K,
            "bm25_top_k": RetrievalService.BM25_TOP_K,
            "fusion_top_k": RetrievalService.FUSION_TOP_K,
            "final_top_k": RetrievalService.FINAL_TOP_K,
            "max_sources": context.max_sources,
            "max_context_tokens": context.max_context_tokens,
            "embedding_model": EmbeddingService.MODEL,
            "reranker_model": RerankerService.MODEL,
            "generation_model": llm.model,
            "rrf_k": 2,
            "temperature": LLMService.DEFAULT_TEMPERATURE,
            "max_completion_tokens": LLMService.DEFAULT_MAX_TOKENS,
        }
        require(
            (settings["dense_top_k"], settings["bm25_top_k"], settings["fusion_top_k"], settings["final_top_k"], settings["max_sources"], settings["max_context_tokens"])
            == (20, 20, 20, 5, 5, 4096),
            "Baseline configuration changed",
        )
        require((settings["embedding_model"], settings["reranker_model"], settings["generation_model"], settings["temperature"], settings["max_completion_tokens"]) == ("@cf/baai/bge-m3", "@cf/baai/bge-reranker-base", "@cf/openai/gpt-oss-120b", 0.1, 2048), "Baseline model configuration changed")
        require(settings["embedding_model"] == manifest["embedding_model"], "Embedding model changed")
        planned = args.variant == "planned"
        if planned:
            context.max_sources = 256
            settings.update(variant="planned", max_sources=context.max_sources,
                            planner_model=llm.model, planner_max_tokens=512,
                            original_pool=8, max_parts=8, hits_per_part=2)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            append_record(stream, {"kind": "run", "started_at": now(), "split": args.split, "settings": settings, "git": git_revision(), "backend_sha256": backend_fingerprint(), "dataset_sha256": manifest["dataset_sha256"], "catalog_sha256": manifest["catalog_sha256"], "planned_question_ids": [case["question_id"] for case in cases]})
            neurons = 0.0
            for i, case in enumerate(cases, 1):
                record = execute_case(case, manifest["document_ids"], store, embedding, reranker, context, llm, planned=planned)
                for stage in ("planning", "generation"):
                    response = record["trace"].get(stage)
                    if response:
                        neurons += response["usage"].get("neurons") or 0
                append_record(stream, record)
                status = record["answer"]["status"] if record["answer"] else f"ERROR {record['error']['type']}"
                print(f"[{i}/{len(cases)}] {case['question_id']}: {status}, {record['elapsed_seconds']:.2f}s, reported LLM neurons so far: {neurons:.1f}", flush=True)
                if planned and record["trace"]["planning"] is None:
                    print("Planning request failed. Stopped after fallback to protect quota.", file=sys.stderr)
                    return 1
                if record["error"]:
                    print("Stopped after an error; saved partial results. Inspect locally before spending more quota.", file=sys.stderr)
                    return 1
        return 0
    finally:
        client.close()


def load_support(case: dict, annotations: dict, catalog: dict[str, dict], document_ids: dict) -> list[list[list[str]]] | None:
    """Return support sets only once every required fact is annotated; never infer from pages."""
    if not case["expected_facts"]:
        return None
    labels = annotations.get(case["question_id"], {})
    allowed = {document_ids[key] for key in case["document_scope"]}
    output = []
    for fact in case["expected_facts"]:
        alternatives = labels.get(fact["fact_id"], {}).get("support_sets", [])
        if not alternatives:
            return None
        require(isinstance(alternatives, list), "support_sets must be a list")
        for group in alternatives:
            require(isinstance(group, list) and bool(group) and all(isinstance(cid, str) for cid in group), "Invalid support set")
            require(len(group) == len(set(group)), "Duplicate chunk in support set")
            require(all(cid in catalog and catalog[cid]["document_id"] in allowed for cid in group), "Unknown or out-of-scope support chunk")
        output.append(alternatives)
    return output


def citation_counts(answer, context, catalog, allowed):
    """Check identity and PDF geometry independently of semantic support."""
    packed = {s["source_id"]: s for s in context["sources"] if "source_id" in s}
    counts = Counter(claims=0, uncited=0, citations=0, verified=0)
    for claim in answer.get("claims", []):
        counts["claims"] += 1
        counts["uncited"] += int(not claim["sources"])
        for ref in claim["sources"]:
            counts["citations"] += 1
            source = packed.get(ref["source_id"])
            chunk = catalog.get(ref["chunk_id"])
            if (source and chunk and ref["document_id"] in allowed
                    and all(ref[k] == source[k] == chunk[k] for k in ("document_id", "chunk_id", "pages"))
                    and ref["text"] == chunk["text"] and ref["spans"] == chunk["sources"]):
                counts["verified"] += 1
    return counts


def score(args) -> int:
    dataset = load_dataset(args.dataset)
    records = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    require(bool(records) and records[0]["kind"] == "run", "Missing run header")
    header, rows = records[0], records[1:]
    require(header["dataset_sha256"] == digest_file(args.dataset), "Dataset differs from run")
    require(all(row["kind"] == "case" for row in rows), "Unexpected run record")
    qids = [row["question_id"] for row in rows]
    require(len(qids) == len(set(qids)) and qids == header["planned_question_ids"][:len(qids)], "Invalid or duplicated case records")
    cases = {case["question_id"]: case for case in dataset["questions"]}
    manifest = read_json(args.index_dir / "index_manifest.json")
    catalog_list = read_json(args.index_dir / "chunk_catalog.json")
    annotations = read_json(args.index_dir / "evidence_map.json")
    require(digest_json(catalog_list) == manifest["catalog_sha256"] == header["catalog_sha256"] == annotations["catalog_sha256"], "Evidence map or catalog belongs to another index")
    require(manifest["dataset_sha256"] == header["dataset_sha256"] == annotations["dataset_sha256"], "Evidence map belongs to another dataset")
    catalog = {chunk["chunk_id"]: chunk for chunk in catalog_list}
    scores = []
    citations = Counter()
    context_tokens = []
    for row in rows:
        case = cases[row["question_id"]]
        answered = row["answer"]
        expected = case["expected_status"]
        item = {"question_id": row["question_id"], "bucket": case["bucket"], "expected_status": expected, "actual_status": answered["status"] if answered else None, "status_correct": answered["status"] == expected if answered else None, "elapsed_seconds": row["elapsed_seconds"], "error": row["error"], "retrieval": None}
        if answered:
            context = row["trace"]["context"]
            allowed = {manifest["document_ids"][key] for key in case["document_scope"]}
            citations.update(citation_counts(answered, context, catalog, allowed))
            if "token_count" in context:
                context_tokens.append(context["token_count"])
            support = load_support(case, annotations["questions"], catalog, manifest["document_ids"])
            if support is not None:
                trace = row["trace"]
                require(trace["context"] is not None, "Missing recorded context")
                by_stage = {
                    "hybrid": ([x["chunk_id"] for x in trace["hybrid"]], [1, 3, 5, 10, 20]),
                    "reranked": ([x["chunk_id"] for x in trace["reranked"]], [1, 3, 5]),
                }
                item["retrieval"] = {
                    f"{stage}@{k}": evidence_metrics(ids, support, k)
                    for stage, (ids, ks) in by_stage.items()
                    for k in ks
                }
                packed_ids = [x["chunk_id"] for x in trace["context"]["sources"]]
                item["retrieval"]["packed_context"] = evidence_metrics(packed_ids, support, max(1, len(packed_ids)))
        scores.append(item)
    successful = [s for s in scores if s["error"] is None]
    labeled = [s for s in successful if s["retrieval"] is not None]
    groups = {}
    for group in sorted({s["bucket"] for s in scores} | {"all"}):
        selected = [s for s in scores if group == "all" or s["bucket"] == group]
        ok = [s for s in selected if s["error"] is None]
        with_labels = [s for s in ok if s["retrieval"] is not None]
        aggregate = {}
        if with_labels:
            aggregate = {
                stage: {metric: mean(s["retrieval"][stage][metric] for s in with_labels) for metric in values}
                for stage, values in with_labels[0]["retrieval"].items()
            }
        groups[group] = {"attempted": len(selected), "successful": len(ok), "errors": len(selected) - len(ok), "status_correct": sum(s["status_correct"] for s in ok), "status_accuracy_successful": mean(s["status_correct"] for s in ok) if ok else None, "retrieval_labeled_cases": len(with_labels), "retrieval_mean": aggregate}
    usage = [row["trace"]["generation"]["usage"] for row in rows if row["trace"]["generation"] is not None]
    plans = [r["trace"]["planning"]["usage"] for r in rows if r["trace"].get("planning")]
    measured_neurons = [u["neurons"] for u in usage if u.get("neurons") is not None]
    report = {
        "run": header,
        "planned": len(header["planned_question_ids"]),
        "attempted": len(scores),
        "successful": len(successful),
        "failed": len(scores) - len(successful),
        "fully_mapped_successful_answerable_cases": len(labeled),
        "successful_cases_with_expected_facts": sum(bool(cases[s["question_id"]]["expected_facts"]) for s in successful),
        "latency_successful_seconds": {"p50": percentile([s["elapsed_seconds"] for s in successful], 50), "p95": percentile([s["elapsed_seconds"] for s in successful], 95)},
        "generation_usage_only": {"responses": len(usage), "neurons_reported": len(measured_neurons), "neurons_sum_reported": sum(measured_neurons) if measured_neurons else None, "prompt_tokens_sum": sum(u["prompt_tokens"] for u in usage), "completion_tokens_sum": sum(u["completion_tokens"] for u in usage), "embedding_and_reranker_neurons": None},
        "structural_citations": dict(citations),
        "mean_context_tokens": mean(context_tokens) if context_tokens else None,
        "planning_usage_only": {
            "responses": len(plans),
            "neurons_reported": sum(u.get("neurons") is not None for u in plans),
            "neurons_sum_reported": sum(u.get("neurons") or 0 for u in plans)
                if any(u.get("neurons") is not None for u in plans) else None,
            "prompt_tokens_sum": sum(u["prompt_tokens"] for u in plans),
            "completion_tokens_sum": sum(u["completion_tokens"] for u in plans),
        },
        "groups": groups,
        "cases": scores,
        "note": "Retrieval averages exclude incompletely annotated cases and no-evidence cases. Labeled chunk recall is against known annotated support chunks, not exhaustive corpus relevance. Semantic answer/citation quality requires manual review; status match alone is not answer correctness.",
    }
    write_new_json(args.output, report)
    print(f"Report: {args.output}; {len(labeled)} fully mapped cases, {len(successful)}/{len(scores)} successful.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run", "score"):
        sub = subs.add_parser(name)
        sub.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
        sub.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX)
        if name == "prepare":
            sub.add_argument("--collection", required=True)
        elif name == "run":
            sub.add_argument("--split", choices=("development", "holdout"), default="development")
            sub.add_argument("--variant", choices=("baseline", "planned"), default="baseline")
            sub.add_argument("--limit", type=int)
            sub.add_argument("--question-id", action="append")
            sub.add_argument("--output", type=Path, required=True)
        else:
            sub.add_argument("--input", type=Path, required=True)
            sub.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(args)
            return 0
        return run(args) if args.command == "run" else score(args)
    except (ValueError, OSError, KeyError) as exc:
        print(f"Evaluation stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
