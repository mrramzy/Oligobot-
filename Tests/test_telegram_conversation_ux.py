from types import SimpleNamespace

import pytest

from chat_smalltalk import clock_question, social_answer
from telegram_interaction import quoted_context
from user_manager import UserManager


@pytest.mark.parametrize("text", ["ساعت چنده الان", "الان ساعت چنده؟", "امروز چندمه؟"])
def test_direct_clock_question(text):
    assert clock_question(text)


def test_local_greetings_do_not_intercept_lab_questions():
    assert social_answer("سلام خوبی؟")
    assert social_answer("چه خبر")
    assert not social_answer("سلام خوبی؟ فریتین آزمایشم ۸ است")
    assert not clock_question("برای آزمایش چند ساعت ناشتا باشم؟")


def test_custom_nonmedical_career_persists_without_injecting_job_title(tmp_path):
    path = str(tmp_path / "users.json")
    manager = UserManager(path)
    assert not manager.set_custom_career(1, "<script>")
    assert manager.set_custom_career(1, "برنامه‌نویس")
    reloaded = UserManager(path)
    assert reloaded.get_custom_career(1) == "برنامه‌نویس"
    assert "Do not assume medical training" in reloaded.get_career_context(1)
    assert "برنامه‌نویس" not in reloaded.get_career_context(1)
    assert reloaded.set_career(1, "student")
    assert not reloaded.get_custom_career(1)


def test_telegram_selected_quote_takes_precedence():
    prior = SimpleNamespace(chat_id=4, from_user=SimpleNamespace(id=8), text="full", caption=None)
    incoming = SimpleNamespace(reply_to_message=prior, quote=SimpleNamespace(text="excerpt"),
                               chat_id=4, chat=SimpleNamespace(type="private"))
    assert quoted_context(incoming, bot_id=8, user_id=4) == "excerpt"
