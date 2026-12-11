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
