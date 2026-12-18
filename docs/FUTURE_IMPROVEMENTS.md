# RAG PDF Chatbot — Future Improvements

**Recorded:** 2026-12-09 · **Updated:** 2026-12-18 (Phase 08 development replay) · **Review:** Phase 08/09 (evaluation and optimization)

These are deferred improvements, not additions to the current acceptance criteria. Implement only when evaluation, measured bottlenecks or actual usage justify them. The mandatory Phase 06 integration contract below is an explicit exception: it is a correctness requirement, not an optional optimization.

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
- Evaluate table splitting on wide tables and refine source-span/highlight precision for split paragraphs where necessary to meet citation requirements. Include cases where table identifiers and cell values are separated, or a contextual heading originates on a different page from its body text (CORE-012). Preserve page numbers, coordinate origins and original provenance. Phase 07 manually verified element-level highlights, including a complete table; finer row/cell and sentence-level alignment remains deferred (see Fine-grained citation highlighting below).
- Calibrate retrieval score thresholds using answerable and unanswerable questions; do not adopt a fixed threshold from the small initial experiment. Evaluate each score type separately: dense similarity, BM25, RRF and reranker scores are not interchangeable.
- Evaluate token overlap at chunk boundaries to preserve nearby evidence; measure duplication, indexing cost and context consumption before changing the ingestion strategy.
- Evaluate neighbor expansion (window retrieval) using `document_id` and `chunk_index` to fetch adjacent chunks from the same document. Deduplicate by `chunk_id` and enforce a context-token budget; no reindexing is expected if all neighbors are already stored.
- Evaluate parent-child retrieval: retrieve smaller chunks and provide their larger source sections when needed. Preserve original source spans and citation precision. Prefer testing neighbor expansion first because it can reuse existing metadata.
- **High-priority evaluation case — standalone headings and document-level questions:** A recovered document title was indexed correctly as chunk 0 on page 1 and ranked second in hybrid retrieval, but the reranker excluded it from the final Top 5. Compare hybrid-only and reranked retrieval on titles, authors, dates, versions and section names. Test contextual enrichment of reliably identified heading types, document-level metadata retrieval and alternative reranking or fusion strategies. Do not assume every `section_header` or first-page heading is the document title. Prefer an offline or query-time experiment before altering indexed text; reindex affected documents if the chunk text or embedding representation changes. The original heading-loss defect (CORE-004) has already been fixed; this is a distinct retrieval-quality issue.
- Expand ingestion evaluation to representative multilingual PDFs, varied scans, complex tables and layouts. Check for partially extracted or silently omitted content, not merely successful conversion. Do not replace Docling or Tesseract without evidence.

## BM25 and hybrid retrieval

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| BM25 parameter tuning | Evaluate `k1` and `b`, particularly the length-normalization penalty on long relevant chunks; verify which settings the deployed Qdrant version exposes. | Phase 08, using numeric, exact-term and long mixed-topic queries. |
| Stemming and stop-word handling | Compare linguistic normalization against the current WORD tokenizer without stemming or stop-word removal; preserve numbers and technical identifiers. | Lexical retrieval quality or language-specific errors justify changes. |
| Indexed text comparison | Compare `text` against `embedding_text` for BM25; repeated headings may affect lexical ranking. | Phase 08, using identical queries and controlled index configurations. |
| RRF parameter tuning | Compare the current native RRF `k=2` and equal weights with alternative constants and supported weighting options. | Evaluation shows systematic ranking errors or one retrieval branch dominates. |
| Candidate and context budget tuning | Compare dense, BM25 and fusion candidate limits and final Top-K (baseline 20/20/20/5). Test final Top 3/5/10 against evidence coverage, latency, token cost and answer quality. | Phase 08, using end-to-end generation. |

