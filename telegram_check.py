"""Temporary, admin-only Telegram round trip without confirming pending updates."""
import asyncio
import logging
import time

from telegram import Bot
from telegram.error import Conflict, NetworkError
from release import VERSION


async def version_command(update, context=None):
    from config import ADMIN_USER_IDS
    msg = update.effective_message
    if (msg and update.effective_user and update.effective_user.id in ADMIN_USER_IDS
            and msg.chat.type == "private"):
        await msg.reply_text(f"✅ OLIGOBOT {VERSION}\nارتباط آزمایشی تلگرام برقرار است.")


async def stop_bot_command(update, context):
    """Request graceful shutdown from a private chat with a configured admin."""
    from config import ADMIN_USER_IDS

    message = update.effective_message
    user = update.effective_user
    if not message or message.chat.type != "private" or not user or user.id not in ADMIN_USER_IDS:
        return

    key = "stop_bot_confirmation_expires"
    if context.args != ["confirm"]:
        await message.reply_text("برای خاموش کردن الیگوبات تا یک دقیقه /stopbot confirm را بفرست.")
        context.user_data[key] = time.monotonic() + 60
        return

    deadline = context.user_data.pop(key, 0)
    if time.monotonic() >= deadline:
        await message.reply_text("ابتدا /stopbot را دوباره بفرست.")
        return

    await message.reply_text("الیگوبات در حال خاموش شدن است.")
    context.application.stop_running()


async def check(seconds=900):
    from config import ADMIN_USER_IDS, TELEGRAM_TOKEN
    if not ADMIN_USER_IDS or not TELEGRAM_TOKEN:
        raise RuntimeError("Missing admin or token")
    async with Bot(TELEGRAM_TOKEN) as bot:
        info = await bot.get_webhook_info()
        if info.url or info.pending_update_count >= 100:
            raise RuntimeError("Webhook active or first update page full")
        initial = {u.update_id for u in await bot.get_updates(timeout=0)}
        print("READY", VERSION, "preserved", len(initial), flush=True)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                # Deliberately omit offset. No queued message is acknowledged here.
                for update in await bot.get_updates(timeout=0):
                    if update.update_id in initial:
                        continue
                    msg = update.message
                    if (msg and msg.chat.type == "private" and msg.from_user
                            and msg.from_user.id in ADMIN_USER_IDS and msg.text == "/test105"):
                        initial.add(update.update_id)
                        await version_command(update)
                        print("REPLIED", flush=True)
                        return
            except Conflict:
                raise
            except NetworkError:
                print("Transient Telegram error", flush=True)
            await asyncio.sleep(4)
        print("No new admin test received", flush=True)


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(check())
    except Exception as exc:
        print("Stopped:", type(exc).__name__)
        raise SystemExit(1)
