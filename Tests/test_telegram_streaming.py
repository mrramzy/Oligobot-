import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from streaming import stream_response


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", ["📌 نتیجهٔ بررسی", ("🧪 ادامهٔ پاسخ\n" * 560).strip()])
async def test_finalizes_preview_without_deleting_or_repeating(answer):
    preview = SimpleNamespace(edit_text=AsyncMock(), delete=AsyncMock())
    request = SimpleNamespace(reply_text=AsyncMock(return_value=preview))
    update = SimpleNamespace(message=request)

    async def source():
        yield "ابتدای پاسخ"
        await asyncio.sleep(0)
        yield "، پایان پاسخ"

    validator = SimpleNamespace(sanitize_output=lambda _: answer)
    citations = SimpleNamespace(format_answer_with_citations=lambda **kw: kw["llm_response"])
    result = await stream_response(update, source(), validator, citations, [], True)
    assert result == answer
    assert request.reply_text.await_args_list[0].args[0].endswith("▌")
    preview.delete.assert_not_awaited()
    final = preview.edit_text.await_args.args[0]
    continuation = "".join(call.args[0] for call in request.reply_text.await_args_list[1:])
    assert final + continuation == answer
    assert len(final.encode("utf-16-le")) <= 8192


@pytest.mark.asyncio
async def test_preview_network_call_does_not_block_model_chunks():
    finished_reading = asyncio.Event()
    preview = SimpleNamespace(edit_text=AsyncMock())

    async def reply(*args, **kwargs):
        await asyncio.wait_for(finished_reading.wait(), 1)
        return preview

    async def source():
        yield "پیش‌نمایش"
        await asyncio.sleep(0)
        yield " و پاسخ کامل"
        finished_reading.set()

    await stream_response(
        SimpleNamespace(message=SimpleNamespace(reply_text=reply)), source(),
        SimpleNamespace(sanitize_output=str),
        SimpleNamespace(format_answer_with_citations=lambda **kw: kw["llm_response"]), [], True,
    )
    preview.edit_text.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("chat, user, allowed", [("private", 9, True), ("group", 9, False), ("private", 2, False)])
async def test_shutdown_requires_private_admin_and_confirmation(monkeypatch, chat, user, allowed):
    import config
    from telegram_check import stop_bot_command

    monkeypatch.setattr(config, "ADMIN_USER_IDS", [9])
    message = SimpleNamespace(chat=SimpleNamespace(type=chat), reply_text=AsyncMock())
    update = SimpleNamespace(effective_message=message, effective_user=SimpleNamespace(id=user))
    application = SimpleNamespace(stop_running=lambda: calls.append("stop"))
    calls = []
    context = SimpleNamespace(args=["confirm"], user_data={}, application=application)
    await stop_bot_command(update, context)
    assert not calls

    context.args = []
    await stop_bot_command(update, context)
    assert not calls
    context.args = ["confirm"]
    await stop_bot_command(update, context)
    assert calls == (["stop"] if allowed else [])
