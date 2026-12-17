from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telegram import BotCommandScopeChat, BotCommandScopeDefault

from telegram_menu import install_command_menu


@pytest.mark.asyncio
async def test_shutdown_command_only_in_private_admin_menu(monkeypatch):
    import config

    monkeypatch.setattr(config, "ADMIN_USER_IDS", [22])
    bot = SimpleNamespace(set_my_commands=AsyncMock())
    await install_command_menu(SimpleNamespace(bot=bot))
    default, private, admin = bot.set_my_commands.await_args_list
    assert "stopbot" not in {item.command for item in private.args[0]}
    assert isinstance(default.kwargs["scope"], BotCommandScopeDefault)
    commands = {item.command for item in default.args[0]}
    assert {"quota", "subscription", "profile", "settings", "webapp", "support"} <= commands
    assert "stopbot" not in commands
    assert not any("eadl" in command for command in commands)
    assert isinstance(admin.kwargs["scope"], BotCommandScopeChat)
    assert admin.kwargs["scope"].chat_id == 22
    assert "stopbot" in {item.command for item in admin.args[0]}
