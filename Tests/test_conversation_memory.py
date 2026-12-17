from types import SimpleNamespace

from conversation_manager import ConversationManager
from telegram_interaction import quoted_context


def test_chat_budget_retains_latest_messages_and_ignores_legacy_system_summary():
    history = [{"role": "system", "content": "old summary"}] + [
        {"role": ("user", "assistant")[i % 2], "content": f"پیام {i}"}
        for i in range(20)
    ]
    manager = ConversationManager()
    assert manager.manage(history) == history[-6:]
    assert manager.manage(history, expanded=True) == history[-14:]


def test_character_limits_are_enforced_even_for_long_messages():
    history = [{"role": "assistant", "content": "ا" * 9000}] * 20
    manager = ConversationManager()
    assert sum(len(x["content"]) for x in manager.manage(history)) == 2400
    assert sum(len(x["content"]) for x in manager.manage(history, expanded=True)) == 7000


def test_reply_is_limited_to_owned_text_in_private_chat():
    prior = SimpleNamespace(chat_id=4, from_user=SimpleNamespace(id=8), text="فریتین", caption=None)
    incoming = SimpleNamespace(reply_to_message=prior, chat_id=4, chat=SimpleNamespace(type="private"))
    assert quoted_context(incoming, bot_id=8, user_id=4) == "فریتین"
    assert quoted_context(incoming, bot_id=9, user_id=4) == ""
    prior.chat_id = 5
    assert quoted_context(incoming, bot_id=8, user_id=4) == ""
    prior.chat_id = 4
    incoming.chat.type = "group"
    assert quoted_context(incoming, bot_id=8, user_id=4) == ""
