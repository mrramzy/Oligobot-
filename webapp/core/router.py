"""
OLIGOBOT WebApp - LLM & Intent Router Adapter
Connects WebApp streaming/routing to OLIGOBOT's IntentManager and LLM generation backends.
"""

import asyncio
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Dict, List, Optional

from intent_rules import Intent, fast_intent
from routing import detect_clinical_domain


@dataclass
class IntentResult:
    intent: str = "EDUCATIONAL"
    domain: str = "OTHER"
    confidence: float = 0.85
    model_preference: str = "default"
    requires_expert_review: bool = False


class LLMRouter:
    """Adapter for intent classification and streaming LLM generation."""

    def __init__(self):
        self._intent_manager = None
        self._init_attempted = False

    def _get_intent_manager(self):
        if self._init_attempted:
            return self._intent_manager
        self._init_attempted = True
        try:
            from intent_manager import IntentManager
            self._intent_manager = IntentManager()
        except Exception:
            self._intent_manager = None
        return self._intent_manager

    @staticmethod
    def _detect_domain(query: str) -> str:
        return detect_clinical_domain(query) or "OTHER"

    async def analyze_intent(
        self,
        query: str,
        context: Optional[List[Dict[str, Any]]] = None,
        career_context: Optional[str] = None,
    ) -> IntentResult:
        """Analyze user query intent and clinical domain."""
        domain = self._detect_domain(query)
        manager = self._get_intent_manager()

        history = [
            {"role": m.get("role", "user"), "content": m.get("content", "")}
            for m in (context or [])[-4:]
        ]
        if manager is not None:
            try:
                result = await manager.detect_intent(query, history)
                intent_name = getattr(result, "name", "EDUCATIONAL")
            except Exception:
                intent_name = self._offline_intent(query, history)
        else:
            intent_name = self._offline_intent(query, history)

        if intent_name in {"CASUAL", "IRRELEVANT"}:
            domain = "OTHER"
        return IntentResult(
            intent=intent_name,
            domain=domain,
            confidence=0.72 if intent_name == "DIAGNOSTIC" else 0.90,
            requires_expert_review=(intent_name == "DIAGNOSTIC" and domain != "OTHER"),
        )

    @staticmethod
    def _offline_intent(query, history):
        return (fast_intent(query, history) or Intent.EDUCATIONAL).name

    async def stream_generate(
        self,
        prompt: str,
        model_preference: str = "default",
    ) -> AsyncGenerator[str, None]:
        """Stream response tokens from configured LLM backend with safe fallback."""
        try:
            from config import ROUTER
            from ai_models import generate_response_stream

            payload = [{"role": "user", "content": prompt}]
            model_name = ROUTER.get("text_gen", "gemini")
            stream = generate_response_stream(
                user_id=0,
                api_payload=payload,
                admin_id=0,
                model=model_name,
            )
            yielded = False
            async for chunk in stream:
                if chunk:
                    yielded = True
                    yield str(chunk)
            if yielded:
                return
        except Exception:
            pass

        # Fallback response when LLM credentials/SDK are unavailable
        fallback_msg = (
            "در حال حاضر اتصال به موتور مدل زبانی برقرار نیست یا کلید API در تنظیمات محیطی تعریف نشده است.\n\n"
            "لطفاً متغیرهای محیطی (`GOOGLE_API_KEY`، `DEEPSEEK_API_KEY` یا `ARVAN_API_KEY`) را بررسی کنید "
            "تا پاسخ هوشمند بر پایه پایگاه دانش الیگوبات تولید شود."
        )
        for word in fallback_msg.split(" "):
            yield word + " "
            await asyncio.sleep(0.015)
