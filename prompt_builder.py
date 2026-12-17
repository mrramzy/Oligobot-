# -*- coding: utf-8 -*-
"""
Prompt Builder Module
Extracted from rag_engine.py - handles prompt selection and system prompt assembly.
"""

import os
import json
import logging

from prompt_provenance import record_psl

# Short text-only defaults. A site-specific PSL file takes precedence.
TEXT_GUIDANCE = {
    "biochemistry": (
        "Check analyte, specimen, units, assay, local interval and trend. Separate diagnostic "
        "thresholds from reference intervals. Flag possible interference and urgent findings. "
        "Never assume a missing unit or prescribe a correction rate."
    ),
    "microbiology": (
        "State specimen site, collection quality and whether findings are preliminary or final. "
        "Distinguish contamination, colonization and infection. Do not infer organism identity "
        "or susceptibility from morphology alone. Flag urgent reports for local escalation."
    ),
    "preanalytical": (
        "Check patient preparation, tube/additive, fill, collection order, transport time, "
        "temperature and integrity as relevant. Explain possible bias. Base acceptance or "
        "recollection on the laboratory SOP and assay-specific criteria."
    ),
    "transfusion": (
        "Distinguish component selection, compatibility testing and reaction assessment. "
        "Identify missing patient identification checks, antibody history and clinical context. "
        "Never authorize release. Escalate suspected reactions immediately to the clinical "
        "team and blood bank under the local emergency protocol."
    ),
    "quality": (
        "Distinguish analytical QC from patient reference intervals and critical reporting. "
        "For QC, check control level, lot, trend and applicable rule before drawing conclusions. "
        "Use local validated policies for release, escalation and documentation."
    ),
}


logger = logging.getLogger(__name__)

