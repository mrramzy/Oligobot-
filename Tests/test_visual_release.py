from types import SimpleNamespace
from unittest.mock import AsyncMock

from PIL import Image
import pytest

from benchmark.visual import evaluate
from visual_index import LABELS, build, retrieve, shadow
from release import VERSION
from telegram_check import version_command


def test_visual_gallery(tmp_path):
    root = tmp_path / "train"
    target = tmp_path / "gallery.npz"
    for i, label in enumerate(LABELS):
        (root / label).mkdir(parents=True)
        image = Image.new("RGB", (64, 64), (i * 32, 90, 100))
        image.save(root / label / "a.png")
        image.save(root / label / "b.png")
    with pytest.raises(ValueError):
        build(tmp_path / "val", target)
    assert build(root, target) == 5
    with pytest.raises(FileExistsError):
        build(root, target)
    assert len(retrieve(image, target)) == 4
    assert label not in shadow(image, target)["labels"]
    with pytest.raises(ValueError, match="Overlapping"):
        evaluate([(label, image)], target)
    image.save(root / LABELS[0] / "other.png")
    with pytest.raises(ValueError, match="conflicting"):
        build(root, tmp_path / "other.npz")
    target.write_bytes(b"bad")
    assert shadow(image, target)["unavailable"]


@pytest.mark.asyncio
async def test_private_admin_only(monkeypatch):
    import config
    monkeypatch.setattr(config, "ADMIN_USER_IDS", [123])
    msg = SimpleNamespace(chat=SimpleNamespace(type="group"), reply_text=AsyncMock())
    update = SimpleNamespace(effective_message=msg, effective_user=SimpleNamespace(id=123))
    await version_command(update)
    msg.chat.type = "private"
    update.effective_user.id = 456
    await version_command(update)
    msg.reply_text.assert_not_awaited()
    update.effective_user.id = 123
    await version_command(update)
    assert VERSION in msg.reply_text.await_args.args[0]


def test_incomplete_generation():
    from completion_guard import checked_completion, UNAVAILABLE
    choice = SimpleNamespace(message=SimpleNamespace(content=" "), finish_reason="stop")
    response = SimpleNamespace(choices=[choice])
    assert checked_completion(response, 0) is None
    assert checked_completion(response, 1) == UNAVAILABLE
    choice.message.content = "ok"
    assert checked_completion(response, 0) == "ok"
    choice.finish_reason = "length"
    assert checked_completion(response, 0) is None
    choice.finish_reason = "content_filter"
    assert checked_completion(response, 0) == UNAVAILABLE


def test_review_flag_is_a_queue_signal_only():
    from visual_index import review_flag
    result = {"labels": ["neutrophil"] * 4 + ["eosinophil"]}
    assert review_flag("ائوزینوفیل", result)
    assert review_flag("Eosinophil", result)
    assert not review_flag("نوتروفیل", result)
    assert not review_flag("ائوزینوفیل یا نوتروفیل", result)
    assert not review_flag("monocyte", {"unavailable": True})
    assert not review_flag("monocyte", {"labels": ["neutrophil"] * 3 + ["eosinophil"] * 2})
