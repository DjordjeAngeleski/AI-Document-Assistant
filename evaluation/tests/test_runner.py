from __future__ import annotations

import json
import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from evaluation.metrics import evidence_metrics, percentile
from evaluation.runner import (
    Observer,
    annotation_template,
    digest_file,
    digest_json,
    guard_collection,
    load_support,
    score,
)

CASE = {
    "question_id": "Q001",
    "question": "What are the limits?",
    "bucket": "multi_part",
    "split": "development",
    "expected_route": "multi_part",
    "expected_status": "answered",
    "document_scope": ["handbook"],
    "expected_facts": [
        {"fact_id": "F01", "answer": "A", "evidence": [{"document_key": "handbook", "page": 1, "locator": "A"}]},
        {"fact_id": "F02", "answer": "B", "evidence": [{"document_key": "handbook", "page": 2, "locator": "B"}]},
    ],
}
CATALOG = [
    {"chunk_id": "a", "document_id": "h", "chunk_index": 0, "pages": [1]},
    {"chunk_id": "b", "document_id": "h", "chunk_index": 1, "pages": [2]},
    {"chunk_id": "c", "document_id": "f", "chunk_index": 0, "pages": [2]},
]


class MetricsTests(unittest.TestCase):
    def test_hit_does_not_imply_complete_evidence(self):
        values = evidence_metrics(["irrelevant", "a", "x"], [[["a"]], [["b"]]], 3)
        self.assertEqual(values["hit"], 1)
        self.assertEqual(values["reciprocal_rank"], 0.5)
        self.assertEqual(values["evidence_coverage"], 0.5)
        self.assertEqual(values["complete_evidence"], 0)

    def test_multi_chunk_support_and_alternative(self):
        labels = [[["a", "b"], ["c"]], [["d"]]]
        self.assertEqual(evidence_metrics(["a", "d"], labels, 5)["evidence_coverage"], 0.5)
        self.assertEqual(evidence_metrics(["c", "d"], labels, 5)["complete_evidence"], 1)
        self.assertEqual(evidence_metrics(["a", "b", "d"], labels, 5)["complete_evidence"], 1)

    def test_empty_results(self):
        self.assertEqual(evidence_metrics([], [[["a"]]], 5)["hit"], 0)
        self.assertEqual(evidence_metrics([], [[["a"]]], 5)["evidence_coverage"], 0)

    def test_no_labels_are_not_perfect(self):
        with self.assertRaises(ValueError):
            evidence_metrics(["a"], [], 5)

    def test_percentiles(self):
        self.assertEqual(percentile([1, 3], 50), 2)
        self.assertAlmostEqual(percentile([1, 3], 95), 2.9)
        self.assertIsNone(percentile([], 95))


class RunnerTests(unittest.TestCase):
    def test_collection_guard(self):
        with patch.dict(os.environ, {"QDRANT_COLLECTION": "rag_eval_production"}):
            guard_collection("rag_eval_phase08_v1")
            for name in ("rag_documents", "rag_eval_production", "rag_eval_", "bad name"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    guard_collection(name)

    def test_observer_calls_service_once(self):
        class Service:
            calls = 0

            def request(self, value):
                self.calls += 1
                return value + 1

        service = Service()
        trace = {"stage_seconds": {}}
        observer = Observer(service, {"request": ("test", lambda x: x)}, trace)
        self.assertEqual(observer.request(7), 8)
        self.assertEqual(service.calls, 1)
        self.assertEqual(trace["test"], 8)
        self.assertGreaterEqual(trace["stage_seconds"]["test"], 0)

    def test_observer_does_not_swallow_failures(self):
        class Service:
            def request(self):
                raise RuntimeError("failure")
        trace = {"stage_seconds": {}}
        with self.assertRaises(RuntimeError):
            Observer(Service(), {"request": ("test", lambda x: x)}, trace).request()
        self.assertIn("test", trace["stage_seconds"])
        self.assertNotIn("test", trace)

    def test_annotation_is_suggestion_only(self):
        template = annotation_template({"questions": [CASE]}, CATALOG, {"document_ids": {"handbook": "h"}, "dataset_sha256": "d", "catalog_sha256": "c"})
        result = template["questions"]["Q001"]["F02"]
        self.assertEqual(result["support_sets"], [])
        self.assertEqual([r["chunk_id"] for r in result["candidate_chunks"]], ["b"])

    def test_partial_mapping_returns_none(self):
        self.assertIsNone(load_support(CASE, {"Q001": {"F01": {"support_sets": [["a"]]}}}, {c["chunk_id"]: c for c in CATALOG}, {"handbook": "h"}))

    def test_scope_validation(self):
        annotations = {"Q001": {"F01": {"support_sets": [["a"]]}, "F02": {"support_sets": [["c"]]}}}
        with self.assertRaises(ValueError):
            load_support(CASE, annotations, {c["chunk_id"]: c for c in CATALOG}, {"handbook": "h"})

    def test_offline_score_uses_verified_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = root / "dataset.json"
            dataset.write_text(json.dumps({"schema_version": "1.0", "documents": {key: {"pages": 3} for key in ("handbook", "field_reference", "tracemonkey")}, "questions": [CASE]}))
            manifest = {"dataset_sha256": digest_file(dataset), "catalog_sha256": digest_json(CATALOG), "document_ids": {"handbook": "h"}}
            (root / "index_manifest.json").write_text(json.dumps(manifest))
            (root / "chunk_catalog.json").write_text(json.dumps(CATALOG))
            annotation = {**manifest, "questions": {"Q001": {"F01": {"support_sets": [["a"]]}, "F02": {"support_sets": [["b"]]}}}}
            (root / "evidence_map.json").write_text(json.dumps(annotation))
            data = [
                {"kind": "run", **manifest, "planned_question_ids": ["Q001"]},
                {"kind": "case", "question_id": "Q001", "answer": {"status": "answered"}, "error": None, "elapsed_seconds": 2.0, "trace": {"hybrid": [{"chunk_id": "a"}, {"chunk_id": "b"}], "reranked": [{"chunk_id": "a"}], "context": {"sources": [{"chunk_id": "a"}]}, "generation": None}},
            ]
            log = root / "run.jsonl"
            log.write_text("\n".join(json.dumps(row) for row in data))
            output = root / "score.json"
            self.assertEqual(score(Namespace(dataset=dataset, index_dir=root, input=log, output=output)), 0)
            report = json.loads(output.read_text())
            self.assertEqual(report["groups"]["all"]["status_accuracy_successful"], 1)
            self.assertEqual(report["groups"]["all"]["retrieval_mean"]["hybrid@20"]["evidence_coverage"], 1)
            self.assertEqual(report["groups"]["all"]["retrieval_mean"]["packed_context"]["evidence_coverage"], 0.5)
            self.assertIsNone(report["generation_usage_only"]["neurons_sum_reported"])


if __name__ == "__main__":
    unittest.main()
