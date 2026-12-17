"""Publish Telegram's command menu at bot startup."""
import logging

from telegram import BotCommand, BotCommandScopeChat, BotCommandScopeDefault
from telegram.error import TelegramError

logger = logging.getLogger(__name__)

PUBLIC_COMMANDS = (
    ("new", "گفت‌وگوی تازه"),
    ("guide", "راهنمای ارسال سؤال، تصویر و فایل"),
    ("settings", "تنظیمات پاسخ و حساب"),
    ("profile", "پروفایل من"),
    ("quota", "اعتبار باقی‌مانده"),
    ("subscription", "اشتراک من"),
    ("timezone", "ساعت و منطقهٔ زمانی"),
    ("webapp", "باز کردن وب‌اپ"),
    ("memory", "نمایش حافظه"),
    ("feedback", "ارسال بازخورد"),
    ("support", "راه‌های پشتیبانی"),
)
ADMIN_COMMANDS = (
    ("stopbot", "خاموش کردن ربات با تأیید"),
    ("test105", "آزمون اتصال و نسخه"),
)


async def set_admin_menu(bot, admin_id, public_commands):
    commands = [BotCommand(*item) for item in (*ADMIN_COMMANDS, *public_commands)]
    await bot.set_my_commands(commands, scope=BotCommandScopeChat(chat_id=admin_id))


async def install_command_menu(application):
    from config import ADMIN_USER_IDS

    bot = application.bot
    try:
        await bot.set_my_commands([BotCommand(*item) for item in PUBLIC_COMMANDS],
                                  scope=BotCommandScopeDefault())
    except TelegramError as exc:
        logger.warning("Could not publish the public Telegram menu (%s)", type(exc).__name__)
    for admin_id in ADMIN_USER_IDS:
        try:
            await set_admin_menu(bot, admin_id, PUBLIC_COMMANDS)
        except TelegramError as exc:
            # A new administrator may not have started their private chat yet.
            logger.warning("Could not publish an admin Telegram menu (%s)", type(exc).__name__)
