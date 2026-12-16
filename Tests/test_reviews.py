import json
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

import config
from eadl_manager import EADLManager
from eadl_semantic_store import EADLSemanticStore


@pytest.fixture
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "EADL_CASES_PATH", str(tmp_path / "cases.json"))
    monkeypatch.setattr(config, "EADL_MIN_CONSENSUS", 2)
    m = EADLManager(str(tmp_path / "stats.json"), str(tmp_path / "config.json"))
    m.config = {"experts": [101, 102, 103, 104, 105]}
    m.semantic_store = AsyncMock()
    return m


async def submit(m, kind="TEXT"):
    return await m.submit_case(10, "example", "initial", "hematology", ["a", "b", "c"], {"case_type": kind})


@pytest.mark.asyncio
async def test_duplicate_and_stats(manager):
    m = manager
    cid = await submit(m)
    votes = await asyncio.gather(*(m.resolve_case(cid, 101, "APPROVE") for _ in range(2)))
    assert sorted(votes) == ["DUPLICATE", "PENDING"]
    assert not await m.get_pending_cases(101)
    assert len(await m.get_pending_cases(102)) == 1
    assert (await m.get_stats("hematology", ["a", "b", "c"]))["total_feedback"] == 0
    assert await m.resolve_case(cid, 102, "APPROVE") == "REVIEWED"
    assert await m.resolve_case(cid, 103, "APPROVE") == "CLOSED"
    assert (await m.get_stats("hematology", ["a", "b", "c"]))["total_feedback"] == 1
    m.semantic_store.add_correction.assert_not_awaited()


@pytest.mark.asyncio
async def test_conflicting_corrections(manager):
    cid = await submit(manager)
    assert await manager.resolve_case(cid, 101, "CORRECT", "A") == "PENDING"
    assert await manager.resolve_case(cid, 102, "CORRECT", "B") == "DISPUTED"
    assert len((await manager.get_case(cid))["reviews"]) == 2
    manager.semantic_store.add_correction.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["TEXT", "IMAGE", "DOC"])
async def test_explicit_endorsement(manager, kind):
    cid = await submit(manager, kind)
    assert await manager.resolve_case(cid, 101, "CORRECT", "A") == "PENDING"
    manager.semantic_store.add_correction.assert_not_awaited()
    assert await manager.resolve_case(cid, 102, "ENDORSE") == "REVIEWED"
    assert manager.semantic_store.add_correction.await_count == int(kind == "TEXT")
    assert (await manager.get_stats("hematology", []))["status"] == "CAUTION"
    store = object.__new__(EADLSemanticStore)
    store.db, store.enabled = MagicMock(), True
    assert store._add_correction_sync(await manager.get_case(cid)) == (kind == "TEXT")
    if kind == "TEXT":
        md = store.db.add_texts.call_args.kwargs["metadatas"][0]
        assert md["confirmations"] == 2 and "correct_answer" not in md
        store.db.similarity_search_with_relevance_scores.assert_not_called()


@pytest.mark.asyncio
async def test_dispute_round_isolation(manager):
    manager.config["admins"] = [105]
    cid = await submit(manager)
    await manager.resolve_case(cid, 101, "CORRECT", "A")
    await manager.resolve_case(cid, 102, "CORRECT", "B")
    assert len(await manager.disputed_cases()) == 1
    new_id = await manager.reopen_dispute(cid, 105)
    assert new_id and cid != new_id
    assert not await manager.reopen_dispute(cid, 105)
    assert not await manager.disputed_cases()
    old = await manager.get_case(cid)
    assert len(old["reviews"]) == 2 and old["next_round"] == new_id
    assert await manager.resolve_case(cid, 103, "ENDORSE") == "CLOSED"
    assert await manager.resolve_case(new_id, 103, "ENDORSE") == "INVALID"
    assert await manager.resolve_case(new_id, 103, "APPROVE") == "PENDING"
    manager.semantic_store.add_correction.assert_not_awaited()


@pytest.mark.asyncio
async def test_distinct_managers_share_case_lock(manager):
    other = EADLManager(manager.storage_path, manager.config_path)
    other.config = manager.config
    cid = await submit(manager)
    states = await asyncio.gather(manager.resolve_case(cid, 101, "APPROVE"),
                                  other.resolve_case(cid, 102, "APPROVE"))
    assert sorted(states) == ["PENDING", "REVIEWED"]
    assert len((await manager.get_case(cid))["reviews"]) == 2


@pytest.mark.asyncio
async def test_visual_priority_respects_existing_votes(manager):
    flagged = await manager.submit_case(10, "example", "answer", "hematology", [],
                                        {"case_type": "IMAGE", "visual_review": True})
    normal = await submit(manager)
    assert [c["id"] for c in await manager.get_pending_cases(101)] == [flagged, normal]
    assert await manager.resolve_case(flagged, 101, "APPROVE") == "PENDING"
    assert [c["id"] for c in await manager.get_pending_cases(101)] == [normal]
    assert (await manager.get_pending_cases(102))[0]["id"] == flagged
    manager.semantic_store.add_correction.assert_not_awaited()


@pytest.mark.asyncio
async def test_reviewed_image_candidates_follow_case_lifecycle(manager):
    import json

    observed = {"nuclear_shape": "bilobed", "granules": "coarse_orange_red"}
    cid = await submit(manager, "IMAGE")
    guide = json.dumps({"requires": observed, "guidance": "Verify granule staining."})
    assert await manager.resolve_case(cid, 101, "CORRECT", guide) == "PENDING"
    assert (await manager.image_guide_candidates(observed))["matches"] == 0
    assert await manager.resolve_case(cid, 102, "ENDORSE") == "REVIEWED"
    assert await manager.image_guide_candidates(observed) == {"matches": 1, "conflicting": False}
    manager.semantic_store.add_correction.assert_not_awaited()


@pytest.mark.asyncio
async def test_withdraw_guide_is_admin_only_and_preserves_audit(manager):
    observed = {"nuclear_shape": "bilobed", "granules": "coarse_orange_red"}
    cid = await submit(manager, "IMAGE")
    guide = json.dumps({"requires": observed, "guidance": "Check the staining."})
    manager.config["admins"] = [105, 106]
    await manager.resolve_case(cid, 101, "CORRECT", guide)
    await manager.resolve_case(cid, 102, "ENDORSE")
    before = await manager.get_case(cid)
    assert (await manager.image_guide_candidates(observed))["matches"] == 1
    assert await manager.withdraw_image_guide(cid, 101, "Reason") == "UNAUTHORIZED"
    assert await manager.withdraw_image_guide(cid, 105, "    ") == "INVALID_REASON"
    other = EADLManager(manager.storage_path, manager.config_path)
    other.config = manager.config
    assert await asyncio.gather(
        manager.withdraw_image_guide(cid, 105, "First reason"),
        other.withdraw_image_guide(cid, 106, "Second reason"),
    ) == ["WITHDRAWN", "WITHDRAWN"]

    after = await other.get_case(cid)
    record = after.pop("image_guide_withdrawal")
    assert after == before
    assert (record["admin_id"], record["reason"]) in {(105, "First reason"), (106, "Second reason")}
    assert record["time"] >= before["review_time"]
    assert (await other.image_guide_candidates(observed))["matches"] == 0
    assert (await other.get_stats("hematology", []))["total_feedback"] == 1
    assert await other.withdraw_image_guide(cid, 106, "Another reason") == "WITHDRAWN"
    assert (await manager.get_case(cid))["image_guide_withdrawal"] == record
