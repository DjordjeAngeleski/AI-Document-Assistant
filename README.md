# RAG PDF Chatbot

## AI core stabilization

The core indexes PDFs with Docling, Tesseract, BGE-M3 and Qdrant. Questions use
dense and BM25 retrieval, RRF, reranking and cited GPT-OSS answers. The API and
PDF viewer are separate project phases.

### Offline verification

Use Python 3.13.2 and the direct dependency versions in `requirements.txt`.
Install Tesseract with English language data and configure `TESSERACT_PATH` if
needed. Offline runs require cached Docling assets, the BAAI/bge-m3 tokenizer
and the tiktoken o200k_harmony encoding. No Cloudflare or Qdrant credentials
are needed for the offline suite. From the repository root in PowerShell run

```powershell
$env:HF_HUB_OFFLINE = "1"
$env:RUN_EMBEDDING_INTEGRATION = "0"
python -m pytest -q tests
```

Copy `.env.example` to a local `.env` only when setting up a new environment.
Importing experiments does not run them. Explicit execution of AI experiments
can consume quota, and Qdrant experiments can create collections or indexes.

### Application contract for Phase 06 (mandatory)

Only successfully indexed documents may be searchable through the application.

1. Assign a new document ID per upload. Keep it ineligible until the original
   PDF is available and `index_pdf` returns a positive count after every batch
   completes. An empty extraction raises `ValueError`. Qdrant upserts, payload
   index creation and deletion require `COMPLETED`. Treat `ACKNOWLEDGED` and
   `WAIT_TIMEOUT` as unconfirmed, even with `wait=True`.
2. Resolve eligible IDs on the server for every application search. Exclude
   processing, failed, unconfirmed and deleted documents. If readiness cannot
   be established, fail closed. Point counts alone cannot establish readiness.
3. For "all documents", pass the explicit eligible IDs. For a selected subset,
   intersect it with those IDs. Pass the result to `RAGService.answer` or
   `RetrievalService.retrieve`. Preserve `[]` for an empty selection. Never
   convert it to `None`, which means unrestricted collection search in the core.
4. Test both retrieval branches with one ready document and one interrupted
   upload. A failed second batch can leave the first 64 points in Qdrant.
   Neither an all-documents search nor an explicit request for the failed
   document may surface those points. Empty selections must skip model calls.

Phase 06 owns readiness tracking. The core does not roll back partial writes,
retry uncertain operations or maintain a document registry.

### Questions, evidence and citations

- `RAGService.answer` and `RetrievalService.retrieve` accept up to 1,000 Unicode
  code points after trimming outer whitespace. This allows multi-part questions
  and rejects large pastes before embedding, without loading a query tokenizer.
  It is a practical input bound. Actual token counts and reranker truncation
  depend on language, content and model.
- For nonempty contexts, `PreparedContext.text` is a compact JSON array of
  records with `id` and `text`. The 4,096-token evidence budget counts this
  exact array, including escaping and delimiters. The question, system message
  and generation budget are separate. The user message contains the escaped
  question and the array under `sources`. Empty contexts bypass generation.
- IDs such as `S1` still resolve to the original chunks and PDF spans.
  Structured boundaries reduce ambiguity. They cannot prevent all prompt
  injection. Conflict responses require two distinct cited claims after case
  and whitespace normalization. Claims may share a source. These checks do
  not establish semantic contradiction or factual support.

### Controlled reindexing plan (requires approval)

Standalone headings now retain their source spans. UUIDv5 still uses document
ID, zero-based chunk index and contextualized text. An inserted heading shifts
subsequent indices and therefore changes their IDs.

| Fixture | Before | After | Effect |
| --- | ---: | ---: | --- |
| `long_mixed_topics.pdf` | 77 | 78 | New page-one title at 0. Previous 0-76 moved to 1-77. All previous IDs changed. |
| Seven other tracked PDFs combined | 37 | 37 | Text, metadata and IDs unchanged for identical document IDs. |

The page-12 training passage moved from 43 to 44. The hybrid experiment finds
it by content. Historical metrics in [FUTURE_IMPROVEMENTS.md](docs/FUTURE_IMPROVEMENTS.md)
refer to the original index.

1. Compare each original PDF's chunk IDs, text and provenance offline using
   the same document ID and pinned environment. Record affected documents.
2. After approval for remote writes and embedding quota, build a separate
   empty collection with the existing schema. Populate it from the original
   PDFs for every document intended to be searchable. Keep the old collection
   intact. Upserting shifted IDs in place would leave obsolete points.
3. Verify completed writes, exact ID sets, counts, title provenance, page-12
   training evidence and document filtering. Run approved live retrieval and
   citation checks. Do not switch readers if any step fails.
4. After review, point readers and writers at the verified collection together.
   Retain the original collection for reversal. Any deletion requires separate
   approval. Rebaseline ranking measurements against the new chunk set.
