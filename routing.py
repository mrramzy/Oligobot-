"""Small routing and candidate selection helpers without embedding dependencies."""
from itertools import zip_longest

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