## Re-ranking and retrieval reliability

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Multilingual reranker evaluation | Compare Cloudflare BGE Reranker Base with a multilingual alternative such as local BGE Reranker V2 M3. Test cross-language queries and paraphrases; account for hardware, latency and the zero-cost constraint. | Phase 08, especially if cross-language quality is insufficient. |
| Reranker input length and truncation | Check the reranker's actual tokenizer and query-plus-chunk input limits; the 512-token BGE-M3 chunk limit does not guarantee that the reranker sees the complete chunk. The 1,000-character question limit is a practical bound, not a tokenizer-level guarantee. | Long-chunk ranking errors or measured truncation justify changes. |
| Relevance threshold calibration | Evaluate reranker scores on answerable and unanswerable queries across languages; measure false rejections and false acceptances. Do not interpret RRF scores or raw reranker scores as calibrated confidence. | Phase 08, with a representative labeled evaluation set. |
| Reranker latency and neuron usage | Measure actual reranker-specific API usage, candidate count, input length, latency percentiles and shared free-tier consumption. Compare alternatives on quality and cost. | Phase 08 or when latency or quota becomes a bottleneck. |
| Retrieval API retries and fallback | Extend the existing bounded-retry and rate-limit proposals to query-time API calls. Evaluate an explicit, observable fallback to hybrid results if reranking fails; preserve document filtering and avoid silently reporting a degraded result as reranked. | Transient failures or quota exhaustion affect query availability. |
| Multi-chunk evidence evaluation | Test questions requiring adjacent and non-adjacent chunks, including cases where only part of the evidence reaches final Top-K. Measure evidence coverage and downstream answer completeness and citation accuracy. | Phase 08; use findings to decide whether overlap, neighbor expansion or parent-child retrieval is justified. |

Current retrieval MVP decision: keep native Qdrant BM25 and RRF, BGE Reranker Base, and the 20/20/20/5 candidate configuration. No fixed relevance threshold, neighbor expansion, automatic fallback or retry policy was added in Phase 04 or stabilization. Preserve explicit service errors and original chunk metadata.

## Phase 08 development results and remaining checks

The saved 30-question run reproduced exactly, including 24 correct statuses and
19 complete evidence sets among 28 questions with reference facts. The offline
comparison used the same rankings, tokenizer, JSON format and 4,096-token limit.

| Development subset | Reranked 5 | Candidate evidence coverage | Next check |
|---|---:|---:|---|
| Factual (8) | 87.5% | 100% with the top two hybrid hits retained | Verify that additional passages preserve answer precision. |
| Multi-part (7) | 83.3% | 93.5% with eight unique hits, before decomposition | Check retrieval per part and the preservation of conditions in generated searches. |
| Global (6) | 40.3% | 88.7% with section coverage | Check unsupported generalizations, omissions and extra context cost. |
| Multi-hop (5) | 100% | Same retrieval path if routed correctly | Inspect calculation details, exceptions and route errors. |

Each candidate was replayed independently on saved development hits. The
comparison excludes live routing and new subqueries. Keep planning opt-in
until paired generation tests verify quality and cost. Compare the same ten
holdout questions once after configuration freeze. Review unanswerable,
partial and conflicting answers separately. The baseline had 68/68 structurally
valid references, yet one answer used a service-history export rule to describe
planned maintenance. Review semantic support as well as citation geometry.

Prioritize checking the missing evidence on long documents, including requests
whose scope exceeds the 256-chunk scroll cap. Revisit larger retrieval windows
only if specific failures justify the extra calls. See evaluation/README_RUNNER.md.

## Adaptive retrieval and query planning (Phase 07 proposals)

