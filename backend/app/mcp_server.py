"""MCP server: lets Claude Desktop (or any MCP client) query the compliance analysis.

    uv run --directory backend python -m app.mcp_server        # stdio transport

Tools work offline over the recorded analysis + corpus (BM25 keyword search, no API key needed):
  obligation_search  — find regulatory obligations and their compliance status
  policy_lookup      — fetch a policy clause by id (e.g. "IR-5.2") or search clauses by text
  gap_report         — list findings filtered by status/regulation, with citations both sides
"""

from __future__ import annotations

import json
from functools import lru_cache

from mcp.server.mcpserver import MCPServer  # MCP Python SDK v2 (FastMCP was renamed)
from rank_bm25 import BM25Okapi

from .config import get_settings
from .corpus import load_demo_documents
from .models import Analysis
from .retrieval.index import tokenize

mcp = MCPServer(
    "complianceiq",
    instructions="Query regulatory obligations, policy clauses and compliance gaps. Demo policies are synthetic.",
)


@lru_cache
def _state():
    s = get_settings()
    a = Analysis.model_validate_json((s.data_dir / "demo" / "analysis.json").read_text(encoding="utf-8"))
    _, policies = load_demo_documents()
    clauses = [c for d in policies for c in d.chunks]
    ob_bm25 = BM25Okapi([tokenize(f"{f.obligation.ref} {f.obligation.topic} {f.obligation.text}") for f in a.findings])
    cl_bm25 = BM25Okapi([tokenize(f"{c.ref} {c.section} {c.text}") for c in clauses])
    return a, clauses, ob_bm25, cl_bm25


def _finding_dict(f) -> dict:
    return {
        "regulation": f.obligation.regulation.upper(),
        "ref": f.obligation.ref,
        "obligation": f.obligation.text,
        "status": f.status,
        "regulation_quote": f.obligation.quote,
        "policy_clauses": f.clause_refs,
        "policy_quote": f.policy_quote,
        "rationale": f.rationale or f.abstain_reason,
        "remediation": f.remediation,
    }


@mcp.tool()
def obligation_search(query: str, regulation: str = "", k: int = 5) -> str:
    """Search regulatory obligations (GDPR, RBI IT Governance 2023) by topic or wording.
    Returns each obligation with its compliance status against the company's policies."""
    a, _, ob_bm25, _ = _state()
    scores = ob_bm25.get_scores(tokenize(query))
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    out = [
        _finding_dict(a.findings[i])
        for i in order
        if scores[i] > 0 and (not regulation or a.findings[i].obligation.regulation == regulation.lower())
    ][: max(1, min(k, 20))]
    return json.dumps(out, indent=1) if out else "No matching obligations."


@mcp.tool()
def policy_lookup(clause_or_query: str, k: int = 3) -> str:
    """Get a policy clause by id (e.g. 'IR-5.2') or search policy clauses by text.
    Note: the demo policies belong to a fictional company (synthetic)."""
    _, clauses, _, cl_bm25 = _state()
    exact = [c for c in clauses if c.ref.lower() == clause_or_query.strip().lower()]
    if exact:
        hits = exact
    else:
        scores = cl_bm25.get_scores(tokenize(clause_or_query))
        hits = [clauses[i] for i in sorted(range(len(scores)), key=lambda i: -scores[i]) if scores[i] > 0][
            : max(1, min(k, 10))
        ]
    return (
        json.dumps(
            [{"clause": c.ref, "document": c.doc_title, "section": c.section, "text": c.text} for c in hits], indent=1
        )
        if hits
        else "No matching clause."
    )


@mcp.tool()
def gap_report(status: str = "", regulation: str = "", limit: int = 25) -> str:
    """List compliance findings. status: covered | partial | conflict | gap | abstain (empty = all non-covered).
    regulation: gdpr | rbi (empty = both). Each finding cites the regulation and the policy verbatim."""
    a, *_ = _state()
    wanted = {status.lower()} if status else {"partial", "conflict", "gap"}
    rows = [
        _finding_dict(f)
        for f in a.findings
        if f.status in wanted and (not regulation or f.obligation.regulation == regulation.lower())
    ][: max(1, min(limit, 100))]
    counts: dict[str, int] = {}
    for f in a.findings:
        counts[f.status] = counts.get(f.status, 0) + 1
    return json.dumps({"summary": counts, "findings": rows}, indent=1)


if __name__ == "__main__":
    mcp.run()
