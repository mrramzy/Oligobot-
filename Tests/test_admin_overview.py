from concurrent.futures import ThreadPoolExecutor
import json

import pytest
from fastapi.testclient import TestClient

import admin_api
import config
from subscription_manager import SubscriptionManager, SubscriptionTier


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    for name, value in {
        "USER_PROFILES_PATH": {"12": {"first_name": "Ada", "statistics": {"total_images": 3}}},
        "EADL_CASES_PATH": {"a": {"id": "a", "timestamp": 100, "status": "DISPUTED",
                                  "query": "clinical example", "reviews": {"1": {}, "2": {}}}},
        "EADL_CONFIG_PATH": {"experts": [4, 5], "requests": {"42": {}}},
    }.items():
        path = tmp_path / name
        path.write_text(json.dumps(value), encoding="utf8")
        monkeypatch.setattr(config, name, str(path))
    path = tmp_path / "subscriptions.json"
    monkeypatch.setattr(admin_api, "subscription_manager", SubscriptionManager(path))
    monkeypatch.setattr(admin_api, "ADMIN_USER_IDS", [900])
    monkeypatch.setattr(admin_api, "ADMIN_SECRET", "test-only")
    with TestClient(admin_api.app, headers={"X-Admin-Secret": "test-only"}) as client:
        yield client, path


def test_merged_snapshot_is_read_only(dashboard):
    client, path = dashboard
    response = client.get("/api/overview?admin_id=900")
    assert response.status_code == 200
    data = response.json()
    assert data["users"][0]["name"] == "Ada"
    assert data["review"]["counts"] == {"DISPUTED": 1}
    assert "clinical example" not in response.text
    assert not path.exists()


def test_dashboard_and_bot_share_quota(dashboard):
    client, path = dashboard
    bot = SubscriptionManager(path)
    assert client.post("/api/bonus?admin_id=900&user_id=12&count=4").is_success
    assert bot.get_remaining_queries(12) == 14
    bot.increment_usage(12)
    assert client.post("/api/user/notes?admin_id=900", json={"user_id": 12, "notes": "note"}).is_success
    row = client.get("/api/overview?admin_id=900").json()["users"][0]
    assert (row["remaining"], row["used"], row["notes"]) == (13, 1, "note")
    assert bot.snapshot()["users"]["12"]["admin_notes"] == "note"


def test_two_subscribers_preserve_updates(tmp_path):
    bot, admin = (SubscriptionManager(tmp_path / "data.json") for _ in range(2))
    with ThreadPoolExecutor(max_workers=2) as pool:
        saves = [pool.submit(bot.increment_usage, 13) for _ in range(12)]
        saves.append(pool.submit(admin.set_tier, 13, SubscriptionTier.PRO))
        for task in saves:
            task.result()
    record = admin.snapshot()["users"]["13"]
    assert record["total_queries_all_time"] == 12
    assert record["tier"] == "pro"


@pytest.mark.asyncio
async def test_team_updates_visible_to_running_bot(dashboard, monkeypatch, tmp_path):
    from eadl_manager import EADLManager
    client, _ = dashboard
    monkeypatch.setattr(config, "EADL_MEMORY_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setattr(config, "ADMIN_USER_IDS", [900])
    manager = EADLManager()
    assert not manager.is_authorized(42)
    assert client.post("/api/experts/42/decision?admin_id=900&approved=true").is_success
    assert manager.is_authorized(42)
    assert client.get("/api/reviews/a?admin_id=900").json()["query"] == "clinical example"


def test_image_review_detail_filters_visual_metadata(dashboard):
    from pathlib import Path

    client, _ = dashboard
    path = Path(config.EADL_CASES_PATH)
    cases = json.loads(path.read_text())
    cases["a"]["meta"] = {
        "case_type": "IMAGE", "visual_review": True,
        "image_memory_shadow": {"matches": 2, "conflicting": True, "note": "private location"},
        "visual_shadow": {"labels": ["neutrophil", "private location", "monocyte"],
                          "source": "private location"}
    }
    path.write_text(json.dumps(cases))
    response = client.get("/api/reviews/a?admin_id=900")
    assert response.json()["visual_labels"] == ["neutrophil", "monocyte"]
    assert response.json()["visual_review"] is True
    assert response.json()["image_memory_shadow"] == {"matches": 2, "conflicting": True}
    assert "private location" not in response.text


def test_withdraw_image_guide_route(dashboard, monkeypatch, tmp_path):
    from pathlib import Path

    client, _ = dashboard
    monkeypatch.setattr(config, "ADMIN_USER_IDS", [900])
    monkeypatch.setattr(config, "EADL_MEMORY_PATH", str(tmp_path / "memory.json"))
    path = Path(config.EADL_CASES_PATH)
    cases = json.loads(path.read_text())
    guide = json.dumps({"requires": {"nuclear_shape": "bilobed", "granules": "coarse_orange_red"},
                        "guidance": "Check the staining."})
    cases["b"] = {
        "id": "b", "domain": "hematology", "status": "REVIEWED", "verdict": "REJECT",
        "comment": guide, "meta": {"case_type": "IMAGE"},
        "reviews": {str(i): {"verdict": "REJECT", "comment": guide} for i in (3, 4)},
    }
    path.write_text(json.dumps(cases))
    url = "/api/reviews/b/withdraw-image-guide?admin_id=900"
    assert client.get("/api/reviews/b?admin_id=900").json()["image_guide_active"] is True
    assert client.post(url, headers={"X-Admin-Secret": "bad"}, json={"reason": "why"}).status_code == 401
    assert client.post(url.replace("900", "4"), json={"reason": "why"}).status_code == 403
    assert client.post(url.replace("/b/", "/missing/"), json={"reason": "why"}).status_code == 404
    assert client.post(url.replace("/b/", "/a/"), json={"reason": "why"}).status_code == 409
    assert client.post(url, json={"reason": "  "}).status_code == 422
    assert client.post(url, json={"reason": "  Inconsistent second review  "}).json()["status"] == "withdrawn"
    updated = client.get("/api/reviews/b?admin_id=900").json()
    assert updated["image_guide_active"] is False
    assert updated["image_guide_withdrawal"]["reason"] == "Inconsistent second review"
    assert updated["image_guide_withdrawal"]["admin_id"] == 900
    assert updated["reviews"] == cases["b"]["reviews"]
