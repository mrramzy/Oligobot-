"""Use quoted messages and answer feedback in private Telegram chats."""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def quoted_context(message, bot_id, user_id):
    """Accept only this user's or this bot's text in the current private chat."""
    quoted = message.reply_to_message
    if (message.chat.type != "private" or not quoted or quoted.chat_id != message.chat_id
            or not quoted.from_user or quoted.from_user.id not in {bot_id, user_id}):
        return ""
    return (quoted.text or quoted.caption or "").strip()[:900]


def answer_feedback(user_id):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("👍 مفید بود", callback_data=f"answer_vote:{user_id}:yes"),
        InlineKeyboardButton("👎 نیاز به اصلاح", callback_data=f"answer_vote:{user_id}:no"),
    ]])


async def handle_answer_vote(update, context):
    query = update.callback_query
    _, owner, vote = query.data.split(":")
    message = query.message
    if (not message or message.chat.type != "private" or not owner.isdecimal()
            or int(owner) != query.from_user.id or vote not in {"yes", "no"}):
        await query.answer()
        return
    votes = context.user_data.setdefault("answer_votes", {})
    votes[message.message_id] = vote
    if len(votes) > 50:
        del votes[next(iter(votes))]
    await query.answer("بازخوردت ثبت شد. ممنون.")
    await query.edit_message_reply_markup(reply_markup=None)
