import math
import re
from collections import Counter

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"\b\w+\b")
_CLAUSE_PATTERN = re.compile(r"(?m)^(\d+(?:\.\d+)*)\.?\s+([A-Z][^\n]{2,80})$")

FIXED_CHUNK_SIZE = 800
FIXED_OVERLAP = 150

RECURSIVE_SEPARATORS = ["\n\n", "\n", ". ", " "]
RECURSIVE_CHUNK_SIZE = 800
RECURSIVE_OVERLAP = 100

SENTENCE_WINDOW_RADIUS = 1

HIERARCHICAL_LEAF_SIZE = 400

SEMANTIC_SIMILARITY_THRESHOLD = 0.2
SEMANTIC_MAX_CHUNK_SIZE = 1000

DOCUMENT_AWARE_CHUNK_SIZE = 800


def chunk_document(strategy: str, pages: list[dict], document: str) -> list[dict]:
    chunks = []
    for page_entry in pages:
        page, text = page_entry["page"], page_entry["text"]
        if strategy == "fixed":
            chunks.extend(_chunk_fixed(text, page, document))
        elif strategy == "recursive":
            chunks.extend(_chunk_recursive(text, page, document))
        elif strategy == "sentence_window":
            chunks.extend(_chunk_sentence_window(text, page, document))
        elif strategy == "hierarchical":
            chunks.extend(_chunk_hierarchical(text, page, document))
        elif strategy == "semantic":
            chunks.extend(_chunk_semantic(text, page, document))
        elif strategy == "document_aware":
            chunks.extend(_chunk_document_aware(text, page, document))
        else:
            raise ValueError(f"Unknown strategy: {strategy}")
    return chunks


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT.split(text.strip()) if s.strip()]


def _split_paragraphs(text: str) -> list[str]:
    # Prefer blank-line paragraph breaks; fall back to single newlines if the
    # extracted text has too few blank lines to be useful (common with some
    # PDF text extraction, where paragraphs aren't separated by blank lines).
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if len(paragraphs) < 2:
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    return paragraphs


def _make_chunk(document: str, page: int, strategy: str, index: int, text: str, metadata: dict | None = None) -> dict:
    meta = {"char_count": len(text)}
    meta.update(metadata or {})
    return {
        "chunk_id": f"{document}:p{page}:{strategy}:{index}",
        "document": document,
        "page": page,
        "strategy": strategy,
        "text": text,
        "metadata": meta,
    }


def _hard_slice(text: str, size: int, overlap: int) -> list[str]:
    if not text:
        return []
    step = max(size - overlap, 1)
    pieces = []
    start = 0
    while start < len(text):
        piece = text[start : start + size]
        if piece.strip():
            pieces.append(piece)
        if start + size >= len(text):
            break
        start += step
    return pieces


# --- fixed -------------------------------------------------------------


def _chunk_fixed(text: str, page: int, document: str) -> list[dict]:
    chunks = []
    step = FIXED_CHUNK_SIZE - FIXED_OVERLAP
    start = 0
    index = 0
    while start < len(text):
        end = start + FIXED_CHUNK_SIZE
        piece = text[start:end]
        if piece.strip():
            chunks.append(
                _make_chunk(
                    document,
                    page,
                    "fixed",
                    index,
                    piece,
                    {"char_start": start, "char_end": min(end, len(text))},
                )
            )
            index += 1
        if end >= len(text):
            break
        start += step
    return chunks


# --- recursive -----------------------------------------------------------


def _split_text_recursive(text: str, separators: list[str], level: int) -> list[tuple[str, int]]:
    if len(text) <= RECURSIVE_CHUNK_SIZE:
        return [(text, level)] if text.strip() else []

    if not separators:
        return [(piece, level) for piece in _hard_slice(text, RECURSIVE_CHUNK_SIZE, RECURSIVE_OVERLAP)]

    separator = separators[0]
    pieces = [p for p in text.split(separator) if p.strip()]
    if len(pieces) <= 1:
        # This separator didn't actually split anything — try the next tier.
        return _split_text_recursive(text, separators[1:], level + 1)

    groups: list[tuple[str, int]] = []
    current = ""
    for piece in pieces:
        candidate = f"{current}{separator}{piece}" if current else piece
        if len(candidate) <= RECURSIVE_CHUNK_SIZE:
            current = candidate
            continue
        if current:
            groups.append((current, level))
            # Carry a small tail of the previous group into the next one for continuity.
            tail = current[-RECURSIVE_OVERLAP:] if len(current) > RECURSIVE_OVERLAP else current
            current = f"{tail}{separator}{piece}"
        else:
            current = piece
        if len(current) > RECURSIVE_CHUNK_SIZE:
            # A single piece from this separator tier is still too big — recurse deeper.
            groups.extend(_split_text_recursive(current, separators[1:], level + 1))
            current = ""
    if current.strip():
        if len(current) > RECURSIVE_CHUNK_SIZE:
            groups.extend(_split_text_recursive(current, separators[1:], level + 1))
        else:
            groups.append((current, level))
    return groups


