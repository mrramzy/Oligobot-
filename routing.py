"""Small routing and candidate selection helpers without embedding dependencies."""
from itertools import zip_longest
import re
import unicodedata

_QUERY_TRANSLATION = str.maketrans(
    "يك‌٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "یک 01234567890123456789."
)


def normalize_query(value):
    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKC", value).casefold().translate(_QUERY_TRANSLATION)
    return " ".join(re.sub(r"[ً-ٰٟ]", "", text).split())


# Tie-break priority: when two domains score equally, the more distinctive/narrow
# domain wins. Pathology is broadest (generic cancer terms), so it ranks lowest.
_DOMAIN_PRIORITY = ['parasitology', 'urinalysis', 'cytopathology', 'hematology', 'pathology']

# Domain keyword maps. Each return value MUST correspond to a real PSL/<domain>.md file.
# Keywords are curated to be distinctive — bare generic biochem terms (glucose, protein,
# قند ...) are intentionally excluded so that biochemistry questions fall back to the
# generic 'diagnostic_protocol' instead of being misrouted (e.g. blood glucose → urinalysis).
_DOMAIN_KEYWORDS = {
    'hematology': [
        'لام هماتو', 'مغز استخوان', 'bone marrow', 'd-dimer', 'd dimer', 'دی دایمر',
        'وارفارین', 'هپارین', 'ufh', 'aptt', 'انعقاد',
        'خون', 'blood', 'cbc', 'هموگلوبین', 'hemoglobin', 'haemoglobin', 'hb', 'hgb', 'hct', 'hematocrit', 'هماتوکریت',
        'گلبول قرمز', 'گلبول سفید', 'rbc', 'wbc', 'پلاکت', 'platelet', 'plt',
        'mcv', 'mch', 'mchc', 'rdw', 'لنفوسیت', 'lymphocyte', 'نوتروفیل', 'neutrophil',
        'مونوسیت', 'monocyte', 'ائوزینوفیل', 'eosinophil', 'بازوفیل', 'basophil',
        'بلاست', 'blast', 'آنمی', 'anemia', 'کم خونی', 'لوسمی', 'لوکمی', 'leukemia',
        'تالاسمی', 'thalassemia', 'فریتین', 'ferritin', 'رتیکولوسیت', 'reticulocyte',
        'اسمیر خون', 'blood smear', 'لام خون', 'انعقاد', 'coagulation', 'pt', 'ptt', 'inr',
        'فقر آهن', 'iron deficiency', 'شیستوسیت', 'schistocyte', 'schistocytes',
    ],
    'cytopathology': [
        'سیتولوژی', 'سایتولوژی', 'cytology', 'cytopathology', 'پاپ اسمیر', 'pap smear', 'pap',
        'بتزدا', 'bethesda', 'fna', 'آسپیراسیون', 'aspiration', 'هسته سلول',
        'nuclear', 'cytoplasm', 'سیتوپلاسم', 'سایتوپلاسم', 'پلیومورفیسم', 'pleomorphism',
        'آتیپی', 'atypia',
    ],
    'pathology': [
        'لام پاتو',
        'بافت شناسی', 'بافت‌شناسی', 'histology', 'histopathology', 'بیوپسی', 'biopsy',
        'نکروز', 'necrosis', 'فیبروز', 'fibrosis', 'کارسینوما', 'carcinoma',
        'آدنوکارسینوما', 'adenocarcinoma', 'آدنوما', 'adenoma', 'سرطان', 'cancer',
        'تومور', 'tumor', 'متاستاز', 'metastasis', 'ihc', 'ایمونوهیستوشیمی',
        'immunohistochemistry', 'h&e', 'هماتوکسیلین', 'تهاجمی', 'invasive',
    ],
    'parasitology': [
        'انگل', 'parasite', 'تروفوزوئیت', 'trophozoite', 'کیست انگل', 'cyst',
        'ژیاردیا', 'giardia', 'آمیب', 'amoeba', 'entamoeba', 'انتامبا',
        'پلاسمودیوم', 'plasmodium', 'مالاریا', 'malaria', 'لیشمانیا', 'leishmania',
        'تخم انگل', 'o&p', 'انگل شناسی', 'انگل‌شناسی', 'مدفوع', 'stool', 'لارو', 'larva',
        'اواسیست', 'oocyst', 'هلمینت', 'helminth',
    ],
    'urinalysis': [
        'ادرار', 'urine', 'urinalysis', 'یورینالیز', 'u/a', 'رسوب ادرار', 'sediment',
        'کست ادراری', 'cast', 'سیلندر', 'استوانه', 'کریستال', 'crystal',
        'پروتئینوری', 'proteinuria', 'گلوکزوری', 'glucosuria', 'هماچوری', 'hematuria',
        'پیوری', 'pyuria', 'leukocyte esterase', 'nitrite', 'نیتریت',
        'specific gravity', 'وزن مخصوص', 'نوار ادرار', 'dipstick',
    ],
}


_GENERIC_MORPHOLOGY_TERMS = {"خون", "blood", "هسته سلول", "nuclear", "cytoplasm",
                             "سیتوپلاسم", "سایتوپلاسم", "پلیومورفیسم", "pleomorphism",
                             "آتیپی", "atypia"}
_NORMALIZED_DOMAIN_KEYWORDS = {
    domain: set(map(normalize_query, keywords)) - _GENERIC_MORPHOLOGY_TERMS
    for domain, keywords in _DOMAIN_KEYWORDS.items()
}


