import json
from pathlib import Path

VALID_MODELS = ("all-MiniLM-L6-v2", "bge-small-en-v1.5", "e5-small-v2")
DEFAULT_MODEL = "all-MiniLM-L6-v2"

VALID_STORES = ("faiss", "chroma")
DEFAULT_STORE = "faiss"

_STORE_PATH = Path(__file__).parent / "config_store.json"


def _read() -> dict:
    if not _STORE_PATH.exists():
        return {}
    return json.loads(_STORE_PATH.read_text())


def _write(update: dict) -> None:
    current = _read()
    current.update(update)
    _STORE_PATH.write_text(json.dumps(current))


def get_embedding_model() -> str:
    return _read().get("embedding_model", DEFAULT_MODEL)


def set_embedding_model(model: str) -> None:
    if model not in VALID_MODELS:
        raise ValueError(f"Unknown embedding model: {model}")
    _write({"embedding_model": model})


def get_vector_store() -> str:
    return _read().get("vector_store", DEFAULT_STORE)


def set_vector_store(store: str) -> None:
    if store not in VALID_STORES:
        raise ValueError(f"Unknown vector store: {store}")
    _write({"vector_store": store})
