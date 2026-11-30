"""Application state: demo corpus, recorded demo analysis, live analyses (SSE), uploads, limits."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import structlog
from fastapi import HTTPException, Request

from .config import get_settings
from .corpus import Corpus, build_demo_corpus, embed_chunks
from .ingest.chunk import semantic_merge
from .ingest.parse import parse_generic, read_upload
from .kg import graph_payload
from .models import Analysis, Document
from .pipeline import checklist, run_analysis, summarize
from .retrieval.index import HybridIndex

log = structlog.get_logger()
UPLOAD_TTL_S = 3600
ANALYSIS_TTL_S = 3600
MAX_UPLOADS_PER_IP = 6


def client_ip(req: Request) -> str:
    """Right-most X-Forwarded-For entry = address seen by our proxy (left-most is client-controlled)."""
    fwd = req.headers.get("x-forwarded-for")
    return fwd.split(",")[-1].strip() if fwd else (req.client.host if req.client else "unknown")


class RateLimiter:
    def __init__(self, per_hour: int, per_day: int) -> None:
        self.per_hour, self.per_day = per_hour, per_day
        self.by_ip: dict[str, deque[float]] = {}
        self.day: tuple[date, int] = (date.today(), 0)

    def check(self, ip: str) -> None:
        now = time.time()
        q = self.by_ip.get(ip, deque())
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= self.per_hour:
            raise HTTPException(
                429, f"Limit: {self.per_hour} live analyses per hour. The demo dataset is always available."
            )
        d, n = self.day
        if d != date.today():
            d, n = date.today(), 0
        if n >= self.per_day:
            raise HTTPException(
                429, "Today's live-analysis budget for this public demo is used up. Explore the demo dataset."
            )
        q.append(now)
        self.by_ip[ip] = q
        self.day = (d, n + 1)
        if len(self.by_ip) > 2000:
            self.by_ip = {k: v for k, v in self.by_ip.items() if v and now - v[-1] < 3600}


@dataclass
class Live:
    analysis: Analysis
    events: list[dict] = field(default_factory=list)
    cond: asyncio.Condition = field(default_factory=asyncio.Condition)
    task: asyncio.Task | None = None
    created: float = field(default_factory=time.time)


@dataclass
class Upload:
    doc: Document
    vectors: Any
    ip: str
    created: float = field(default_factory=time.time)


class Service:
    def __init__(self) -> None:
        s = get_settings()
        self.corpus: Corpus | None = None
        self.demo: dict | None = None
        self.live: dict[str, Live] = {}
        self.uploads: dict[str, Upload] = {}
        self.limiter = RateLimiter(s.analyses_per_ip_per_hour, s.analyses_per_day_global)

    async def start(self) -> None:
        self.corpus = await build_demo_corpus()
        p = get_settings().data_dir / "demo" / "analysis.json"
        if p.exists():
            a = Analysis.model_validate_json(p.read_text(encoding="utf-8"))
            self.demo = self.bundle(a)
        log.info("ready", policies=len(self.corpus.policy_index.chunks), demo=self.demo is not None)

    def bundle(self, a: Analysis) -> dict:
        assert self.corpus
        regs = {**self.corpus.reg_chunks, **{c.id: c for u in self.uploads.values() for c in u.doc.chunks}}
        reg_chunks = {
            f.obligation.chunk_id: {"ref": c.ref, "section": c.section, "text": c.text}
            for f in a.findings
            if (c := regs.get(f.obligation.chunk_id))
        }
        return {
            "analysis": a.model_dump(),
            "summary": summarize(a),
            "graph": graph_payload(a),
            "checklist": checklist(a),
            "reg_chunks": reg_chunks,
        }

    def gc(self) -> None:
        now = time.time()
        self.uploads = {k: u for k, u in self.uploads.items() if now - u.created < UPLOAD_TTL_S}
        self.live = {
            k: lv
            for k, lv in self.live.items()
            if now - lv.created < ANALYSIS_TTL_S or (lv.task is not None and not lv.task.done())
        }

    # ------------------------------------------------------------ uploads
    async def add_upload(self, filename: str, data: bytes, kind: str, ip: str) -> Document:
        s = get_settings()
        self.gc()
        if sum(1 for u in self.uploads.values() if u.ip == ip) >= MAX_UPLOADS_PER_IP:
            raise HTTPException(429, f"At most {MAX_UPLOADS_PER_IP} uploads per hour from one address.")
        if len(data) > s.max_upload_bytes:
            raise HTTPException(413, f"File too large (max {s.max_upload_bytes // 1_000_000} MB).")
        text = read_upload(filename, data)
        if len(text.strip()) < 200:
            raise HTTPException(422, "Could not extract enough text (scanned PDFs are not supported).")
        doc_id = f"u{uuid.uuid4().hex[:8]}"
        title = filename.rsplit(".", 1)[0][:80]
        doc = parse_generic(doc_id, title, text[:400_000], kind)
        if not doc.chunks:
            raise HTTPException(422, "No paragraphs found in the document.")
        doc.chunks = doc.chunks[:400]
        vecs = await embed_chunks(doc.chunks)
        if not any("-" in c.ref and c.ref[:2].isupper() for c in doc.chunks):  # unstructured → semantic merge
            merged = semantic_merge(doc.chunks, vecs.tolist())
            if len(merged) != len(doc.chunks):
                doc.chunks = merged
                vecs = await embed_chunks(doc.chunks)
        self.uploads[doc_id] = Upload(doc=doc, vectors=vecs, ip=ip)
        return doc

    # ------------------------------------------------------------ live analyses
    async def start_analysis(
        self, regulation_ids: list[str], sections: dict[str, list[str]], policy_ids: list[str], ip: str
    ) -> Analysis:
        assert self.corpus
        self.gc()
        regs = [d for d in self.corpus.regulations if d.id in regulation_ids]
        regs += [u.doc for k, u in self.uploads.items() if k in regulation_ids and u.doc.kind == "regulation"]
        if not regs:
            raise HTTPException(422, "Choose at least one regulation.")
        total_sections = (
            sum(len(v) for v in sections.values())
            if sections
            else sum(len({c.section for c in d.chunks}) for d in regs)
        )
        if total_sections > 8:
            raise HTTPException(
                422,
                "Live runs are limited to 8 sections to keep the public demo free. "
                "The full corpus is analysed in the demo dataset.",
            )
        self.limiter.check(ip)
        # policy index: demo policies (optionally filtered) + uploaded policies
        uploaded = [u for k, u in self.uploads.items() if k in policy_ids and u.doc.kind == "policy"]
        if uploaded:
            import numpy as np

            demo_ids = {d.id for d in self.corpus.policies} & set(policy_ids)
            base = self.corpus.policy_index
            keep = [i for i, c in enumerate(base.chunks) if c.doc_id in demo_ids]
            chunks = [base.chunks[i] for i in keep] + [c for u in uploaded for c in u.doc.chunks]
            vecs = (
                np.vstack([base.vectors[keep]] + [u.vectors for u in uploaded])
                if keep
                else np.vstack([u.vectors for u in uploaded])
            )
            index = HybridIndex(f"run_{uuid.uuid4().hex[:6]}", chunks, vecs)
            filter_ids: list[str] = []
        else:
            index = self.corpus.policy_index
            filter_ids = [p for p in policy_ids if any(d.id == p for d in self.corpus.policies)]
        a = Analysis(id=uuid.uuid4().hex[:12], regulation_ids=[d.id for d in regs], policy_ids=filter_ids)
        lv = Live(analysis=a)
        self.live[a.id] = lv
        reg_chunks = {**self.corpus.reg_chunks, **{c.id: c for d in regs for c in d.chunks}}

        async def emit(kind: str, data: dict) -> None:
            async with lv.cond:
                lv.events.append({"seq": len(lv.events), "type": kind, "data": data})
                lv.cond.notify_all()

        async def drive() -> None:
            try:
                async with asyncio.timeout(600):
                    await run_analysis(a, regs, index, reg_chunks, sections=sections or None, emit=emit)
                await emit("result", self.bundle(a))
            except Exception as e:
                log.exception("analysis_failed", id=a.id)
                a.status, a.error = "failed", f"{type(e).__name__}: {str(e)[:200]}"
                await emit("status", {"status": "failed", "error": a.error})

        lv.task = asyncio.create_task(drive())
        return a

    async def subscribe(self, aid: str, after: int):
        lv = self.live.get(aid)
        if not lv:
            return
        idx = after + 1
        while True:
            async with lv.cond:
                await lv.cond.wait_for(lambda i=idx: i < len(lv.events) or lv.analysis.status in ("done", "failed"))
                batch = lv.events[idx:]
            for e in batch:
                yield e
            idx += len(batch)
            if lv.analysis.status in ("done", "failed") and idx >= len(lv.events) and lv.task and lv.task.done():
                return

    async def shutdown(self) -> None:
        tasks = [lv.task for lv in self.live.values() if lv.task and not lv.task.done()]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
