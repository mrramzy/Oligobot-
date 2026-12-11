"""
OLIGOBOT WebApp - LLM & Intent Router Adapter
Connects WebApp streaming/routing to OLIGOBOT's IntentManager and LLM generation backends.
"""

import asyncio
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Dict, List, Optional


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
        try:
            from utils import detect_clinical_domain
            return detect_clinical_domain(query) or "OTHER"
        except Exception:
            q = query.lower()
            if any(k in q for k in ("هموگلوبین", "cbc", "پلاکت", "آنمی", "گلبول", "hematology", "hemoglobin", "rbc", "wbc")):
                return "HEMATOLOGY"
            if any(k in q for k in ("ادرار", "کست", "urinalysis", "urine", "crystal")):
                return "URINALYSIS"
            if any(k in q for k in ("انگل", "ژیاردی", "آمیب", "گیمزا", "parasite", "malaria")):
                return "PARASITOLOGY"
            if any(k in q for k in ("پاتولوژی", "بیوپسی", "pathology", "histology")):
                return "PATHOLOGY"
            if any(k in q for k in ("قند", "کراتینین", "آنزیم", "بیوشیمی", "chemistry", "alt", "ast", "bun")):
                return "CLINICAL_CHEMISTRY"
            return "OTHER"

    async def analyze_intent(
        self,
        query: str,
        context: Optional[List[Dict[str, Any]]] = None,
        career_context: Optional[str] = None,
    ) -> IntentResult:
        """Analyze user query intent and clinical domain."""
        domain = self._detect_domain(query)
        manager = self._get_intent_manager()

        if manager is not None:
            try:
                history = [
                    {"role": m.get("role", "user"), "content": m.get("content", "")}
                    for m in (context or [])[-4:]
                ]
                intent_enum = await manager.detect_intent(query, history)
                intent_name = getattr(intent_enum, "name", "EDUCATIONAL")
                confidence = 0.72 if intent_name == "DIAGNOSTIC" else 0.90
                return IntentResult(
                    intent=intent_name,
                    domain=domain,
                    confidence=confidence,
                    requires_expert_review=(intent_name == "DIAGNOSTIC" and domain != "OTHER"),
                )
            except Exception:
                pass

        q_lower = query.lower()
        casual_markers = ("سلام", "درود", "خوبی", "مرسی", "ممنون", "hello", "hi", "thanks")
        if len(q_lower.split()) <= 5 and any(w in q_lower for w in casual_markers):
            return IntentResult(intent="CASUAL", domain="OTHER", confidence=0.95)

        is_diagnostic = any(c.isdigit() for c in query) or any(
            w in q_lower for w in ("بیمار", "نتیجه", "تفسیر", "آزمایش", "تشخیص", "cbc")
        )
        return IntentResult(
            intent="DIAGNOSTIC" if is_diagnostic else "EDUCATIONAL",
            domain=domain,
            confidence=0.78 if is_diagnostic else 0.88,
            requires_expert_review=is_diagnostic and domain != "OTHER",
        )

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