The current fixed final Top 5 is a deliberate MVP baseline. During frontend checks, broad questions about the main topics of the handbook and the prospect of asking several independent questions in one request exposed a potential evidence-coverage limitation: the top five chunks may omit relevant evidence even when enough relevant chunks exist among the initial candidates. This is a retrieval/context-construction concern, not a frontend defect. Phase 08 keeps this configuration as the control.

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Adaptive Top-K and score-cliff detection | Compare the sorted reranker scores for each query and experimentally detect a meaningful drop separating similarly relevant candidates from the rest. Initially test retaining the candidates before the drop plus up to two additional candidates as a buffer (the Phase 07 proposal). Use configurable minimum/maximum K, candidate and token-budget caps, deduplication, and an explicit fallback when there is no clear drop. Calibrate absolute/relative gaps on labeled queries; similar scores do not prove relevance, and even the highest score can be weak. This heuristic must not replace unanswerable-query handling or be treated as calibrated confidence. | Phase 08; compare against fixed Top 3/5/10 for evidence recall, answer completeness, irrelevant-context inclusion, citation accuracy, latency and neuron usage. |
| Query decomposition for multi-part questions | Detect when one input contains multiple independent questions or separable information needs. Retrieve and rerank evidence for the necessary subquestions, merge and deduplicate results while preserving source IDs and provenance, enforce a shared evidence budget, and generate a grounded answer that addresses each part or explicitly lists unanswered parts. Evaluate conditional decomposition rather than making additional requests for every simple question. Avoid an unrestricted number of subqueries or model calls. | Phase 08; include questions with two, three and five independent parts and evidence distributed across more than five chunks, including partly answerable requests. |
| Query routing and retrieval strategy selection | Evaluate distinguishing narrow fact lookup, multi-part/multi-hop retrieval, document metadata lookup and global document-level requests. Route only when a measured improvement over the single retrieval path justifies complexity; prefer a simple deterministic baseline, then evaluate alternatives. Preserve the user's selected-document scope and CORE-003 eligibility in every route. | Phase 08, after collecting failure categories and comparing targeted strategies. |
| Cross-document evidence coverage | Build labeled examples where needed evidence is spread across two or more eligible PDFs (both complementary and contradictory). Check all-documents and explicitly selected-document requests, unrelated distractor documents, same-topic duplicate sources and missing evidence in one document. Measure whether global reranking suppresses needed evidence from a second document; compare optional document-aware candidate allocation or diversity with the current global ranking only if failures justify it. Do not force irrelevant evidence from every selected PDF. Verify correct document IDs, page numbers, source spans and conflict/unanswered status. | Phase 08; cross-document behavior is supported by the existing API design, but a representative multi-document end-to-end evaluation has not been established. |
| Global questions, document summaries and exhaustive retrieval | A narrow Top-K search is not inherently adequate for questions such as "What are the main topics covered in this document?" or a request for a complete list/summary. Evaluate document-level metadata, section coverage, hierarchical or staged retrieval, and bounded summarization of relevant sections or complete documents where warranted. Preserve source traceability, disclose incomplete coverage and do not claim exhaustiveness from a small retrieved subset. Respect selected documents, context windows, latency and the zero-budget constraint. | Phase 08; separate global/exhaustive questions from ordinary factual retrieval in evaluation. |

The table records the original hypotheses. The Phase 08 section above tracks their evaluation. Adaptive K must be evaluated jointly with query decomposition and the serialized evidence budget; increasing K alone cannot guarantee that complementary or cross-document evidence is retrieved. Keep the existing candidate limits and final Top 5 as a reproducible control.

## Vector storage and document lifecycle

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Automatic document replacement | Replace an existing document and its indexed chunks safely, rather than requiring manual deletion followed by a new upload. Coordinate the SQLite registry, original PDF storage and vector index state. | Users frequently update existing documents. |
| Content-hash duplicate detection | Detect repeated uploads of identical PDF content without relying on filenames or upload IDs. Keep document identity separate from content identity. | Duplicate uploads become a practical problem. |
| Incremental indexing | Reuse embeddings for unchanged chunks and update or remove only affected chunks, while keeping source metadata correct. | Large or frequently revised documents make full reindexing expensive. |
| Partial-write recovery | Support safe retry, reconciliation or cleanup after incomplete or unconfirmed Qdrant mutations; coordinate with the existing indexing checkpoint proposal. Completion-status validation is already implemented (CORE-002); an unconfirmed operation can still complete later. Search eligibility is implemented at the Phase 06 application boundary (CORE-003), independent of automated recovery; retain its regression checks. | Network interruptions or large multi-batch writes justify stronger recovery. |
| Vector search scalability benchmark | Measure search latency, recall against exact search, memory and storage consumption on larger collections before tuning HNSW or indexing parameters. | Representative data volumes or measured performance justify tuning. |

Current MVP decision: every new upload receives a new document ID; updates use manual Delete & Upload. Automatic replacement, deduplication and incremental indexing remain deferred. When chunking changes deterministic IDs, rebuild affected indexes in an isolated collection, verify counts, IDs and provenance, and switch only after validation; retain the old collection until accepted. Do not upsert changed IDs over an existing index and leave stale points behind.

