"""Conservative local intent rules for Persian and English queries."""
import re
from enum import Enum, auto

from routing import detect_clinical_domain, normalize_query


class Intent(Enum):
    DIAGNOSTIC = auto()
    EDUCATIONAL = auto()
    CASUAL = auto()
    IRRELEVANT = auto()


_SMALL_TALK = (
    "سلام", "درود", "وقت بخیر", "خوبی", "چطوری", "مرسی", "ممنون", "تشکر", "متشکرم",
    "سلام علیکم", "خیلی ممنون", "حالت چطوره", "hi", "hello", "thanks",
    "thank you", "tnx", "ok", "okay", "how are you",
)
_TALK_ONLY = re.compile(r"(?:" + "|".join(re.escape(w) for w in _SMALL_TALK) + r")(?:\s+|$)")
_GREETING_PREFIX = re.compile(r"^(?:سلام|درود|وقت بخیر|ممنون|مرسی|hi|hello|thanks)(?:[,،!\s]+)")
_NON_CLINICAL = re.compile(
    r"(?<!\w)(?:قیمت|دلار|یورو|ارز|سکه|طلا|بورس|سهام|فوتبال|پرسپولیس|"
    r"آهنگ|فیلم|سریال|آشپزی|recipe|stock|crypto|bitcoin|weather)(?!\w)"
)
_CLINICAL = re.compile(
    r"(?<!\w)(?:بیمار\w*|آزمایش\w*|تشخیص|تفسیر|علائم|درمان|تجویز|نمونه|نتیجه|"
    r"کراتینین|فولات|ویتامین|عفونت|ترومبوز|بیماری|patient|diagnosis|lab|medical|test)(?!\w)"
)
_CASE_OWNER = re.compile(
    r"(?<!\w)(?:بیمارم|آزمایشم|بیمار من|آزمایش من|نتیجه من|نتیجه ام|my lab|my patient)(?!\w)"
)
_CASE_PATIENT = re.compile(r"(?<!\w)(?:بیمار|مرد|زن|کودک|نوزاد|patient)(?!\w)")
_CASE_PRESENTATION = re.compile(r"(?<!\w)(?:مراجعه|شکایت|دارد|داشت|داره|presented|reports)(?!\w)|\d+\s*ساله")
_LEARNING = re.compile(
    r"(?<!\w)(?:چیست|توضیح بده|برای یادگیری|نام ببر|علل عمومی|محدوده طبیعی|حد طبیعی|"
    r"چه تفاوتی|explain|what is|normal range|what causes)(?!\w)"
)
_LAB_READING = re.compile(
    r"(?<!\w)(?:hb|hgb|hba1c|hct|wbc|plt|platelets?|mcv|rdw|inr|aptt|pt|cr|esr|crp|"
    r"هموگلوبین|پلاکت|کراتینین|فریتین|قند خون)\s*(?:[=:]\s*|\s+)\d"
)
_MEASURED = re.compile(r"\d+(?:\.\d+)?\s*(?:mg/dl|g/dl|mmol/l|mmol|%)(?!\w)")
_FOLLOW_UP = re.compile(
    r"^(?:خب\s+)?(?:با (?:این|اون) نتیجه|این نتیجه|این عدد|پس نتیجه|یعنی نرماله|"
    r"what about this result|is it normal)(?:\W|$)"
)


def _casual(text):
    words = " ".join(re.sub(r"[^\w\s]", " ", text).split())
    return bool(words) and not _TALK_ONLY.sub("", words).strip()


def _specific_case(text):
    return bool(_CASE_OWNER.search(text) or _LAB_READING.search(text)
                or (_CASE_PATIENT.search(text) and _CASE_PRESENTATION.search(text)))


def fast_intent(text, history=()):
    text = normalize_query(text)
    if _casual(text):
        return Intent.CASUAL

    # Ignore a social opening when a question follows it.
    text = _GREETING_PREFIX.sub("", text).strip()
    if _CASE_OWNER.search(text):
        return Intent.DIAGNOSTIC
    clinical = bool(_CLINICAL.search(text) or detect_clinical_domain(text) != "diagnostic_protocol")
    if _LEARNING.search(text) and clinical:
        return Intent.EDUCATIONAL
    if _specific_case(text) or (clinical and _MEASURED.search(text)):
        return Intent.DIAGNOSTIC
    if _FOLLOW_UP.match(text):
        previous = next((item.get("content", "") for item in reversed(history[-4:])
                         if item.get("role") == "user"), "")
        if _specific_case(normalize_query(previous)):
            return Intent.DIAGNOSTIC
    if not clinical and _NON_CLINICAL.search(text):
        return Intent.IRRELEVANT
    return None
