"""Write the frontend's static demo files from the recorded analysis + eval results.

    uv run python -m scripts.export_frontend

frontend/static/demo/bundle.json   full analysis bundle (matrix, graph, checklist, regulation texts)
frontend/static/demo/graph.json    graph only (landing page hero)
frontend/static/demo/featured.json one real finding shown on the landing page
frontend/static/demo/metrics.json  headline numbers read from eval/results/latest.json (never typed by hand)
"""

from __future__ import annotations

import asyncio
import json

from app.config import REPO, get_settings
from app.models import Analysis
from app.service import Service

OUT = REPO / "frontend" / "static" / "demo"


async def main() -> None:
    s = get_settings()
    svc = Service()
    await svc.start()
    a = Analysis.model_validate_json((s.data_dir / "demo" / "analysis.json").read_text(encoding="utf-8"))
    bundle = svc.bundle(a)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "bundle.json").write_text(json.dumps(bundle, separators=(",", ":")), encoding="utf-8")
    (OUT / "graph.json").write_text(json.dumps(bundle["graph"], separators=(",", ":")), encoding="utf-8")

    # featured: a verified conflict on a well-known obligation (GDPR breach notification if present)
    conflicts = [f for f in a.findings if f.status == "conflict" and f.policy_quote_verified]
    pick = next((f for f in conflicts if f.obligation.regulation == "gdpr" and "33" in f.obligation.ref), None) or (
        conflicts[0] if conflicts else a.findings[0]
    )
    (OUT / "featured.json").write_text(json.dumps({"finding": pick.model_dump()}), encoding="utf-8")

    ev = REPO / "backend" / "eval" / "results" / "latest.json"
    if ev.exists():
        r = json.loads(ev.read_text(encoding="utf-8"))
        g = r.get("gap_analysis", {})
        metrics = {
            "obligations": len(a.findings),
            "policies_clauses": len(svc.corpus.policy_index.chunks) if svc.corpus else 0,
            "status_accuracy": g.get("status_accuracy"),
            "abstention_accuracy": g.get("abstention_accuracy"),
            "recall_at_5": r["retrieval"]["hybrid"]["recall@5"],
            "issue_recall": g.get("issue_detection", {}).get("recall"),
            "cost_per_obligation": g.get("cost_usd_per_obligation"),
        }
        (OUT / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print("wrote", sorted(p.name for p in OUT.iterdir()), f"bundle={(OUT / 'bundle.json').stat().st_size // 1024} KB")


if __name__ == "__main__":
    asyncio.run(main())
