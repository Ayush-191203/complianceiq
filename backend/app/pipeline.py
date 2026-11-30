"""End-to-end analysis: extract obligations → per-obligation agent (parallel) → findings → graph.

Emits typed progress events for SSE. The same function powers the API, the eval and the
offline demo recording.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from .agents.analyze import analyze_obligation, build_obligation_graph
from .agents.extract import extract_obligations
from .config import get_settings
from .models import Analysis, Chunk, Document, Finding, Obligation, Usage
from .retrieval.index import HybridIndex

Emit = Callable[[str, dict[str, Any]], Awaitable[None]]


async def _noop(_: str, __: dict) -> None:
    return None


STATUS_ORDER = {"conflict": 0, "gap": 1, "partial": 2, "abstain": 3, "covered": 4}


async def run_analysis(
    a: Analysis,
    regulations: list[Document],
    policy_index: HybridIndex,
    reg_chunks: dict[str, Chunk],
    *,
    sections: dict[str, list[str]] | None = None,
    obligations: list[Obligation] | None = None,
    emit: Emit = _noop,
) -> Analysis:
    s = get_settings()
    t0 = time.perf_counter()
    if obligations is None:
        a.status = "extracting"
        await emit("status", {"status": a.status})
        obligations = []
        for doc in regulations:
            obs, u = await extract_obligations(doc, (sections or {}).get(doc.id))
            a.usage = a.usage + u
            obligations += obs
            await emit("extracted", {"regulation": doc.id, "count": len(obs), "usage": a.usage.model_dump()})
    a.obligations = obligations[: s.max_obligations]

    a.status = "analyzing"
    await emit("status", {"status": a.status, "obligations": len(a.obligations)})
    graph = build_obligation_graph(policy_index, set(a.policy_ids) or None)
    sem = asyncio.Semaphore(s.analysis_concurrency)
    done = 0

    async def one(ob: Obligation) -> Finding:
        nonlocal done
        async with sem:
            f = await analyze_obligation(graph, ob, reg_chunks.get(ob.chunk_id))
        done += 1
        a.usage = a.usage + f.usage
        await emit(
            "finding",
            {"finding": f.model_dump(), "done": done, "total": len(a.obligations), "usage": a.usage.model_dump()},
        )
        return f

    findings = await asyncio.gather(*(one(ob) for ob in a.obligations))
    a.findings = sorted(
        findings, key=lambda f: (STATUS_ORDER.get(f.status, 9), f.obligation.regulation, f.obligation.ref)
    )
    a.status = "done"
    a.latency_s = round(time.perf_counter() - t0, 1)
    await emit("status", {"status": a.status, "latency_s": a.latency_s, "usage": a.usage.model_dump()})
    return a


def summarize(a: Analysis) -> dict:
    counts = {k: 0 for k in ("covered", "partial", "conflict", "gap", "abstain")}
    for f in a.findings:
        counts[f.status] += 1
    judged = len(a.findings) - counts["abstain"]
    return {
        "counts": counts,
        "obligations": len(a.findings),
        "coverage_score": round((counts["covered"] + 0.5 * counts["partial"]) / judged, 3) if judged else 0.0,
        "usage": a.usage.model_dump(),
    }


def checklist(a: Analysis) -> list[dict]:
    """Remediation items for partial / conflict / gap findings, highest priority first."""
    prio = {"conflict": "P1", "gap": "P1", "partial": "P2"}
    rows = []
    for f in a.findings:
        if f.status not in prio:
            continue
        target = next((c.doc_title for c in f.retrieved if c.ref in f.clause_refs), "") or (
            f.retrieved[0].doc_title if f.retrieved else ""
        )
        rows.append(
            {
                "priority": prio[f.status],
                "status": f.status,
                "regulation": f.obligation.regulation.upper(),
                "reference": f.obligation.ref,
                "obligation": f.obligation.text,
                "regulation_quote": f.obligation.quote,
                "policy_clauses": ", ".join(f.clause_refs),
                "policy_quote": f.policy_quote,
                "owner_document": target,
                "action": f.remediation or "Add a clause that implements this obligation.",
                "rationale": f.rationale,
            }
        )
    return sorted(rows, key=lambda r: (r["priority"], r["regulation"], r["reference"]))


def empty_usage() -> Usage:
    return Usage()
