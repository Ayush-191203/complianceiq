"""Agent loop + refusal layer with a scripted fake LLM (no network)."""

import numpy as np
import pytest

from app.agents.analyze import Assessment, analyze_obligation, build_obligation_graph
from app.corpus import load_demo_documents
from app.models import Obligation
from app.retrieval.index import HybridIndex


@pytest.fixture
async def index(fake_llm):
    _, pols = load_demo_documents()
    chunks = [c for d in pols for c in d.chunks]
    vecs = np.asarray(await fake_llm.embed([c.text for c in chunks]), dtype=np.float32)
    return HybridIndex("t", chunks, vecs)


def ob(**kw) -> Obligation:
    base = dict(
        id="o1",
        regulation="gdpr",
        ref="Art. 33(1)",
        text="Notify the supervisory authority within 72 hours.",
        quote="not later than 72 hours after having become aware of it",
        chunk_id="",
        quote_verified=True,
    )
    return Obligation(**{**base, **kw})


async def test_conflict_with_verified_policy_quote(fake_llm, index):
    fake_llm.script["Assessment"] = lambda u: Assessment(
        relevant_refs=["IR-5.2"],
        status="conflict",
        confidence=0.9,
        rationale="5 business days > 72 hours",
        policy_quote="the DPO notifies the competent supervisory authority within 5 business days",
    )
    f = await analyze_obligation(build_obligation_graph(index), ob(), None)
    assert f.status == "conflict" and f.policy_quote_verified and f.clause_refs == ["IR-5.2"]


async def test_hallucinated_policy_quote_forces_abstain(fake_llm, index):
    fake_llm.script["Assessment"] = lambda u: Assessment(
        relevant_refs=["IR-5.2"],
        status="covered",
        confidence=0.99,
        rationale="looks fine",
        policy_quote="the DPO notifies the supervisory authority within 72 hours",
    )  # not what IR-5.2 says
    f = await analyze_obligation(build_obligation_graph(index), ob(), None)
    assert f.status == "abstain" and "not verbatim" in f.abstain_reason


async def test_citing_a_clause_that_was_never_retrieved_forces_abstain(fake_llm, index):
    fake_llm.script["Assessment"] = lambda u: Assessment(
        relevant_refs=["ZZ-9.9"], status="covered", policy_quote="x" * 30
    )
    f = await analyze_obligation(build_obligation_graph(index), ob(), None)
    assert f.status == "abstain" and "no retrieved policy clause" in f.abstain_reason


async def test_unverified_regulation_quote_abstains_without_llm_calls(fake_llm, index):
    f = await analyze_obligation(build_obligation_graph(index), ob(quote_verified=False), None)
    assert f.status == "abstain" and fake_llm.calls == []


async def test_corrective_loop_rewrites_at_most_twice_then_gap(fake_llm, index):
    fake_llm.script["Assessment"] = lambda u: Assessment(
        relevant_refs=[], sufficient=False, rewritten_query="sub-processor written authorisation", status="gap"
    )
    f = await analyze_obligation(
        build_obligation_graph(index), ob(text="Processor needs authorisation for sub-processors"), None
    )
    assert f.status == "gap" and len(f.rewrites) == 2 and fake_llm.calls.count("Assessment") == 3


async def test_hybrid_search_fuses_dense_and_bm25(fake_llm, index):
    q = "vulnerability assessment and penetration testing of critical systems"
    v = (await fake_llm.embed([q]))[0]
    refs = [h.chunk.ref for h in index.search(q, v, k=5, mode="hybrid")]
    assert "IS-9.2" in refs
    assert all(h.rrf > 0 for h in index.search(q, v, k=3, mode="hybrid"))
