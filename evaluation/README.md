# Phase 08 - Focused evaluation dataset v1

This is a targeted, labeled evaluation for the AI Document Assistant portfolio project. It contains 40 questions and a synthetic companion PDF. No backend, frontend, prompts, retrieval settings, or production indexes were changed.

## Setup

Extract the archive into the repository root, preserving the `evaluation/` directory:

- `evaluation/phase08_evaluation.json` - all question records, ground truth, reference evidence and document manifest.
- `evaluation/documents/northbridge_field_operations_reference.pdf` - new fictional companion document.
- Existing `tests/fixtures/long_mixed_topics.pdf` - keep the current fixture.
- Obtain the original [TraceMonkey paper from Mozilla PDF.js](https://github.com/mozilla/pdf.js/blob/ba2edeae/web/compressed.tracemonkey-pldi-09.pdf) (use Download raw file). Save as `evaluation/documents/compressed.tracemonkey-pldi-09.pdf`. It is not redistributed here.

Verify the SHA-256 hashes in the dataset manifest against your local PDFs. For example, in PowerShell:

    Get-FileHash tests/fixtures/long_mixed_topics.pdf -Algorithm SHA256
    Get-FileHash evaluation/documents/compressed.tracemonkey-pldi-09.pdf -Algorithm SHA256
    Get-FileHash evaluation/documents/northbridge_field_operations_reference.pdf -Algorithm SHA256

The two existing source documents were inspected from the pinned repository revisions. The companion PDF is deliberately a fictional reference covering field assignments and contains two conflicting standard limits with no precedence between documents.

## Dataset composition

| Evaluation bucket | Count |
|---|---:|
| Factual | 10 |
| Multi-part | 10 |
| Multi-hop | 6 |
| Global / section-level | 8 |
| Status controls | 6 |
| **Total** | **40** |

30 development cases; 10 question-level holdout cases. The same corpus is shared by both splits, so holdout is not a test of unseen-document generalization. Do not tune on holdout responses. This is not a statistically representative production benchmark.

Status labels are independent of route labels: an unanswerable or conflicting question can still be factual, and a partial answer can be multi-part. Expected route labels represent the primary intended strategy; genuine ambiguity should be recorded, not forced into an artificial failure.

## Schema and annotation

- `question_id`: stable case identifier.
- `bucket`: dataset composition category.
- `expected_route`: factual, multi_part, multi_hop or global.
- `document_scope`: logical document keys; map them to the indexed document IDs, always preserving selection and eligibility.
- `expected_status`: answer status.
- `expected_facts`: minimum required atomic or closely related facts. Evaluate semantic equivalence, including values, units, negations and qualifiers.
- `expected_facts[].evidence`: document, 1-based PDF page and semantic passage locator; labels are not bound to chunk IDs.
- `expected_subquestions`: expected independent information needs for multi-part questions, not mandatory exact planner wording.
- `expected_unanswered_parts`: required acknowledgement of missing information.
- `tags`: diagnostic attributes.

For conflict questions require both conflicting claims and their separate document sources; do not accept choosing one arbitrarily. For global questions the facts are a minimum coverage rubric, not the only acceptable wording or content. Alternative supporting evidence is allowed if manually verified against the original PDF.

## Baseline protocol

1. Use a new, isolated evaluation collection/index and explicit case-specific document IDs. Do not modify existing application data. Record the Git commit, hashes, index revision, model IDs and configuration.
2. Map passage labels to actual chunk IDs after indexing, verifying that the content is present. Page-only matches do not prove evidence coverage. Q014 requests information from more than five separate regions; confirm the actual number of chunks after indexing instead of assuming a fixed mapping.
3. Run the unchanged baseline: dense 20 / BM25 20 / fusion 20 / reranked 5; RRF k=2; maximum 5 sources and 4096 serialized evidence tokens; GPT-OSS 120B (temperature 0.1, max completion 2048). Limit live API calls to the available free quota.
4. Save ordered candidate and packed-context evidence, answers, actual citations, status, latency and usage. Score using the ground truth outside the production pipeline. Never supply dataset labels, expected routes, evidence or answers to the planner or generator.
5. Measure Hit@K and evidence coverage on answerable cases; score actual context coverage, answer completeness, claim faithfulness, citation correctness and status separately. Record API failures as errors rather than insufficient evidence.
6. Optimize on development questions only. For final verification run the pinned baseline and candidate implementation on holdout with the same inputs. Capture paired differences; do not overclaim small-sample results.

The prepared local index contains 300 chunks and 98 mapped facts. The development baseline is complete. See README_RUNNER.md for offline replay and the pending live comparison.
