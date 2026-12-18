# Phase 08 - Evaluation Runner

Extract the ZIP in the repository root, beside the earlier evaluation dataset.
This development tool adds no production routes, changes no backend/frontend source,
and requires no additional Python dependencies. Use the existing project venv.

## 1. Offline verification (no external calls)

From the repository root in PowerShell:

    python -m unittest discover -s evaluation/tests -v
    python -m evaluation.runner --help

The wiring test uses actual RAGService, RetrievalService, ContextBuilder and API
serializers with fake external services and a fake tokenizer; no model download
or provider requests. If backend dependencies aren't installed it is skipped.

Ensure these sources match the SHA-256 hashes in phase08_evaluation.json:
- tests/fixtures/long_mixed_topics.pdf
- evaluation/documents/compressed.tracemonkey-pldi-09.pdf
- evaluation/documents/northbridge_field_operations_reference.pdf

## 2. Prepare isolated index (live embedding calls)

    python -m evaluation.runner prepare --collection rag_eval_phase08_v1

This uses the existing PDFParser, DocumentChunker, index_pdf and QdrantStore,
validates source hashes before indexing, creates a NEW collection, and verifies
positive counts and payload catalog. It refuses existing collections and the
application's configured collection, never deletes any collection, and writes
index_manifest.json last. There is no application SQLite/document-registry write.

Outputs in evaluation/artifacts/baseline_index/:
- index_manifest.json: confirmed collection, document IDs, hashes and counts.
- chunk_catalog.json: actual indexed chunks, contextualized text and provenance.
- evidence_map.json: proposed page-based candidates and blank support_sets.

If prepare fails midway, leave the partial collection untouched (it is not
eligible here without a complete manifest). Choose a new collection AND index
directory for a retry, for example:

    python -m evaluation.runner prepare --collection rag_eval_phase08_v2 --index-dir evaluation/artifacts/baseline_index_v2

Use that same --index-dir for subsequent commands. Never fill an application
collection with evaluation data. Run sequentially, not concurrently with
modifications to the evaluation collection.

## 3. Map actual chunk IDs to the gold facts (no API calls)

Inspect the candidate chunks in evidence_map.json in chunk_catalog.json. Verify
their actual text and source spans against the PDF. Fill support_sets only with
chunk IDs that demonstrate the fact; candidate page matches alone are not evidence.

For a fact supported entirely by chunk A, with an alternative valid source B:

    "support_sets": [["actual-chunk-id-A"], ["actual-chunk-id-B"]]

For a fact requiring both chunks A and B together:

    "support_sets": [["actual-chunk-id-A", "actual-chunk-id-B"]]

Use real GUIDs from the catalog, not these illustrative placeholders. If an
essential fact cannot be found in the indexed text, leave it unmapped and record
an ingestion/annotation issue. Do not silently mark it irrelevant or count it as
a retrieval failure. The scorer excludes incompletely mapped questions, reports
its denominator, and never treats no-answer questions as perfect retrieval
results. Alternative sources may be annotated beyond suggested page candidates
after verification, provided they stay inside the document scope.

## 4. Run the unchanged baseline (live AI requests)

Start with ONE development question:

    python -m evaluation.runner run --split development --limit 1 --output evaluation/artifacts/baseline_smoke.jsonl

Then, only after verifying the smoke output and remaining free-tier quota:

    python -m evaluation.runner run --split development --output evaluation/artifacts/baseline_development.jsonl

The runner validates the index catalog and explicit document scopes, reuses
RAGService.answer, and requests the existing 20/20/20/5 settings with five
context sources and 4096 evidence tokens; it explicitly uses GPT-OSS 120B.
Hooks observe the actual service calls; they do not make additional API calls.
It writes a header and one JSONL record per attempted question, flushes each
record immediately, stops at the first error, and never overwrites results.
A provider failure isn't treated as insufficient_evidence. If an error occurs,
inspect the output and local environment before retrying with a new output path.

Use --question-id Q014 for a targeted development case (repeat the flag for
multiple cases). Holdout is supported but should remain unused for tuning.
Baseline and candidate final comparisons should use the same held-out questions.

## 5. Offline scoring (no API calls)

    python -m evaluation.runner score --input evaluation/artifacts/baseline_smoke.jsonl --output evaluation/artifacts/baseline_smoke_score.json

