"""Coalesce Telegram preview edits and finalize the existing message."""

import asyncio

from telegram import InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import BadRequest, InvalidToken, RetryAfter, TelegramError

from completion_guard import UNAVAILABLE
from telegram_delivery import send_smart_message, split_message

DRAFT_INTERVAL = 0.35
EDIT_INTERVAL = 0.85
MIN_PREVIEW_CHARS = 24
PREVIEW_LIMIT = 3800


def retry_seconds(exc):
    delay = exc.retry_after
    return delay.total_seconds() if hasattr(delay, "total_seconds") else delay


async def finish_response(update, message, text, reply_markup, quote_reply=False):
    if message is None:
        await send_smart_message(update, text, reply_markup=reply_markup, quote_reply=quote_reply)
        return

    first, *remaining = [part for part in split_message(text) if part.strip()]

    inline = reply_markup if isinstance(reply_markup, InlineKeyboardMarkup) and not remaining else None

    async def edit(mode):
        try:
            await message.edit_text(first, parse_mode=mode, reply_markup=inline)
        except RetryAfter as exc:
            await asyncio.sleep(retry_seconds(exc))
            await message.edit_text(first, parse_mode=mode, reply_markup=inline)

    try:
        await edit(None if remaining else ParseMode.MARKDOWN)
    except BadRequest as exc:
        error = str(exc).lower()
        if "parse entities" in error:
            try:
                await edit(None)
            except BadRequest as fallback:
                if "not modified" not in str(fallback).lower():
                    raise
        elif "not modified" not in error:
            if "message to edit not found" not in error and "message can't be edited" not in error:
                raise
            await send_smart_message(update, text, reply_markup=reply_markup, quote_reply=quote_reply)
            return

    # The first chunk is already visible in the original message.
    for i, part in enumerate(remaining):
        await update.message.reply_text(part, reply_markup=reply_markup if i == len(remaining) - 1 else None)


def draft_sender(bot, chat):
    if not chat or chat.type != "private":
        return None
    native = getattr(bot, "send_message_draft", None)
    if callable(native):
        return native
    request = getattr(bot, "do_api_request", None)
    if not callable(request):
        return None

    async def send_draft(**payload):
        # PTB 22.5 exposes the public API dispatcher but not this newer wrapper.
        return await request("sendMessageDraft", api_kwargs=payload)

    return send_draft


async def stream_response(update, response_stream, validator, citation_manager,
                          retrieved_docs, show_references, reply_markup=None, bot=None,
                          *, quote_reply=False):
    """Render the newest available preview at a fixed cadence."""
    chunks = []
    preview = ""
    preview_size = 0
    last_preview = ""
    message = None
    rate_limited_until = 0.0
    loop = asyncio.get_running_loop()
    changed = asyncio.Event()
    complete = asyncio.Event()
    chat = getattr(update, "effective_chat", None)
    draft = draft_sender(bot, chat)
    draft_id = (getattr(update, "update_id", 0) or 0) % (2**31 - 1) or 1
    quote = {"do_quote": True} if quote_reply else {}

    async def show(frame):
        nonlocal draft, message, last_preview, rate_limited_until
        try:
            if draft is not None:
                try:
                    if await draft(chat_id=chat.id, draft_id=draft_id, text=frame) is not False:
                        last_preview = frame
                        return
                except (BadRequest, InvalidToken):
                    # An unsupported method may return a 404, which PTB maps to InvalidToken.
                    pass
                draft = None
            if message is None:
                message = await update.message.reply_text(frame, **quote)
            else:
                await message.edit_text(frame)
            last_preview = frame
        except RetryAfter as exc:
            rate_limited_until = loop.time() + retry_seconds(exc)
        except TelegramError:
            # Failure of a preview must not interrupt generation.
            pass

    async def preview_loop():
        next_edit = 0.0
        while not complete.is_set():
            await changed.wait()
            changed.clear()
            if complete.is_set():
                break
            delay = max(next_edit, rate_limited_until) - loop.time()
            if delay > 0:
                try:
                    await asyncio.wait_for(complete.wait(), delay)
                    break
                except asyncio.TimeoutError:
                    pass
            frame = preview.rstrip()
            if len(frame) >= MIN_PREVIEW_CHARS and frame != last_preview:
                start = loop.time()
                await show(frame)
                next_edit = start + (DRAFT_INTERVAL if draft is not None else EDIT_INTERVAL)

    publisher = asyncio.create_task(preview_loop())
    try:
        async for chunk in response_stream:
            chunks.append(chunk)
            if preview_size >= PREVIEW_LIMIT:
                continue
            budget = PREVIEW_LIMIT - preview_size
            portion = next(split_message(chunk, budget), "") if budget > 1 else ""
            preview += portion
            preview_size += len(portion.encode("utf-16-le")) // 2
            if len(portion) < len(chunk) or budget == 1:
                preview_size = PREVIEW_LIMIT
            changed.set()
    finally:
        complete.set()
        changed.set()
        await publisher

    cleaned = validator.sanitize_output("".join(chunks))
    final_answer = citation_manager.format_answer_with_citations(
        retrieved_docs=retrieved_docs, llm_response=cleaned, show_references=show_references
    )
    final_answer = final_answer.strip() or UNAVAILABLE
    if rate_limited_until > loop.time():
        await asyncio.sleep(rate_limited_until - loop.time())
    await finish_response(update, message, final_answer, reply_markup, quote_reply)
    return final_answer
