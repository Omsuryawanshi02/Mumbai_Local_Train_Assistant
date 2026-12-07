# Mumbai Local Train Assistant

A grounded Retrieval-Augmented Generation (RAG) assistant for Mumbai suburban railway questions across **Central**, **Western**, **Harbour**, and **Trans-Harbour** lines—covering routes, timetable guidance, UTS & paper ticketing, season passes, refunds/cancellations, AC locals, and passenger rules.

> **Stack:** FastAPI · Google ADK (`Gemini`) · NVIDIA NIM Embeddings · Pinecone Serverless · Vanilla HTML/SSE UI · Docker

[Features](#features) · [Architecture](#architecture) · [Quickstart](#quickstart-local) · [Docker](#run-with-docker) · [API](#api-reference) · [Configuration](#configuration) · [Tests](#tests) · [Troubleshooting](#troubleshooting)

---

## Features

- **Strictly Grounded Answers:** The system prompt forbids answering factual railway questions from model memory. Every factual query flows through `search_knowledge_base()`; if nothing matches, the assistant says so explicitly.
- **Inline Citations & Source Cards:** Every retrieved chunk preserves `source`, `title`, `page`, `section`, and `doc_type`, returned alongside responses in `sources[]`.
- **Streaming Chat UI:** Zero-build single-page app (`web/index.html`) using Server-Sent Events (`POST /chat/stream`) with automatic fallback to `POST /chat`.
- **Idempotent Ingestion:** Chunk IDs are content hashes, so re-running ingestion updates vectors cleanly without duplicates.
- **Dated-Snapshot Awareness:** Quotes effective dates from source documents and reminds travelers to verify live schedules, delays, and platforms officially.

---

## Architecture

```mermaid
flowchart LR
    U["Browser (web/index.html)"] -->|"POST /chat or /chat/stream"| API["FastAPI (app/main.py)"]
    API --> ADK["Google ADK Agent (app/agent/assistant.py)"]
    ADK -->|"calls tool"| Tool["search_knowledge_base()"]
    Tool -->|"query embedding"| NIM["NVIDIA NIM (input_type=query)"]
    NIM --> PC["Pinecone Serverless (cosine top-k)"]
    PC -->|"ranked passages"| Tool
    Tool --> ADK
    ADK -->|"grounded answer + sources[]"| U
```

**Offline Ingestion Pipeline:**

```mermaid
flowchart LR
    Docs["data/knowledge/** (.md, .txt, .pdf, .csv)"] --> Load["Load & extract metadata"]
    Load --> Chunk["Heading-aware chunker"]
    Chunk --> Embed["NVIDIA NIM (input_type=passage)"]
    Embed --> Upsert["Pinecone upsert (namespace)"]
```

---

## Quickstart (Local)

### 1. Prerequisites

- **Python 3.11+** (tested on Python 3.14)
- API keys for:
  - [Google AI Studio (Gemini)](https://aistudio.google.com/app/apikey)
  - [NVIDIA NIM](https://build.nvidia.com)
  - [Pinecone](https://app.pinecone.io)

### 2. Create a Virtual Environment & Install Dependencies

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` (if `.env` does not already exist) and fill in your three API keys:

```env
GOOGLE_API_KEY=your_google_api_key
NVIDIA_API_KEY=your_nvidia_api_key
PINECONE_API_KEY=your_pinecone_api_key
```

All other variables already have sensible defaults (see [Configuration](#configuration)).

### 4. Add Knowledge Documents

Place `.md`, `.txt`, `.pdf`, or `.csv` files inside `data/knowledge/` (subfolders supported). A seed reference document is included at `data/knowledge/mumbai_local_train_reference.md`.

Filenames automatically hint `doc_type` metadata (for example: `refund_rules.pdf` → `refunds`, `season_pass.md` → `passes`, `timetable_2026.pdf` → `timings`). You can override metadata in Markdown using YAML front matter:

```markdown
---
title: Refund and Cancellation Rules
doc_type: refunds
---
```

### 5. Ingest into Pinecone

```powershell
# Preview files and chunking without calling NVIDIA or Pinecone
python -m scripts.ingest --dry-run

# Embed and upsert (creates the Pinecone index on first run; --reset clears existing namespace vectors first)
python -m scripts.ingest --reset
```

Omit `--reset` for incremental updates, or pass `--json` for machine-readable output.

### 6. Start the Server

```powershell
python -m uvicorn app.main:app --reload
```

> **Tip (Windows):** Invoking `python -m uvicorn` avoids Windows Application Control blocks on unsigned `.venv\Scripts\uvicorn.exe` shims. If port `8000` is already occupied, pass `--port 8001`.

Open **http://127.0.0.1:8000** for the chat UI, or **http://127.0.0.1:8000/docs** for interactive OpenAPI docs.

---

## Run with Docker

The repository includes `Dockerfile`, `docker-compose.yml`, and `.dockerignore`.

1. Ensure `.env` exists in the project root with your API keys.
2. Ensure your Pinecone index has been populated at least once:
   ```powershell
   docker compose run --rm agent python -m scripts.ingest
   ```
3. Build and start the container:
   ```powershell
   docker compose up --build
   ```

The service listens on **`http://127.0.0.1:8000`** with an automated `/health` check and `unless-stopped` restart policy.

---

## API Reference

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the single-page chat UI (`web/index.html`) |
| `GET` | `/health` | Returns config status, document count, and Pinecone index readiness |
| `POST` | `/chat` | Synchronous chat response with `answer`, `sources`, `session_id`, `latency_ms` |
| `POST` | `/chat/stream` | Server-Sent Events stream (`token`, `sources`, `done`, `error`) |

### `POST /chat`

```powershell
curl.exe -X POST http://127.0.0.1:8000/chat `
  -H "Content-Type: application/json" `
  -d '{\"message\":\"Can I use a second-class ticket on an AC local?\"}'
```

```json
{
  "session_id": "8f2c...",
  "answer": "No. A second-class ticket is not valid on an AC service ...",
  "sources": [
    {
      "source": "mumbai_local_train_reference.md",
      "title": "Mumbai Local Railway — Raw Reference Data",
      "page": null,
      "section": "AC Local Services",
      "doc_type": "general",
      "score": 0.73,
      "snippet": "Passengers must hold a valid ticket or season ticket ..."
    }
  ],
  "latency_ms": 1840,
  "model": "gemini-3.5-flash-lite"
}
```

Pass the returned `session_id` on follow-up requests to preserve multi-turn conversation state.

### `POST /chat/stream`

```powershell
curl.exe -N -X POST http://127.0.0.1:8000/chat/stream `
  -H "Content-Type: application/json" `
  -d '{\"message\":\"What are the season ticket durations?\"}'
```

Streamed events:

```text
event: token
data: {"type":"token","text":"Season tickets are listed "}

event: sources
data: {"type":"sources","sources":[...]}

event: done
data: {"type":"done","session_id":"8f2c..."}
```

---

## Configuration

All settings load from `.env` or environment variables via `pydantic-settings` (`app/config.py`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_NAME` | `Mumbai Local Train Assistant` | API title and health label |
| `ENVIRONMENT` | `development` | Environment label |
| `GOOGLE_API_KEY` | — | Gemini API key for Google ADK |
| `GEMINI_MODEL` | `gemini-2.5-flash` *(code)* / `gemini-3.5-flash-lite` *(`.env.example`)* | Gemini model ID |
| `NVIDIA_API_KEY` | — | NVIDIA NIM API key for embeddings |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` | NVIDIA NIM OpenAI-compatible base URL |
| `NVIDIA_EMBED_MODEL` | `nvidia/nemotron-3.5-embed-1b` | Embedding model (`input_type` aware) |
| `EMBED_DIM` | `2048` | Vector dimension (must match model and Pinecone index) |
| `EMBED_BATCH_SIZE` | `32` | Passages per embedding batch |
| `EMBED_TIMEOUT_SECONDS` | `60.0` | HTTP timeout for NVIDIA embedding calls |
| `PINECONE_API_KEY` | — | Pinecone API key |
| `PINECONE_INDEX_NAME` | `mumbai-local-kb` | Serverless Pinecone index name |
| `PINECONE_NAMESPACE` | `knowledge` | Namespace inside the index |
| `PINECONE_CLOUD` / `PINECONE_REGION` | `aws` / `us-east-1` | Serverless index cloud & region |
| `KNOWLEDGE_DIR` | `data/knowledge` | Source documents directory |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `150` | Chunk size & overlap in characters |
| `TOP_K` | `6` | Passages retrieved per query (`1`–`20`) |
| `MIN_SCORE` | `0.0` | Optional minimum cosine similarity threshold |

> **Switching embedding models:** Update `NVIDIA_EMBED_MODEL` and `EMBED_DIM` together, then recreate or target a matching-dimension Pinecone index and run `python -m scripts.ingest --reset`. Pinecone does not allow resizing an existing index's dimension.

---

## Knowledge Base Notes

| Format | Ingestion Behaviour |
| --- | --- |
| `.md` / `.txt` | Heading-aware sectioning; supports YAML front matter (`title`, `doc_type`) |
| `.pdf` | Page-by-page extraction with page-number citations (`pypdf` default; optional PyMuPDF fast path) |
| `.csv` | Grouped 25 rows per segment with headers repeated as `column: value` |

- **Scanned PDFs:** Image-only PDFs are skipped and reported as `no extractable text`—run OCR externally before ingesting.
- **Wide Tables:** Prefer `.csv` for large timetable spreadsheets for cleaner row-level retrieval.
- **Privacy:** Never add personal tickets, PNRs, or payment details into `data/knowledge/`.

---

## Project Structure

```text
.
├── app/
│   ├── main.py              # FastAPI app, routes, SSE streaming, /health probe
│   ├── config.py            # pydantic-settings configuration
│   ├── schemas.py           # Request/response, Source, Health, and Ingest models
│   ├── errors.py            # Typed exceptions mapped to HTTP status codes
│   ├── agent/
│   │   ├── assistant.py     # Google ADK Agent, Runner, and in-memory sessions
│   │   └── prompts.py       # Grounded-answer system instructions
│   └── rag/
│       ├── loaders.py       # Markdown, TXT, PDF, and CSV loaders
│       ├── chunker.py       # Heading-aware text chunking with overlap
│       ├── embeddings.py    # Async NVIDIA NIM embedding client with retries
│       ├── vectorstore.py   # Pinecone serverless index management & queries
│       ├── ingest.py        # End-to-end ingestion orchestration
│       └── retriever.py     # RetrievalService & search_knowledge_base tool
├── data/
│   └── knowledge/           # Corpus directory (bundled seed reference included)
├── scripts/
│   └── ingest.py            # CLI ingestion entry point
├── tests/                   # Offline pytest suite (mocked NVIDIA, Pinecone, ADK)
├── web/
│   └── index.html           # Single-file chat UI
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .env.example
├── requirements.txt
└── requirements-dev.txt
```

---

## Tests

Install dev dependencies and run the offline test suite (mocks NVIDIA NIM, Pinecone, and Google ADK—no API keys or network access required):

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

---

## Troubleshooting

| Symptom | Cause & Fix |
| --- | --- |
| `Application Control policy has blocked this file` (`uvicorn.exe`) | Windows blocks unsigned `.venv\Scripts\*.exe` shims. Run `python -m uvicorn app.main:app --reload` and `python -m pytest` instead. |
| `[WinError 10013]` on startup | Port `8000` is already in use or reserved. Stop the existing process or run with `--port 8001`. |
| UI banner: `Pinecone index not ready` | Run `python -m scripts.ingest` if you haven't ingested yet. If already ingested, `/health` may have hit its 5s Pinecone probe timeout—refresh the page. |
| `503 missing_credential` on `/chat` | Add `GOOGLE_API_KEY` to `.env` and restart the server. |
| `503 empty_corpus` | Add `.md`/`.txt`/`.pdf`/`.csv` files to `data/knowledge/` and run `python -m scripts.ingest`. |
| `index_dimension_mismatch` | `EMBED_DIM` does not match your Pinecone index dimension. Align `EMBED_DIM` or recreate the index and re-ingest. |
| `502` / `The assistant model returned an error` | Check `GOOGLE_API_KEY`, Gemini quota, and `GEMINI_MODEL` in `.env` (restart server after editing `.env`). |
| Ingest `410 Gone` from NVIDIA | Embedding model ID retired; update `NVIDIA_EMBED_MODEL` and re-ingest with `--reset`. |
| `403` / `404` from Pinecone | Verify `PINECONE_API_KEY`, `PINECONE_CLOUD`, and `PINECONE_REGION`. |

---

## Accuracy & Safety

This project is a **reference assistant**, not an official Indian Railways service. The bundled knowledge snapshot is dated **6 December 2026** and cannot verify live train running, delays, cancellations, or platform changes. Always confirm travel-critical details via official Central/Western Railway timetables, UTS/IRCTC, station indicators, and railway staff. The assistant will never request OTPs, PINs, or passwords.