## RAG generation and context construction

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Generation model comparison | Compare the GPT-OSS 120B baseline with GPT-OSS 20B and other viable free or local models on identical representative evidence and questions. Measure claim support, completeness, conflict handling, multilingual quality, structured-output compliance, latency and neuron usage. Include provider availability and privacy considerations; retain the zero-budget constraint. | Phase 08, or if quota or latency becomes unacceptable. |
| Context and completion budget tuning | Compare the current 4,096-token serialized evidence budget, final Top 5 and 2,048 completion tokens against alternative settings. Account for question, system prompt, JSON serialization, provider message overhead and reasoning tokens. Measure evidence coverage, truncation and total cost. | Phase 08; do not increase budgets solely to fix one failed query. |
| Dynamic evidence/context budget | Evaluate allocating the existing serialized-evidence budget across questions, evidence groups and document sections rather than always using the same number of sources. Couple adaptive K with tokenizer-aware packing, preserving complete evidence where possible, deduplicating shared chunks, and balancing coverage of subquestions. Compare bounded alternative budget sizes only if needed. Include system/question/serialization overhead, reasoning and completion considerations; never truncate provenance or silently omit required parts while claiming a complete answer. | Phase 08; jointly evaluate evidence coverage, unsupported claims, partial answers, latency and shared free-tier neuron consumption. |
| Generation failure handling | Evaluate bounded retries for transient transport errors and, separately, a limited regeneration attempt after invalid structured output, unknown citations or truncation. Preserve error propagation and never fabricate citations or silently convert technical failures into insufficient evidence. | Real failure rates justify additional requests. |
| Shared quota and cost observability | Capture embedding, reranking and generation usage separately; monitor aggregate daily neuron consumption, latency by stage and error rates. Consider a configurable application-side quota guard or request limits if needed to maintain the zero-budget constraint. Do not treat an estimate or a free allowance as a guaranteed billing cap. | Phase 08 or before wider usage if quota exhaustion becomes a practical risk. |
| Grounding and prompt-injection evaluation | Test untrusted PDF text and questions containing misleading instructions, source-like labels and structured-data delimiters. JSON source serialization reduces formatting ambiguity but is not a security boundary. Measure unsupported claims, false citations and instruction-following failures before adding further mitigations. | Phase 08, with baseline security checks at the application boundary in Phase 06. |
| Semantic citation and answer verification (CORE-013) | Evaluate whether each cited passage actually supports its claim, including numerical accuracy, missing qualifiers and contradictory evidence. Structural validation alone cannot detect a false claim citing an existing source. Consider additional verification only if measured failures justify the cost and complexity; do not add an unconditional second LLM request. | Phase 08. |

Current generation MVP decision: GPT-OSS 120B via Cloudflare Workers AI, temperature 0.1, maximum completion tokens 2,048; GPT-OSS `o200k_harmony` tokenizer for a 4,096-token serialized evidence budget and maximum five sources. The RAG pipeline preserves request-local source IDs and resolves citations against original chunk metadata. `answered`, `partially_answered`, `insufficient_evidence` and `conflicting_evidence` are supported, with `unanswered_parts` for unsupported question parts. Invalid structural responses propagate errors; empty context bypasses generation. No automatic retries, fallback model or semantic verification pass is enabled. The evidence budget does not represent the complete provider-side prompt token count.

## Dependency maintenance and deployment verification

- Review deprecated Docling metadata access (`meta.captions`, CORE-014) during a deliberate dependency upgrade. Preserve the public `Chunk.captions` contract and regression-test chunk text and provenance; do not suppress warnings globally.
- Verify a clean Linux/VPS installation of the pinned direct dependencies and compatible Python runtime. Record reproducible transitive dependencies if deployment discrepancies justify it. The stabilization audit validated the existing Windows environment, not a fresh Linux deployment.
- Verify remote Qdrant native BM25/hybrid behavior, operation completion and persistence under realistic load and restart conditions when deployment testing requires it. The offline audit could not reproduce the production text-index configuration with in-memory Qdrant. Live regression confirmed the normal remote query path, not failure recovery or concurrency behavior.

