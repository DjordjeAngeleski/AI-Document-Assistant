# RAG PDF Chatbot — Future Improvements

**Recorded:** 2026-12-09 · **Updated:** 2026-12-11 (Phase 03) · **Review:** Phase 08/09 (evaluation and optimization)

These are deferred improvements, not additions to the current acceptance criteria. Implement only when evaluation, measured bottlenecks or actual usage justify them.

## Embedding service

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Bounded retries with exponential backoff and jitter | Recover from transient network failures, timeouts and retryable HTTP errors. | API failures measurably affect indexing or query reliability. |
| Rate-limit handling | Respect Retry-After; distinguish temporary HTTP 429 from exhausted daily quota; do not retry permanent failures. | Rate limits or quota exhaustion occur in practice. |
| Connection pooling | Reuse HTTP connections via a managed requests.Session. | Network overhead becomes significant. |
| Padding-aware batching | Estimate padded context as batch length × longest tokenized sequence (including special tokens). | Larger inputs or context-limit errors justify adaptive batches. |
| Length bucketing | Group similarly sized texts to reduce padding, latency and neuron consumption; restore original vector order. | Embedding cost or free-tier usage becomes a bottleneck. |
| Controlled parallel batch processing | Improve indexing throughput with bounded concurrency. | Large-document indexing latency is unacceptable; respect API limits. |
| Resume/checkpoint failed indexing | Avoid repeating completed batches after an interrupted upload. | Large or frequent uploads make restarting expensive. |

## Retrieval and ingestion

- Reevaluate chunk size and merge_peers settings using retrieval metrics; consider semantic merging only if it improves measured quality.
- Evaluate topic-aware splitting of long mixed-topic paragraphs to reduce semantic dilution; compare with the current Docling HybridChunker baseline before changing the ingestion strategy.
- Evaluate table splitting on wide tables and refine source-span/highlight precision for split paragraphs where necessary to meet citation requirements.
- Calibrate retrieval score thresholds using answerable and unanswerable questions; do not adopt a fixed threshold from the small initial experiment.

## Vector storage and document lifecycle

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Automatic document replacement | Replace an existing document and its indexed chunks safely, rather than requiring manual deletion followed by a new upload. Coordinate original PDF storage and index state when that storage is implemented. | Users frequently update existing documents. |
| Content-hash duplicate detection | Detect repeated uploads of identical PDF content without relying on filenames or upload IDs. Keep document identity separate from content identity. | Duplicate uploads become a practical problem. |
| Incremental indexing | Reuse embeddings for unchanged chunks and update or remove only affected chunks, while keeping source metadata correct. | Large or frequently revised documents make full reindexing expensive. |
| Partial-write recovery | Detect incomplete Qdrant batch upserts and support safe retry or cleanup; do not mark partially indexed documents as ready for search. Coordinate with the existing indexing checkpoint proposal. | Network interruptions or large multi-batch writes justify stronger recovery. |
| Vector search scalability benchmark | Measure search latency, recall against exact search, memory and storage consumption on larger collections before tuning HNSW or indexing parameters. | Representative data volumes or measured performance justify tuning. |

Current MVP decision: every new upload receives a new document ID; updates use manual Delete & Upload. Automatic replacement, deduplication and incremental indexing are deferred, not required for Phase 03.

## Baseline and evidence

- BGE-M3 via Cloudflare Workers AI, 1024 dimensions; document chunk limit 512 tokens; fixed sequential batches of 64.
- Benchmark: batch 64 produced 43.79 embeddings/s (single measurement); 122 succeeded, 123 and 128 failed with context error 8007 for the tested inputs.
- Observed context calculation: 123 × (489 + 2) = 60,393; 128 × (489 + 2) = 62,848, exceeding the 60,000 limit.
- Dashboard reported 64.37 neurons for the successful batch of 122, close to the padded-token estimate of 64.39. This supports, but does not universally establish, padding-based billing.
- Phase 03: Qdrant integration indexed and retrieved all 10 chunks of `multipage.pdf`; indexing took 13.87 s and the four answerable queries returned the correct chunk at rank 1. Data remained available across application runs; persistence across a server restart was not tested.
- Long-document dense retrieval baseline (`long_mixed_topics.pdf`, 20 pages): 7 of 9 single-hop questions had complete evidence at rank 1; all three multi-hop questions had complete evidence within rank 3. Query 2's exact correct rank was not confirmed in the supplied output, so the aggregate Complete@3 and Complete@5 figures remain provisional pending that confirmation.
- Query 9 (training expenses): the correct chunk 43 ranked second (0.544590), below an unrelated purchasing approval chunk (0.578482). Chunk 43 mixes asset management and training procedures; semantic dilution is a hypothesis, not a proven cause. Query 12 also needed this chunk, at rank 3 (0.535390).
- A threshold of 0.55 would remove necessary evidence for queries 9 and 12. Keep the default threshold unset until evaluation supports calibration.
- Current priority: Phase 04 (BM25, hybrid retrieval, RRF and reranking), using the same long-document questions for comparison. Keep timeout, input/response validation and basic error handling. Failed indexing must not be presented as ready for search.

## Review criteria

Measure indexing and query latency, API error rates, neuron usage, retrieval quality and citation accuracy. Compare before/after changes; prioritize original requirements and fixes over optional optimization. No commitment to implement every item.
