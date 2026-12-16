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
