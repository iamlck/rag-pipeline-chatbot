from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from chunking.chunker import chunk_document
from chunking.config import VALID_STRATEGIES as CHUNKING_STRATEGIES
from chunking.config import get_chunking_strategy, set_chunking_strategy
from embedding.config import VALID_MODELS as EMBEDDING_MODELS
from embedding.config import VALID_STORES as VECTOR_STORES
from embedding.config import get_embedding_model, get_vector_store, set_embedding_model, set_vector_store
from embedding.store import index_chunks
from embedding.store import search as search_embeddings
from generation.llm_client import generate
from ingestion.config import VALID_STRATEGIES as PARSING_STRATEGIES
from ingestion.config import get_parsing_strategy, set_parsing_strategy
from ingestion.documents import DOCUMENTS
from ingestion.pdf_parser import parse_document, parse_first_page

load_dotenv()

app = FastAPI(title="Amazon Seller Support Assistant")

SYSTEM_PROMPT = (
    "You are a support assistant for third-party sellers on Amazon's "
    "marketplace, helping with fees, account rules, and code of conduct. "
    "You do not yet have retrieved policy documents to ground your answers "
    "in — retrieval is not wired up yet. If asked something requiring a "
    "specific fee amount or policy rule, say you don't have that "
    "information available yet rather than guessing. Do not answer "
    "questions from Amazon buyers/customers or about other platforms "
    "(eBay, Etsy, etc.) — explain this assistant is for Amazon sellers only."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str
    query: str


class Citation(BaseModel):
    source: str
    page: int | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = []


class ParsingStrategyRequest(BaseModel):
    strategy: str


class PreviewRequest(BaseModel):
    strategy: str
    document: str


class ChunkingStrategyRequest(BaseModel):
    strategy: str


class ChunkingPreviewRequest(BaseModel):
    strategy: str
    document: str


class EmbeddingModelRequest(BaseModel):
    model: str


class VectorStoreRequest(BaseModel):
    store: str


class IndexRequest(BaseModel):
    embedding_model: str
    document: str
    vector_store: str


class SearchRequest(BaseModel):
    embedding_model: str
    query: str
    vector_store: str
    top_k: int = 5


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/config/parsing-strategy")
def get_parsing_strategy_config():
    return {"strategy": get_parsing_strategy(), "options": PARSING_STRATEGIES}


@app.post("/config/parsing-strategy")
def set_parsing_strategy_config(request: ParsingStrategyRequest):
    if request.strategy not in PARSING_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {request.strategy}")
    set_parsing_strategy(request.strategy)
    return {"strategy": request.strategy}


@app.get("/config/chunking-strategy")
def get_chunking_strategy_config():
    return {"strategy": get_chunking_strategy(), "options": CHUNKING_STRATEGIES}


@app.post("/config/chunking-strategy")
def set_chunking_strategy_config(request: ChunkingStrategyRequest):
    if request.strategy not in CHUNKING_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {request.strategy}")
    set_chunking_strategy(request.strategy)
    return {"strategy": request.strategy}


@app.get("/config/embedding-model")
def get_embedding_model_config():
    return {"model": get_embedding_model(), "options": EMBEDDING_MODELS}


@app.post("/config/embedding-model")
def set_embedding_model_config(request: EmbeddingModelRequest):
    if request.model not in EMBEDDING_MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model: {request.model}")
    set_embedding_model(request.model)
    return {"model": request.model}


@app.get("/config/vector-store")
def get_vector_store_config():
    return {"store": get_vector_store(), "options": VECTOR_STORES}


@app.post("/config/vector-store")
def set_vector_store_config(request: VectorStoreRequest):
    if request.store not in VECTOR_STORES:
        raise HTTPException(status_code=400, detail=f"Unknown store: {request.store}")
    set_vector_store(request.store)
    return {"store": request.store}


@app.get("/ingestion/documents")
def list_documents():
    return {"documents": DOCUMENTS}


@app.post("/ingestion/preview")
def preview_parsing(request: PreviewRequest):
    if request.strategy not in PARSING_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {request.strategy}")
    if request.document not in DOCUMENTS:
        raise HTTPException(status_code=400, detail=f"Unknown document: {request.document}")
    try:
        text = parse_first_page(request.strategy, request.document)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"text": text}


@app.post("/chunking/preview")
def preview_chunking(request: ChunkingPreviewRequest):
    if request.strategy not in CHUNKING_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {request.strategy}")
    if request.document not in DOCUMENTS:
        raise HTTPException(status_code=400, detail=f"Unknown document: {request.document}")
    try:
        pages = parse_document(get_parsing_strategy(), request.document)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    chunks = chunk_document(request.strategy, pages, request.document)
    max_preview_chunks = 30
    return {"chunks": chunks[:max_preview_chunks], "total_chunks": len(chunks)}


@app.post("/embedding/index")
def index_embeddings(request: IndexRequest):
    if request.embedding_model not in EMBEDDING_MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model: {request.embedding_model}")
    if request.vector_store not in VECTOR_STORES:
        raise HTTPException(status_code=400, detail=f"Unknown store: {request.vector_store}")
    if request.document not in DOCUMENTS:
        raise HTTPException(status_code=400, detail=f"Unknown document: {request.document}")
    try:
        pages = parse_document(get_parsing_strategy(), request.document)
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    chunks = chunk_document(get_chunking_strategy(), pages, request.document)
    return index_chunks(request.embedding_model, chunks, request.vector_store)


@app.post("/embedding/search")
def search_embedding_stores(request: SearchRequest):
    if request.embedding_model not in EMBEDDING_MODELS:
        raise HTTPException(status_code=400, detail=f"Unknown model: {request.embedding_model}")
    if request.vector_store not in VECTOR_STORES:
        raise HTTPException(status_code=400, detail=f"Unknown store: {request.vector_store}")
    results = search_embeddings(request.embedding_model, request.query, request.top_k, request.vector_store)
    return {"results": results, "store": request.vector_store}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    # Scope guard, retrieval, and reranking are not wired in yet — this
    # calls the LLM directly with no document grounding.
    try:
        answer = generate(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": request.query},
            ]
        )
    except Exception as error:
        answer = f"Couldn't reach the LLM ({error}). Is it running?"

    return ChatResponse(answer=answer, citations=[])
