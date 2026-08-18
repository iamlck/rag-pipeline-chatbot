from sentence_transformers import SentenceTransformer

_HF_MODEL_IDS = {
    "all-MiniLM-L6-v2": "sentence-transformers/all-MiniLM-L6-v2",
    "bge-small-en-v1.5": "BAAI/bge-small-en-v1.5",
    "e5-small-v2": "intfloat/e5-small-v2",
}

_BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

_MODEL_CACHE: dict[str, SentenceTransformer] = {}


def _get_model(model: str) -> SentenceTransformer:
    if model not in _MODEL_CACHE:
        hf_id = _HF_MODEL_IDS.get(model)
        if hf_id is None:
            raise ValueError(f"Unknown embedding model: {model}")
        _MODEL_CACHE[model] = SentenceTransformer(hf_id)
    return _MODEL_CACHE[model]


def _apply_prefix(model: str, texts: list[str], is_query: bool) -> list[str]:
    # e5 models require "query: "/"passage: " prefixes, and bge recommends an
    # instruction prefix on queries only — skipping these measurably hurts
    # retrieval quality for those model families.
    if model == "e5-small-v2":
        prefix = "query: " if is_query else "passage: "
        return [prefix + t for t in texts]
    if model == "bge-small-en-v1.5" and is_query:
        return [_BGE_QUERY_INSTRUCTION + t for t in texts]
    return texts


def embed_texts(model: str, texts: list[str], is_query: bool = False) -> list[list[float]]:
    prefixed = _apply_prefix(model, texts, is_query)
    vectors = _get_model(model).encode(prefixed, normalize_embeddings=True)
    return vectors.tolist()
