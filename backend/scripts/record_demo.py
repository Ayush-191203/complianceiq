"""Run the real pipeline on the demo corpus and save it as the instant-demo dataset.

    uv run python -m scripts.record_demo

Writes data/demo/analysis.json (full findings incl. retrieved clauses), graph.json and summary.json.
Nothing is hand-edited: the demo is a recorded real run.
"""

from __future__ import annotations

import asyncio
import json
import time

from app.config import get_settings
from app.corpus import build_demo_corpus
from app.kg import graph_payload
from app.models import Analysis
from app.pipeline import checklist, run_analysis, summarize


async def main() -> None:
    s = get_settings()
    s.max_obligations = 200
    c = await build_demo_corpus()
    a = Analysis(
        id="demo", is_demo=True, regulation_ids=[d.id for d in c.regulations], policy_ids=[d.id for d in c.policies]
    )
    t0 = time.time()

    async def emit(kind: str, data: dict) -> None:
        if kind == "finding":
            f = data["finding"]
            print(
                f"[{time.time() - t0:5.0f}s] {data['done']:3d}/{data['total']} {f['status']:8s} "
                f"{f['obligation']['regulation']} {f['obligation']['ref']}",
                flush=True,
            )
        elif kind in ("extracted", "status"):
            print(
                f"[{time.time() - t0:5.0f}s] {kind} {json.dumps({k: v for k, v in data.items() if k != 'usage'})}",
                flush=True,
            )

    await run_analysis(a, c.regulations, c.policy_index, c.reg_chunks, emit=emit)
    out = s.data_dir / "demo"
    out.mkdir(parents=True, exist_ok=True)
    (out / "analysis.json").write_text(a.model_dump_json(indent=1), encoding="utf-8")
    (out / "graph.json").write_text(json.dumps(graph_payload(a)), encoding="utf-8")
    (out / "summary.json").write_text(
        json.dumps({**summarize(a), "checklist": len(checklist(a))}, indent=1), encoding="utf-8"
    )
    print(json.dumps(summarize(a), indent=1))


if __name__ == "__main__":
    asyncio.run(main())
