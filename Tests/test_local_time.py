from datetime import datetime, timezone

from user_manager import UserManager
from utils import get_time_metadata, get_time_prompt_hint


def test_timezone_updates_date_and_keeps_triage_based_on_findings():
    instant = datetime(2026, 1, 2, 22, 30, tzinfo=timezone.utc)
    tabriz = get_time_metadata(instant, "Asia/Tehran")
    london = get_time_metadata(instant, "Europe/London")
    assert (tabriz["date"], tabriz["time_24"]) == ("2026-01-03", "02:00")
    assert (london["date"], london["time_24"]) == ("2026-01-02", "22:30")
    hint = get_time_prompt_hint(tabriz)
    assert "2026-01-03" in hint and "hour of day alone" in hint


def test_user_timezone_persists(tmp_path):
    profile = str(tmp_path / "users.json")
    manager = UserManager(profile)
    assert manager.get_timezone(5) == "Asia/Tehran"
    assert not manager.set_timezone(5, "somewhere")
    assert manager.set_timezone(5, "Europe/London")
    assert UserManager(profile).get_timezone(5) == "Europe/London"
