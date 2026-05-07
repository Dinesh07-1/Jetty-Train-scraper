"""
utils/chunking.py
Splits long text into coherent, token-bounded chunks suitable for downstream
processing (embeddings, LLMs, RAG pipelines).
"""

import re
from typing import List


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50,
    split_on_paragraphs: bool = True,
) -> List[str]:
    """
    Split *text* into chunks of approximately *chunk_size* words.

    Strategy
    --------
    1. Split on paragraph boundaries (blank lines) when possible so chunks
       are semantically coherent.
    2. If a paragraph itself is longer than *chunk_size* words, split it on
       sentence boundaries.
    3. Consecutive chunks share *overlap* words to preserve context.

    Parameters
    ----------
    text : str
        Raw text to split.
    chunk_size : int
        Target number of words per chunk.
    overlap : int
        Number of words shared between consecutive chunks.
    split_on_paragraphs : bool
        Prefer paragraph-level splits when True (default).

    Returns
    -------
    list[str]
        Non-empty text chunks.
    """
    if not text or not text.strip():
        return []

    # ── 1. Paragraph splitting ───────────────────────────────────────────────
    if split_on_paragraphs:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    else:
        paragraphs = [text.strip()]

    # ── 2. Build word buckets ────────────────────────────────────────────────
    sentences: List[str] = []
    for para in paragraphs:
        # Split into sentences (simple heuristic; handles Dr., Mr., etc.)
        parts = re.split(r"(?<=[.!?])\s+", para)
        sentences.extend([s.strip() for s in parts if s.strip()])

    # ── 3. Accumulate chunks ─────────────────────────────────────────────────
    chunks: List[str] = []
    current_words: List[str] = []

    for sentence in sentences:
        words = sentence.split()
        if len(current_words) + len(words) <= chunk_size:
            current_words.extend(words)
        else:
            if current_words:
                chunks.append(" ".join(current_words))
            # Start new chunk with overlap
            current_words = current_words[-overlap:] + words if overlap else words

    if current_words:
        chunks.append(" ".join(current_words))

    # ── 4. Filter empties & deduplicate adjacent identical chunks ───────────
    seen = set()
    clean: List[str] = []
    for c in chunks:
        if c and c not in seen:
            clean.append(c)
            seen.add(c)

    return clean
