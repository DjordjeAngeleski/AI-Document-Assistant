# Future improvements

AI Document Assistant is complete for its intended local, single-user workflow. The most promising next step is to improve how the assistant selects and cites evidence when an answer spans several passages.

## Adaptive retrieval and context selection

The default pipeline reranks up to 20 hybrid search results and passes up to five passages to the generator. A single policy lookup may need just one passage, while a comparison across manuals may need several from each document.

Test a variable passage count within the existing 4,096-token evidence budget. Use gaps between reranker scores to identify possible stopping points and reserve space for distinct sections or documents when a question spans them. Keep the current selection rule when the scores show no clear gap.

## Experimental query planning

The existing planner (`RAG_PLANNING=1`) can split independent questions and select passages across sections for summaries. **Baseline retrieval remains the default.** Across eight paired holdout questions, both configurations averaged 85.6% evidence coverage. With planning, mean latency rose from 7.11 to 12.99 seconds and reported LLM usage also increased.

Neither holdout summary question reached the intended summary route. Future experiments could test routing and passage selection separately. Compare the chosen route with a labeled route, then check whether generated subquestions preserve the original language, quantities and exceptions.

## Citation precision and verification

The viewer highlights source elements. For example, a question about two benchmark rows in the TraceMonkey paper highlights the entire table. Preserving row, cell and sentence coordinates during parsing could let the viewer highlight just the supporting text and relevant headers. Keep the full element visible when finer coordinates are unreliable.

The backend already validates citation IDs. A separate semantic check could compare each claim with its cited passages for incorrect values, missing conditions or contradictory statements. Evaluate that check against manually reviewed claims before adding it to live requests.

## Embedding and retrieval performance

Group passages of similar token lengths into embedding batches to reduce padding, then restore the original order before associating vectors with chunks. Measure indexing throughput against the current batches of up to 64 passages.

For queries, profile search and reranking separately. Compare smaller candidate pools on the same questions to determine how much latency can be reduced without losing supporting evidence.

## Broader evaluation

The current 40 questions share three PDFs. Add held-out documents with scanned pages, dense tables and multi-column layouts. Include cross-language questions and cases where two documents provide complementary or conflicting rules.

Score evidence coverage, answer correctness, status accuracy and citation validity separately. Review whether answers retain important qualifications even when every citation points to a valid source.

## Beyond local use

A shared deployment would require authentication and document-level access controls across search, PDF viewing and deletion. If indexing must survive restarts or run across multiple workers, a persistent job queue could coordinate retries and track progress. Preserve the existing rule that only successfully indexed documents with available originals are searchable.
