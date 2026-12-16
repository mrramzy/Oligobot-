# -*- coding: utf-8 -*-
import asyncio
import warnings
from typing import List, Dict

import structlog

warnings.filterwarnings("ignore", category=FutureWarning)
from google import genai as google_genai

from config import GOOGLE_API_KEY, AVAILABLE_MODELS
from key_manager import KeyManager
from intent_rules import Intent, fast_intent

logger = structlog.get_logger(__name__)

class IntentManager:
    """
    The 'Smart Traffic Cop' for OLIGOBOT.
    Classifies user input into one of four strategic buckets.
    """
    def __init__(self):
        self.lite_model_name = AVAILABLE_MODELS["gemini"]["light_model"]
        if GOOGLE_API_KEY:
            try:
                first_key = GOOGLE_API_KEY.split(',')[0].strip()
                self.client = google_genai.Client(api_key=first_key)
                logger.info("intent_manager.initialized", model=self.lite_model_name)
            except Exception as e:
                logger.error("intent_manager.init_failed", error=str(e))
                self.client = None
        else:
            self.client = None
            logger.warning("intent_manager.no_api_key", message="Google API Key not found. LLM-based intent detection disabled.")

    async def detect_intent(self, text: str, history: List[Dict[str, str]]) -> Intent:
        local = fast_intent(text, history)
        if local is not None:
            logger.info("intent_manager.fast_check_hit", intent=local.name)
            return local
        if not self.client:
            return Intent.EDUCATIONAL

        history_str = "\n".join(f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in history[-2:])
        
        prompt = f"""
        Your task is to classify the user's **most recent query**. Use the chat history for context, but the classification MUST be based on the LATEST QUERY.
        Classify into ONE of these categories: DIAGNOSTIC, EDUCATIONAL, CASUAL, IRRELEVANT.

        - **DIAGNOSTIC**: Specific patient case, lab results (e.g., "Hb=9"), patient descriptions.
        - **EDUCATIONAL**: General medical/lab knowledge question (e.g., "What causes anemia?").
        - **CASUAL**: Greetings, thanks, small talk, questions about the bot itself (e.g., "Hello", "How are you?").
        - **IRRELEVANT**: Non-medical topics (e.g., sports, politics).

        **CRITICAL RULE:** Even if the history is medical, if the LATEST QUERY is simple small talk like "How are you?" or "Thanks", the intent is **CASUAL**.

        ---
        CHAT HISTORY:
        {history_str}
        ---
        LATEST USER QUERY:
        "{text}"
        ---

        CATEGORY (ONLY ONE WORD):
        """

        try:
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.lite_model_name, contents=prompt
            )
            result_text = response.text.strip().upper()
            logger.info("intent_manager.llm_result", valid=result_text in Intent.__members__)
            return Intent[result_text]
        except Exception as e:
            # 🔄 Auto-Rotate Key on Quota Error
            if "429" in str(e) or "quota" in str(e).lower() or "resource" in str(e).lower():
                logger.warning("intent_manager.quota_exceeded", message="Rotating key and retrying...")
                try:
                    new_key = KeyManager.get_instance().rotate()
                    if not new_key:
                        return Intent.EDUCATIONAL
                    self.client = google_genai.Client(api_key=new_key)
                    response = await asyncio.to_thread(
                        self.client.models.generate_content,
                        model=self.lite_model_name, contents=prompt
                    )
                    result_text = response.text.strip().upper()
                    return Intent[result_text]
                except Exception as e2:
                    logger.error("intent_manager.retry_failed", error_type=type(e2).__name__)
            
            logger.error("intent_manager.detection_error", error_type=type(e).__name__)
            return Intent.EDUCATIONAL


# Singleton instance
intent_manager = IntentManager()