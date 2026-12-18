from fastapi.testclient import TestClient
from webapp.main import app

client = TestClient(app)

def test_preview_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["clinical_rag"] == "disabled"
    assert r.json()["mode"] == "read-only-preview"

def test_real_public_frontend_and_csp():
    r = client.get("/")
    assert r.status_code == 200
    assert "دستیار آزمایشگاهی" in r.text
    assert "هیچ پیامی به سرور یا مدل ارسال نمی‌شود." in r.text
    assert "id=\"send\" type=\"button\" class=\"send\" disabled" in r.text
    assert "cdn.jsdelivr" not in r.text
    assert "unsafe-eval" not in r.headers["Content-Security-Policy"]
    assert client.get("/css/chat-staging.css?v=3").status_code == 200
    assert client.get("/cloud-preview.js").status_code == 200
    assert "/js/chat-staging.js?v=3" in r.text
    assert client.get("/js/chat-staging.js?v=3").status_code == 200
    assert "worker-src 'none'" in r.headers["Content-Security-Policy"]
    assert client.get("/css/main.css").status_code == 200
    assert client.get("/js/app.js").status_code == 200

def test_no_live_services():
    for path in ("/api/v1/query","/api/v1/auth/dev-login","/api/v1/payment/create","/api/v1/images/upload"):
        assert client.post(path, json={"test": "synthetic"}).status_code == 503
    assert client.get("/.env").status_code == 404
    assert client.get("/sw.js").status_code == 404