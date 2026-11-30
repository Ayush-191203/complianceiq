"""Reproducible evaluation — `make eval` (or `uv run python -m eval.run_eval`).

1. Retrieval ablation (embeddings only): realistic queries = the regulation paragraph that contains
   each gold obligation → recall@3/5, nDCG@5 per pipeline mode.
2. Gap analysis (agent, per gold obligation): status accuracy, macro-F1, gap / conflict / issue
   detection precision & recall.
3. Abstention: 39 real obligations (must not abstain) + 6 fabricated ones (must abstain).
4. Extraction coverage (from the recorded demo run): share of gold obligations the extractor found.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from app.agents.analyze import analyze_obligation, build_obligation_graph
from app.config import get_settings
from app.corpus import build_demo_corpus
from app.llm import get_llm
from app.models import Analysis, Obligation
from app.textutil import norm, quote_in_text

HERE = Path(__file__).parent
OUT = HERE / "results"
STATUSES = ["covered", "partial", "conflict", "gap"]


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def reg_chunk_for(corpus, reg: str, quote: str):
    return next((c for c in corpus.reg_chunks.values() if c.doc_id == reg and quote_in_text(quote, c.text)), None)


async def retrieval_ablation(corpus, gold) -> dict:
    items = [g for g in gold if g["expected_clauses"]]
    queries = [reg_chunk_for(corpus, g["reg"], g["reg_quote"]).text for g in items]
    qv = await get_llm().embed(queries)
    s = get_settings()
    res = {}
    for mode in ["dense", "bm25", "hybrid", "hybrid_rerank", "full"]:
        row = {}
        for k in (3, 5):
            rec = ndcg = 0.0
            for g, q, v in zip(items, queries, qv, strict=True):
                refs = [h.chunk.ref for h in corpus.policy_index.search(q, v, k=k, mode=mode)]
                exp = set(g["expected_clauses"])
                rec += len(exp & set(refs)) / len(exp)
                dcg = sum(1 / math.log2(i + 2) for i, x in enumerate(refs) if x in exp)
                ndcg += dcg / sum(1 / math.log2(i + 2) for i in range(min(len(exp), k)))
            row[f"recall@{k}"] = round(rec / len(items), 3)
            row[f"ndcg@{k}"] = round(ndcg / len(items), 3)
        res[mode] = row
        print(f"retrieval {mode:14s} {row}", flush=True)
    s.retrieval_mode = "hybrid"
    return res


async def gap_analysis(corpus, gold, abstain, concurrency: int) -> tuple[list[dict], dict]:
    graph = build_obligation_graph(corpus.policy_index)
    sem = asyncio.Semaphore(concurrency)

    async def one(m: dict, expected: str) -> dict:
        reg = reg_chunk_for(corpus, m["reg"], m["reg_quote"])
        ob = Obligation(
            id=m["id"],
            regulation=m["reg"],
            ref=m["ref"],
            text=m["obligation"],
            quote=m["reg_quote"],
            chunk_id=reg.id if reg else "",
            quote_verified=reg is not None,
        )
        async with sem:
            t = time.perf_counter()
            f = await analyze_obligation(graph, ob, reg)
        row = {
            "id": m["id"],
            "expected": expected,
            "got": f.status,
            "expected_clauses": m.get("expected_clauses", []),
            "got_clauses": f.clause_refs,
            "rewrites": len(f.rewrites),
            "abstain_reason": f.abstain_reason,
            "rationale": f.rationale,
            "latency_s": round(time.perf_counter() - t, 2),
            "cost_usd": f.usage.cost_usd,
            "llm_calls": f.usage.llm_calls,
        }
        print(
            f"  {m['id']} expected={expected:8s} got={f.status:8s} {'ok' if expected == f.status else 'MISS'}",
            flush=True,
        )
        return row

    rows = await asyncio.gather(*(one(m, m["status"]) for m in gold), *(one(a, "abstain") for a in abstain))
    g_rows = [r for r in rows if r["id"][0] != "A"]
    a_rows = [r for r in rows if r["id"][0] == "A"]

    def detect(pos: set[str]) -> dict:
        tp = sum(1 for r in g_rows if r["expected"] in pos and r["got"] in pos)
        fp = sum(1 for r in g_rows if r["expected"] not in pos and r["got"] in pos)
        fn = sum(1 for r in g_rows if r["expected"] in pos and r["got"] not in pos)
        return prf(tp, fp, fn)

    per_class = {c: detect({c}) for c in STATUSES}
    judged = [r for r in g_rows if r["got"] != "abstain"]
    clause_hits = [
        len(set(r["expected_clauses"]) & set(r["got_clauses"])) / len(r["expected_clauses"])
        for r in g_rows
        if r["expected_clauses"] and r["got"] in ("covered", "partial", "conflict")
    ]
    metrics = {
        "n_gold": len(g_rows),
        "status_accuracy": round(sum(r["expected"] == r["got"] for r in g_rows) / len(g_rows), 3),
        "macro_f1": round(sum(per_class[c]["f1"] for c in STATUSES) / len(STATUSES), 3),
        "per_class": per_class,
        "gap_detection": per_class["gap"],
        "conflict_detection": per_class["conflict"],
        "issue_detection": detect({"partial", "conflict", "gap"}),
        "cited_clause_accuracy": round(sum(clause_hits) / len(clause_hits), 3) if clause_hits else 0.0,
        "abstained_on_real": sum(r["got"] == "abstain" for r in g_rows),
        "abstention_accuracy": round(
            (sum(r["got"] != "abstain" for r in g_rows) + sum(r["got"] == "abstain" for r in a_rows))
            / (len(g_rows) + len(a_rows)),
            3,
        ),
        "fabricated_abstained": f"{sum(r['got'] == 'abstain' for r in a_rows)}/{len(a_rows)}",
        "confusion": dict(Counter(f"{r['expected']}->{r['got']}" for r in g_rows if r["expected"] != r["got"])),
        "cost_usd_per_obligation": round(sum(r["cost_usd"] for r in judged) / max(1, len(judged)), 5),
        "llm_calls_per_obligation": round(sum(r["llm_calls"] for r in judged) / max(1, len(judged)), 2),
        "latency_s_per_obligation_p50": sorted(r["latency_s"] for r in judged)[len(judged) // 2] if judged else 0,
        "rewrites_triggered": sum(1 for r in g_rows if r["rewrites"]),
    }
    return rows, metrics


def extraction_coverage(corpus, gold) -> dict:
    p = get_settings().data_dir / "demo" / "analysis.json"
    if not p.exists():
        return {"note": "run scripts.record_demo first"}
    a = Analysis.model_validate_json(p.read_text(encoding="utf-8"))
    obs = [f.obligation for f in a.findings]
    found = 0
    for g in gold:
        gq = norm(g["reg_quote"])
        if any(o.regulation == g["reg"] and (gq[:50] in norm(o.quote) or norm(o.quote)[:50] in gq) for o in obs):
            found += 1
    return {
        "extracted_obligations": len(obs),
        "quote_verified_rate": round(sum(o.quote_verified for o in obs) / max(1, len(obs)), 3),
        "gold_obligations_found": f"{found}/{len(gold)}",
        "extraction_recall": round(found / len(gold), 3),
    }


def write_markdown(res: dict) -> str:
    r, g, x = res["retrieval"], res["gap_analysis"], res["extraction"]
    L = [
        f"# Eval results — {res['meta']['date']}",
        "",
        f"Model `{res['meta']['model']}` · embeddings `{res['meta']['embed']}` · gold: {g['n_gold']} obligations + 6 fabricated",
        "",
        "## Retrieval ablation (query = regulation paragraph)",
        "",
        "| Mode | recall@3 | recall@5 | nDCG@5 |",
        "|---|---|---|---|",
    ]
    names = {
        "dense": "Dense (Qdrant)",
        "bm25": "BM25",
        "hybrid": "**Hybrid: dense + BM25 → RRF (default)**",
        "hybrid_rerank": "Hybrid → cross-encoder rerank",
        "full": "Hybrid → rerank → MMR",
    }
    for m, row in r.items():
        L.append(f"| {names[m]} | {row['recall@3']:.3f} | {row['recall@5']:.3f} | {row['ndcg@5']:.3f} |")
    L += [
        "",
        "## Gap analysis (agent)",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Status accuracy (4 classes) | **{g['status_accuracy']:.0%}** |",
        f"| Macro-F1 | {g['macro_f1']:.3f} |",
        f"| Issue detection (partial/conflict/gap) P / R | {g['issue_detection']['precision']:.2f} / {g['issue_detection']['recall']:.2f} |",
        f"| Gap detection P / R | {g['gap_detection']['precision']:.2f} / {g['gap_detection']['recall']:.2f} |",
        f"| Conflict detection P / R | {g['conflict_detection']['precision']:.2f} / {g['conflict_detection']['recall']:.2f} |",
        f"| Cited the expected clause | {g['cited_clause_accuracy']:.0%} |",
        f"| Abstention accuracy (39 real + 6 fabricated) | **{g['abstention_accuracy']:.0%}** (fabricated abstained {g['fabricated_abstained']}) |",
        f"| Corrective re-retrieval triggered | {g['rewrites_triggered']} obligations |",
        f"| Cost per obligation (list price) | ${g['cost_usd_per_obligation']:.4f} · {g['llm_calls_per_obligation']} LLM calls |",
        f"| Latency per obligation (p50) | {g['latency_s_per_obligation_p50']}s |",
        "",
        f"Misclassifications: `{json.dumps(g['confusion'])}`",
        "",
        "## Obligation extraction (full demo run)",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    for k, v in x.items():
        L.append(f"| {k.replace('_', ' ')} | {v} |")
    L += ["", "## Per obligation", "", "| id | expected | got | clauses | note |", "|---|---|---|---|---|"]
    for row in res["rows"]:
        note = row["abstain_reason"] or row["rationale"]
        L.append(f"| {row['id']} | {row['expected']} | {row['got']} | {', '.join(row['got_clauses'])} | {note[:110]} |")
    return "\n".join(L) + "\n"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--skip-agent", action="store_true", help="retrieval + extraction only (no LLM calls)")
    a = ap.parse_args()
    s = get_settings()
    gold_all = json.loads((s.data_dir / "gold.json").read_text(encoding="utf-8"))
    gold, abstain = gold_all["mappings"], gold_all["abstain"]
    corpus = await build_demo_corpus()
    res = {"meta": {"date": datetime.now(UTC).strftime("%Y-%m-%d"), "model": s.llm_model, "embed": s.embed_model}}
    res["retrieval"] = await retrieval_ablation(corpus, gold)
    res["extraction"] = extraction_coverage(corpus, gold)
    if not a.skip_agent:
        rows, metrics = await gap_analysis(corpus, gold, abstain, a.concurrency)
        res["gap_analysis"], res["rows"] = metrics, rows
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "latest.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if "gap_analysis" in res:
        (OUT / "RESULTS.md").write_text(write_markdown(res), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
