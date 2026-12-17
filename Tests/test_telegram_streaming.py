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
        yield "ابتدای پاسخ و چند واژهٔ بیشتر برای نمایش"
        await asyncio.sleep(0)
        yield "، پایان پاسخ"

    validator = SimpleNamespace(sanitize_output=lambda _: answer)
    citations = SimpleNamespace(format_answer_with_citations=lambda **kw: kw["llm_response"])
    result = await stream_response(update, source(), validator, citations, [], True)
    assert result == answer
    assert request.reply_text.await_args_list[0].kwargs == {}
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
        yield "پیش‌نمایش پاسخ با چند واژهٔ کافی"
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


@pytest.mark.asyncio
async def test_private_draft_delivers_only_final_message():
    request = SimpleNamespace(reply_text=AsyncMock())
    bot = SimpleNamespace(send_message_draft=AsyncMock())
    update = SimpleNamespace(message=request, effective_chat=SimpleNamespace(type="private", id=2),
                             update_id=123)

    async def source():
        yield "پاسخ به‌اندازه کافی برای پیش‌نمایش"
        await asyncio.sleep(0)
        yield " و انتهای متن"

    result = await stream_response(
        update, source(), SimpleNamespace(sanitize_output=str),
        SimpleNamespace(format_answer_with_citations=lambda **kw: kw["llm_response"]),
        [], True, bot=bot,
    )
    bot.send_message_draft.assert_awaited_once()
    assert bot.send_message_draft.await_args.kwargs["draft_id"] == 123
    request.reply_text.assert_awaited_once()
    assert request.reply_text.await_args.args[0] == result


@pytest.mark.asyncio
async def test_unavailable_draft_falls_back_to_preview_without_reply_keyboard():
    from telegram.error import BadRequest

    preview = SimpleNamespace(edit_text=AsyncMock())
    incoming = SimpleNamespace(reply_text=AsyncMock(return_value=preview))
    bot = SimpleNamespace(send_message_draft=AsyncMock(side_effect=BadRequest("Method not found")))
    update = SimpleNamespace(message=incoming, effective_chat=SimpleNamespace(type="private", id=2))

    async def source():
        yield "پاسخ به‌اندازه کافی برای پیش‌نمایش"
        await asyncio.sleep(0)
        yield " و انتهای متن"

    result = await stream_response(
        update, source(), SimpleNamespace(sanitize_output=str),
        SimpleNamespace(format_answer_with_citations=lambda **kw: kw["llm_response"]),
        [], True, reply_markup=object(), bot=bot,
    )
    incoming.reply_text.assert_awaited_once()
    assert incoming.reply_text.await_args.kwargs == {}
    assert preview.edit_text.await_args.args == (result,)


@pytest.mark.asyncio
async def test_older_ptb_uses_native_draft_api_and_final_quotes_user():
    bot = SimpleNamespace(do_api_request=AsyncMock(return_value=True))
    update = SimpleNamespace(
        message=SimpleNamespace(reply_text=AsyncMock()),
        effective_chat=SimpleNamespace(type="private", id=2),
        update_id=8,
    )

    async def source():
        yield "متن کافی برای نمایش پیش‌نویس تلگرام"
        await asyncio.sleep(0)
        yield " و پایان"

    result = await stream_response(
        update, source(), SimpleNamespace(sanitize_output=str),
        SimpleNamespace(format_answer_with_citations=lambda **kw: kw["llm_response"]),
        [], True, bot=bot, quote_reply=True,
    )
    bot.do_api_request.assert_awaited_once()
    assert bot.do_api_request.await_args.args == ("sendMessageDraft",)
    assert bot.do_api_request.await_args.kwargs["api_kwargs"]["chat_id"] == 2
    assert update.message.reply_text.await_args.args == (result,)
    assert update.message.reply_text.await_args.kwargs["do_quote"] is True
