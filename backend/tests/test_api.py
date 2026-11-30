import pytest
from fastapi.testclient import TestClient

from app.config import get_settings

DEMO = get_settings().data_dir / "demo" / "analysis.json"


@pytest.fixture
def client(fake_llm):
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health_and_corpus(client):
    assert client.get("/health").json()["status"] == "ok"
    c = client.get("/api/corpus").json()
    assert {r["id"] for r in c["regulations"]} == {"gdpr", "rbi"}
    assert len(c["policies"]) == 8 and all(p["synthetic"] for p in c["policies"])
    assert any(s.startswith("Article 33") for s in c["regulations"][0]["sections"])


def test_document_endpoint_and_404(client):
    d = client.get("/api/documents/incident_response_policy").json()
    assert any(ch["ref"] == "IR-5.2" for ch in d["chunks"])
    assert client.get("/api/documents/nope").status_code == 404


@pytest.mark.skipif(not DEMO.exists(), reason="demo dataset not recorded")
def test_demo_bundle_and_csv(client):
    b = client.get("/api/demo").json()
    assert {"analysis", "summary", "graph", "checklist", "reg_chunks"} <= set(b)
    assert b["summary"]["obligations"] == len(b["analysis"]["findings"]) > 0
    r = client.get("/api/analyses/demo/checklist.csv")
    assert r.status_code == 200 and r.text.startswith("priority,")


def test_live_runs_are_capped_and_validated(client):
    too_many = {"regulation_ids": ["gdpr"], "sections": {}, "policy_ids": []}  # all 16 articles
    r = client.post("/api/analyses", json=too_many)
    assert r.status_code == 422 and "8 sections" in r.json()["detail"]
    assert client.post("/api/analyses", json={"regulation_ids": [], "sections": {}}).status_code == 422
    assert client.post("/api/analyses", json={"regulation_ids": ["nope"], "sections": {}}).status_code == 422


def test_upload_parses_markdown_policy(client):
    md = (
        b"# Backup Policy\n\nBK-1.1 Production databases and file stores are backed up daily and the backups are encrypted.\n"
        b"BK-1.2 Restores from backup are tested every quarter and the results are reported to IT risk.\n"
        b"BK-1.3 Backups are retained for 35 days and stored in a separate region from production.\n"
    )
    r = client.post("/api/uploads", files={"file": ("backup.md", md, "text/markdown")}, data={"kind": "policy"})
    assert r.status_code == 201, r.text
    assert r.json()["chunks"] == 3


def test_upload_rejects_bad_type_and_tiny_files(client):
    assert (
        client.post(
            "/api/uploads", files={"file": ("x.exe", b"MZ", "application/octet-stream")}, data={"kind": "policy"}
        ).status_code
        == 415
    )
    assert (
        client.post(
            "/api/uploads", files={"file": ("x.txt", b"too short", "text/plain")}, data={"kind": "policy"}
        ).status_code
        == 422
    )


def test_rate_limit_keys_on_proxy_appended_ip_not_spoofable_left_entry():
    from fastapi import HTTPException

    from app.service import RateLimiter

    rl = RateLimiter(per_hour=2, per_day=100)
    rl.check("203.0.113.7")
    rl.check("203.0.113.7")
    with pytest.raises(HTTPException):
        rl.check("203.0.113.7")
    from starlette.requests import Request

    from app.service import client_ip

    req = Request(
        {"type": "http", "headers": [(b"x-forwarded-for", b"6.6.6.6, 203.0.113.7")], "client": ("10.0.0.1", 1)}
    )
    assert client_ip(req) == "203.0.113.7"


@pytest.mark.skipif(not DEMO.exists(), reason="demo dataset not recorded")
def test_mcp_tools_answer_from_recorded_analysis():
    import json

    from app import mcp_server

    hits = json.loads(mcp_server.obligation_search("breach notification supervisory authority", regulation="gdpr"))
    assert hits and all(h["regulation"] == "GDPR" for h in hits)
    assert "IR-5.2" in mcp_server.policy_lookup("IR-5.2")
    rep = json.loads(mcp_server.gap_report(status="conflict"))
    assert all(f["status"] == "conflict" for f in rep["findings"])