# VIP SOURCES (Authority Boost List)
def _load_vip_config():
    try:
        from config import BOOK_ALIASES_PATH
        alias_path = BOOK_ALIASES_PATH
        with open(alias_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            aliases = data.get("aliases", {})
            
            vips = []
            guidelines = ["guideline", "clsi", "protocol", "standard", "treatment", "algorithm"]
            
            for key, val in aliases.items():
                if val.get("type") == "book":
                    vips.append(key)
                    en_name = val.get("display", {}).get("en", "").lower()
                    vips.append(en_name)
                    # Add parts for better matching (e.g. "bailey" from "Bailey & Scott")
                    vips.extend([p for p in en_name.replace("&", "").replace("'", "").split() if len(p) > 3])
                
                elif val.get("type") == "guideline":
                    guidelines.append(key)
                    guidelines.append(val.get("display", {}).get("en", "").lower())
            
            return list(set(vips)), list(set(guidelines))
            
    except Exception as e:
        logger.error(f"⚠️ Could not load book_aliases.json: {e}. Using fallback defaults.")
        return (
            ["henry", "rodak", "hoffbrand", "tietz", "bailey", "scott", "koneman", "harper", "abbas", "harrison", "murray"],
            ["who", "cdc", "moh", "ministry", "guideline", "clsi", "protocol", "standard"]
        )

VIP_SOURCES, GUIDELINE_SOURCES = _load_vip_config()


def build_system_prompt(intent: str, prompt_cache, career_context: str = "", mode: str = "text", domain: str = "", load_specialized_prompt=None, *, psl_sources=None, domain_conflict=False) -> list:
    """
    Build system prompt messages based on intent, mode, and domain.
    
    Args:
        intent: One of "DIAGNOSTIC", "EDUCATIONAL", "CASUAL"
        prompt_cache: PromptCache instance for retrieving cached prompts
        career_context: Optional career context string (reserved for future use)
        mode: Query mode - "text", "image", or "document"
        domain: Detected clinical domain (e.g., "hematology", "cytopathology")
        load_specialized_prompt: Callable that loads a specialized prompt for a domain
    
    Returns:
        List of system message dicts to append to llm_chat_history
    """
    messages = []
    
    active_prompts = []

    def core(key):
        text = prompt_cache.get(key) or ""
        if psl_sources is not None:
            record_psl(psl_sources, key, text)
        return text

    
    # 1. System Core & Identity (Always Required)
    active_prompts.append(core("system_core"))
    active_prompts.append(
        "Speak like a warm, attentive lab colleague. Match the user's language and level of formality. "
        "A brief, gentle joke is welcome when the user is playful. Use a calm, direct tone for distress, "
        "urgent situations, critical results and clinical uncertainty. Avoid canned invitations to ask again."
    )
    
    # 2. Security Shield (Always Required)
    active_prompts.append(core("prompt_injection_shield"))
    
    # 3. Intent-Specific Logic
    if intent in ["DIAGNOSTIC", "EDUCATIONAL"]:
        if intent == "DIAGNOSTIC":
            logger.info("🏥 Diagnostic Intent: Activating Diagnostic Protocol.")
            active_prompts.append(core("diagnostic_protocol"))
        
        # 4. Human Interaction & Formatting Rules
        active_prompts.append(core("human_interaction"))
        
        # 5. Career Context (if enabled)
        if career_context:
            active_prompts.append(career_context)
        # ---------------------------------------------
        
        combined_prompt = "\n\n---\n\n".join(filter(None, active_prompts))
        messages.append({"role": "system", "content": combined_prompt})
        
        text_guide = domain in TEXT_GUIDANCE
        eligible = mode != "image" if text_guide else mode == "image" or intent == "DIAGNOSTIC"
        if eligible and not domain_conflict and domain and domain != "diagnostic_protocol":
            specialized_prompt = load_specialized_prompt(domain) if load_specialized_prompt else None
            if text_guide and not (specialized_prompt or "").strip():
                specialized_prompt = TEXT_GUIDANCE[domain]
            if psl_sources is not None:
                record_psl(psl_sources, domain, specialized_prompt)
            if specialized_prompt:
                messages.append({"role": "system", "content": specialized_prompt})

        # 🧬 IMAGE FUSION PROTOCOL (لایه‌ی ۳: تقاطعِ مشاهده‌ی بصری با رفرنس‌های متنی)
        # فقط برای حالت تصویر: به مدل می‌گوییم تشخیص نهایی را از تقاطع «آنچه در عکس دید»
        # با «توصیفات/رفرنس‌های بازیابی‌شده» بسازد تا توهم به حداقل برسد.
        if mode == "image" and not domain_conflict:
            fusion_rule = (
                "**IMAGE FUSION PROTOCOL (ضدِ توهم):**\n"
                "1. ابتدا فقط آنچه را در تصویر می‌بینی توصیف کن (مورفولوژی، نه تشخیص).\n"
                "2. سپس آن را با 'VERIFIED REFERENCES' بالا تقاطع بده: کدام رفرنس با مشاهده‌ی تو هم‌خوان است؟\n"
                "3. تشخیص افتراقی را فقط بر پایه‌ی هم‌پوشانیِ مشاهده + رفرنس بساز. "
                "اگر مشاهده با هیچ رفرنسی هم‌خوان نبود، صراحتاً بگو «شواهد بصری با منابع موجود قطعی نیست» "
                "و تست‌های تکمیلی پیشنهاد بده — هرگز تشخیص قطعیِ بدون پشتوانه نده.\n"
                "4. در پایان درجه‌ی اطمینان (🟢/🟡/🔴) را طبق پروتکل بده."
            )
            messages.append({"role": "system", "content": fusion_rule})
    
    elif intent == "CASUAL":
        casual_rule = "Rule for Casual Talk: Directly answer the user's latest question. Do not refer to previous turns or thank them for past feedback unless they are giving feedback in the *current* message. When career mode is ON, adapt your tone and depth to the user's professional level — do NOT assume they are in a laboratory or mention lab-specific scenarios unless they bring it up first."
        
        active_prompts.append(core("human_interaction"))
        active_prompts.append(casual_rule)
        if career_context:
            active_prompts.append(career_context)
        combined_prompt = "\n\n---\n\n".join(filter(None, active_prompts))
        messages.append({"role": "system", "content": combined_prompt})
    
    else:
        # Defensive fallback only — intent is normalized above, so this is unreachable
        # in normal flow. Build a minimal valid prompt and fall through to the normal
        # 3-tuple return so we never emit a malformed payload.
        logger.error(f"RAG engine received an unhandled intent: {intent}")
        active_prompts.append(core("human_interaction"))
        combined_prompt = "\n\n---\n\n".join(filter(None, active_prompts))
        messages.append({"role": "system", "content": combined_prompt})
    
    if mode == "image" and domain_conflict:
        messages.append({
            "role": "system",
            "content": "The caption and image category disagree. Explain the uncertainty, ask the user "
                       "to confirm the specimen type, and defer diagnostic interpretation until then.",
        })
    return messages
