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

At the current stage, four pipeline stages are implemented:

- **Ingestion** — PDF parsing with a swappable strategy, exposed as a dev
  tool for comparing extraction quality; also parses whole documents
  page-by-page (`parse_document`) to feed chunking.
- **Chunking** — 6 swappable chunking strategies over parsed page text
  (`fixed`, `recursive`, `sentence_window`, `hierarchical`, `semantic`,
  `document_aware`), with the same settings/preview pattern as ingestion.
- **Embedding** — 3 swappable local Hugging Face embedding models, with
  every indexing run writing to **both** FAISS and ChromaDB so the two can
  be compared directly.
- **Generation** — a thin, provider-agnostic LLM client.

Everything else in the RAG pipeline — retrieval, reranking, guardrails
(scope enforcement), and conversation memory — exists only as empty
placeholder packages. `POST /chat` currently forwards the user's raw query
straight to the LLM with no retrieval and no citations.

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
├── embedding/                  # ✅ implemented
│   ├── config.py               #   embedding-model get/set, JSON-backed
│   ├── embedder.py             #   sentence-transformers model loading + encode
│   ├── faiss_store.py          #   local FAISS index per model, file-backed
│   ├── chroma_store.py         #   Chroma collection per model, HTTP client
│   └── store.py                #   composes both stores for index/search
├── generation/                 # ✅ implemented
│   └── llm_client.py          #   OpenAI-SDK-compatible chat completion wrapper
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
| `GET /config/embedding-model` | Returns the active embedding model + valid options. |
| `POST /config/embedding-model` | Sets the active embedding model (validated against `VALID_MODELS`). |
| `GET /config/vector-store` | Returns the active vector store (`faiss` or `chroma`) + valid options. |
| `POST /config/vector-store` | Sets the active vector store (validated against `VALID_STORES`). |
| `POST /embedding/index` | Parses + chunks the chosen document with the *currently configured* parsing/chunking strategies, embeds the chunks with the given `embedding_model`, and upserts them into the one given `vector_store`. Returns `{chunk_count, store, count}`. |
| `POST /embedding/search` | Embeds a query with the given `embedding_model` and returns top-k results from the one given `vector_store`, as `{results, store}`. |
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
    bag-of-words cosine similarity stays above a threshold. **This is still
    a lexical proxy, not real embedding-based similarity** — it predates
    `embedding/` and hasn't been switched over yet, so it's explicitly
    commented in code as a placeholder; `embedding/embedder.py`'s
    `embed_texts()` now exists and would be the natural replacement.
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

## `embedding/` — 3 local models, choice of vector store

- **`config.py`** — persists two independent settings to one shared
  `config_store.json`: the embedding model and the vector store, each with
  its own `get_*`/`set_*` pair. Reads/writes merge into the existing JSON
  dict (`_read()`/`_write()`) rather than overwriting the file, since two
  unrelated settings share it — writing one must not silently erase the
  other. Three embedding models, all 384-dimensional, chosen to be
  architecturally different for the embedding-model ablation `plan.md`
  calls for: `all-MiniLM-L6-v2`, `bge-small-en-v1.5`, `e5-small-v2`
  (default). Two vector stores: `faiss`, `chroma` (default) — exactly one
  is active per index/search call, not both; a document indexed into one
  store is invisible to the other unless indexed into it separately.
- **`embedder.py`** — `embed_texts(model, texts, is_query)` loads the
  matching `sentence-transformers` model (cached in-process after first
  load, since loading is expensive) and encodes with
  `normalize_embeddings=True` so cosine similarity reduces to a dot
  product. Applies each model's recommended query/passage prefix internally
  (`e5-small-v2`: `"query: "`/`"passage: "`; `bge-small-en-v1.5`: an
  instruction prefix on queries only; `all-MiniLM-L6-v2`: none) — skipping
  this measurably hurts retrieval quality for the two models that expect it.
- **`faiss_store.py`** — one `faiss.IndexIDMap(IndexFlatIP)` file per model
  under `faiss_indexes/` (git-ignored), plus a JSON sidecar mapping each
  chunk's stable integer id (`zlib.crc32` of its `chunk_id`) back to its
  document/page/text. `upsert()` removes any existing ids for the
  document(s) in the batch before adding the new ones, so re-indexing a
  document replaces rather than duplicates its vectors.
- **`chroma_store.py`** — connects to the `chroma` docker-compose service
  via `chromadb.HttpClient` (`CHROMA_HOST`/`CHROMA_PORT`, previously
  declared in `.env.example` but unused until now), one collection per
  model (`chunks_{model}`), created with `hnsw:space: "cosine"` so its
  distance is directly convertible to a similarity score
  (`1 - distance`) comparable to FAISS's. Uses Chroma's native
  `collection.upsert()` for the same replace-not-duplicate behavior.
- **`store.py`** — thin dispatch layer: `index_chunks(model, chunks, store)`
  embeds once and upserts into whichever backend `store` names;
  `search(model, query, top_k, store)` embeds the query once and queries
  only that backend. A `_BACKENDS = {"faiss": faiss_store, "chroma": chroma_store}`
  lookup keeps this a single dispatch point rather than an if/elif per
  caller.

Verified against the real PDFs: indexing and searching all 3 models against
each store independently (via explicit `vector_store` selection) returns
correct, consistent results, the shared `config_store.json` correctly keeps
`embedding_model` and `vector_store` independent (setting one doesn't
clobber the other — this was an actual bug caught during implementation,
since the original single-key JSON-overwrite pattern from `chunking/config.py`
doesn't hold once two keys share one file), and FAISS/ChromaDB return
near-identical scores for the same model+query (confirming the cosine-space
alignment still holds per-store).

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
| `retrieval/` | Query the vector stores for relevant chunks given a user question — dense/sparse/hybrid, and actually wire retrieval into `/chat`. |
| `reranking/` | Re-score/reorder retrieved chunks before generation (e.g. cross-encoder). |
| `guardrails/` | Scope classifier: seller-in-scope vs. buyer question vs. other-platform question — currently only loosely enforced via the `/chat` system prompt text. |
| `memory/` | Conversation history, backed by a separate SQLite-container service (`MEMORY_HOST`/`MEMORY_PORT`), gated by `ENABLE_CHAT_MEMORY`. |

## Supporting files

- **`requirements.txt`** — fastapi, uvicorn, pydantic, openai, python-dotenv,
  pymupdf, pdfplumber, sentence-transformers, faiss-cpu, chromadb. The last
  three are a substantially heavier dependency set (pulls in `torch`) than
  everything before them — an accepted tradeoff for local, no-API-key
  embeddings.
- **`Dockerfile`** — Python 3.12-slim, installs deps, runs
  `uvicorn main:app` on port 8000.
- **`.env.example`** — documents the intended full architecture: Chroma as
  vector DB (`CHROMA_HOST`/`CHROMA_PORT` — now actually consumed by
  `embedding/chroma_store.py`), a swappable LLM provider
  (`LLM_PROVIDER`/`LLM_MODEL`/`LLM_API_BASE`/`LLM_API_KEY`), a separate
  memory service (`MEMORY_HOST`/`MEMORY_PORT`, `ENABLE_CHAT_MEMORY`), and
  `DATA_DIR` for mounted source PDFs. Embedding model choice is *not* an
  env var — like parsing/chunking strategy, it's an in-app runtime setting
  (`embedding/config_store.json`), not an infra endpoint. `LLM_*`,
  `DATA_DIR`, and now `CHROMA_HOST`/`CHROMA_PORT` are consumed by code
  today; `MEMORY_*`/`ENABLE_CHAT_MEMORY` are not yet.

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
