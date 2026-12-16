import pytest

from benchmark.eadl import GUIDE_DELIMITER, compare


@pytest.mark.asyncio
async def test_paired_score_tracks_corrections_regressions_and_skips():
    calls = []

    async def prepare(image):
        return None if image == 3 else "frozen image observations"

    async def answer(prompt, image):
        guided = GUIDE_DELIMITER in prompt
        calls.append((image, guided))
        if image == 1:
            return "neutrophil" if guided else "eosinophil"
        return "" if guided else "monocyte"

    result = await compare(
        [("neutrophil", 1), ("monocyte", 2), ("basophil", 3)],
        prepare, answer, "Check the granules."
    )
    assert calls == [(1, False), (1, True), (2, True), (2, False)]
    assert result["requested"] == 3
    assert result["skipped_prep"] == 1
    assert result["wrong_to_right"] == result["right_to_wrong"] == 1
    assert result["current"]["correct"] == result["with_guide"]["correct"] == 1
    assert result["with_guide"]["confusion_true_by_prediction"]["monocyte"]["unparsed"] == 1
