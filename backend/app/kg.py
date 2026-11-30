"""Obligation ↔ control knowledge graph (NetworkX) with a deterministic 3D layout for the UI.

Nodes: regulation sections, obligations, policy clauses (and their documents). Edges carry the
finding status, so graph analytics answer questions like "which clauses carry the most
obligations?" (single points of failure) and "which sections have no supporting control?".
"""

from __future__ import annotations

import networkx as nx
import numpy as np

from .models import Analysis

STATUS_WEIGHT = {"covered": 1.0, "partial": 0.6, "conflict": 0.4, "gap": 0.2, "abstain": 0.1}


def build_graph(a: Analysis) -> nx.Graph:
    g = nx.Graph()
    for f in a.findings:
        ob = f.obligation
        hub = f"reg:{ob.regulation}"
        g.add_node(
            hub, kind="regulation", label={"gdpr": "GDPR", "rbi": "RBI IT Governance"}.get(ob.regulation, ob.regulation)
        )
        sec = f"sec:{ob.regulation}:{ob.ref.split('(')[0].strip()}"
        g.add_node(sec, kind="section", label=f"{ob.regulation.upper()} {ob.ref.split('(')[0].strip()}")
        g.add_edge(hub, sec, rel="contains", weight=1.0)
        g.add_node(
            f"ob:{ob.id}",
            kind="obligation",
            label=ob.ref,
            text=ob.text,
            status=f.status,
            regulation=ob.regulation,
            topic=ob.topic,
        )
        g.add_edge(sec, f"ob:{ob.id}", rel="imposes", weight=1.0)
        for ref in f.clause_refs:
            cl = next((c for c in f.retrieved if c.ref == ref), None)
            doc = cl.doc_title if cl else ""
            g.add_node(f"cl:{ref}", kind="clause", label=ref, doc=doc)
            g.add_edge(f"ob:{ob.id}", f"cl:{ref}", rel=f.status, weight=STATUS_WEIGHT.get(f.status, 0.3))
            if doc:
                short = doc.replace("Acme Pay — ", "").split(" (")[0]
                g.add_node(f"doc:{short}", kind="policy", label=short)
                g.add_edge(f"cl:{ref}", f"doc:{short}", rel="part_of", weight=1.0)
    return g


def graph_payload(a: Analysis) -> dict:
    g = build_graph(a)
    if g.number_of_nodes() == 0:
        return {"nodes": [], "links": [], "stats": {}}
    pos = nx.spring_layout(g, dim=3, seed=7, k=1.1 / np.sqrt(g.number_of_nodes()), iterations=300)
    # centre + balance the axes so the cloud fills the viewport instead of a thin diagonal
    keys = list(pos)
    arr = np.array([pos[k] for k in keys], dtype=float)
    arr -= arr.mean(axis=0)
    arr /= arr.std(axis=0) + 1e-9
    arr /= np.abs(arr).max() + 1e-9
    pos = {k: arr[i] for i, k in enumerate(keys)}
    nodes = []
    for n, d in g.nodes(data=True):
        x, y, z = (float(v) for v in pos[n])
        nodes.append({"id": n, **{k: v for k, v in d.items()}, "x": x, "y": y, "z": z, "degree": g.degree(n)})
    links = [{"source": u, "target": v, **d} for u, v, d in g.edges(data=True)]
    clause_load = sorted(
        ((n, g.degree(n)) for n, d in g.nodes(data=True) if d.get("kind") == "clause"), key=lambda x: -x[1]
    )[:5]
    unsupported_sections = [
        g.nodes[n]["label"]
        for n, d in g.nodes(data=True)
        if d.get("kind") == "section"
        and all(
            g.nodes[o].get("status") in ("gap", "conflict", "abstain")
            for o in g.neighbors(n)
            if g.nodes[o].get("kind") == "obligation"
        )
    ]
    return {
        "nodes": nodes,
        "links": links,
        "stats": {
            "most_loaded_clauses": [{"clause": n.removeprefix("cl:"), "obligations": k} for n, k in clause_load],
            "sections_without_support": unsupported_sections,
            "components": nx.number_connected_components(g),
        },
    }
