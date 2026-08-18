import json
from pathlib import Path

VALID_STRATEGIES = ("fixed", "recursive", "sentence_window", "hierarchical", "semantic", "document_aware")
DEFAULT_STRATEGY = "fixed"

_STORE_PATH = Path(__file__).parent / "config_store.json"


def get_chunking_strategy() -> str:
    if not _STORE_PATH.exists():
        return DEFAULT_STRATEGY
    return json.loads(_STORE_PATH.read_text()).get("chunking_strategy", DEFAULT_STRATEGY)


def set_chunking_strategy(strategy: str) -> None:
    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"Unknown chunking strategy: {strategy}")
    _STORE_PATH.write_text(json.dumps({"chunking_strategy": strategy}))
