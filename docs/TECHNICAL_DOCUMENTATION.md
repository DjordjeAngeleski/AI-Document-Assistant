# AI Document Assistant

Technical reference for [AI Document Assistant](https://github.com/DjordjeAngeleski/AI-Document-Assistant) | API version 0.1.0

[Installation](#3-installation-and-configuration) | [Processing](#4-document-processing-pipeline) | [Retrieval](#5-retrieval-and-answer-generation) | [API](#6-api-and-frontend-integration) | [Evaluation](#7-testing-and-evaluation)

## 1. System overview

The assistant answers questions about uploaded PDFs and lets readers check each claim against the original page. A user can search the entire knowledge base or select specific documents. When the available passages cover only part of a question, disagree, or provide no answer, the API can report that outcome explicitly.

The application is designed for local, single-user use with external model and search services. For example, a reviewer can compare two policy manuals, follow each citation to the relevant rule, and decide whether the rules apply under the same conditions.

## 2. System architecture

[![System architecture showing PDF ingestion, retrieval, answer generation and citation navigation](./ai-document-assistant-architecture.svg)](./ai-document-assistant-architecture.svg)

| Component | Responsibility |
| --- | --- |
| React, TypeScript and Vite | Uploads files, tracks indexing, manages search scope and chat turns, and displays cited pages with React-PDF and PDF.js. |
| FastAPI | Validates requests, schedules indexing, checks document eligibility, coordinates retrieval and generation, and serves the original PDFs. |
| SQLite | Stores filenames, sizes, timestamps, indexing status, chunk counts and errors in `data/documents.db`. The registry determines which documents can become searchable. |
| Local filesystem | Keeps the original bytes in `data/uploads/<document_id>.pdf`. A UUID identifies each upload, even when filenames repeat. |
| Qdrant | Stores vectors, searchable text and source geometry. Applies document filters and combines semantic and lexical rankings. |
| Cloudflare Workers AI | Embeds passages and questions, reranks candidates and generates structured answers. The optional planner uses the same chat model. |

**Data boundary.** The browser calls FastAPI. Parsing and OCR run locally. Extracted text and questions go to Workers AI, and Qdrant receives chunk text, metadata, vectors and search queries. Choose documents suitable for those services. Keep provider credentials on the backend.

## 3. Installation and configuration

### Windows prerequisites

The verified fresh clone used Python **3.13.2**, Node.js **22.14.0**, npm **10.9.2** and Tesseract **5.4.0** with English language data. Install Git, Python with the `py` launcher, Node.js with npm, and Tesseract, then open PowerShell. The commands call the virtual environment directly, so activation is optional.

For live operation, provision both services before starting FastAPI.

- **Cloudflare Workers AI** requires an account ID and an API token authorized to run the embedding, reranking and chat models listed in section 5.
- **Qdrant** requires a reachable server with native BM25 text scoring and reciprocal rank fusion support. The development environment used Qdrant Server 1.20.3 with `qdrant-client==1.20.0`. Supply the REST endpoint and a key with access to manage the application collection, payload indexes and points. Use a dedicated collection. Startup creates missing resources and checks existing schema compatibility.

### Install dependencies

```powershell
git clone https://github.com/DjordjeAngeleski/AI-Document-Assistant.git
Set-Location AI-Document-Assistant
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
Push-Location frontend
npm ci
Copy-Item .env.example .env
Pop-Location
```

Run the copy commands once on a fresh clone. [Python requirements](../requirements.txt) pin direct dependencies. The frontend uses the committed npm lockfile. All subsequent commands start at the repository root unless stated otherwise.

### Configure the environment

Set these values in the root `.env` copied from [.env.example](../.env.example). Restart the backend after changing it.

| Variable | Value |
| --- | --- |
| `TESSERACT_PATH` | Leave empty if `tesseract` is on `PATH`. Otherwise set the executable path, for example `"C:/Program Files/Tesseract-OCR/tesseract.exe"`. |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Account identifier and Workers AI token. Both must be nonempty. |
| `QDRANT_URL`, `QDRANT_API_KEY` | Server REST URL and API key. The application reads both at startup. |
| `QDRANT_COLLECTION` | Defaults to `rag_documents`. Keep this collection separate from evaluation data. |
| `LLM_MODEL` | Keep `@cf/openai/gpt-oss-120b` or omit the variable for the default. An empty value is invalid. Overrides must support structured output. |
| `RAG_PLANNING` | Optional, absent from the template. Only `1` enables experimental planning. Leave unset for the baseline. |

In [frontend/.env.example](../frontend/.env.example), the only setting is `VITE_API_BASE_URL`. Its default, `http://127.0.0.1:8000`, matches the commands below. Edit `frontend/.env` only if the API address changes. Vite exposes these values to the browser.

Check that the project resolves the executable and that the language list includes `eng`.

```powershell
$ocr = .\.venv\Scripts\python.exe -c "from backend.config import resolve_tesseract_path; print(resolve_tesseract_path())"
& $ocr --version
& $ocr --list-langs
```

### Start the application

Allow network access on first use for Docling model assets, the `BAAI/bge-m3` tokenizer and the `o200k_harmony` encoding. Startup initializes Qdrant, the local registry and upload directory. Use one server process because indexing and document access rely on in-process locks.

**Terminal 1** runs the API.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2** checks the API and starts Vite.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Set-Location frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the application](http://127.0.0.1:5173). FastAPI allows the browser origins `http://127.0.0.1:5173` and `http://localhost:5173`. If port 5173 is occupied, free it before restarting Vite.

**Live smoke check.** Upload `tests/fixtures/long_mixed_topics.pdf`, wait for it to appear in the knowledge base and select it. Ask "Who approves purchases exceeding EUR 2,500?" The handbook identifies the finance manager on page 1. Open the page citation and compare the highlighted passage with the answer. Uploading and asking questions consume Workers AI quota.

## 4. Document processing pipeline

1. **Accept and register.** FastAPI accepts one `.pdf` per request, checks the file signature and uses pypdf to reject unreadable, encrypted or empty documents. Limits are 50 MiB and 500 pages per file. The server stores the PDF, creates a `processing` record and returns HTTP 202. Background jobs index one document at a time.
2. **Parse.** Docling extracts document structure, including headings, tables and page coordinates. Its PDF pipeline enables heading hierarchy detection and Tesseract CLI OCR with English language data. Conversion must finish successfully.
3. **Chunk.** Docling's `HybridChunker` preserves standalone headings, disables peer merging and repeats headers when splitting Markdown tables. The BGE-M3 tokenizer enforces a 512-token limit on contextualized text. Each chunk keeps the original text, contextualized `embedding_text`, headings, captions and source spans. A chunk can span multiple pages. Its UUID is derived from the document ID, chunk index and contextualized text.
4. **Embed and index.** The embedding service batches up to 64 texts by default. Qdrant stores one 1,024-dimensional cosine vector named `dense` per chunk, a keyword index on `document_id` and a BM25 text index on `embedding_text`. Empty extraction, missing provenance, invalid vectors or unconfirmed writes fail indexing.
5. **Publish.** The registry marks a document `ready` only after a positive chunk count, confirmed writes and a final check that the PDF exists. Failed jobs become `failed`. Startup marks interrupted jobs as failed. Re-upload to retry.

**Search eligibility.** Every query resolves an explicit list of ready IDs whose PDFs still exist, intersected with any requested selection. A partial write can leave points in Qdrant, but those points alone cannot make a document eligible. If eligibility cannot be established, the API returns HTTP 503.

**Deletion.** The server marks the record `deleted` before removing its points and original PDF. If cleanup fails, the document stays excluded from search. Retry `DELETE` with the same UUID to finish cleanup.

## 5. Retrieval and answer generation

### Default retrieval

| Stage | Operation |
| --- | --- |
| Dense search | `@cf/baai/bge-m3` embeds the question with the same model used for chunks. Qdrant retrieves up to 20 semantic matches. |
| Lexical search | BM25 retrieves up to 20 matches from contextualized text, preserving a search path for exact terms and identifiers. |
| Fusion | Qdrant applies the same document scope to both searches. Reciprocal rank fusion (RRF, `k=2`) combines rank positions and keeps up to 20 candidates. |
| Reranking | `@cf/baai/bge-reranker-base` scores the candidates against the question and returns up to five. |
| Context construction | `ContextBuilder` deduplicates chunk IDs and assigns request-local IDs such as `S1`. It skips empty or untraceable sources and any whole passage that would exceed the budget. |

The **4,096-token evidence budget** applies to the serialized JSON array of source IDs and contextualized text, including JSON syntax. The builder uses tiktoken's `o200k_harmony` encoding. This limit is separate from both the ingestion chunk limit and the model's output budget.

An empty document scope skips model calls. If no evidence fits, the service returns `insufficient_evidence` with the question in `unanswered_parts`. Otherwise, `@cf/openai/gpt-oss-120b` receives the original question and evidence at temperature 0.1 with a 2,048-token completion limit. The prompt directs it to answer in the question's language, treat document text as untrusted data and cite each claim.

The [response parser](../backend/generation/response_parser.py) validates the JSON shape, status rules and nonempty claims. It requires at least one known source ID per claim and removes duplicate IDs within a claim. The backend resolves those IDs to stored text and coordinates. A valid reference establishes where the passage came from. Whether it supports the claim requires a separate check.

### Experimental retrieval planner

Set `RAG_PLANNING=1` and restart FastAPI to enable a preliminary model call. No reindexing or frontend change is required. The planner can change evidence selection within the server-approved scope.

| Route | Selection policy |
| --- | --- |
| `direct` | Add the top two hybrid hits to the reranked five, removing duplicates. |
| `multi_part` | Search two to eight independent subquestions. Take each first hit, up to eight distinct original-query results, then each second hit. |
| `global` | Favor section leads and distribute selections across groups. If the scope exceeds 256 chunks, use ranked candidates instead of scanning a partial document set. |
| `multi_hop` | Retain the baseline search for the original question. This route performs no iterative searches. |

In planned mode the context builder accepts up to 256 sources under the same 4,096-token budget. Invalid plans and planner request failures fall back to baseline retrieval. A valid plan can still select the wrong route. Planning stays disabled by default because the paired holdout cases showed equal evidence coverage with higher latency and reported model usage (section 7).

## 6. API and frontend integration

The running API provides [interactive OpenAPI documentation](http://127.0.0.1:8000/docs). See the [Pydantic schemas](../backend/api/schemas.py) and [TypeScript types](../frontend/src/types/api.ts) for exact field definitions. Paths below are relative to the API base URL. Document IDs are UUIDs.

| Method and path | Contract |
| --- | --- |
| `GET /health` | Returns `200` with `status: ok`. This is a liveness check. It does not exercise model inference. |
| `POST /documents` | Multipart field `file`. Returns `202` and the registered document before indexing finishes. |
| `GET /documents` | Lists non-deleted records, including processing and failed uploads. |
| `GET /documents/{document_id}` | Returns one record. Unknown and deleted IDs return `404`. |
| `GET /documents/{document_id}/file` | Returns the original inline `application/pdf`. A missing file returns `404`. |
| `DELETE /documents/{document_id}` | Returns `204` on success, `409` during processing or `503` for incomplete cleanup or an unavailable registry. |
| `POST /query` | Accepts a JSON question and optional document scope. Returns `200` with a structured answer, including when evidence is insufficient. |

**Document management.** Each record contains `document_id`, `filename`, `file_size` in bytes, `status`, nullable `chunk_count` and `error_message`, and timestamps `created_at` and `updated_at`. React uploads multiple files sequentially and polls the list every two seconds while any record is processing. Only ready records are selectable. Failures appear separately as feedback.

**Question scope.** The API accepts a trimmed, nonempty `question` of up to 1,000 characters. Omit `document_ids` or send `null` for all eligible documents. An array selects the eligible subset of those IDs. An empty array selects nothing. The UI blocks an empty selection and keeps chat history in memory. Each request sends only the current question and scope, so follow-up questions must be self-contained.

**Answer contract.** A response contains `status`, `claims` and `unanswered_parts`. Each claim contains `text` and a `sources` array.

| Status | Required interpretation |
| --- | --- |
| `answered` | At least one cited claim and no unanswered parts. |
| `partially_answered` | Cited claims plus an explicit list of unresolved parts. |
| `insufficient_evidence` | No claims. The available evidence cannot support an answer. |
| `conflicting_evidence` | At least two distinct cited statements. The prompt asks for incompatible rules under the same conditions with no established precedence. |

**Citation navigation.** Each source includes `source_id`, `document_id`, `chunk_id`, original chunk `text`, one-based `pages` and `spans`. A span identifies the Docling item, `page_number`, bounding box (`bbox`), coordinate origin (`coord_origin`) and optional character range (`charspan`). React groups citations by document and page within each claim. Clicking a page opens the original PDF. The viewer converts top-left or bottom-left coordinates through the PDF.js viewports, accounts for scale and rotation, clips rectangles to the page and scrolls to the first highlight.

**Errors.** Uploads can return `400` for an invalid PDF, `413` for excess size or `415` for an unsupported extension. Invalid query bodies return `422`. A model service failure or invalid generated response returns `502`. Registry and vector service availability failures can return `503`. Keep these errors separate from valid evidence statuses.

## 7. Testing and evaluation

### Local verification

The Python suite covers PDF fixtures and OCR, chunk provenance, vector and retrieval contracts, structured responses, document lifecycle, API serialization and evaluation logic. External calls use test doubles in the offline suite. Tesseract and cached Docling, BGE-M3 tokenizer and tiktoken assets are still required.

On a machine without cached assets, first run the following in a network-enabled PowerShell session with Hugging Face offline mode unset. These checks exercise local processing and allow asset downloads without invoking Workers AI or connecting to Qdrant.

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:RUN_EMBEDDING_INTEGRATION = "0"
& $py -m pytest -q tests/test_pdf_parser.py tests/test_document_chunker.py
& $py -c "from backend.generation.context_builder import ContextBuilder; ContextBuilder()"
```

For offline verification, use a separate PowerShell session at the repository root. Install frontend dependencies first as described in section 3.

```powershell
$env:HF_HUB_OFFLINE = "1"
$env:RUN_EMBEDDING_INTEGRATION = "0"
.\.venv\Scripts\python.exe -m pytest -q tests evaluation/tests
Push-Location frontend
npm run lint
npm run build
Pop-Location
```

**Recorded fresh-clone verification on Windows.** Python reported **258 passed, 1 skipped and 4 passed subtests** with cached assets. Frontend lint reported **0 warnings and 0 errors**. The production build and a separate live end-to-end application smoke test both succeeded. The live test required configured services.

### Dataset and scoring

The [evaluation dataset](../evaluation/phase08_evaluation.json) contains 40 questions and 98 reference facts. The 30 development and 10 holdout questions share the same PDFs. The recorded index contained 300 chunks across the Northbridge handbook (78), TraceMonkey paper (203) and Northbridge field reference (19). Questions include factual lookups, multi-part requests, multi-hop reasoning, summaries and status controls.

The runner calls the RAG services directly with explicit document scopes. It records rankings, the exact evidence sent to the generator, answers, citations, timings and available usage. Reference labels are used for scoring only. Latency includes tracing and serialization and excludes the HTTP and browser layers.

| Measure | What it establishes |
| --- | --- |
| Evidence coverage | A fact is covered when all chunks in at least one verified support set are present. Average the covered fraction per question, giving each labeled question equal weight. Complete evidence means every reference fact is covered. |
| Status accuracy | Fraction of successful responses whose status matches the expected label. Provider errors are reported separately. |
| Structural citation validity | Checks references against the packed sources, allowed documents and catalog metadata, including text, pages and spans. |
| Answer correctness | Requires manual comparison of claims with the cited passages and expected facts, including conditions, units, omissions and unsupported additions. No overall semantic accuracy rate was established. |

### Recorded results

| Baseline measure | Development | Holdout |
| --- | ---: | ---: |
| Completed requests | 30/30 | 10/10 |
| Expected status matched | 24/30 | 10/10 |
| Mean evidence coverage in final context | 79.5% | 88.5% |
| Questions with complete evidence | 19/28 | 8/10 |

Two development questions expected abstention and had no reference facts. They count toward status accuracy and are excluded from retrieval averages. Across the 28 labeled questions, the hybrid top 20 covered **94.0%** of facts on average, with complete evidence for **24/28**. After reranking and selection, all 30 requests used five sources, averaging 573 evidence tokens. Median latency was 4.74 seconds and p95 was 9.22 seconds.

All **68/68** development citation references passed structural checks. A single reviewer found that answers fully expressed **18/25** required facts for multi-part questions and **9/26** for summaries. For example, Q029 cited a real service-history export procedure but incorrectly described it as a planned-maintenance control. The response still carried the `answered` status.

**Planner comparison.** Only eight holdout questions have comparable traces for both variants.

| Measure over the same eight questions | Baseline | Planner enabled |
| --- | ---: | ---: |
| Status matches | 8/8 | 8/8 |
| Mean final evidence coverage | 85.625% | 85.625% |
| Complete evidence | 6/8 | 6/8 |
| Structurally valid references | 28/28 | 31/31 |
| Mean latency | 7.11 s | 12.99 s |
| Reported LLM neurons, total | 481.12 | 731.05 |

One planning call failed and fell back to baseline. Neither of the two summary questions used the intended global route. Separate console results for Q039 and Q040 brought the planner's reported status matches to 10/10. Their raw traces were unavailable for a ten-case comparison of coverage, citations or answer quality. Usage includes reported generation and planning only, excluding embeddings, reranking and any unreported failed calls.

### Reproduce the evaluation

The [runner guide](../evaluation/README_RUNNER.md) describes the artifact formats. Git excludes `evaluation/artifacts/` and the TraceMonkey PDF. A fresh clone contains neither saved traces nor the completed evidence mapping.

**1. Restore the missing paper.** Download the raw file from [Mozilla PDF.js at revision ba2edeae](https://github.com/mozilla/pdf.js/blob/ba2edeae/web/compressed.tracemonkey-pldi-09.pdf) to `evaluation/documents/compressed.tracemonkey-pldi-09.pdf`. The following command uses the full revision and checks the dataset hash.

```powershell
$pdf = "evaluation/documents/compressed.tracemonkey-pldi-09.pdf"
$url = "https://raw.githubusercontent.com/mozilla/pdf.js/ba2edeae18739e767f10087df521f6355f917c45/web/compressed.tracemonkey-pldi-09.pdf"
Invoke-WebRequest -Uri $url -OutFile $pdf
$dataset = Get-Content -Raw -Encoding UTF8 evaluation/phase08_evaluation.json | ConvertFrom-Json
if ((Get-FileHash $pdf -Algorithm SHA256).Hash -ne $dataset.documents.tracemonkey.sha256) {
    throw "TraceMonkey PDF hash mismatch"
}
```

**2. Prepare an isolated index.** Both `prepare` and `run` make live requests and consume quota. Check available allowance first. The runner validates all three PDF hashes and requires a new collection with the `rag_eval_` prefix, separate from the application collection. The default index directory must also be new. The runner bypasses the application registry.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m evaluation.runner prepare --collection rag_eval_reference_v1
```

**3. Verify the evidence map.** In `evaluation/artifacts/baseline_index/`, compare `chunk_catalog.json` with the source PDFs. Populate each fact's `support_sets` in `evidence_map.json` with actual chunk IDs. Each inner list is a jointly required set. Separate lists represent alternatives. A matching page alone is insufficient. The scorer excludes questions with incomplete mappings from retrieval averages. The mapping records verified sources and may omit other valid passages.

**4. Run and score.** In the same shell, run the development baseline and score the saved trace. The runner fixes the generation model to GPT-OSS 120B and selects the planner via `--variant`, independently of the application's `.env` overrides. Add `--limit 1` to the run command and use a separate output name for a smaller smoke check.

```powershell
$run = "evaluation/artifacts/baseline_development"
& $py -m evaluation.runner run --variant baseline --split development --output "$run.jsonl"
if ($LASTEXITCODE -ne 0) { throw "Inspect the partial trace before retrying" }
& $py -m evaluation.runner score --input "$run.jsonl" --output "$run.json"
```

For a paired comparison, freeze the settings and repeat step 4 with `--split holdout`, once per variant (`baseline` and `planned`). Give each run a fresh output stem. Compare matching question IDs, dataset and catalog hashes, backend fingerprint and generation settings. If preparing a replacement index, choose a new collection and pass the same new `--index-dir` to `prepare`, `run` and `score`.

**Offline analysis.** With matching local artifacts, `score` needs no live services. With the complete development trace and mapped index at the default paths, `& $py -m evaluation.replay` checks the original evidence and compares selection policies using saved rankings. Replay cannot recreate new planner calls, subquery searches or generated answers. Keep traces private because they contain document text.

## 8. Limitations and future work

- **Deployment.** The application has no user authentication or tenant isolation. Keep it on a trusted local interface. In-process locks serialize indexing and protect document access, including during queries. There is no durable job queue or transaction spanning SQLite, Qdrant and disk.
- **Extraction and highlighting.** OCR is configured for English. Scan quality and complex layouts can affect extraction. Highlights follow Docling elements, so a citation can cover an entire table when the answer uses only two rows.
- **Answer quality.** Five sources may omit evidence distributed across sections. A correct status and valid source IDs can accompany an incomplete or incorrect answer. Check the original passages for consequential decisions.
- **Reproducibility.** The holdout set tests ten new questions on a shared corpus. Results do not establish performance on unseen document collections. Live service availability, model behavior and latency can vary.

See [Future improvements](./FUTURE_IMPROVEMENTS.md) for proposed extensions and the recorded evaluation decisions.
