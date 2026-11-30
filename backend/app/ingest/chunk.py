"""Semantic chunking for unstructured uploads: merge adjacent paragraphs about the same thing.

Structured documents (clause ids / numbered articles) are chunked by `parse.py` on their own
citation units. For free text, consecutive paragraphs are merged while (a) their embeddings stay
similar to the running chunk centroid and (b) the chunk stays under a size budget. Tables are
never merged with prose and never split.
"""

from __future__ import annotations

import numpy as np

from ..models import Chunk


def semantic_merge(
    chunks: list[Chunk], vectors: list[list[float]], threshold: float = 0.80, max_chars: int = 1400
) -> list[Chunk]:
    if not chunks:
        return []
    out: list[Chunk] = []
    cur = chunks[0].model_copy()
    centroid = np.asarray(vectors[0], dtype=np.float32)
    n = 1
    for ch, v in zip(chunks[1:], vectors[1:], strict=True):
        vec = np.asarray(v, dtype=np.float32)
        sim = float(centroid @ vec / (np.linalg.norm(centroid) * np.linalg.norm(vec) + 1e-9))
        mergeable = not cur.is_table and not ch.is_table and len(cur.text) + len(ch.text) <= max_chars
        if mergeable and sim >= threshold:
            cur.text = f"{cur.text}\n\n{ch.text}"
            centroid = (centroid * n + vec) / (n + 1)
            n += 1
        else:
            out.append(cur)
            cur, centroid, n = ch.model_copy(), vec, 1
    out.append(cur)
    return out
