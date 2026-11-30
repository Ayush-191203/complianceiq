"""Verbatim-quote verification (the core of the citation-grounded refusal layer)."""

from __future__ import annotations

import re
import unicodedata


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"[‐-―]", "-", text)
    text = re.sub(r"[*_`|]", " ", text)  # markdown emphasis / table pipes
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_in_text(quote: str, text: str, min_ratio: float = 0.85) -> bool:
    """Exact match after normalisation; else ≥85% of the quote's 6-word shingles must appear
    (tolerates ellipses/whitespace, rejects paraphrase). Very short quotes must match exactly."""
    q, t = norm(quote).strip(" ."), norm(text)
    if len(q) < 12:
        return False
    if q in t:
        return True
    words = q.replace("...", " ").replace("…", " ").split()
    if len(words) < 8:
        return False
    sh = [" ".join(words[i : i + 6]) for i in range(len(words) - 5)]
    return sum(1 for x in sh if x in t) / len(sh) >= min_ratio
