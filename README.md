# AI Document Assistant

[`Python 3.13`](requirements.txt) [`React 19`](frontend/package.json) [`Cloudflare Workers AI`](docs/TECHNICAL_DOCUMENTATION.md#5-retrieval-and-answer-generation)

Ask questions about your PDFs in plain language, then click a citation to check each claim against the highlighted passage in the original document.

[Demo](#demo) · [Getting started](#getting-started) · [Evaluation](#evaluation-and-testing) · [Technical documentation](docs/TECHNICAL_DOCUMENTATION.md)

![A two-part answer with the EUR 85 nightly hotel limit highlighted on page 2 of the operations handbook](docs/screenshots/citation-verification.webp)

*The answer gives the EUR 85 nightly limit. The highlighted policy also explains which fees count and who can approve an exception.*

## Demo

**[Watch the 33-second demo](docs/demo.mp4)** · [Download MP4](docs/demo.mp4?raw=true)

See how to upload a handbook, ask when nightly backups run and verify the schedule on page 8.

## Key features

- **Choose your sources.** Add or remove PDFs and search all indexed documents or a selection.
- **Read scans and structured PDFs.** Parsing preserves headings and tables, with English OCR for scanned text.
- **Search by meaning and keyword.** Hybrid retrieval combines semantic search and BM25 using Reciprocal Rank Fusion (RRF), then reranks the results.
- **Verify each claim.** Page citations open the original PDF beside the answer and highlight the cited passages.
- **Identify gaps and conflicts.** The assistant can flag unanswered parts, report insufficient evidence or cite conflicting statements.

## System architecture

[![React and FastAPI workflows for PDF indexing, hybrid retrieval, answer generation and citation highlighting](docs/ai-document-assistant-architecture.svg)](docs/ai-document-assistant-architecture.svg)

**Indexing.** FastAPI saves each PDF locally and tracks its status in SQLite. Background processing creates page-aware chunks of up to 512 tokens and stores text, embeddings and coordinates in Qdrant. A PDF becomes searchable only after indexing succeeds and the server confirms the original is available.

**Question answering.** By default, the retrieval-augmented generation (RAG) pipeline reranks up to 20 candidates. GPT-OSS 120B generates a response from up to five passages. FastAPI checks that every cited ID belongs to those passages before returning the answer.

## Application screenshots

| Upload your first PDF | Manage the knowledge base | Follow multiple citations |
| --- | --- | --- |
| [![First upload screen with an example citation](docs/screenshots/welcome-screen-first-time.webp)](docs/screenshots/welcome-screen-first-time.webp) | [![Two of three PDFs selected for search](docs/screenshots/knowledge-base.webp)](docs/screenshots/knowledge-base.webp) | [![Hotel and training policies cited separately on pages 2 and 12](docs/screenshots/rag-answer.webp)](docs/screenshots/rag-answer.webp) |

[View the citation and highlighted PDF side by side](docs/screenshots/citation-verification.webp)

## Technology stack

| Responsibility | Technologies |
| --- | --- |
| Frontend and PDF viewer | React, TypeScript, Vite, Tailwind CSS, TanStack Query, React-PDF, PDF.js |
| API and document storage | FastAPI, Pydantic, Uvicorn, SQLite, local filesystem |
| Document processing | pypdf, Docling, Tesseract OCR, Hugging Face Transformers |
| Retrieval and vector storage | Qdrant, dense vectors, BM25, RRF |
| Models on Cloudflare Workers AI | BGE-M3 for embeddings, BGE Reranker Base for reranking, GPT-OSS 120B for generation and optional planning |
| Testing and evaluation | pytest, Oxlint, TypeScript, Python evaluation runner and offline replay |

## Evaluation and testing

The [benchmark](evaluation/phase08_evaluation.json) contains **40 questions and 98 reference facts** across three PDFs. The holdout tests new questions on the same PDFs, so these results may differ on other document collections. The [automated runner](evaluation/runner.py) records retrieval rankings and generated answers, then scores evidence coverage, response status and citation structure.

| Baseline metric | Development (30 questions) | Holdout (10 questions) |
| --- | ---: | ---: |
| Mean evidence coverage in the final context | 79.5% | 88.5% |
| Questions with evidence for every reference fact | 19/28 | 8/10 |
| Responses matching the expected answer status | 24/30 | 10/10 |

Coverage is the share of reference facts supported by retrieved passages, averaged per question. On the development set, coverage fell from **94.0%** in the top 20 results to **79.5%** in the final five. Two development questions had no supporting facts. They count toward status matching because the expected response was `insufficient_evidence`.

**Answer quality.** All 68 development citations passed structural checks. A reviewer found that answers fully expressed 18 of 25 required facts for multi-part questions and 9 of 26 for summaries. Valid references and matching statuses alone cannot establish answer correctness.

**Why planning is opt-in.** The experimental planner can split multi-part questions or sample sections for summaries. On the eight holdout questions with comparable traces, both variants averaged 85.6% evidence coverage. With planning enabled, mean latency rose from 7.11 to 12.99 seconds and reported LLM usage increased. Baseline retrieval remains the default. To try planning, add `RAG_PLANNING=1` to the root `.env` and restart FastAPI.

**Software tests.** In the [clean-clone check](docs/TECHNICAL_DOCUMENTATION.md#local-verification), 258 Python tests passed and one was skipped. Frontend lint, the production build and a separate live upload-to-citation check also passed.

## Getting started

The verified Windows setup used Git, Python **3.13.2** with the `py` launcher, Node.js **22.14.0**, npm **10.9.2** and Tesseract **5.4.0** with English language data (`eng`). You also need a reachable Qdrant server with native BM25 and RRF support (tested with **1.20.3**) and a Cloudflare Workers AI account.

### 1. Install dependencies

Run these commands in PowerShell.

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

### 2. Configure services

Edit the root `.env` copied from [.env.example](.env.example). Keep credentials out of the frontend.

| Setting | Value |
| --- | --- |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Account ID and token authorized to run the three Workers AI models above. |
| `QDRANT_URL`, `QDRANT_API_KEY` | REST endpoint and key with permission to manage collections, indexes and points. |
| `QDRANT_COLLECTION` | Keep `rag_documents` or choose a dedicated collection. FastAPI creates it if missing. |
| `LLM_MODEL` | Keep `@cf/openai/gpt-oss-120b`. |
| `TESSERACT_PATH` | Leave blank if `tesseract` is on `PATH`. Otherwise set it to the executable, for example `"C:/Program Files/Tesseract-OCR/tesseract.exe"`. |

Keep the default in `frontend/.env`. The [template](frontend/.env.example) sets `VITE_API_BASE_URL=http://127.0.0.1:8000`. Allow network access on first use for Docling assets, the BGE-M3 tokenizer and the tiktoken encoding.

### 3. Start the application

Start both terminals at the repository root. In **terminal 1**, run a single API process.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In **terminal 2**, check the API and start the frontend.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Set-Location frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open the app at [http://127.0.0.1:5173](http://127.0.0.1:5173). The API runs at `http://127.0.0.1:8000` with [interactive API docs](http://127.0.0.1:8000/docs).

**Try the demo question.** Upload the [sample handbook](tests/fixtures/long_mixed_topics.pdf), wait for indexing, then ask *“When do nightly backup jobs run?”* Open the page 8 citation to verify **02:00 local time**. Indexing and questions consume Workers AI quota.

For OCR checks, startup issues and configuration details, see the [installation guide](docs/TECHNICAL_DOCUMENTATION.md#3-installation-and-configuration).

## Scope and limitations

AI Document Assistant runs locally for one user without authentication. Keep it on a trusted machine. Parsing and OCR run locally, but Cloudflare Workers AI receives extracted text and questions. Qdrant stores text, vectors and source metadata.

Each question is independent. Scan quality can affect extraction, highlights can span a whole table, and retrieval can miss details spread across sections. Check important claims against the original pages.

## Documentation

- [Technical reference](docs/TECHNICAL_DOCUMENTATION.md) · [API contracts](docs/TECHNICAL_DOCUMENTATION.md#6-api-and-frontend-integration)
- [Dataset and scoring protocol](evaluation/README.md) · [Runner and offline replay](evaluation/README_RUNNER.md) · [Recorded results](docs/TECHNICAL_DOCUMENTATION.md#recorded-results)
- [Future improvements](docs/FUTURE_IMPROVEMENTS.md)
