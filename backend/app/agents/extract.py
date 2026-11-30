"""Obligation extraction: one LLM call per article/section; every quote is verified against the
source text. Unverifiable obligations are kept but flagged (they are abstained on downstream)."""

from __future__ import annotations

import asyncio
import re
from collections import OrderedDict

from ..llm import get_llm
from ..models import Chunk, Document, ExtractedObligations, Obligation, Usage
from ..textutil import quote_in_text
from . import prompts


def group_sections(doc: Document) -> OrderedDict[str, list[Chunk]]:
    groups: OrderedDict[str, list[Chunk]] = OrderedDict()
    for c in doc.chunks:
        groups.setdefault(c.section, []).append(c)
    return groups


async def extract_section(doc: Document, section: str, chunks: list[Chunk]) -> tuple[list[Obligation], Usage]:
    short = chunks[0].ref.rsplit(" ", 2)[0] if chunks else doc.id
    body = "\n\n".join(f"[{c.ref}] {c.text}" for c in chunks)
    out, usage = await get_llm().complete_json(
        prompts.EXTRACT,
        f'<regulation title="{doc.title}" section="{section}">\n{body}\n</regulation>',
        ExtractedObligations,
    )
    obs: list[Obligation] = []
    for i, e in enumerate(out.obligations[:15]):
        home = next((c for c in chunks if quote_in_text(e.quote, c.text)), None)
        ref = e.ref if e.ref.startswith(("Art", "Sec")) else (home.ref.replace(short, "").strip() if home else e.ref)
        slug = re.sub(r"[^a-z0-9]+", "-", f"{doc.id}-{ref}".lower()).strip("-")
        obs.append(
            Obligation(
                id=f"{slug}-{i + 1}",
                regulation=doc.id,
                ref=ref,
                text=e.text[:500],
                quote=e.quote[:900],
                chunk_id=home.id if home else "",
                topic=e.topic[:60],
                modality=e.modality,
                quote_verified=home is not None,
            )
        )
    return obs, usage


async def extract_obligations(
    doc: Document, sections: list[str] | None = None, concurrency: int = 4
) -> tuple[list[Obligation], Usage]:
    groups = group_sections(doc)
    wanted = [(s, cs) for s, cs in groups.items() if not sections or s in sections]
    sem = asyncio.Semaphore(concurrency)

    async def one(s: str, cs: list[Chunk]):
        async with sem:
            return await extract_section(doc, s, cs)

    results = await asyncio.gather(*(one(s, cs) for s, cs in wanted), return_exceptions=True)
    obs: list[Obligation] = []
    usage = Usage()
    for r in results:
        if isinstance(r, BaseException):
            continue
        obs += r[0]
        usage = usage + r[1]
    return obs, usage
