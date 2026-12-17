"""Context from same-chat Telegram replies."""


def quoted_context(message, bot_id, user_id):
    """Accept this user's or this bot's text in the current private chat."""
    quoted = message.reply_to_message
    if (message.chat.type != "private" or not quoted or quoted.chat_id != message.chat_id
            or not quoted.from_user or quoted.from_user.id not in {bot_id, user_id}):
        return ""
    selected = getattr(getattr(message, "quote", None), "text", None)
    return (selected or quoted.text or quoted.caption or "").strip()[:900]


async def retired_chat_controls(update, context):
    """Handle old inline keyboards without creating new ones."""
    query = update.callback_query
    if query.data.startswith("eadl:"):
        await query.answer("پنل EADL در داشبورد ادمین قرار دارد.", show_alert=True)
    else:
        await query.answer()
        await query.edit_message_reply_markup(reply_markup=None)
