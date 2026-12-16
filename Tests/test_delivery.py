import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from telegram_delivery import send_smart_message, split_message
from webapp.core.rag_engine import RAGEngine


@pytest.mark.asyncio
async def test_delivery():
    update = SimpleNamespace(message=AsyncMock())
    text = "خط اول\n" + "آزمایش " * 700 + "🧪" * 3000
    await send_smart_message(update, text, reply_markup="keyboard")
    calls = update.message.reply_text.await_args_list
    assert "".join(c.args[0] for c in calls) == text
    assert all(len(c.args[0].encode("utf-16-le")) <= 8192 for c in calls)
    assert calls[-1].kwargs["reply_markup"] == "keyboard"
    assert all(c.kwargs["reply_markup"] is None for c in calls[:-1])
    assert list(split_message("a" * 4096)) == ["a" * 4096]


@pytest.mark.asyncio
async def test_web_evidence(monkeypatch):
    docs = [dict(title="Lab", source="Book", page=42, content="sample", hybrid_score=.65),
            SimpleNamespace(metadata={"source": "Atlas"}, page_content="image")]
    fake = SimpleNamespace(async_text_search=AsyncMock(return_value=docs))
    monkeypatch.setitem(sys.modules, "async_rag_search", fake)
    first, second = await RAGEngine().hybrid_search("example")
    assert (first["title"], first["source"], first["page"], first["score"]) == ("Lab", "Book", 42, .65)
    assert first["content"] == "sample" and second["score"] is None
