"""FastAPI entrypoint for ComplianceIQ."""

from __future__ import annotations

import csv
import io
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Literal

import structlog
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from .config import get_settings
from .ingest.parse import group_sections_titles
from .service import Service, client_ip

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(message)s")
structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ]
)
svc = Service()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await svc.start()
    yield
    await svc.shutdown()


app = FastAPI(title="ComplianceIQ", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(settings.cors_origins.split(",")[0].strip() if settings.cors_origins != "*" else "/docs")


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok" if svc.corpus else "starting",
        "llm_configured": bool(settings.llm_api_key),
        "version": os.getenv("RENDER_GIT_COMMIT", "dev")[:7],
    }


@app.get("/api/corpus")
async def corpus() -> dict:
    assert svc.corpus
    return {
        "regulations": [
            {
                "id": d.id,
                "title": d.title,
                "source": d.source,
                "paragraphs": len(d.chunks),
                "sections": group_sections_titles(d),
            }
            for d in svc.corpus.regulations
        ],
        "policies": [
            {"id": d.id, "title": d.title, "synthetic": d.synthetic, "clauses": len(d.chunks)}
            for d in svc.corpus.policies
        ],
    }


@app.get("/api/documents/{doc_id}")
async def document(doc_id: str) -> dict:
    assert svc.corpus
    docs = svc.corpus.regulations + svc.corpus.policies + [u.doc for u in svc.uploads.values()]
    d = next((x for x in docs if x.id == doc_id), None)
    if not d:
        raise HTTPException(404, "document not found")
    return d.model_dump()


@app.get("/api/demo")
async def demo() -> dict:
    if not svc.demo:
        raise HTTPException(404, "demo dataset not built")
    return svc.demo


class StartAnalysis(BaseModel):
    regulation_ids: list[str] = Field(min_length=1, max_length=3)
    sections: dict[str, list[str]] = Field(default_factory=dict)
    policy_ids: list[str] = Field(default_factory=list, max_length=20)


@app.post("/api/analyses", status_code=201)
async def start(body: StartAnalysis, req: Request) -> dict:
    if not settings.llm_api_key:
        raise HTTPException(503, "LLM is not configured on this server")
    a = await svc.start_analysis(body.regulation_ids, body.sections, body.policy_ids, client_ip(req))
    return {"id": a.id, "status": a.status}


@app.get("/api/analyses/{aid}")
async def get_analysis(aid: str) -> dict:
    if aid == "demo" and svc.demo:
        return svc.demo
    lv = svc.live.get(aid)
    if not lv:
        raise HTTPException(404, "analysis not found (live analyses expire after an hour)")
    a = lv.analysis
    return svc.bundle(a) if a.status == "done" else {"analysis": a.model_dump(), "summary": None}


@app.get("/api/analyses/{aid}/events")
async def events(aid: str, req: Request):
    if aid not in svc.live:
        raise HTTPException(404, "analysis not found")
    last = req.headers.get("last-event-id") or req.query_params.get("after", "")
    after = int(last) if last.isdigit() else -1

    async def gen():
        async for e in svc.subscribe(aid, after):
            if await req.is_disconnected():
                break
            yield {"id": str(e["seq"]), "event": "message", "data": json.dumps(e)}
        yield {"event": "end", "data": "{}"}

    return EventSourceResponse(gen(), ping=15)


@app.get("/api/analyses/{aid}/checklist.csv")
async def checklist_csv(aid: str) -> StreamingResponse:
    bundle = svc.demo if aid == "demo" else (svc.bundle(svc.live[aid].analysis) if aid in svc.live else None)
    if not bundle:
        raise HTTPException(404, "analysis not found")
    buf = io.StringIO()
    rows = bundle["checklist"]
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["priority"])
    w.writeheader()
    w.writerows(rows)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="remediation-{aid}.csv"'},
    )


@app.post("/api/uploads", status_code=201)
async def upload(req: Request, file: UploadFile = File(...), kind: Literal["policy", "regulation"] = Form(...)) -> dict:
    name = file.filename or "upload.txt"
    if not name.lower().endswith((".pdf", ".md", ".txt")):
        raise HTTPException(415, "Upload a PDF, Markdown or text file.")
    data = await file.read(settings.max_upload_bytes + 1)
    doc = await svc.add_upload(name, data, kind, client_ip(req))
    return {
        "id": doc.id,
        "title": doc.title,
        "kind": doc.kind,
        "chunks": len(doc.chunks),
        "tables": sum(c.is_table for c in doc.chunks),
        "sections": group_sections_titles(doc),
    }
