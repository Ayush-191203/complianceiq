"""Hybrid retrieval: dense (Qdrant) + BM25 → Reciprocal Rank Fusion → cross-encoder rerank → MMR.

Every stage's rank is kept on the result so the UI can explain *why* a clause was retrieved and
the eval can ablate stages (dense-only, BM25-only, hybrid, hybrid+rerank, full).
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import structlog
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from rank_bm25 import BM25Okapi

from ..config import get_settings
from ..models import Chunk

log = structlog.get_logger()
Mode = Literal["dense", "bm25", "hybrid", "hybrid_rerank", "full"]

_STOP = set(
    """a an and are as at be by can do does for from has have how in into is it its of on or that the their this
    to was were what when where which who why will with shall must should may any all such other than then
    those these each within without under over per""".split()
)


def tokenize(text: str) -> list[str]:
    return [w[:6] for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP and len(w) > 1]


@dataclass
class Hit:
    chunk: Chunk
    score: float
    dense_rank: int | None = None
    bm25_rank: int | None = None
    rrf: float = 0.0
    rerank: float | None = None
    stages: dict = field(default_factory=dict)


class _Reranker:
    """Lazy FlashRank cross-encoder (ms-marco-TinyBERT, ~4 MB ONNX) — loaded on first use."""

    _lock = threading.Lock()
    _ranker = None

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._ranker is None:
                from flashrank import Ranker  # lazy: keeps cold start light

                s = get_settings()
                cls._ranker = Ranker(model_name=s.reranker_model, cache_dir=str(s.runtime_dir / "models"))
            return cls._ranker


def rerank_scores(query: str, texts: list[str]) -> list[float]:
    from flashrank import RerankRequest

    res = _Reranker.get().rerank(
        RerankRequest(query=query, passages=[{"id": i, "text": t} for i, t in enumerate(texts)])
    )
    by_id = {r["id"]: float(r["score"]) for r in res}
    return [by_id[i] for i in range(len(texts))]


class HybridIndex:
    def __init__(self, name: str, chunks: list[Chunk], vectors: np.ndarray):
        s = get_settings()
        self.s = s
        self.name = name
        self.chunks = chunks
        self.vectors = vectors.astype(np.float32)
        self.bm25 = BM25Okapi([tokenize(f"{c.ref} {c.section} {c.text}") for c in chunks])
        self.qdrant = (
            QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key or None)
            if s.qdrant_url
            else QdrantClient(location=":memory:")
        )
        self.collection = f"ciq_{name}"
        if self.qdrant.collection_exists(self.collection):
            self.qdrant.delete_collection(self.collection)
        self.qdrant.create_collection(
            self.collection, vectors_config=VectorParams(size=self.vectors.shape[1], distance=Distance.COSINE)
        )
        self.qdrant.upsert(
            self.collection,
            points=[
                PointStruct(id=i, vector=self.vectors[i].tolist(), payload={"chunk_id": c.id, "doc": c.doc_id})
                for i, c in enumerate(chunks)
            ],
        )

    # ------------------------------------------------------------ stages
    def _dense(self, qvec: list[float], k: int, doc_ids: set[str] | None) -> list[int]:
        res = self.qdrant.query_points(self.collection, query=qvec, limit=k if not doc_ids else k * 4).points
        idx = [int(p.id) for p in res]
        return [i for i in idx if not doc_ids or self.chunks[i].doc_id in doc_ids][:k]

    def _bm25(self, query: str, k: int, doc_ids: set[str] | None) -> list[int]:
        scores = self.bm25.get_scores(tokenize(query))
        order = np.argsort(-scores)
        return [int(i) for i in order if scores[i] > 0 and (not doc_ids or self.chunks[i].doc_id in doc_ids)][:k]

    def _mmr(self, cand: list[int], rel: dict[int, float], k: int, lam: float) -> list[int]:
        chosen: list[int] = []
        rest = list(cand)
        rmax = max(rel.values()) or 1.0
        while rest and len(chosen) < k:

            def score(i: int) -> float:
                div = max((float(self.vectors[i] @ self.vectors[j]) for j in chosen), default=0.0)
                return lam * (rel[i] / rmax) - (1 - lam) * div

            best = max(rest, key=score)
            chosen.append(best)
            rest.remove(best)
        return chosen

    # ------------------------------------------------------------ public
    def search(
        self,
        query: str,
        qvec: list[float],
        *,
        k: int | None = None,
        mode: Mode = "full",
        doc_ids: set[str] | None = None,
    ) -> list[Hit]:
        s = self.s
        k = k or s.final_k
        dense = self._dense(qvec, s.retrieve_k, doc_ids) if mode != "bm25" else []
        sparse = self._bm25(query, s.retrieve_k, doc_ids) if mode != "dense" else []
        if mode == "dense":
            return [Hit(self.chunks[i], 1.0 / (r + 1), dense_rank=r + 1) for r, i in enumerate(dense[:k])]
        if mode == "bm25":
            return [Hit(self.chunks[i], 1.0 / (r + 1), bm25_rank=r + 1) for r, i in enumerate(sparse[:k])]

        # Reciprocal Rank Fusion: robust to incomparable score scales
        rrf: dict[int, float] = {}
        drank = {i: r + 1 for r, i in enumerate(dense)}
        brank = {i: r + 1 for r, i in enumerate(sparse)}
        for i in set(dense) | set(sparse):
            rrf[i] = sum(1.0 / (s.rrf_k + rk[i]) for rk in (drank, brank) if i in rk)
        fused = sorted(rrf, key=lambda i: -rrf[i])
        if mode == "hybrid":
            return [Hit(self.chunks[i], rrf[i], drank.get(i), brank.get(i), rrf[i]) for i in fused[:k]]

        cand = fused[: s.rerank_k]
        try:
            rs = rerank_scores(query, [f"{self.chunks[i].ref}: {self.chunks[i].text}" for i in cand])
            rel = dict(zip(cand, rs, strict=True))
        except Exception as e:  # reranker unavailable → fall back to fused order
            log.warning("rerank_failed", error=str(e)[:200])
            rel = {i: rrf[i] for i in cand}
        ordered = sorted(cand, key=lambda i: -rel[i])
        final = ordered[:k] if mode == "hybrid_rerank" else self._mmr(ordered, rel, k, s.mmr_lambda)
        return [Hit(self.chunks[i], rel[i], drank.get(i), brank.get(i), rrf[i], rel[i]) for i in final]
