# Architecture — Current State (As-Built)

> This document tracks what is **actually implemented** in `ecommerce/backend/`
> today, as opposed to `plan.md` (target design) and `TODO.md` (remaining work).
> It is kept up to date automatically whenever backend code changes — see
> "Keeping this document current" at the bottom.

Last reviewed: 2026-08-16

## Overview

The backend is a FastAPI service for an "Amazon Seller Support Assistant" — a
RAG chatbot intended to answer third-party Amazon sellers' questions about
fees, account rules, and code of conduct, grounded in the policy PDFs shipped
in this repo.

At the current stage, three pipeline stages are implemented:

- **Ingestion** — PDF parsing with a swappable strategy, exposed as a dev
  tool for comparing extraction quality; also parses whole documents
  page-by-page (`parse_document`) to feed chunking.
- **Chunking** — 6 swappable chunking strategies over parsed page text
  (`fixed`, `recursive`, `sentence_window`, `hierarchical`, `semantic`,
  `document_aware`), with the same settings/preview pattern as ingestion.
- **Generation** — a thin, provider-agnostic LLM client.

Everything else in the RAG pipeline — embedding, retrieval, reranking,
guardrails (scope enforcement), and conversation memory — exists only as
empty placeholder packages. `POST /chat` currently forwards the user's raw
query straight to the LLM with no retrieval and no citations.

## Directory layout

```
backend/
├── main.py                    # FastAPI app entrypoint, all routes
├── requirements.txt
├── Dockerfile
├── .env.example
├── ingestion/                 # ✅ implemented
│   ├── documents.py           #   hardcoded list of source PDFs
│   ├── config.py              #   parsing-strategy get/set, JSON-backed
│   └── pdf_parser.py          #   pymupdf / pdfplumber / layout_aware, page-1 or whole-document
├── chunking/                  # ✅ implemented
│   ├── config.py              #   chunking-strategy get/set, JSON-backed
│   └── chunker.py             #   fixed / recursive / sentence_window / hierarchical / semantic / document_aware
├── generation/                 # ✅ implemented
│   └── llm_client.py          #   OpenAI-SDK-compatible chat completion wrapper
├── embedding/                  # ⬜ empty stub
├── retrieval/                 # ⬜ empty stub
├── reranking/                 # ⬜ empty stub
├── guardrails/                # ⬜ empty stub
└── memory/                    # ⬜ empty stub
```

## `main.py` — routes

| Method & path | Purpose |
|---|---|
| `GET /health` | Liveness check. |
| `GET /config/parsing-strategy` | Returns the active PDF parsing strategy + valid options. |
| `POST /config/parsing-strategy` | Sets the active parsing strategy (validated against `VALID_STRATEGIES`). |
| `GET /ingestion/documents` | Lists the known source documents (shared by both ingestion and chunking preview UIs). |
| `POST /ingestion/preview` | Parses just the first page of a chosen document with a chosen strategy — a dev tool for comparing parser output side by side, not part of the chat flow. |
| `GET /config/chunking-strategy` | Returns the active chunking strategy + valid options. |
| `POST /config/chunking-strategy` | Sets the active chunking strategy (validated against `VALID_STRATEGIES`). |
| `POST /chunking/preview` | Parses the chosen document with the *currently configured parsing strategy*, then chunks it with a chosen chunking strategy. Returns up to 30 chunks plus a `total_chunks` count — a dev tool, not part of the chat flow. |
| `POST /chat` | Sends the user's query straight to the LLM with a fixed system prompt. **No retrieval, no reranking, no citations yet** — the system prompt explicitly tells the model it has no retrieved documents and to admit that rather than guess fee/policy specifics. |

CORS is restricted to `http://localhost:5173` (the Vite dev frontend).

## `ingestion/`

- **`documents.py`** — hardcoded list of the 3 seller-policy PDFs available
  for ingestion.
- **`config.py`** — persists the selected parsing strategy to a JSON file
  (`config_store.json`, written next to this module, git-ignored/created at
  runtime). Three strategies are defined: `pymupdf`, `pdfplumber`,
  `layout_aware`. Defaults to `pymupdf` when no store file exists yet.
- **`pdf_parser.py`** — `parse_document(strategy, document)` dispatches to
  one of three whole-document text-extraction backends and returns
  `[{"page": 1, "text": "..."}, ...]` (1-indexed, all pages):
  - `pymupdf` (via `fitz`) — fast, general text extraction.
  - `pdfplumber` — alternate extractor.
  - `layout_aware` — pdfplumber's `layout=True` mode, preserving
    column/spacing positions instead of linear reading order (useful for
    tables / multi-column PDFs).
  `parse_first_page(strategy, document)` is now a thin wrapper —
  `parse_document(...)[0]["text"]` — kept for the existing `/ingestion/preview`
  dev tool. Documents are resolved from `DATA_DIR` (default `/app/data`,
  overridable via env var — matches the Docker volume mount).

