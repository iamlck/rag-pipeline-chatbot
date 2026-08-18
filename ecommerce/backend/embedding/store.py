from embedding import chroma_store, faiss_store
from embedding.embedder import embed_texts

_BACKENDS = {"faiss": faiss_store, "chroma": chroma_store}


def _backend(store: str):
    backend = _BACKENDS.get(store)
    if backend is None:
        raise ValueError(f"Unknown vector store: {store}")
    return backend


def index_chunks(model: str, chunks: list[dict], store: str) -> dict:
    vectors = embed_texts(model, [c["text"] for c in chunks], is_query=False)
    count = _backend(store).upsert(model, chunks, vectors)
    return {"chunk_count": len(chunks), "store": store, "count": count}


def search(model: str, query: str, top_k: int, store: str) -> list[dict]:
    query_vector = embed_texts(model, [query], is_query=True)[0]
    return _backend(store).search(model, query_vector, top_k)