def _keyword_matches(keyword: str, text: str) -> bool:
    """
    Matches a keyword against text.
    - Short ASCII tokens (e.g. 'pt', 'wbc', 'u/a') use word-boundary matching so they
      don't false-trigger as substrings of larger words (e.g. 'pt' inside 'aptt').
    - Persian / mixed keywords use plain substring matching (Persian word boundaries are
      unreliable without an NLP tokenizer).
    """
    if re.fullmatch(r'[a-z0-9][a-z0-9/&.\-]*', keyword):
        return re.search(r'(?<![a-z0-9])' + re.escape(keyword) + r'(?![a-z0-9])', text) is not None
    return keyword in text


def detect_clinical_domain(text: str) -> str:
    """
    Detects the clinical laboratory domain of a query via curated keyword matching.
    The return value maps directly to a PSL prompt file:
      - hematology     → PSL/hematology.md      (CBC, blood smear, anemia, leukemia ...)
      - cytopathology  → PSL/cytopathology.md   (Pap smear, FNA, Bethesda ...)
      - pathology      → PSL/pathology.md        (biopsy, histology, carcinoma, IHC ...)
      - parasitology   → PSL/parasitology.md     (parasites, cysts, malaria, stool O&P ...)
      - urinalysis     → PSL/urinalysis.md       (urine sediment, casts, crystals ...)
      - diagnostic_protocol → default fallback (biochemistry & general clinical cases)

    Offline, zero-cost. On ties the more distinctive domain wins (see _DOMAIN_PRIORITY).
    """
    if not text or not isinstance(text, str):
        return 'diagnostic_protocol'

    text_lower = normalize_query(text)

    domain_scores = {
        domain: sum(1 for kw in terms if _keyword_matches(kw, text_lower))
        for domain, terms in _NORMALIZED_DOMAIN_KEYWORDS.items()
    }

    best_score = max(domain_scores.values())
    if best_score == 0:
        return 'diagnostic_protocol'

    # Resolve ties deterministically using the priority order.
    for domain in _DOMAIN_PRIORITY:
        if domain_scores[domain] == best_score:
            return domain

    return 'diagnostic_protocol'


VISUAL_DOMAINS = frozenset({"hematology", "cytopathology", "pathology", "urinalysis", "parasitology"})


def image_domain(caption_domain, category):
    """A specific caption takes precedence. Surface conflicts for manual review."""
    visual = str(category or "").strip().lower()
    if visual not in VISUAL_DOMAINS:
        return caption_domain, False
    if caption_domain in VISUAL_DOMAINS:
        return caption_domain, visual != caption_domain
    return visual, False


def interleave_providers(docs, limit):
    """Preserve each provider's ranking without comparing unlike distance scales."""
    groups = {}
    for doc in docs:
        groups.setdefault(doc.get("provider_source", "Unknown"), []).append(doc)
    candidates = []
    for row in zip_longest(*groups.values()):
        candidates.extend(doc for doc in row if doc is not None)
        if len(candidates) >= limit:
            break
    return candidates[:limit]


_TEXT_TERMS = {
    "preanalytical": (
        "ترتیب خونگیری", "ترتیب صحیح کشیدن نمونه", "order of draw", "تورنیکه",
        "tourniquet", "ناشتا بودن", "لوله سیترات", "خون به سیترات", "پیش تحلیلی",
        "همولیز حین نمونه", "انتقال نمونه", "sample handling",
    ),
    "transfusion": (
        "انتقال خون", "ترانسفوزیون", "transfusion", "کراس مچ", "crossmatch",
        "cross match", "anti-d", "rhig", "ffp", "کرایوپرسیپیتات", "cryoprecipitate",
    ),
    "quality": (
        "کنترل کیفیت", "quality control", "وستگارد", "westgard", "کالیبراسیون",
        "critical value", "اعلام مقدار بحرانی", "بازه مرجع چگونه تعریف", "تعریف بازه مرجع", "traceability",
    ),
    "microbiology": (
        "کشت خون", "خون برای کشت", "کشت ادرار", "کشت مایع", "کشت باکتری",
        "blood culture", "urine culture", "آنتی بیوگرام", "antibiogram",
        "رنگ آمیزی گرم", "gram stain", "گرم مثبت", "گرم منفی", "کشت خلط", "نمونه خلط", "نمونه های استریل",
    ),
    "biochemistry": (
        "پتاسیم", "سدیم", "هیپوناترمی", "گلوکز", "دیابت", "قند خون", "hba1c",
        "ترپونین", "تروپونین", "troponin", "alt", "ast", "لیپاز", "آمیلاز",
        "tsh", "egfr", "bun", "کراتینین", "پنل آهن", "tibc", "serum glucose",
        "creatinine", "potassium", "sodium",
    ),
}


def text_domain(query):
    """Select text guidance without changing the five visual routes."""
    base = detect_clinical_domain(query)
    text = normalize_query(query)
    for name, terms in _TEXT_TERMS.items():
        if any(_keyword_matches(term, text) for term in terms):
            if name == "microbiology" and base == "urinalysis" and not any(
                term in text for term in ("آنتی بیوگرام", "antibiogram", "گرم مثبت", "گرم منفی")
            ):
                return base
            if name == "biochemistry" and base != "diagnostic_protocol" and "پنل آهن" not in text:
                return base
            return name
    return base
