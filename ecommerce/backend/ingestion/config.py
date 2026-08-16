import json
from pathlib import Path

VALID_STRATEGIES = ("pymupdf", "pdfplumber", "layout_aware")
DEFAULT_STRATEGY = "pymupdf"

_STORE_PATH = Path(__file__).parent / "config_store.json"


def get_parsing_strategy() -> str:
    if not _STORE_PATH.exists():
        return DEFAULT_STRATEGY
    return json.loads(_STORE_PATH.read_text()).get("parsing_strategy", DEFAULT_STRATEGY)


def set_parsing_strategy(strategy: str) -> None:
    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"Unknown parsing strategy: {strategy}")
    _STORE_PATH.write_text(json.dumps({"parsing_strategy": strategy}))