## Application backend and document management (Phase 06)

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| SQLite concurrency and WAL | Evaluate WAL on the local filesystem, short transactions and bounded lock handling. An external database browser can hold a read transaction that blocks a startup write in rollback-journal mode. WAL does not remove the single-writer constraint. | Repeated lock contention or concurrent use warrants it. |
| Durable indexing queue and admission control | Replace process-local BackgroundTasks and indexing lock with bounded scheduling, persisted job state and explicit cancellation/retry policies. On restart, processing documents currently become failed; this is not job recovery. Avoid duplicate work from repeated upload requests; combine with content-hash detection where justified. | Many simultaneous uploads, long indexing times or repeated interruptions. |
| Query/delete concurrency | Replace the single process-local document-access lock with a measured concurrency strategy that preserves eligibility during retrieval and cleanup. The current lock serializes queries, deletion and PDF reads; a slow query can delay other requests. Multi-worker deployment requires cross-process coordination and a different restart policy. | Phase 09, after latency and concurrency measurements. |
| PDF streaming and range requests | Serve large PDFs with bounded memory and HTTP range support, while preserving safe coordination with deletion. Current endpoint reads the entire bounded PDF before releasing its lock. | Viewer performance or memory measurements justify it. |
| Cleanup reconciliation | Surface incomplete physical deletion and orphaned files/points to an operator, with safe retry and reconciliation. A deleted registry record immediately excludes the document from retrieval; HTTP 204 requires confirmed vector deletion and successful file removal. The current API can retry deletion by ID, but hides deleted records from ordinary lists. | Cleanup failures become operationally significant. |
| Storage integrity and backup | Coordinate SQLite, PDF files and the Qdrant collection in backups/restores; detect missing or changed originals, stale vector state and configuration changes. A ready status is not proof that independently restored storage remains consistent. Never infer readiness from point counts alone. | Before deployment with valuable persistent documents. |
| Upload resource controls | Evaluate limits on concurrent requests, disk usage, parser time and memory, and malicious or unusually complex PDFs. The current 50 MiB and 500-page bounds and preliminary PDF validation do not establish complete document safety. | Before accepting untrusted uploads or exposing the service beyond local development. |
| Application observability | Add request IDs, per-stage latency, safe diagnostic error categories, indexing progress and resource metrics without logging credentials or sensitive document text. | Phase 08/09 or when diagnosing operational failures becomes difficult. |

Current Phase 06 MVP: local SQLite registry and UUID-named PDF files; dedicated application Qdrant collection; one Uvicorn worker; process-local background indexing and locks; explicit document eligibility; bounded uploads; typed query/citation responses; list, status, original-file and delete endpoints. Interrupted indexing is recorded as failed rather than resumed. No automatic recovery or retry of unconfirmed mutations is enabled. Query and delete synchronization protects in-flight server operations, not the permanent availability of citations after a user deletes a document.

**Deployment prerequisites (not optional for public or multi-user use):** implement authentication, per-document authorization/tenant isolation, appropriate transport security and resource/rate limits. Explicit local-development CORS origins are not an authorization boundary. Review upload/body limits, storage permissions and backup strategy before deployment. Do not enable multiple workers merely by changing the Uvicorn command.

## Frontend, PDF viewer and citation precision (Phase 07)

