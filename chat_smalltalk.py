"""Recognize narrow, zero-cost social and clock requests in Telegram."""
import re

from routing import normalize_query


def _words(text):
    return " ".join(re.sub(r"[^\w\s]", " ", normalize_query(text)).split())


def clock_question(text):
    return bool(re.fullmatch(
        r"(?:(?:الان|حالا) )?(?:ساعت چنده(?: الان)?|ساعت چند است|"
        r"تاریخ امروز چنده|امروز چندمه|امروز چه روزی(?:ه| است)?|what time is it|what day is it)",
        _words(text),
    ))


def social_answer(text):
    words = _words(text)
    if re.fullmatch(r"(?:سلام |درود )?(?:خوبی|چطوری|حالت چطوره|چه خبر|how are you)", words):
        return "خوبم، مرسی که پرسیدی 🙂 تو چطوری؟ امروزت چطور می‌گذره؟"
    if words in {"سلام", "درود", "سلام علیکم", "hi", "hello"}:
        return "سلام 🙂 خوش اومدی. روزت چطور می‌گذره؟"
    if words in {"شب بخیر", "عصر بخیر", "صبح بخیر", "وقت بخیر"}:
        return f"{words} 🙂 خوشحالم سر زدی."
    if words in {"هستی", "هنوز هستی", "are you there"}:
        return "آره، اینجام 🙂 داشتی چی می‌گفتی؟"
    if words in {"مرسی", "ممنون", "دمت گرم", "خیلی ممنون", "thanks", "thank you"}:
        return "خواهش می‌کنم 🙂 خوشحالم که به کارت اومد."
    return None
