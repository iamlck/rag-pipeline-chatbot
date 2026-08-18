import json
import zlib
from pathlib import Path

import faiss
import numpy as np

_INDEX_DIR = Path(__file__).parent / "faiss_indexes"


def _paths(model: str) -> tuple[Path, Path]:
    _INDEX_DIR.mkdir(exist_ok=True)
    return _INDEX_DIR / f"{model}.index", _INDEX_DIR / f"{model}_meta.json"


def _chunk_int_id(chunk_id: str) -> int:
    return zlib.crc32(chunk_id.encode())


def _load(model: str, dim: int):
    index_path, meta_path = _paths(model)
    if index_path.exists() and meta_path.exists():
        index = faiss.read_index(str(index_path))
        meta = json.loads(meta_path.read_text())
    else:
        index = faiss.IndexIDMap(faiss.IndexFlatIP(dim))
        meta = {}
    return index, meta


def _save(model: str, index, meta: dict) -> None:
    index_path, meta_path = _paths(model)
    faiss.write_index(index, str(index_path))
    meta_path.write_text(json.dumps(meta))


def upsert(model: str, chunks: list[dict], vectors: list[list[float]]) -> int:
    dim = len(vectors[0])
    index, meta = _load(model, dim)

    documents_in_batch = {c["document"] for c in chunks}
    stale_ids = [int(id_str) for id_str, entry in meta.items() if entry["document"] in documents_in_batch]
    if stale_ids:
        index.remove_ids(np.array(stale_ids, dtype=np.int64))
        for id_str in [str(i) for i in stale_ids]:
            meta.pop(id_str, None)

    ids = np.array([_chunk_int_id(c["chunk_id"]) for c in chunks], dtype=np.int64)
    matrix = np.array(vectors, dtype=np.float32)
    index.add_with_ids(matrix, ids)
    for chunk, int_id in zip(chunks, ids.tolist()):
        meta[str(int_id)] = {
            "chunk_id": chunk["chunk_id"],
            "document": chunk["document"],
            "page": chunk["page"],
            "text": chunk["text"],
        }

    _save(model, index, meta)
    return index.ntotal


def search(model: str, query_vector: list[float], top_k: int) -> list[dict]:
    index_path, meta_path = _paths(model)
    if not index_path.exists():
        return []
    index, meta = _load(model, len(query_vector))
    if index.ntotal == 0:
        return []

    query = np.array([query_vector], dtype=np.float32)
    scores, ids = index.search(query, min(top_k, index.ntotal))

    results = []
    for score, int_id in zip(scores[0], ids[0]):
        if int_id == -1:
            continue
        entry = meta.get(str(int_id))
        if entry is None:
            continue
        results.append(
            {
                "chunk_id": entry["chunk_id"],
                "document": entry["document"],
                "page": entry["page"],
                "text": entry["text"],
                "score": float(score),
            }
        )
    return results