For the full run, replace the input and output names appropriately.
Scoring can be repeated after improving label mapping, with a new report filename.
It measures status accuracy, Hit@K, reciprocal rank, recall of labeled supporting
chunks (not exhaustive relevance recall), evidence coverage, complete evidence,
latency, and generation usage. It also aggregates by question bucket. All packed
context sources are scored, even when their count differs from retrieval K.

Semantics are not scored automatically: manually check returned claims against
expected facts and cited passages, including qualifiers. The JSONL preserves
actual claims, citation spans, exact serialized context, hybrid and reranker
ranks, per-stage elapsed times, and generation's token/Neuron usage when reported.
Embedding/reranker consumption is not exposed by the normal service return
values; it is NOT included in the generation-only neuron total. Check the
Cloudflare dashboard for shared allowance and full usage. The CLI cannot
guarantee a hard billing cap: remain on the existing free plan, check the free
quota before live calls, start with small samples and stop at provider errors.

This is a core evaluation, not an HTTP/frontend latency measurement. Its
elapsed time includes trace recording and answer serialization. Index validation
checks payload/catalog integrity, not a hash of vector values or remote model
weights. The default variant remains the pinned baseline. The planned variant
uses the same model, retrieval settings for the original query and evidence limit.
Keep raw traces local; they contain source text. The evaluation .gitignore
excludes artifacts; export only reviewed, non-sensitive results to the portfolio.

## 6. Replay the saved development run offline

Use the original local artifacts, including the mapped evidence file. Do not run
prepare again. The following commands are for PowerShell at the repository root.

    python -m evaluation.replay
    python -m evaluation.runner score --input evaluation/artifacts/baseline_development.jsonl --output evaluation/artifacts/rechecked.json
    python -m pytest -q tests evaluation/tests

Replay verifies dataset and catalog hashes and the exact baseline evidence strings.
It packs hybrid 5/10/20, reranked 5, and reranked 5 extended to 8/10/12 distinct
chunks in hybrid order. Only five reranker outputs were logged. Higher reranker
ranks cannot be reconstructed. Each additional strategy is applied independently
to all development inputs. Read the corresponding bucket for each strategy.
The multi_part replay excludes new searches and the global replay uses the
whole selected scope without a generated section name. No labels control
selection. Scores exclude cases with no expected facts from retrieval averages.

## 7. Live validation pending

Check remaining free allowance first. The runner uses the isolated index and
never changes the application setting. For a small initial test, use for example

    python -m evaluation.runner run --variant planned --split development --question-id Q011 --question-id Q030 --output evaluation/artifacts/planned_smoke.jsonl

Inspect planner output, searches, claims and citations. If the settings stay
unchanged, reuse successful smoke cases by selecting only the remaining
development IDs with repeated --question-id flags. Keep each run header and
score each result file separately. Aggregate case-level observations by ID.
Never average split percentages without weighting their denominators.

After development review, freeze the configuration. Run each full holdout arm
once, checking the available allowance before each. Use fresh output paths.

    python -m evaluation.runner run --variant baseline --split holdout --output evaluation/artifacts/control_holdout.jsonl
    python -m evaluation.runner score --input evaluation/artifacts/control_holdout.jsonl --output evaluation/artifacts/control_holdout_score.json
    python -m evaluation.runner run --variant planned --split holdout --output evaluation/artifacts/planned_holdout.jsonl
    python -m evaluation.runner score --input evaluation/artifacts/planned_holdout.jsonl --output evaluation/artifacts/planned_holdout_score.json

Compare only paired, complete runs with identical IDs and dataset/catalog hashes.
Report failures separately. Do not tune on holdout. Use packed_context for final
coverage. Hybrid and reranked ranks describe the original question only.
The trace keeps branch rankings, planner response and usage separate. Provider
errors during planning trigger baseline fallback and stop the evaluation after
the case. Malformed plans also fall back. Review the raw plan for route validity.
Reported neuron totals omit embeddings and reranking. No billing cap is enforced.

For each successful answer review each required fact with its units, qualifiers
and exceptions. Count fully expressed facts for completeness, and count answers
with every required fact, correct status, correct missing parts and no false or
unsupported additions for strict correctness. Check each claim against its cited
passages for groundedness. A correct abstention has no claims. For conflicts
require separate incompatible values and sources. Structural citation checks
compare packed IDs, document, pages, text and spans to the catalog. They cannot
judge semantic support or the rendered PDF highlight.

The application uses baseline retrieval by default. To exercise the candidate,
set RAG_PLANNING=1 before starting the backend. Remove it to restore baseline
behavior. No reindexing or frontend change is needed.