def _chunk_recursive(text: str, page: int, document: str) -> list[dict]:
    pieces = _split_text_recursive(text, RECURSIVE_SEPARATORS, level=0)
    chunks = []
    for index, (piece, level) in enumerate(pieces):
        separator = RECURSIVE_SEPARATORS[level] if level < len(RECURSIVE_SEPARATORS) else "char"
        chunks.append(_make_chunk(document, page, "recursive", index, piece, {"separator": separator, "level": level}))
    return chunks


# --- sentence_window -----------------------------------------------------


def _chunk_sentence_window(text: str, page: int, document: str) -> list[dict]:
    sentences = _split_sentences(text)
    chunks = []
    for i, sentence in enumerate(sentences):
        window_start = max(0, i - SENTENCE_WINDOW_RADIUS)
        window_end = i + SENTENCE_WINDOW_RADIUS + 1
        window_text = " ".join(sentences[window_start:window_end])
        chunks.append(
            _make_chunk(
                document,
                page,
                "sentence_window",
                i,
                sentence,
                {
                    "window_text": window_text,
                    "sentence_index": i,
                    "window_radius": SENTENCE_WINDOW_RADIUS,
                },
            )
        )
    return chunks


# --- hierarchical ----------------------------------------------------------


def _chunk_hierarchical(text: str, page: int, document: str) -> list[dict]:
    paragraphs = _split_paragraphs(text)
    chunks = []
    for section_index, paragraph in enumerate(paragraphs):
        section_chunk = _make_chunk(
            document,
            page,
            "hierarchical",
            len(chunks),
            paragraph,
            {"level": "section", "parent_id": None, "section_index": section_index},
        )
        chunks.append(section_chunk)

        if len(paragraph) <= HIERARCHICAL_LEAF_SIZE:
            continue

        leaves = _split_text_recursive(paragraph, RECURSIVE_SEPARATORS, level=0)
        for leaf_index, (leaf_text, _level) in enumerate(leaves):
            chunks.append(
                _make_chunk(
                    document,
                    page,
                    "hierarchical",
                    len(chunks),
                    leaf_text,
                    {
                        "level": "leaf",
                        "parent_id": section_chunk["chunk_id"],
                        "section_index": section_index,
                        "leaf_index": leaf_index,
                    },
                )
            )
    return chunks


# --- semantic --------------------------------------------------------------


def _lexical_vector(sentence: str) -> Counter:
    return Counter(w.lower() for w in _WORD_RE.findall(sentence))


def _cosine_similarity(a: Counter, b: Counter) -> float:
    common = set(a) & set(b)
    dot = sum(a[w] * b[w] for w in common)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# PLACEHOLDER: lexical (bag-of-words) cosine similarity stands in for real
# embedding-based semantic similarity because embedding/ is not implemented
# yet. Once embedding/ exists, swap `_lexical_vector`/`_cosine_similarity`
# for a real sentence-embedding + cosine-similarity call — the public
# chunk_document() dispatch signature does not need to change.
def _chunk_semantic(text: str, page: int, document: str) -> list[dict]:
    sentences = _split_sentences(text)
    chunks = []
    current_sentences: list[str] = []
    current_vector: Counter = Counter()
    boundary_similarity = None

    def flush():
        if not current_sentences:
            return
        chunk_text = " ".join(current_sentences)
        chunks.append(
            _make_chunk(
                document,
                page,
                "semantic",
                len(chunks),
                chunk_text,
                {"boundary_similarity": boundary_similarity, "sentence_count": len(current_sentences)},
            )
        )

    for sentence in sentences:
        vector = _lexical_vector(sentence)
        if not current_sentences:
            current_sentences = [sentence]
            current_vector = vector
            continue

        similarity = _cosine_similarity(current_vector, vector)
        candidate_text = " ".join(current_sentences + [sentence])
        if similarity >= SEMANTIC_SIMILARITY_THRESHOLD and len(candidate_text) <= SEMANTIC_MAX_CHUNK_SIZE:
            current_sentences.append(sentence)
            current_vector.update(vector)
        else:
            flush()
            boundary_similarity = similarity
            current_sentences = [sentence]
            current_vector = vector
    flush()
    return chunks


# --- document_aware ----------------------------------------------------


def _chunk_document_aware(text: str, page: int, document: str) -> list[dict]:
    matches = list(_CLAUSE_PATTERN.finditer(text))
    if len(matches) >= 2:
        chunks = []
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            clause_text = text[start:end].strip()
            if not clause_text:
                continue
            chunks.append(
                _make_chunk(
                    document,
                    page,
                    "document_aware",
                    i,
                    clause_text,
                    {
                        "structure": "clause",
                        "clause_label": match.group(1),
                        "clause_title": match.group(2).strip(),
                    },
                )
            )
        return chunks

    chunks = []
    for i, paragraph in enumerate(_split_paragraphs(text)):
        pieces = [paragraph] if len(paragraph) <= DOCUMENT_AWARE_CHUNK_SIZE else _hard_slice(
            paragraph, DOCUMENT_AWARE_CHUNK_SIZE, 0
        )
        for piece in pieces:
            chunks.append(
                _make_chunk(
                    document,
                    page,
                    "document_aware",
                    len(chunks),
                    piece,
                    {"structure": "fallback_paragraph", "paragraph_index": i},
                )
            )
    return chunks