| Improvement | Purpose | When to revisit |
| --- | --- | --- |
| Fine-grained citation highlighting (CORE-012) | Current citations resolve to original Docling elements, not necessarily the exact sentence or cell supporting a claim. In the real-world TraceMonkey fixture, page 12 was correctly cited and the complete table was accurately highlighted for a question about two benchmark rows. Evaluate preserving usable cell/row-level provenance, linking evidence identifiers to specific rows/cells (including headers) and mapping sentence/character ranges to reliable original text geometry. Preserve the current element-level fallback whenever precise geometry or a defensible claim-to-span mapping is unavailable; do not guess a smaller box from answer text or claim that a whole-element highlight identifies exact wording. Assess schema/payload compatibility, reindexing needs, multi-page and split/wide tables, OCR and two-column documents. Preserve raw provenance and coordinate origins, including native rotation and visible crop geometry; measure rendered highlight accuracy after zoom, resize and navigation. | Phase 08 or later if source precision is prioritized; table/paragraph-level highlighting meets the current MVP scope. |
| Automated frontend regression testing | Add a focused free, offline-deterministic frontend suite: Vitest for API/selection/geometry utilities, React Testing Library with a DOM test environment for interactive components, and a small Playwright suite for real browser workflows and PDF rendering with real fixtures. Use stable, compatible development-only dependencies and mock HTTP APIs rather than calling Cloudflare Workers AI, Qdrant or modifying the real knowledge base. Cover upload validation, indexing polling and failure handling, ready-only selection and null versus empty ID lists, deletion, all four answer states, loading and recovery, citation identity across turns, correct document/page navigation, highlight scrolling, rotation/crop/zoom/resize, responsive layout and keyboard accessibility. Distinguish mocked E2E tests from real full-stack smoke checks. | Deferred by agreement at Phase 07 closure in favor of manual functional and real-document testing; revisit before major frontend changes or public deployment. |

Current Phase 07 MVP decision: the React/TypeScript application uses TanStack Query for server state and polling, local React state for document selection and chat, and React-PDF/PDF.js for original PDF rendering and source-span overlays. Failed indexing is shown as a temporary error rather than a regular knowledge-base entry. A citation opens an appropriate document/page and marks available source elements; precise cell/sentence highlighting is not guaranteed. The application intentionally does not persist user conversation or navigation state across refreshes. Do not introduce authentication, persistent chat or other unrelated features solely as part of frontend refinement; authentication and authorization remain mandatory before public/multi-user deployment as above.

## Mandatory Phase 06 integration contract (not deferred)

CORE-003 from the independent audit: a failed or unconfirmed indexing operation can leave earlier batches committed and searchable. Completion-status validation does not make multi-batch indexing atomic. The application must maintain document eligibility before exposing the question-answering API:

- Mark a document ready only after indexing completes successfully. Exclude processing, failed, deleted and unconfirmed documents from retrieval.
- Resolve an all-documents request to explicit eligible document IDs and intersect selected IDs with eligible IDs available to the caller. Preserve `[]` for an empty eligible selection; never replace it with `None`, which searches the entire collection.
- Preserve the original PDF and its document ID association for citation delivery. Apply upload size/page-count and question-length limits, use safe HTTP error responses and keep credentials server-side. Initialize reusable resources appropriately and keep synchronous OCR and network operations off the async event loop. If multiple users are supported, enforce document authorization at the application boundary.
- Explicitly serialize citation pages, source spans, bounding boxes and coordinate origins for the frontend; `Chunk.pages` is a computed property and is not automatically included in ordinary dataclass serialization.

Automatic rollback, checkpointing and interrupted-index recovery remain deferred. Phase 06 implements the eligibility gate, including explicit IDs and original-file checks. The final suite was reported successful (232 passed, 1 skipped); retain the eligibility regression tests. This result does not establish completed physical cleanup in every failure scenario or multi-worker safety. See the repository README for the mandatory application contract and controlled reindexing plan.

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
- Phase 04 implementation and automated tests were reported successful. Keep timeouts, input/response validation and basic error handling. Failed indexing must not be presented as ready for search.

### Phase 05 and stabilization evidence (2026-12-12)

