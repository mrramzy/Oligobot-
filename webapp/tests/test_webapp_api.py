"""
OLIGOBOT WebApp - API Integration Tests
Tests auth, profile, career, subscription/payment, query, EADL, and static PWA serving.
"""

import pytest
from fastapi.testclient import TestClient

from webapp.backend.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def auth_headers(client):
    resp = client.post("/api/v1/auth/dev-login", json={"user_id": 999001, "first_name": "Test"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["token"]
    return {"Authorization": f"Bearer {data['token']}"}


def test_health_and_static_assets(client):
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/index.html").status_code == 200
    assert client.get("/manifest.json").status_code == 200
    assert client.get("/sw.js").status_code == 200
    assert client.get("/offline.html").status_code == 200
    assert client.get("/icons/icon-192.png").status_code == 200
    assert client.get("/css/main.css").status_code == 200
    assert client.get("/js/app.js").status_code == 200
    assert client.get("/js/i18n/fa.js").status_code == 200
    assert client.get("/js/i18n/en.js").status_code == 200


def test_profile_career_and_tiers(client, auth_headers):
    profile = client.get("/api/v1/user/profile", headers=auth_headers)
    assert profile.status_code == 200
    assert profile.json()["profile"]["user_id"] == 999001

    career = client.post("/api/v1/user/career", json={"career": "mls"}, headers=auth_headers)
    assert career.status_code == 200
    assert career.json()["career"] == "mls"

    tiers = client.get("/api/v1/tiers")
    assert tiers.status_code == 200
    assert len(tiers.json()["tiers"]) == 4


def test_query_and_stream(client, auth_headers):
    resp = client.post(
        "/api/v1/query",
        json={"query": "سلام", "context": [], "show_references": True, "language": "fa"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert len(data["content"]) > 0

    token = auth_headers["Authorization"].split(" ", 1)[1]
    stream = client.get(f"/api/v1/query/stream?query=سلام&token={token}")
    assert stream.status_code == 200
    assert "data:" in stream.text


def test_sandbox_payment_flow(client, auth_headers):
    created = client.post("/api/v1/payment/create", json={"tier": "basic"}, headers=auth_headers)
    assert created.status_code == 200
    cdata = created.json()
    assert cdata["success"] is True
    authority = cdata["authority"]

    verified = client.post("/api/v1/payment/verify", json={"authority": authority}, headers=auth_headers)
    assert verified.status_code == 200
    assert verified.json()["success"] is True


def test_document_upload(client, auth_headers):
    files = {"document": ("lab_note.txt", b"Hemoglobin: 14.2 g/dL", "text/plain")}
    resp = client.post("/api/v1/analyze-document", files=files, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "Hemoglobin" in data["extracted_text"]


def test_web_specialty_guidance(tmp_path, monkeypatch):
    import config
    from webapp.backend.sse import StreamingEngine
    from webapp.core.router import IntentResult, LLMRouter

    domain = LLMRouter._detect_domain("TSH بالا و T4 آزاد پایین")
    assert domain == "biochemistry"
    (tmp_path / "biochemistry.md").write_text("Site-specific assay guidance.", encoding="utf-8")
    monkeypatch.setattr(config, "PSL_PATH", str(tmp_path))
    prompt = StreamingEngine()._build_prompt(
        query="TSH بالا", context=[], search_results=[], entity_context={},
        intent_result=IntentResult(domain=domain), career_context=None, language="fa",
    )
    assert "Site-specific assay guidance." in prompt


def test_web_image_reuses_vision_result(client, auth_headers, monkeypatch):
    import io
    import sys
    from types import SimpleNamespace
    from PIL import Image
    from webapp.backend import webapp_api
    from webapp.core import rag_engine

    vision = {"category": "HEMATOLOGY", "keywords": "neutrophil", "findings": "Segmented nucleus"}
    calls = []

    async def analyze(*args, **kwargs):
        calls.append("vision")
        return vision

    async def answer(**kwargs):
        calls.append("response")
        assert kwargs["strategy"]["vision_result"] is vision
        assert vision["findings"] not in kwargs["user_query"]
        return "نوتروفیل", "", {}

    async def store(*args):
        return "test.png"

    engine = rag_engine.RAGEngine()
    monkeypatch.setattr(engine, "store_image", store)
    monkeypatch.setattr(engine, "_get_rag_system", lambda: SimpleNamespace(process_query=answer))
    monkeypatch.setattr(webapp_api, "get_rag_engine", lambda: engine)
    monkeypatch.setitem(sys.modules, "ai_models", SimpleNamespace(analyze_image_for_rag=analyze))
    img = io.BytesIO()
    Image.new("RGB", (4, 4)).save(img, format="PNG")

    response = client.post("/api/v1/analyze-image", files={"image": ("test.png", img.getvalue(), "image/png")},
                           headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["analysis"] == "نوتروفیل"
    assert calls == ["vision", "response"]
