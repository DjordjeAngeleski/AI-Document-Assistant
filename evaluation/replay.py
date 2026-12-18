"""Offline development-only comparisons using the frozen rankings and real packing."""
import json
from statistics import mean

from backend.generation.context_builder import ContextBuilder
from backend.reranking.reranking_models import RerankedResult
from backend.retrieval.planning import Plan
from backend.retrieval.selection import select
from backend.vector_store.payload_serializer import payload_to_chunk
from evaluation.metrics import evidence_metrics
from evaluation.runner import (
    DEFAULT_DATASET, DEFAULT_INDEX, digest_file, digest_json, load_support, read_json,
    require,
)


def replay():
    dataset = read_json(DEFAULT_DATASET)
    cases = {q["question_id"]: q for q in dataset["questions"] if q["split"] == "development"}
    manifest = read_json(DEFAULT_INDEX / "index_manifest.json")
    labels = read_json(DEFAULT_INDEX / "evidence_map.json")
    catalog = read_json(DEFAULT_INDEX / "chunk_catalog.json")
    path = DEFAULT_INDEX.parent / "baseline_development.jsonl"
    header, *rows = map(json.loads, path.read_text(encoding="utf-8").splitlines())
    require(header["split"] == "development" and
            [r["question_id"] for r in rows] == list(cases), "Expected complete development run")
    require(digest_file(DEFAULT_DATASET) == manifest["dataset_sha256"] ==
            header["dataset_sha256"] == labels["dataset_sha256"], "Dataset mismatch")
    require(digest_json(catalog) == manifest["catalog_sha256"] ==
            header["catalog_sha256"] == labels["catalog_sha256"], "Index mismatch")
    payloads = {c["chunk_id"]: c for c in catalog}
    chunks = {cid: payload_to_chunk(cid, c) for cid, c in payloads.items()}
    builder = ContextBuilder(max_sources=256)
    scores = {}
    for row in rows:
        qid = row["question_id"]
        case = cases[qid]
        trace = row["trace"]
        support = load_support(case, labels["questions"], payloads, manifest["document_ids"])
        allowed = {manifest["document_ids"][key] for key in case["document_scope"]}
        scoped = [c for c in chunks.values() if c.document_id in allowed]
        hybrid = [chunks[x["chunk_id"]] for x in trace["hybrid"]]
        ranked = [chunks[x["chunk_id"]] for x in trace["reranked"]]
        options = {f"hybrid{k}": hybrid[:k] for k in (5, 10, 20)}
        options["reranked5"] = ranked
        union = list(dict.fromkeys(ranked + hybrid))
        for k in (8, 10, 12):
            options[f"reranked+hybrid{k}"] = union[:k]
        # Apply each policy to every question. No route label or oracle subquery.
        for route in ("direct", "multi_part", "global"):
            options[route] = select(Plan(route), ranked, hybrid, [], scoped)
        for name, selected in options.items():
            require(all(c.document_id in allowed for c in selected), "Scope violation")
            packed = builder.build([RerankedResult(c, 0., 0.) for c in selected])
            if name == "reranked5":
                require(packed.text == trace["context"]["serialized_evidence"], "Baseline mismatch")
            ids = [s.chunk.chunk_id for s in packed.sources]
            metrics = evidence_metrics(ids, support, len(ids)) if support else {}
            scores.setdefault(name, {})[qid] = dict(metrics, tokens=packed.token_count, sources=len(ids))
    report = {}
    for name, values in scores.items():
        groups = {}
        for bucket in ["all", *sorted({q["bucket"] for q in cases.values()})]:
            subset = [v for k, v in values.items() if bucket == "all" or cases[k]["bucket"] == bucket]
            labeled = [v for v in subset if "evidence_coverage" in v]
            groups[bucket] = {
                "n": len(subset), "labeled": len(labeled),
                "coverage": mean(v["evidence_coverage"] for v in labeled),
                "complete": sum(int(v["complete_evidence"]) for v in labeled),
                "tokens": mean(v["tokens"] for v in subset),
                "sources": mean(v["sources"] for v in subset),
            }
        report[name] = {"groups": groups, "cases": values}
    return report


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
