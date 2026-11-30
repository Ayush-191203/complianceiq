<div align="center">

# ComplianceIQ

**Agentic regulatory-gap analyst: maps regulations to internal policies, finds gaps, and proves every finding with citations.**

[![CI](https://github.com/Ayush-191203/complianceiq/actions/workflows/ci.yml/badge.svg)](https://github.com/Ayush-191203/complianceiq/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.2-1C3C3C)
![Qdrant](https://img.shields.io/badge/Qdrant-hybrid-DC244C)
![SvelteKit](https://img.shields.io/badge/SvelteKit-3-FF3E00?logo=svelte&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**[Live demo](https://complianceiq-fln3.onrender.com)** · [Demo analysis (instant)](https://complianceiq-fln3.onrender.com/analysis/demo) · [Evaluation](#evaluation) · [Architecture](#architecture) · [MCP](#use-it-from-claude-desktop-mcp)

<img src="docs/screenshots/home-d.png" alt="ComplianceIQ home with the 3D obligation graph" width="860" />

</div>

> **What's real and what's synthetic.** The regulations are the official texts of the **EU GDPR** (16 articles) and the **RBI IT Governance, Risk, Controls and Assurance Practices Directions 2023** (11 sections). The internal policies belong to **"Acme Pay", a fictional payments company**, and are clearly marked synthetic. They were written for this demo, with realistic gaps and conflicts planted in them. No proprietary documents were used.

## What it does

1. **Extract**: one LLM call per article or section pulls out every actionable obligation, each with a **verbatim quote** that is checked against the source text.
2. **Retrieve**: hybrid search (Qdrant dense vectors and BM25, fused with Reciprocal Rank Fusion) finds candidate policy clauses. Chunking follows each document's own citation units (Article paragraph, RBI sub-section, policy clause), and tables are never split.
3. **Assess and correct (CRAG)**: a LangGraph agent grades the retrieved clauses. If they are insufficient, it **rewrites the query and re-retrieves**, up to twice. It then labels the obligation `covered`, `partial`, `conflict` or `gap`, with a rationale and a remediation step.
4. **Verify or abstain**: this is the citation-grounded refusal layer. A finding is only issued if the regulation quote is verbatim in the regulation, the policy quote is verbatim in a cited clause, and that clause was actually retrieved. Otherwise the result is **`abstain` with the reason**. No confidence thresholds are used.
5. **Act**: the results appear as a gap matrix (obligations × policies), a 3D obligation ↔ control graph (NetworkX), and a prioritized remediation checklist that cites both sides (CSV/PDF export). There is also an **MCP server** for Claude Desktop.

| Gap matrix | Evidence drawer (regulation vs policy, quotes highlighted) |
|---|---|
| ![Matrix](docs/screenshots/matrix-d.png) | ![Drawer](docs/screenshots/drawer-l.png) |
| **3D obligation graph** | **Remediation checklist** |
| ![Graph](docs/screenshots/graph-d.png) | ![Checklist](docs/screenshots/checklist-d.png) |

<p align="center"><img src="docs/screenshots/home-m.png" width="230" alt="Mobile home" /> &nbsp; <img src="docs/screenshots/matrix-m.png" width="230" alt="Mobile matrix" /> &nbsp; <img src="docs/screenshots/home-l.png" width="430" alt="Light theme" /></p>

## Evaluation

Gold set ([`data/gold.json`](data/gold.json)):
- **39 obligation → clause mappings:** 21 covered, 6 partial, 7 conflict, 5 gap. Each has a verbatim regulation quote and the expected clause(s).
- **6 fabricated obligations:** plausible requirements that are *not* in the regulation, e.g. "GDPR: notify within 24 hours".
- A validator ([test](backend/tests/test_ingest_and_text.py)) checks every quote and clause against the corpus.

### Retrieval ablation (query = the regulation paragraph, as the system sees it)

| Pipeline | recall@3 | recall@5 | nDCG@5 |
|---|---|---|---|
| Dense only (Qdrant, `gemini-embedding-001`) | 0.926 | 0.941 | 0.892 |
| BM25 only | 0.853 | 0.882 | 0.852 |
| **Hybrid: dense + BM25 → RRF (default)** | **0.956** | **0.956** | **0.890** |
| Hybrid → cross-encoder rerank (FlashRank TinyBERT) | 0.824 | 0.897 | 0.831 |
| Hybrid → rerank → MMR | 0.809 | 0.882 | 0.822 |

**The measured surprise:** MS-MARCO cross-encoders made retrieval worse on regulation→policy matching, and a larger MiniLM-L-12 scored even lower (nDCG@5 0.760). They were trained on web queries, not legal paraphrase. MMR's diversity penalty also hurt, because it drops the second of two near-identical relevant clauses (e.g. encryption *and* pseudonymisation). So both stages are **off by default** and stay available as options. Precision instead comes from the agent's LLM grading step.

### Gap analysis (agent)

| Metric | Result |
|---|---|
| Status accuracy (covered / partial / conflict / gap) | **82%** (macro-F1 0.84) |
| Issue detection (anything not fully covered): precision / recall | 0.82 / **1.00** |
| Gap detection: precision / recall | 1.00 / 0.80 |
| Conflict detection: precision / recall | 1.00 / 0.86 |
| Cited the expected policy clause | **100%** |
| **Abstention accuracy** (39 real + 6 fabricated) | **98%**: all 6 fabricated obligations refused, 1 real one abstained |
| Corrective re-retrieval triggered | 4 of 39 obligations |
| Cost per obligation | $0.0006 at list price (1.2 LLM calls), $0 on the free tier |
| Latency per obligation (p50) | 5.5 s |

**Error profile:**
- **No missed issues:** every partial, conflict or gap was flagged as an issue (recall 1.00).
- **Errs toward caution:** 4 obligations labeled `covered` in the gold set were judged `partial`.
- **1 conflict scored as partial.**
- **1 gap scored as partial.**

The full per-obligation table is in [`backend/eval/results/RESULTS.md`](backend/eval/results/RESULTS.md).

### Extraction (full demo run: 27 sections → 136 obligations)

| Metric | Result |
|---|---|
| Gold obligations found by the extractor | 33 / 39 (85%) |
| Extracted quotes verified verbatim | 97.8%: the 3 paraphrased quotes were caught and abstained on |

<sub>Agent eval: `gemini-3.1-flash-lite` (the free-tier daily quota of 3.5 Flash-Lite was exhausted by the demo recording; `make eval` re-runs with the configured model). Demo dataset: `gemini-3.5-flash-lite`, with the last 14 of 136 obligations served by the automatic 3.1 Flash-Lite fallback. Embeddings: `gemini-embedding-001` (768-d). **Caveat:** the policies and gold labels were written by the same author, so this is a regression benchmark for the pipeline, not a measure of legal accuracy.</sub>

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI["SvelteKit static UI<br/>matrix · 3D graph · drawer · checklist"]
  end
  subgraph API["FastAPI (Render free, Docker)"]
    R[REST + SSE] --> SVC[Service: live analyses, uploads, limits]
    SVC --> PIPE[Pipeline]
    PIPE --> EX[Obligation extractor]
    PIPE --> AG[LangGraph CRAG agent per obligation]
    AG --> HY[Hybrid retriever]
    HY --> Q[(Qdrant: local mode / Cloud)]
    HY --> BM[BM25]
    PIPE --> KG[NetworkX knowledge graph]
  end
  MCP[MCP server: stdio] --> KG
  UI -- "fetch / SSE" --> R
  UI -. "instant demo: static JSON" .-> UI
  EX & AG -- "OpenAI-compatible" --> L[Gemini 3.5 Flash-Lite<br/>fallback 3.1 Flash-Lite]
  HY -- embeddings --> E[gemini-embedding-001]
```

### Agent graph (per obligation)

```mermaid
flowchart TD
  S((obligation)) --> V0{regulation quote<br/>verbatim in source?}
  V0 -- no --> AB1[abstain: unverifiable obligation<br/>0 LLM calls]
  V0 -- yes --> R[retrieve: dense + BM25 → RRF]
  R --> A[assess: grade clauses + judge status]
  A -- "insufficient & rewrites < 2" --> RW[rewrite query] --> R
  A -- otherwise --> V{verify citations}
  V -- "policy quote verbatim in a<br/>retrieved, cited clause" --> F[finding: covered / partial / conflict / gap]
  V -- "fails" --> AB2[abstain + reason]
```

## Tech stack

| Layer | Choice |
|---|---|
| Agent | LangGraph 1.2 (per-obligation state graph with a conditional corrective loop) |
| LLM | Gemini 3.5 Flash-Lite through a thin OpenAI-compatible adapter (fallback model, quota-aware retries, JSON-schema validation with one repair turn, cost tracking) |
| Retrieval | Qdrant (in-process local mode; Qdrant Cloud via `QDRANT_URL`), `rank-bm25`, RRF; FlashRank cross-encoder and MMR as ablation options |
| Ingestion | Structure-aware, table-aware chunking for Markdown, PDF (pypdf) and text; semantic merging for unstructured uploads |
| Graph | NetworkX (deterministic 3D spring layout, load analysis, unsupported sections) |
| API | FastAPI, Pydantic v2, SSE, structlog |
| UI | SvelteKit 3 (static), Svelte 5 runes, Tailwind 4, Three.js (lazy, instanced, 5 draw calls) |
| MCP | `mcp` Python SDK (FastMCP), stdio transport |
| Quality | pytest (offline fakes), ruff, svelte-check, GitHub Actions (tests, build, Docker smoke test), Playwright visual QA |

## Key design decisions

- **Citation-grounded refusal instead of confidence thresholds.** LLM confidence doesn't calibrate across models or prompts. Verbatim-quote checks do. On the full demo run, the layer caught 3 paraphrased regulation quotes and 1 invented policy quote that would otherwise have been findings.
- **Refuse before spending.** Obligations whose quote can't be verified are abstained on *before* any agent call, so fabricated obligations cost $0.
- **The eval picks the retriever.** The cross-encoder and MMR were removed from the default path because the ablation showed they hurt (see above). That is the opposite of stacking every RAG technique.
- **Chunk on citation units.** Chunks follow Article paragraphs, RBI sub-sections and policy clauses, so every finding cites something a compliance officer recognizes. Tables stay attached to the clause that introduces them.
- **Instant, honest demo.** The demo is a **recorded real run**, shipped as static JSON, so it loads instantly even while the free API sleeps. Live runs, including your own uploads, go through the same pipeline and are capped at 8 sections.
- **Free-tier engineering.** Committed embedding cache (a cold start makes zero embedding calls), lazy reranker import, about 145 MB RSS, per-IP limits keyed on the proxy-appended IP (spoof-resistant), uploads kept in memory only (1-hour TTL, 3 MB cap).
- **3D without a performance cost.** The graph uses instanced meshes (about 5 draw calls), boots only after the first user interaction, pauses off-screen, and falls back to an SVG projection of the same layout without a GPU or with reduced motion.

## Use it from Claude Desktop (MCP)

```json
{
  "mcpServers": {
    "complianceiq": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/complianceiq/backend", "python", "-m", "app.mcp_server"]
    }
  }
}
```

Add this to `claude_desktop_config.json` (Settings → Developer → Edit Config), then restart Claude Desktop. Tools:

| Tool | What it does |
|---|---|
| `obligation_search(query, regulation?)` | Find obligations and their compliance status |
| `policy_lookup(clause_or_query)` | Fetch a clause by id (e.g. `IR-5.2`) or search clauses |
| `gap_report(status?, regulation?)` | Findings with quotes from both sides and remediation |

Example prompt: *"Which GDPR obligations do our policies conflict with, and what should we change?"* The server works offline over the recorded analysis and needs no API key.

## Run locally

```bash
git clone https://github.com/Ayush-191203/complianceiq && cd complianceiq
cp .env.example .env              # add GEMINI_API_KEY (free: aistudio.google.com/apikey)
make install                      # uv + npm
make api                          # terminal 1 → http://localhost:8000
make web                          # terminal 2 → http://localhost:5173
```

The tests need no keys: `cd backend && uv run pytest` (fake LLM + committed vectors). To reproduce the numbers above: `make eval` (agent + retrieval) or `make eval-retrieval` (embeddings only).

## Deploy on Render (free)

1. Push this repo to GitHub, then go to Render → **New → Blueprint** and select it. [`render.yaml`](render.yaml) creates the Docker API (`complianceiq-api`) and the static site (`complianceiq`).
2. Enter `GEMINI_API_KEY` → **Apply**.
3. If Render appends a suffix to the URLs, update `CORS_ORIGINS`, `VITE_API_URL` and the CSP `connect-src` in `render.yaml`, then push.

## Limitations & future work

- **Synthetic policies and a self-authored gold set.** Real policy corpora are messier (scanned PDFs, cross-references, exceptions). Next: a second annotator, and public sample policies as an extra test set.
- **Extraction recall is 85%.** Some obligations are split or merged differently from the gold set. Next: section-level coverage checks and a second extraction pass for long articles.
- **Errs toward "partial".** 4 of 21 covered obligations were judged partial. Next: few-shot calibration examples per status in the assessor prompt.
- **Gemini free tier.** Live runs can hit daily quotas (a fallback model is wired in). Production would use a paid key or per-app projects.
- **OCR is not supported:** scanned PDFs are rejected with a clear message.

---

Personal project by **[Ayush Tikone](https://www.linkedin.com/in/ayushtikone19)**, built independently of my employment on public regulatory texts and synthetic policies. Not legal advice. MIT licensed.
