from unittest.mock import AsyncMock

import pytest

from benchmark.intent import cases
from intent_manager import Intent, IntentManager
from utils import detect_clinical_domain
from webapp.core.router import LLMRouter


@pytest.mark.asyncio
async def test_telegram_and_web_offline_intent_use_same_rules(monkeypatch):
    manager = IntentManager()
    manager.client = None
    web = LLMRouter()
    monkeypatch.setattr(web, "_get_intent_manager", lambda: None)
    for case in cases():
        history = [{"role": "user", "content": case["history"]}] if "history" in case else []
        result = await manager.detect_intent(case["text"], history)
        web_result = await web.analyze_intent(case["text"], history)
        assert result.name == web_result.intent == case["intent"], case["id"]


@pytest.mark.asyncio
async def test_web_fallback_on_manager_failure(monkeypatch):
    class Unavailable:
        detect_intent = AsyncMock(side_effect=RuntimeError("provider disconnected"))

    router = LLMRouter()
    monkeypatch.setattr(router, "_get_intent_manager", lambda: Unavailable())
    result = await router.analyze_intent("سلام Hb=۹")
    assert result.intent == Intent.DIAGNOSTIC.name
    assert result.domain == "hematology"


def test_generic_morphology_and_blood_do_not_force_the_wrong_psl():
    assert detect_clinical_domain("سیتوپلاسم و شکل هسته") == "diagnostic_protocol"
    assert detect_clinical_domain("آزمایش قند خون") == "diagnostic_protocol"
    assert detect_clinical_domain("شکل هسته و سیتوپلاسم مونوسیت") == "hematology"
    assert detect_clinical_domain("لام خون و مالاریا") == "parasitology"
    assert detect_clinical_domain("پاپ‌اسمير و سیتوپلاسم") == "cytopathology"