- Model selection: GPT-OSS 120B passed all 11 final synthetic scenarios in the model-selection experiment. GPT-OSS 20B was less consistent on conflict handling and occasionally regressed on other questions after prompt changes. This supports the current model choice but does not establish general superiority.
- Original Phase 05 live RAG checks: five complete queries averaged 3.72 s (2.76–4.38 s), with five supported claims and correct source mappings on the tested sample. The empty document selection returned `insufficient_evidence` without a model call. The original parser validated source IDs, not semantic entailment.
- Independent audit of revision `2f75b29`: 14 findings (0 Critical, 3 High, 8 Medium, 3 Low); 177 passed, 1 skipped. Stabilization commit `69fd4f5` implemented CORE-001, CORE-002 and CORE-004 through CORE-011, documented CORE-003 and deferred CORE-012 through CORE-014. Agent reported 192 passed, 1 skipped, 126 warnings; 15 new offline regression cases. No live API calls or remote mutations were made by the agent during stabilization.
- The core now rejects empty indexing, checks Qdrant synchronous mutation completion, preserves standalone headings, serializes questions and sources as JSON, limits questions to 1,000 Unicode characters, rejects structurally incomplete conflict responses, pins direct dependencies, completes `.env.example` and removes experiment import-time execution. These are completed corrections, not new backlog items.
- Controlled reindexing used `retrieval_long_experiment_v2`; the modified chunker produces 78 chunks rather than 77 for the handbook fixture, with the training passage shifted from chunk 43 to 44 and hotel passage from 7 to 8. The old Phase 03/04 metrics above refer to the original index revision. The user's live outputs confirm the shifted indices and the presence of the new title chunk; an exact remote count was not included in the shared output.
- Post-stabilization live RAG regression: six of seven scenarios passed (including empty selection); six full queries averaged 4.82 s (3.89–5.91 s). All previously tested answerable, partial, unanswerable and cross-language scenarios passed. The new title question failed; no unsupported claim was observed in this small sample. These timings do not establish a performance regression because the question sets differ and the measurements are single runs.
- Title diagnostic: `What is the full title of the handbook?` returned `insufficient_evidence`. Qdrant contained chunk 0, `Northbridge Services - Internal Operations Handbook`, with 10 tokens, page 1 and original `section_header` provenance. Hybrid retrieval ranked it second (RRF 0.583333), but the reranked Top 5 were chunks 1, 77, 74, 50 and 49; the highest reranker score was 0.017045. The title never reached generation. Short text and missing explicit title-type context are hypotheses, not confirmed causes. The ingestion fix is verified; defer retrieval-quality tuning to Phase 08.
- Live synthetic conflict regression after stabilization: GPT-OSS 120B returned `conflicting_evidence`, two distinct claims (EUR 85 and EUR 110 per night), correctly cited S1 and S2, and empty `unanswered_parts`. HTTP 200, finish reason `stop`, 4.27 s, 430 prompt tokens, 207 completion tokens, 27.7954 neurons. This confirms model compliance on that case with the revised JSON prompt; deterministic parser conflict checks were tested separately offline.

### Phase 06 application integration evidence (2026-12-13)

- FastAPI application integrates the existing core without intentional core changes. The SQLite registry distinguishes processing, ready, failed and deleted documents; only confirmed ready documents with available original PDFs are eligible for query. The empty eligible selection remains an explicit list, not an unrestricted search.
- Live API smoke checks returned EUR 85 per night for the hotel question (chunk 8, page 2) and finance-manager approval for the selected-document purchase question (chunk 2, page 1). The empty selection returned `insufficient_evidence`. The user also confirmed the typed Swagger response schema and the preserved page/bounding-box/charspan metadata in a serialized response.
- A previous upload was marked failed on server startup after its processing state remained unconfirmed; re-uploading with a new document ID restored a successful query. A SQLite lock error during startup was also observed. These observations motivate the deferred lifecycle and concurrency improvements above; the precise causes were not independently verified.
- The user reported a successful DELETE response (HTTP 204). Under the application contract, this requires logical exclusion, confirmed vector deletion and successful original-file removal; no independent remote point-count verification was provided.
- Phase 06 final regression run reported by the user: **232 passed, 1 skipped, 126 warnings in 69.63s**. The aggregate result does not separately establish the outcome of every external deletion/concurrency scenario; do not infer independent remote cleanup verification. These checks do not establish performance, semantic accuracy across a representative dataset, crash recovery or multi-worker safety.

### Phase 07 frontend and real-world validation evidence (2026-12-17)

