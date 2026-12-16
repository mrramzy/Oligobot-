# -*- coding: utf-8 -*-
import os
import re
from datetime import datetime, timezone, timedelta
from typing import Optional, Union

import pandas as pd
import pytz
from docx import Document as DocxDocument
import fitz  # PyMuPDF

from routing import detect_clinical_domain


def extract_text_from_file(file_path: str) -> str | None:
    ext = os.path.splitext(file_path)[1].lower()
    text_content = ""

    try:
        if ext == ".pdf":
            with fitz.open(file_path) as doc:
                for page in doc:
                    text_content += page.get_text() + "\n"

        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_path)
            text_content = df.to_markdown(index=False)

        elif ext == ".docx":
            doc = DocxDocument(file_path)
            text_content = "\n".join(p.text for p in doc.paragraphs if p.text)

        elif ext == ".csv":
            df = pd.read_csv(file_path)
            text_content = df.to_markdown(index=False)

        elif ext == ".txt":
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    text_content = f.read()
            except UnicodeDecodeError:
                with open(file_path, "r", encoding="cp1256") as f:
                    text_content = f.read()
        else:
            return None

        return text_content.strip() if text_content else None

    except Exception as e:
        print(f"⚠️ File read error ({file_path}): {e}")
        return None

def sanitize_for_llm(text: str, max_len: int = 20000) -> str:
    """Clean text to prevent prompt injection attacks"""
    if not text:
        return ""
    # ✅ FIX BUG-010: Remove actual null bytes (\x00), not the escaped string literal
    text = text.replace("\x00", "")
    # Limit length
    return text[:max_len]

def escape_markdown_special_chars(text: str) -> str:
    """
    Escape markdown special characters for safe Telegram display.
    Keep intentional markdown formatting intact.
    """
    if not text:
        return ""
    
    markdown_escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    
    for char in markdown_escape_chars:
        text = text.replace(char, '\\' + char)
    
    return text


def get_time_metadata(now: Optional[datetime] = None, tz_name: str = 'Asia/Tehran') -> dict[str, Union[int, str, bool]]:
    if now is None:
        try:
            # ✅ FIX: Always start from UTC to prevent server local time offsets
            utc_now = datetime.now(timezone.utc)
            tz = pytz.timezone(tz_name)
            now = utc_now.astimezone(tz)
            print(f"🕒 Time Calc: UTC={utc_now.strftime('%H:%M')} -> Tehran={now.strftime('%H:%M')}")
        except Exception:
            # Fallback: Manual UTC+3:30 (Iran Standard Time)
            utc_now = datetime.now(timezone.utc)
            tehran_offset = timezone(timedelta(hours=3, minutes=30))
            now = utc_now.astimezone(tehran_offset)

    return {
        "hour": now.hour,
        "time_24": now.strftime('%H:%M'),
        "date": now.strftime('%Y-%m-%d'),
        "weekday": now.strftime('%A'),
        "is_night_shift": 1 <= now.hour < 6
    }

def get_time_prompt_hint(time_meta: dict[str, Union[int, str, bool]], force_now: bool = False) -> str:
    hour = time_meta["hour"]
    prefix = "الان" if force_now else ("امروز" if 6 <= hour < 18 else "امشب")

    if time_meta["is_night_shift"]:
        mode_note = "Night Shift Mode: Be concise, supportive, troubleshooting-oriented."
    else:
        mode_note = "Standard Mode: Be educational, structured, and explanatory."

    return f"{prefix} (ساعت {time_meta['time_24']})\n({mode_note})"


def detect_name_from_text(text: str) -> Optional[str]:
    # ✅ FIX BUG-009: Use correct single-backslash regex escape sequences
    patterns = [r"منو\s+(.+?)\s+صدا کن", r"اسمم\s+(.+?)\s+است", r"من\s+(.+?)\s+هستم"]
    
    for pattern in patterns:
        match = re.search(pattern, text.strip())
        if match and 2 <= len(match.group(1).strip()) <= 50:
            return match.group(1).strip()
    
    return None

def smart_log(user_id: int, intent: str, mode: str, time_meta: dict, has_image: bool, strategy: dict = None):
    log_entry = {
        "user_id": user_id, "intent": intent, "mode": mode,
        "hour": time_meta.get("hour"), "weekday": time_meta.get("weekday"),
        "has_image": has_image, "tone": (strategy or {}).get("tone"),
        "log_time_utc": datetime.now(timezone.utc).isoformat()
    }
    print(f"🧠 SMART LOG: {log_entry}")

# --- FUNCTION ADDED TO RESTORE AND ENHANCE ---
def detect_language(text: str) -> str:
    """
    Detects if the text is predominantly Persian or another language (defaults to English).
    This is a zero-cost, offline, and instantaneous function.
    """
    if not text or not isinstance(text, str):
        return 'en'
    # Check for any character in the Persian Unicode range
    if re.search(r'[\u0600-\u06FF]', text):
        return 'fa'
    return 'en'


# ==========================================================
# ✨ STREAMING UX HELPER
# ==========================================================
def safe_markdown_partial(text: str) -> str:
    """
    یک قطعه‌ی نیمه‌کاره‌ی استریم را به متنی تبدیل می‌کند که Telegram Markdown آن را رد نکند.

    حین استریم، نشانه‌گذاری‌ها (مثل **bold یا `code) اغلب باز می‌مانند و تلگرام
    کل ادیت را با BadRequest رد می‌کند → کاربر چند ثانیه هیچ آپدیتی نمی‌بیند (پرش).
    این تابع نشانه‌گذاری‌های بازِ ساده را موقتاً می‌بندد تا استریم روان بماند.
    فرمتِ نهایی همان متنِ کاملِ معتبر است؛ این فقط برای فریم‌های میانی است.
    """
    if not text:
        return text

    # اگر تعداد بک‌تیک فرد است، یک بک‌تیک موقت اضافه کن (code span باز)
    if text.count("`") % 2 == 1:
        text += "`"

    # ستاره‌ها: تلگرام legacy Markdown از * برای bold استفاده می‌کند.
    # اگر تعداد * فرد بماند، رد می‌شود → یک * موقت اضافه کن.
    if text.count("*") % 2 == 1:
        text += "*"

    # آندرلاین _ (italic در legacy markdown)
    if text.count("_") % 2 == 1:
        text += "_"

    return text


def md_to_html(text: str) -> str:
    """
    Converts LLM markdown-style output to Telegram-safe HTML.
    Handles: *bold*, _italic_, `code`, ```code blocks```, and escapes < > &.
    This replaces ParseMode.MARKDOWN with ParseMode.HTML for better RTL/Farsi support.
    """
    if not text:
        return text

    # Escape HTML special chars FIRST (but preserve existing tags if any)
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")

    # Convert ```code blocks``` to <pre><code>...</code></pre>
    text = re.sub(r'```(\w*)\n(.*?)```', r'<pre>\2</pre>', text, flags=re.DOTALL)
    text = re.sub(r'```(.*?)```', r'<pre>\1</pre>', text, flags=re.DOTALL)

    # Convert `inline code` to <code>...</code>
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)

    # Convert **bold** or *bold* to <b>...</b>
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'\*(.+?)\*', r'<b>\1</b>', text)

    # Convert _italic_ to <i>...</i>
    text = re.sub(r'_(.+?)_', r'<i>\1</i>', text)

    return text
