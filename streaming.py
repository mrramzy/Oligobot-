"""Coalesce Telegram preview edits and finalize the existing message."""

import asyncio

from telegram import InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import BadRequest, RetryAfter, TelegramError

from completion_guard import UNAVAILABLE
from telegram_delivery import send_smart_message, split_message

EDIT_INTERVAL = 0.7
MIN_PREVIEW_CHARS = 24
PREVIEW_LIMIT = 3800


def retry_seconds(exc):
    delay = exc.retry_after
    return delay.total_seconds() if hasattr(delay, "total_seconds") else delay


async def finish_response(update, message, text, reply_markup):
    if message is None:
        await send_smart_message(update, text, reply_markup=reply_markup)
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
            await send_smart_message(update, text, reply_markup=reply_markup)
            return

    # The first chunk is already visible in the original message.
    for i, part in enumerate(remaining):
        await update.message.reply_text(part, reply_markup=reply_markup if i == len(remaining) - 1 else None)


async def stream_response(update, response_stream, validator, citation_manager,
                          retrieved_docs, show_references, reply_markup=None, bot=None):
    """Receive model chunks while Telegram edits are in flight."""
    chunks = []
    preview = ""
    preview_size = 0
    last_preview = ""
    message = None
    pending = None
    next_edit = 0.0
    loop = asyncio.get_running_loop()
    chat = getattr(update, "effective_chat", None)
    draft = getattr(bot, "send_message_draft", None) if chat and chat.type == "private" else None
    draft_id = (getattr(update, "update_id", 0) or 0) % (2**31 - 1) or 1

    async def show(frame):
        nonlocal draft, message, last_preview, next_edit
        try:
            if draft is not None:
                try:
                    await draft(chat_id=chat.id, draft_id=draft_id, text=frame)
                    last_preview = frame
                    return
                except BadRequest:
                    # Older API servers can reject drafts. Keep the fallback editable.
                    draft = None
            if message is None:
                message = await update.message.reply_text(frame)
            else:
                await message.edit_text(frame)
            last_preview = frame
        except RetryAfter as exc:
            next_edit = max(next_edit, loop.time() + retry_seconds(exc))
        except TelegramError:
            # A rejected preview must not interrupt completion of the model output.
            pass

    try:
        async for chunk in response_stream:
            chunks.append(chunk)
            if preview_size < PREVIEW_LIMIT:
                budget = PREVIEW_LIMIT - preview_size
                portion = next(split_message(chunk, budget), "") if budget > 1 else ""
                preview += portion
                preview_size += len(portion.encode("utf-16-le")) // 2
                if len(portion) < len(chunk) or budget == 1:
                    preview_size = PREVIEW_LIMIT
            frame = preview.rstrip()
            now = loop.time()
            if (len(frame) >= MIN_PREVIEW_CHARS and frame != last_preview and now >= next_edit
                    and (pending is None or pending.done())):
                next_edit = now + EDIT_INTERVAL
                pending = asyncio.create_task(show(frame))
    finally:
        if pending is not None:
            await pending

    cleaned = validator.sanitize_output("".join(chunks))
    final_answer = citation_manager.format_answer_with_citations(
        retrieved_docs=retrieved_docs, llm_response=cleaned, show_references=show_references
    )
    final_answer = final_answer.strip() or UNAVAILABLE
    # Observe a Telegram flood-control cooldown even if the model already finished.
    if next_edit > loop.time() + EDIT_INTERVAL:
        await asyncio.sleep(next_edit - loop.time())
    await finish_response(update, message, final_answer, reply_markup)
    return final_answer
