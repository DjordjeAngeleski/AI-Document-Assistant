# RAG PDF Chatbot — Future Improvements

**Recorded:** 2026-12-09 · **Updated:** 2026-12-11 (Phase 04) · **Review:** Phase 08/09 (evaluation and optimization)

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
- Calibrate retrieval score thresholds using answerable and unanswerable questions; do not adopt a fixed threshold from the small initial experiment. Evaluate each score type separately: dense similarity, BM25, RRF and reranker scores are not interchangeable.
- Evaluate token overlap at chunk boundaries to preserve nearby evidence; measure duplication, indexing cost and context consumption before changing the ingestion strategy.
- Evaluate neighbor expansion (window retrieval) using `document_id` and `chunk_index` to fetch adjacent chunks from the same document. Deduplicate by `chunk_id` and enforce a context-token budget; no reindexing is expected if all neighbors are already stored.
- Evaluate parent-child retrieval: retrieve smaller chunks and provide their larger source sections when needed. Preserve original source spans and citation precision. Prefer testing neighbor expansion first because it can reuse existing metadata.

## BM25 and hybrid retrieval

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| BM25 parameter tuning | Evaluate `k1` and `b`, particularly the length-normalization penalty on long relevant chunks; verify which settings the deployed Qdrant version exposes. | Phase 08, using numeric, exact-term and long mixed-topic queries. |
| Stemming and stop-word handling | Compare linguistic normalization against the current WORD tokenizer without stemming or stop-word removal; preserve numbers and technical identifiers. | Lexical retrieval quality or language-specific errors justify changes. |
| Indexed text comparison | Compare `text` against `embedding_text` for BM25; repeated headings may affect lexical ranking. | Phase 08, using identical queries and controlled index configurations. |
| RRF parameter tuning | Compare the current native RRF `k=2` and equal weights with alternative constants and supported weighting options. | Evaluation shows systematic ranking errors or one retrieval branch dominates. |
| Candidate and context budget tuning | Compare dense, BM25 and fusion candidate limits and final Top-K (baseline 20/20/20/5). Test final Top 3/5/10 against evidence coverage, latency, token cost and answer quality. | Phase 08, after answer generation is available. |

## Re-ranking and retrieval reliability

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Multilingual reranker evaluation | Compare Cloudflare BGE Reranker Base with a multilingual alternative such as local BGE Reranker V2 M3. Test cross-language queries and paraphrases; account for hardware, latency and the zero-cost constraint. | Phase 08, especially if cross-language quality is insufficient. |
| Reranker input length and truncation | Check the reranker's actual tokenizer and query-plus-chunk input limits; the 512-token BGE-M3 chunk limit does not guarantee that the reranker sees the complete chunk. | Long-chunk ranking errors or measured truncation justify changes. |
| Relevance threshold calibration | Evaluate reranker scores on answerable and unanswerable queries across languages; measure false rejections and false acceptances. Do not interpret RRF scores or raw reranker scores as calibrated confidence. | Phase 08, with a representative labeled evaluation set. |
| Reranker latency and neuron usage | Measure actual reranker-specific API usage, candidate count, input length, latency percentiles and shared free-tier consumption. Compare alternatives on quality and cost. | Phase 08 or when latency or quota becomes a bottleneck. |
| Retrieval API retries and fallback | Extend the existing bounded-retry and rate-limit proposals to query-time API calls. Evaluate an explicit, observable fallback to hybrid results if reranking fails; preserve document filtering and avoid silently reporting a degraded result as reranked. | Transient failures or quota exhaustion affect query availability. |
| Multi-chunk evidence evaluation | Test questions requiring adjacent and non-adjacent chunks, including cases where only part of the evidence reaches final Top-K. Measure evidence coverage and downstream answer completeness and citation accuracy. | Phase 08; use findings to decide whether overlap, neighbor expansion or parent-child retrieval is justified. |

Current retrieval MVP decision: keep native Qdrant BM25 and RRF, BGE Reranker Base, and the 20/20/20/5 candidate configuration. No fixed relevance threshold, neighbor expansion, automatic fallback or retry policy is added in Phase 04. Preserve explicit service errors and original chunk metadata.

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
- Phase 04: native Qdrant BM25 indexes `embedding_text` with WORD tokenization, lowercase enabled, token lengths 1–256, no stemming or stop-word removal, and default BM25 scoring parameters. The tested collection retained all 77 chunks after index creation; no document reindexing was needed.
- Hybrid retrieval uses native Qdrant RRF (`k=2`, equal branch weights), dense Top 20, BM25 Top 20 and fusion Top 20. Cloudflare `@cf/baai/bge-reranker-base` reranks `embedding_text` for these candidates and returns final Top 5 by default; original chunks and both scores are retained.
- Phase 04 comparison on `long_mixed_topics.pdf` used five answerable queries targeting chunk 43 and one unanswerable synthetic query. This is a small, targeted diagnostic, not a representative benchmark. It differs from the Phase 03 question set.

| Method | Hit@1 (target chunk) | Hit@5 (target chunk) |
| --- | ---: | ---: |
| Semantic | 2/5 (40%) | 3/5 (60%) |
| BM25 | 1/5 (20%) | 3/5 (60%) |
| Hybrid | 3/5 (60%) | 5/5 (100%) |
| Hybrid + reranking | 3/5 (60%) | 5/5 (100%) |

- Target-chunk MRR increased from 0.707 for hybrid retrieval to 0.800 after reranking (approximately 13.2% relative improvement). Ranks for the five answerable queries were 1, 5, 1, 3, 1 before reranking and 1, 1, 1, 2, 2 afterward. The unanswerable query was excluded from hit-rate and MRR calculations.
- `EUR 600`: the correct chunk ranked fifth in BM25 and hybrid retrieval but first after reranking (0.989055). BM25 score for the correct chunk was 2.341207 = 1.400938 (`600`) + 0.940269 (`EUR`); shorter chunks matching only `EUR` scored higher. This motivates testing length normalization and exact numeric retrieval behavior.
- The paraphrased training-expenses query improved from hybrid rank 3 to reranked rank 2, but the target score remained low (0.015906); the first-ranked chunk was not inspected for relevance. The Serbian query moved from rank 1 to rank 2, with target score 0.000037, indicating a potential cross-language weakness rather than establishing general multilingual performance.
- The synthetic unanswerable query returned no BM25 results but did return dense and hybrid candidates. Its highest reranker score (0.000075) exceeded the Serbian query's target score. Both queries had a hybrid top score of 0.5. These observations rule out treating either score as a reliable universal confidence threshold on this sample.
- Reranking latency: mean 0.473 s, range 0.39–0.59 s, across six requests with 20 candidates each. The end-to-end retrieval pipeline took 1.25 s for one training-expenses question and returned the same five results as the separately invoked services. Reranker neuron usage was not measured; the printed API metadata belonged to the embedding service.
- Phase 04 implementation and automated tests were reported successful. Current priority: Phase 05 (RAG answer generation and grounded citations using the final retrieved chunks). Keep timeouts, input/response validation and basic error handling. Failed indexing must not be presented as ready for search.

## Review criteria

Measure indexing and query latency, API error rates, neuron usage, retrieval quality and citation accuracy. Include Hit@K, Recall@K, MRR, multi-chunk evidence completeness, answer quality and unanswerable-query behavior on representative labeled questions. Compare before/after changes with identical inputs and report the evaluation sample size, score definitions and latency measurement scope. Prioritize original requirements and fixes over optional optimization. No commitment to implement every item.
