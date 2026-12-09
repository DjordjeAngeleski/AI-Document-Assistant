# RAG PDF Chatbot — Future Improvements

**Recorded:** 2026-12-09 · **Review:** Phase 08/09 (evaluation and optimization)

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
- Evaluate table splitting on wide tables and refine source-span/highlight precision for split paragraphs where necessary to meet citation requirements.
- Calibrate retrieval score thresholds using answerable and unanswerable questions; do not adopt a fixed threshold from the small initial experiment.

## Baseline and evidence

- BGE-M3 via Cloudflare Workers AI, 1024 dimensions; document chunk limit 512 tokens; fixed sequential batches of 64.
- Benchmark: batch 64 produced 43.79 embeddings/s (single measurement); 122 succeeded, 123 and 128 failed with context error 8007 for the tested inputs.
- Observed context calculation: 123 × (489 + 2) = 60,393; 128 × (489 + 2) = 62,848, exceeding the 60,000 limit.
- Dashboard reported 64.37 neurons for the successful batch of 122, close to the padded-token estimate of 64.39. This supports, but does not universally establish, padding-based billing.
- Current priorities: embedding tests, then Phase 03 vector database. Keep timeout, input/response validation and basic error handling. Failed indexing must not be presented as ready for search.

## Review criteria

Measure indexing and query latency, API error rates, neuron usage, retrieval quality and citation accuracy. Compare before/after changes; prioritize original requirements and fixes over optional optimization. No commitment to implement every item.
