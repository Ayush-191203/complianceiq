"""Structure-aware, table-aware parsing of regulations and policies into citable chunks.

Chunk boundaries follow the document's own citation units (Article paragraph, RBI sub-section,
policy clause) so every finding can cite something a compliance officer recognises. Tables are
never split: a table belongs to the clause/paragraph that introduces it. Unstructured uploads fall
back to paragraph chunking with semantic merging (see `chunk.semantic_merge`).
"""

from __future__ import annotations

import io
import re

from ..models import Chunk, Document

CLAUSE_RX = re.compile(r"^\*\*([A-Z]{2,4}-\d+(?:\.\d+)*)\*\*\s*(.*)$")
H1_RX = re.compile(r"^#\s+(.+)$")
H2_RX = re.compile(r"^##\s+(.+)$")
TABLE_RX = re.compile(r"^\s*\|.*\|\s*$")


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def _table_to_text(lines: list[str]) -> str:
    """Keep markdown tables intact but drop the --- separator row (noise for embeddings/BM25)."""
    return "\n".join(ln.strip() for ln in lines if not re.match(r"^\s*\|[\s:|-]+\|\s*$", ln))


# ---------------------------------------------------------------- policies (clause-level)
def parse_policy_md(doc_id: str, md: str, source: str = "") -> Document:
    lines = md.splitlines()
    title = next((m.group(1) for ln in lines if (m := H1_RX.match(ln))), doc_id)
    synthetic = "SYNTHETIC" in md[:400]
    chunks: list[Chunk] = []
    section = ""
    cur: dict | None = None

    def flush():
        if cur and cur["text"].strip():
            chunks.append(
                Chunk(
                    id=f"pol:{cur['ref']}",
                    doc_id=doc_id,
                    doc_title=title,
                    kind="policy",
                    ref=cur["ref"],
                    section=section_of(cur),
                    text=cur["text"].strip(),
                    is_table=cur["table"],
                )
            )

    def section_of(c: dict) -> str:
        return f"{title} › {c['section']}" if c["section"] else title

    i = 0
    while i < len(lines):
        ln = lines[i]
        if m := H2_RX.match(ln):
            flush()
            cur = None
            section = _clean(m.group(1))
        elif m := CLAUSE_RX.match(ln.strip()):
            flush()
            cur = {"ref": m.group(1), "text": _clean(m.group(2)), "section": section, "table": False}
        elif TABLE_RX.match(ln) and cur is not None:
            tbl = []
            while i < len(lines) and TABLE_RX.match(lines[i]):
                tbl.append(lines[i])
                i += 1
            cur["text"] += "\n" + _table_to_text(tbl)
            cur["table"] = True
            continue
        elif ln.strip() and cur is not None and not ln.startswith(">") and not H1_RX.match(ln):
            cur["text"] += " " + _clean(ln)
        i += 1
    flush()
    return Document(id=doc_id, title=title, kind="policy", source=source, synthetic=synthetic, chunks=chunks)


# ---------------------------------------------------------------- regulations (paragraph-level)
ART_RX = re.compile(r"^##\s+(Article|Section)\s+(\d+)\s+—\s+(.+)$")
PARA_RX = re.compile(r"^(?:(\d+)\.\s+|\(([a-z])\)\s*)(.*)$")


def parse_regulation_md(doc_id: str, md: str, short: str, source: str = "") -> Document:
    """Regulation markdown → one chunk per numbered paragraph; list items stay with their lead-in."""
    lines = md.splitlines()
    title = next((m.group(1) for ln in lines if (m := H1_RX.match(ln))), doc_id)
    chunks: list[Chunk] = []
    unit, num, heading = "", "", ""
    cur: dict | None = None

    def flush():
        if cur and cur["text"].strip():
            prefix = "Art." if unit == "Article" else "Sec."
            sub = f"({cur['p']})" if cur["p"] else ""
            ref = f"{prefix} {num}{sub}"
            chunks.append(
                Chunk(
                    id=f"reg:{doc_id}:{num}{('.' + cur['p']) if cur['p'] else ''}",
                    doc_id=doc_id,
                    doc_title=title,
                    kind="regulation",
                    ref=f"{short} {ref}",
                    section=f"{unit} {num} — {heading}",
                    text=cur["text"].strip(),
                )
            )

    for ln in lines:
        if m := ART_RX.match(ln):
            flush()
            unit, num, heading = m.group(1), m.group(2), _clean(m.group(3))
            cur = None
            continue
        if not num or not ln.strip() or ln.startswith("#") or ln.startswith("Source:"):
            continue
        m = PARA_RX.match(ln.strip())
        if m and (m.group(1) or m.group(2)):
            flush()
            cur = {"p": m.group(1) or m.group(2), "text": _clean(m.group(3))}
        elif cur is None:  # article/section without numbered paragraphs
            cur = {"p": "", "text": _clean(ln)}
        else:  # continuation / bullet of the current paragraph
            cur["text"] += " " + _clean(ln)
    flush()
    return Document(id=doc_id, title=title, kind="regulation", source=source, chunks=chunks)


# ---------------------------------------------------------------- uploads
def read_upload(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader  # lazy

        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((p.extract_text() or "") for p in reader.pages[:200])
    return data.decode("utf-8", errors="replace")


def split_paragraphs(text: str) -> list[tuple[str, bool]]:
    """Blocks of (text, is_table). Consecutive table-like lines stay together."""
    blocks: list[tuple[str, bool]] = []
    buf: list[str] = []
    tbl: list[str] = []

    def table_like(ln: str) -> bool:
        return bool(TABLE_RX.match(ln)) or len(re.findall(r"\S(?:\s{3,}|\t)\S", ln)) >= 2

    def flush_buf():
        if buf:
            blocks.append((_clean(" ".join(buf)), False))
            buf.clear()

    def flush_tbl():
        if tbl:
            blocks.append(("\n".join(x.strip() for x in tbl), True))
            tbl.clear()

    for ln in text.splitlines():
        if not ln.strip():
            flush_buf()
            flush_tbl()
        elif table_like(ln):
            flush_buf()
            tbl.append(ln)
        else:
            flush_tbl()
            buf.append(ln)
    flush_buf()
    flush_tbl()
    return [(t, is_t) for t, is_t in blocks if len(t) > 25]


def parse_generic(doc_id: str, title: str, text: str, kind: str) -> Document:
    """Uploads: if the text has clause ids like 'AB-1.2', use them; else paragraph blocks."""
    if kind == "policy" and len(re.findall(r"\b[A-Z]{2,4}-\d+\.\d+\b", text)) >= 3:
        md = re.sub(r"(?m)^\s*(?:\*\*)?([A-Z]{2,4}-\d+\.\d+)(?:\*\*)?[\s:.-]+", r"**\1** ", text)
        doc = parse_policy_md(doc_id, f"# {title}\n" + md)
        if doc.chunks:
            return doc
    chunks = [
        Chunk(
            id=f"{'pol' if kind == 'policy' else 'reg'}:{doc_id}:{i + 1}",
            doc_id=doc_id,
            doc_title=title,
            kind=kind,  # type: ignore[arg-type]
            ref=f"{title[:24]} ¶{i + 1}",
            section=title,
            text=t,
            is_table=is_t,
        )
        for i, (t, is_t) in enumerate(split_paragraphs(text))
    ]
    return Document(id=doc_id, title=title, kind=kind, chunks=chunks)  # type: ignore[arg-type]


def group_sections_titles(doc: Document) -> list[str]:
    seen: list[str] = []
    for c in doc.chunks:
        if c.section not in seen:
            seen.append(c.section)
    return seen
