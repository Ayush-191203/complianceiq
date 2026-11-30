"""Per-obligation agentic RAG loop (LangGraph): retrieve → assess → [rewrite → retrieve]* → verify.

Corrective-RAG: when the assessor judges the retrieved clauses insufficient, it proposes a better
query and the graph re-retrieves (bounded by `max_rewrites`).

Citation-grounded refusal: a finding is only emitted if every quote it relies on is verbatim in
the source — the regulation quote in the regulation, the policy quote in one of the cited
clauses, and cited clauses must be among those actually retrieved. Otherwise the result is
`abstain` with the reason. No confidence threshold is used (they don't calibrate across models).
"""

from __future__ import annotations

from typing import Any, TypedDict

import structlog
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from ..config import get_settings
from ..llm import get_llm
from ..models import Chunk, Finding, Obligation, RetrievedClause, Usage
from ..retrieval.index import HybridIndex
from ..textutil import quote_in_text
from . import prompts

log = structlog.get_logger()


class Assessment(BaseModel):
    relevant_refs: list[str] = Field(default_factory=list)
    sufficient: bool = True
    rewritten_query: str = ""
    status: str = Field(description="covered | partial | conflict | gap")
    policy_quote: str = ""
    rationale: str = ""
    remediation: str = ""
    confidence: float = Field(default=0.5, ge=0, le=1)


class State(TypedDict, total=False):
    obligation: dict
    reg_text: str
    query: str
    candidates: dict[str, dict]  # ref → RetrievedClause (accumulated over rewrites)
    rewrites: list[str]
    assessment: dict | None
    usage: dict
    finding: dict


def _usage_add(a: dict | None, b: Usage) -> dict:
    return (Usage.model_validate(a or {}) + b).model_dump()


def build_obligation_graph(index: HybridIndex, doc_ids: set[str] | None = None):
    s = get_settings()

    async def retrieve(st: State) -> dict:
        q = st.get("query") or st["obligation"]["text"]
        qvec = (await get_llm().embed([q]))[0]
        hits = index.search(q, qvec, k=s.final_k, mode=s.retrieval_mode, doc_ids=doc_ids)  # type: ignore[arg-type]
        cands = dict(st.get("candidates") or {})
        for h in hits:
            if h.chunk.ref not in cands:
                cands[h.chunk.ref] = RetrievedClause(
                    chunk_id=h.chunk.id,
                    ref=h.chunk.ref,
                    doc_title=h.chunk.doc_title,
                    text=h.chunk.text,
                    score=round(h.score, 4),
                    rank=len(cands) + 1,
                ).model_dump()
        return {"candidates": cands}

    async def assess(st: State) -> dict:
        ob = st["obligation"]
        clauses = "\n\n".join(
            f'<clause ref="{c["ref"]}" doc="{c["doc_title"]}">\n{c["text"]}\n</clause>'
            for c in st["candidates"].values()
        )
        user = (
            f"OBLIGATION ({ob['ref']}): {ob['text']}\n\n"
            f"<regulation>\n{st['reg_text']}\n</regulation>\n\nCANDIDATE POLICY CLAUSES:\n{clauses or '(none found)'}"
        )
        a, u = await get_llm().complete_json(prompts.ASSESS, user, Assessment)
        return {"assessment": a.model_dump(), "usage": _usage_add(st.get("usage"), u)}

    def route(st: State) -> str:
        a = st["assessment"] or {}
        if (
            not a.get("sufficient", True)
            and a.get("rewritten_query")
            and len(st.get("rewrites") or []) < s.max_rewrites
        ):
            return "rewrite"
        return "verify"

    def rewrite(st: State) -> dict:
        q = st["assessment"]["rewritten_query"][:300]
        return {"query": q, "rewrites": [*(st.get("rewrites") or []), q]}

    def verify(st: State) -> dict:
        ob = Obligation.model_validate(st["obligation"])
        a = Assessment.model_validate(st["assessment"] or {})
        cands = st.get("candidates") or {}
        status = a.status if a.status in ("covered", "partial", "conflict", "gap") else "abstain"
        refs = [r for r in a.relevant_refs if r in cands]
        f = Finding(
            obligation=ob,
            status=status,
            clause_refs=refs,
            policy_quote=a.policy_quote[:800],
            rationale=a.rationale[:600],
            confidence=a.confidence,
            remediation=a.remediation[:400],
            retrieved=[RetrievedClause.model_validate(c) for c in cands.values()],
            rewrites=st.get("rewrites") or [],
            usage=Usage.model_validate(st.get("usage") or {}),
        )
        reasons = []
        if not ob.quote_verified:
            reasons.append("the cited regulation text was not found verbatim in the regulation")
        if status in ("covered", "partial", "conflict"):
            if not refs:
                reasons.append("no retrieved policy clause was cited")
            elif not any(quote_in_text(a.policy_quote, cands[r]["text"]) for r in refs):
                reasons.append("the policy quote is not verbatim in the cited clause(s)")
            else:
                f.policy_quote_verified = True
        if status == "abstain":
            reasons.append(f"assessor returned an invalid status ({a.status!r})")
        if reasons:
            f.abstain_reason = "; ".join(reasons)
            f.status = "abstain"
        return {"finding": f.model_dump()}

    g = StateGraph(State)
    g.add_node("retrieve", retrieve)
    g.add_node("assess", assess)
    g.add_node("rewrite", rewrite)
    g.add_node("verify", verify)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "assess")
    g.add_conditional_edges("assess", route, {"rewrite": "rewrite", "verify": "verify"})
    g.add_edge("rewrite", "retrieve")
    g.add_edge("verify", END)
    return g.compile()


async def analyze_obligation(graph: Any, ob: Obligation, reg_chunk: Chunk | None) -> Finding:
    reg_text = reg_chunk.text if reg_chunk else ob.quote
    if not ob.quote_verified:  # refusal before spending any LLM call on an unverifiable obligation
        return Finding(
            obligation=ob,
            status="abstain",
            abstain_reason="the cited regulation text was not found verbatim in the regulation",
        )
    try:
        out = await graph.ainvoke(
            {"obligation": ob.model_dump(), "reg_text": reg_text, "rewrites": []}, {"recursion_limit": 20}
        )
        return Finding.model_validate(out["finding"])
    except Exception as e:  # one failed obligation must not sink the analysis
        log.warning("obligation_failed", ref=ob.ref, error=str(e)[:200])
        return Finding(obligation=ob, status="abstain", abstain_reason=f"analysis error ({type(e).__name__})")
