import io
from types import SimpleNamespace
from unittest.mock import AsyncMock

from PIL import Image
import pytest
from telegram.error import BadRequest

import handlers
from completion_guard import UNAVAILABLE


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answer,cleanup_fails,queue_fails,expect_case",
    [
        ("Cell description", True, False, True),
        ("Cell description", False, True, True),
        (UNAVAILABLE, False, False, False),
        ("", False, False, False),
    ],
)
async def test_photo_delivery_and_review(
    monkeypatch, answer, cleanup_fails, queue_fails, expect_case
):
    encoded = io.BytesIO()
    Image.new("RGB", (16, 16)).save(encoded, format="PNG")

    async def download(out):
        out.write(encoded.getvalue())

    delete = AsyncMock(side_effect=BadRequest("message already gone") if cleanup_fails else None)
    progress = SimpleNamespace(delete=delete)
    photo = SimpleNamespace(get_file=AsyncMock(return_value=SimpleNamespace(download_to_memory=download)))
    message = SimpleNamespace(caption="تست لام خون 105", photo=[photo], reply_text=AsyncMock(return_value=progress))
    update = SimpleNamespace(message=message, effective_user=SimpleNamespace(id=41), update_id=1)
    meta = {"domain": "hematology", "visual_review": True}
    submit = AsyncMock(side_effect=OSError("store unavailable") if queue_fails else None)
    context = SimpleNamespace(bot_data={
        "user_manager": SimpleNamespace(get_show_references=lambda uid: True),
        "state_manager": SimpleNamespace(async_is_verified=AsyncMock(return_value=True),
                                         async_add_verified_user=AsyncMock()),
        "eadl_manager": SimpleNamespace(submit_case=submit),
        "handle_user_message": AsyncMock(return_value=(answer, "", meta)),
    })
    monkeypatch.setattr(handlers, "can_user_use", AsyncMock(return_value=True))

    await handlers.handle_photo(update, context)

    delete.assert_awaited_once()
    assert message.reply_text.await_count == 2
    assert message.reply_text.await_args.args[0] == (answer or UNAVAILABLE)
    if expect_case:
        submit.assert_awaited_once()
        assert submit.await_args.args[-1] == {**meta, "case_type": "IMAGE"}
    else:
        submit.assert_not_awaited()