- The user confirmed the frontend's upload, indexing polling, document selection, chat, citation navigation, PDF rendering and source highlights during iterative manual development. They also reported successful tests on rotated (0/90/180/270 degrees) and cropped PDF fixtures, followed by UI/UX and responsive refinements. These are manual confirmations, not automated coverage for every PDF geometry, layout or supported browser.
- Citation navigation regression during integration: updating the active citation without updating the viewer page initially opened page 1. Reusing the handler that updates both states resolved the problem in the user's live test. Include this regression in the future frontend suite.
- Real-world smoke test: a 14-page published research paper, *Trace-based Just-in-Time Type Specialization for Dynamic Languages* (PLDI 2009), obtained from the Mozilla PDF.js repository. It includes two-column text, charts, code and tables, and was not a fixture designed for this RAG pipeline. Five factual queries and one deliberately unsupported licensing-cost question returned their expected primary answers in user-provided screenshots.

| Real-world query | Expected primary answer | Observed result / cited PDF pages |
| --- | --- | --- |
| Initial TraceMonkey execution system | Existing bytecode interpreter | Correct; p. 2 |
| Guard failure during trace execution | Trace exits; hot exits may be recorded as branches | Correct primary answer and additional context; pp. 2, 4, 7 |
| Speedups for traceable programs | Approximately 2x–20x | Correct; pp. 2, 13; additional integer-heavy benchmark context (up to 25x), p. 10 |
| Benchmark speedups for 3d-cube and 3d-morph | 2.20x and 2.86x | Both correct; p. 12 |
| Trace execution break-even estimate | Approximately 270 executions | Correct number; p. 12; response omitted the experimental-estimate qualifier |
| Annual licensing cost of TraceMonkey | No supporting evidence in the selected paper | Correctly returned `insufficient_evidence` |

- The user supplied a viewer screenshot for the table query confirming accurate highlighting of the complete table on PDF page 12. The current source-element granularity does not isolate the two rows, so fine-grained highlighting is deferred rather than incorrectly reported as sentence/cell-level precision. The screenshot validates this specific table highlight; comprehensive geometric/citation accuracy has not been measured.
- The six real-world queries matched the expected primary outcomes (five factual, one abstention). This is a small manual smoke test, not a 100% production accuracy claim, a semantic verification of every supplementary claim, an automated regression suite or a statistically meaningful hallucination-rate estimate. No latency or neuron measurements were recorded for these six queries. Broader multi-part, global and cross-document evaluations remain open.
- Phase 07 closure decision: functional React frontend, PDF viewer, manual checks and UI/UX refinement complete based on user confirmation. A comprehensive automated frontend test suite was explicitly deferred in favor of the real-world smoke test above. Do not report the proposed Vitest/React Testing Library/Playwright suite as implemented.

## Review criteria

Measure indexing and query latency, API error rates, neuron usage, retrieval quality and citation accuracy. Include Hit@K, Recall@K, MRR, multi-chunk evidence completeness, answer quality and unanswerable-query behavior on representative labeled questions. Compare before/after changes with identical inputs and report the evaluation sample size, score definitions and latency measurement scope. Prioritize original requirements and fixes over optional optimization. No commitment to implement every item.

For Phase 08, use diverse document types and query categories (including document-level metadata, standalone headings, exact numeric facts, tables, multi-hop and multi-part questions, complementary and conflicting cross-document evidence, global/complete-list requests, cross-language queries, partial answers, conflicting and superseded evidence, unanswerable questions and adversarial source content). Evaluate evidence recall and completeness per subquestion and per document when applicable. Measure evidence coverage before and after reranking separately, answer completeness, claim-level factual support, citation correctness and page/highlight accuracy. Record index revision, model/configuration, per-stage latency and usage, and repeated-run variability. Distinguish structural validation from semantic correctness and avoid tuning on a single failing query.

**Phase 05 closure decision:** the functional AI core and approved stabilization changes are complete. Freeze core development until evaluation unless a concrete defect blocks application integration. Phase 06 must enforce the document-eligibility contract above. No optional improvement is automatically approved for implementation.

**Phase 07 closure decision:** retain the working frontend and AI core baseline. Phase 08 should establish a representative labeled evaluation before choosing retrieval changes. Prioritize measured quality and correctness improvements over adding complexity; preserve the zero-EUR budget, explicit eligibility, structured answer statuses and citation provenance. The adaptive Top-K buffer of two and other Phase 07 proposals are hypotheses to test, not approved production settings.
