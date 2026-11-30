"""Typed contracts shared by ingestion, agents, API, eval and the MCP server."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


Status = Literal["covered", "partial", "gap", "conflict", "abstain"]
DocKind = Literal["regulation", "policy"]


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    llm_calls: int = 0
    cost_usd: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            llm_calls=self.llm_calls + other.llm_calls,
            cost_usd=round(self.cost_usd + other.cost_usd, 6),
        )


# ---------------------------------------------------------------- documents
class Chunk(BaseModel):
    id: str  # e.g. "pol:IR-5.2" or "reg:gdpr:art33:p1"
    doc_id: str
    doc_title: str
    kind: DocKind
    ref: str  # human citation: "IR-5.2" / "GDPR Art. 33(1)"
    section: str  # heading path
    text: str
    is_table: bool = False


class Document(BaseModel):
    id: str
    title: str
    kind: DocKind
    source: str = ""
    synthetic: bool = False
    chunks: list[Chunk] = Field(default_factory=list)


# ---------------------------------------------------------------- obligations
class Obligation(BaseModel):
    id: str
    regulation: str  # "gdpr" | "rbi" | uploaded doc id
    ref: str  # "Art. 33(1)"
    text: str  # normative statement in plain language
    quote: str  # verbatim regulation text that creates the obligation
    chunk_id: str = ""
    topic: str = ""
    modality: Literal["must", "should", "may"] = "must"
    quote_verified: bool = False


class ExtractedObligation(BaseModel):
    ref: str = Field(description="article/section reference, e.g. 'Art. 33(1)' or 'Sec. 27(d)'")
    text: str = Field(description="one normative requirement in plain language")
    quote: str = Field(description="VERBATIM sentence(s) from the regulation that impose it")
    topic: str = Field(description="2-4 word topic, e.g. 'breach notification'")
    modality: Literal["must", "should", "may"] = "must"


class ExtractedObligations(BaseModel):
    obligations: list[ExtractedObligation] = Field(default_factory=list)


# ---------------------------------------------------------------- analysis
class RetrievedClause(BaseModel):
    chunk_id: str
    ref: str
    doc_title: str
    text: str
    score: float
    rank: int


class Grade(BaseModel):
    relevant_refs: list[str] = Field(default_factory=list, description="clause refs that address the obligation")
    sufficient: bool = Field(description="true if the relevant clauses are enough to judge compliance")
    rewritten_query: str = Field(default="", description="better search query if not sufficient")


class Judgement(BaseModel):
    status: Literal["covered", "partial", "gap", "conflict"]
    clause_refs: list[str] = Field(default_factory=list)
    policy_quote: str = Field(default="", description="VERBATIM policy text supporting the judgement ('' for gap)")
    rationale: str
    confidence: float = Field(ge=0, le=1)
    remediation: str = Field(default="", description="concrete fix if not covered")


class Finding(BaseModel):
    obligation: Obligation
    status: Status
    clause_refs: list[str] = Field(default_factory=list)
    policy_quote: str = ""
    policy_quote_verified: bool = False
    rationale: str = ""
    confidence: float = 0.0
    remediation: str = ""
    abstain_reason: str = ""
    retrieved: list[RetrievedClause] = Field(default_factory=list)
    rewrites: list[str] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)


class Analysis(BaseModel):
    id: str
    created_at: str = Field(default_factory=now_iso)
    status: Literal["queued", "extracting", "analyzing", "done", "failed"] = "queued"
    regulation_ids: list[str] = Field(default_factory=list)
    policy_ids: list[str] = Field(default_factory=list)
    obligations: list[Obligation] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)
    error: str | None = None
    is_demo: bool = False
    latency_s: float | None = None
