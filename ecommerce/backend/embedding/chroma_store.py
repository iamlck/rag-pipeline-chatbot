import os

import chromadb


def _client() -> chromadb.HttpClient:
    return chromadb.HttpClient(
        host=os.environ.get("CHROMA_HOST", "localhost"),
        port=int(os.environ.get("CHROMA_PORT", 8000)),
    )


def _collection(model: str):
    return _client().get_or_create_collection(f"chunks_{model}", metadata={"hnsw:space": "cosine"})


def upsert(model: str, chunks: list[dict], vectors: list[list[float]]) -> int:
    collection = _collection(model)
    collection.upsert(
        ids=[c["chunk_id"] for c in chunks],
        embeddings=vectors,
        documents=[c["text"] for c in chunks],
        metadatas=[{"document": c["document"], "page": c["page"], "strategy": c["strategy"]} for c in chunks],
    )
    return collection.count()


def search(model: str, query_vector: list[float], top_k: int) -> list[dict]:
    collection = _collection(model)
    if collection.count() == 0:
        return []
    result = collection.query(query_embeddings=[query_vector], n_results=min(top_k, collection.count()))

    results = []
    ids = result["ids"][0]
    documents = result["documents"][0]
    metadatas = result["metadatas"][0]
    distances = result["distances"][0]
    for chunk_id, text, metadata, distance in zip(ids, documents, metadatas, distances):
        results.append(
            {
                "chunk_id": chunk_id,
                "document": metadata["document"],
                "page": metadata["page"],
                "text": text,
                "score": 1 - distance,
            }
        )
    return results