This module exists so a parsing strategy can be picked empirically (via
`/ingestion/preview`) before committing to a chunking approach, and its
whole-document output feeds `chunking/` directly.

## `chunking/` — 6 swappable chunking strategies

- **`config.py`** — exact mirror of `ingestion/config.py`: persists the
  selected chunking strategy to its own `config_store.json`. Defaults to
  `fixed` when no store file exists yet.
- **`chunker.py`** — `chunk_document(strategy, pages, document)` processes
  each page independently (chunks never span a page boundary, so every
  chunk maps unambiguously to one page for citations) and dispatches to one
  of six strategies, each returning a consistent schema
  (`chunk_id`, `document`, `page`, `strategy`, `text`, `metadata`):
  - `fixed` — 800-char sliding windows, 150-char overlap.
  - `recursive` — LangChain-style: splits on paragraph → line → sentence →
    word separators in turn, merging pieces up to 800 chars with overlap
    carried between groups.
  - `sentence_window` — one sentence per retrievable chunk; `metadata`
    carries the sentence ± 1 neighbor as `window_text` for context
    expansion at generation time.
  - `hierarchical` — paragraph-level "section" chunks, each further split
    into ≤400-char "leaf" chunks when oversized; both levels are returned,
    linked via `metadata.parent_id`.
  - `semantic` — walks sentences, grouping consecutive ones whose
    bag-of-words cosine similarity stays above a threshold. **This is a
    lexical proxy, not real embedding-based similarity** — `embedding/` is
    still an empty stub, so this is explicitly commented in code as a
    placeholder to swap out once real embeddings exist.
  - `document_aware` — regex-detects numbered clause headings (e.g.
    `3. Term and Termination.`); if a page has ≥2 such headings, it splits
    on clause boundaries, otherwise it falls back to paragraph splitting.
    Verified against the real PDFs: fires as `"clause"` on parts of the
    45-page Business Solutions Agreement and throughout the 8-page Code of
    Conduct, and falls back to `"fallback_paragraph"` on the short Selling
    Policies summary.

All size/overlap/threshold constants are reasonable defaults, not measured —
per `REQUIREMENT.md`'s ablation-table requirement, they should eventually be
tuned with real R@1/R@3/MRR@10/NDCG@3 numbers once retrieval exists.

## `generation/llm_client.py`

A thin, provider-agnostic wrapper around the OpenAI SDK's chat-completions
API. `_client()` points at `LLM_API_BASE` (env var, defaults to OpenAI's
API), with `LLM_API_KEY` optional — left unset for a self-hosted model.
`.env.example` currently configures this against a local Ollama server via
`host.docker.internal:11434/v1` running `qwen2.5:7b`. `generate(messages)`
takes `[{role, content}, ...]` and returns the assistant's text. Swapping
LLM providers/models is a config change, not a code change.

## Empty stubs — not yet implemented

| Package | Intended responsibility |
|---|---|
| `embedding/` | Generate vector embeddings for chunks. |
| `retrieval/` | Query the vector DB (Chroma, per `.env.example`) for relevant chunks given a user question — dense/sparse/hybrid. |
| `reranking/` | Re-score/reorder retrieved chunks before generation (e.g. cross-encoder). |
| `guardrails/` | Scope classifier: seller-in-scope vs. buyer question vs. other-platform question — currently only loosely enforced via the `/chat` system prompt text. |
| `memory/` | Conversation history, backed by a separate SQLite-container service (`MEMORY_HOST`/`MEMORY_PORT`), gated by `ENABLE_CHAT_MEMORY`. |

## Supporting files

- **`requirements.txt`** — fastapi, uvicorn, pydantic, openai, python-dotenv,
  pymupdf, pdfplumber.
- **`Dockerfile`** — Python 3.12-slim, installs deps, runs
  `uvicorn main:app` on port 8000.
- **`.env.example`** — documents the intended full architecture: Chroma as
  vector DB (`CHROMA_HOST`/`CHROMA_PORT`), a swappable LLM provider
  (`LLM_PROVIDER`/`LLM_MODEL`/`LLM_API_BASE`/`LLM_API_KEY`), a separate
  memory service (`MEMORY_HOST`/`MEMORY_PORT`, `ENABLE_CHAT_MEMORY`), and
  `DATA_DIR` for mounted source PDFs. Only `LLM_*` and `DATA_DIR` are
  actually consumed by code today.

## Related docs

- `plan.md` (repo root) — the target/planned architecture for the full RAG
  pipeline, evaluation harness, and frontend.
- `ecommerce/TODO.md` — the ordered implementation checklist to get from
  this state to that plan.
- `ecommerce/REQUIREMENT.md` — the original assignment requirements and
  grading criteria this project is built against.

## Keeping this document current

A Claude Code hook (`.claude/settings.json`, `PostToolUse` on `Edit`/`Write`
against `ecommerce/backend/**`) reminds Claude to review and update this file
whenever backend code changes, so it stays a reliable as-built reference
instead of drifting from the code like a stale doc would.
