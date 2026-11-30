import json

from app.config import get_settings
from app.corpus import load_demo_documents
from app.ingest.chunk import semantic_merge
from app.ingest.parse import parse_generic, parse_policy_md, split_paragraphs
from app.models import Chunk
from app.textutil import quote_in_text


def test_demo_corpus_parses_into_citable_units():
    regs, pols = load_demo_documents()
    refs = {c.ref for d in pols for c in d.chunks}
    assert len(refs) == 85 and {"IR-5.2", "CM-4.1", "TP-2.2"} <= refs
    assert all(d.synthetic for d in pols)
    gdpr = next(d for d in regs if d.id == "gdpr")
    assert any(c.ref == "GDPR Art. 33(1)" and "72 hours" in c.text for c in gdpr.chunks)


def test_tables_stay_with_their_clause():
    md = "# P\n\n## 4. Patch\n\n**CM-4.1** Patches apply within:\n\n| Sev | Days |\n|---|---|\n| Critical | 30 |\n\n**CM-4.2** Report monthly.\n"
    doc = parse_policy_md("p", md)
    c = next(c for c in doc.chunks if c.ref == "CM-4.1")
    assert c.is_table and "| Critical | 30 |" in c.text and "|---|" not in c.text
    assert next(c for c in doc.chunks if c.ref == "CM-4.2").text == "Report monthly."


def test_generic_upload_detects_clause_ids_or_falls_back_to_paragraphs():
    with_ids = "Policy\nAC-1.1 Access is need based.\nAC-1.2 MFA for admins.\nAC-1.3 Reviews quarterly."
    assert [c.ref for c in parse_generic("u1", "Access", with_ids, "policy").chunks] == ["AC-1.1", "AC-1.2", "AC-1.3"]
    free = "First paragraph about encryption of data at rest.\n\nSecond paragraph about backups and restore tests."
    assert len(parse_generic("u2", "Free", free, "policy").chunks) == 2


def test_split_paragraphs_keeps_pdf_like_tables_together():
    text = "Intro paragraph that explains the schedule.\n\nType    Period    Trigger\nKYC    5 years    Closure\nLogs    1 year    Creation\n"
    blocks = split_paragraphs(text)
    assert blocks[-1][1] is True and "KYC" in blocks[-1][0] and "Logs" in blocks[-1][0]


def test_semantic_merge_merges_similar_neighbours_but_never_tables():
    def mk(i, t=False):
        return Chunk(
            id=str(i), doc_id="d", doc_title="d", kind="policy", ref=str(i), section="s", text=f"text {i}", is_table=t
        )

    chunks = [mk(1), mk(2), mk(3, True), mk(4)]
    v = [[1, 0], [0.99, 0.1], [1, 0], [0, 1]]
    merged = semantic_merge(chunks, v)
    assert [c.ref for c in merged] == ["1", "3", "4"] and "text 2" in merged[0].text


def test_quote_verification_rejects_paraphrase_and_numbers():
    src = "Breaches are notified to the supervisory authority within 5 business days of the breach being confirmed."
    assert quote_in_text("notified to the supervisory authority within 5 business days", src)
    assert not quote_in_text("notified to the supervisory authority within 72 hours", src)
    assert not quote_in_text("short", src)


def test_gold_set_is_consistent_with_corpus():
    g = json.loads((get_settings().data_dir / "gold.json").read_text(encoding="utf-8"))
    regs, pols = load_demo_documents()
    text = {d.id: " ".join(c.text for c in d.chunks) for d in regs}
    clause_refs = {c.ref for d in pols for c in d.chunks}
    for m in g["mappings"]:
        assert quote_in_text(m["reg_quote"], text[m["reg"]]), m["id"]
        assert set(m["expected_clauses"]) <= clause_refs, m["id"]
    for a in g["abstain"]:
        assert not quote_in_text(a["reg_quote"], text[a["reg"]]), a["id"]
