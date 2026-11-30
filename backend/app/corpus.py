"""Demo corpus loading + embedding cache (vectors are precomputed and committed so a cold start
spends zero embedding calls)."""

from __future__ import annotations

import glob
import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import get_settings
from .ingest.parse import parse_policy_md, parse_regulation_md
from .llm import get_llm
from .models import Chunk, Document
from .retrieval.index import HybridIndex

REGULATIONS = {
    "gdpr": ("gdpr.md", "GDPR", "https://eur-lex.europa.eu/eli/reg/2016/679/oj"),
    "rbi": ("rbi_itgov_2023.md", "RBI ITGRCA", "https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=12562&Mode=0"),
}


def load_demo_documents() -> tuple[list[Document], list[Document]]:
    d = get_settings().data_dir
    regs = [
        parse_regulation_md(rid, (d / "regulations" / fn).read_text(encoding="utf-8"), short, src)
        for rid, (fn, short, src) in REGULATIONS.items()
    ]
    pols = [
        parse_policy_md(Path(f).stem[3:], Path(f).read_text(encoding="utf-8"))
        for f in sorted(glob.glob(str(d / "policies" / "*.md")))
    ]
    return regs, pols


def _vec_path(name: str) -> Path:
    return get_settings().data_dir / "index" / f"{name}.npz"


async def embed_chunks(chunks: list[Chunk], name: str | None = None) -> np.ndarray:
    """Embed chunk texts, reusing the committed cache when the texts are unchanged."""
    texts = [f"{c.ref} — {c.section}\n{c.text}" for c in chunks]
    key = [c.id for c in chunks]
    if name:
        p = _vec_path(name)
        if p.exists():
            z = np.load(p, allow_pickle=False)
            if list(z["ids"]) == key and json.loads(str(z["texts_hash"])) == [hash_text(t) for t in texts]:
                return z["vectors"].astype(np.float32)
    vecs = np.asarray(await get_llm().embed(texts), dtype=np.float32)
    if name:
        p = _vec_path(name)
        os.makedirs(p.parent, exist_ok=True)
        np.savez_compressed(
            p,
            ids=np.asarray(key),
            vectors=vecs.astype(np.float16),
            texts_hash=json.dumps([hash_text(t) for t in texts]),
        )
    return vecs


def hash_text(t: str) -> str:
    import hashlib

    return hashlib.sha1(t.encode()).hexdigest()[:12]


@dataclass
class Corpus:
    regulations: list[Document]
    policies: list[Document]
    policy_index: HybridIndex
    reg_chunks: dict[str, Chunk]

    def regulation(self, rid: str) -> Document | None:
        return next((d for d in self.regulations if d.id == rid), None)


async def build_demo_corpus() -> Corpus:
    regs, pols = load_demo_documents()
    pchunks = [c for d in pols for c in d.chunks]
    pvecs = await embed_chunks(pchunks, "policies")
    return Corpus(
        regulations=regs,
        policies=pols,
        policy_index=HybridIndex("demo_policies", pchunks, pvecs),
        reg_chunks={c.id: c for d in regs for c in d.chunks},
    )
