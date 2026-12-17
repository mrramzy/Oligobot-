"""Bound outgoing Telegram messages, including non-BMP characters."""
from telegram.constants import ParseMode
from telegram.error import BadRequest


def split_message(text, limit=4096):
    start = last_break = size = 0
    for i, char in enumerate(text):
        width = 2 if ord(char) > 0xffff else 1
        if size + width > limit:
            cut = last_break if last_break > start and text[start:last_break].strip() else i
            yield text[start:cut]
            start = cut
            size = len(text[start:i].encode("utf-16-le")) // 2
        size += width
        if char == "\n":
            last_break = i + 1
    if start < len(text):
        yield text[start:]


async def send_smart_message(update, text, reply_markup=None, case_id=None, user_id=None,
                             *, quote_reply=False):
    parts = [p for p in split_message(text) if p.strip()]
    for i, part in enumerate(parts):
        markup = reply_markup if i == len(parts) - 1 else None
        quote = {"do_quote": True} if quote_reply and i == 0 else {}
        if len(parts) == 1:
            try:
                await update.message.reply_text(part, parse_mode=ParseMode.MARKDOWN, reply_markup=markup, **quote)
                continue
            except BadRequest as exc:
                if "parse entities" not in str(exc).lower():
                    raise
        await update.message.reply_text(part, parse_mode=None, reply_markup=markup, **quote)
