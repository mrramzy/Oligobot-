"""Search generated atlas descriptions independently of the general text index."""
from functools import lru_cache
import json
import logging
from pathlib import Path
import re

logger = logging.getLogger(__name__)
STOP = set("the and for this with are from image seen has cell cells blood smear present visible appears central white nucleus cytoplasm".split())
COMPARE = ("Atlas captions are candidate comparisons, not observations or diagnoses. "
           "Check supporting and contradictory visible findings against the original image. "
           "Do not infer a feature from the reference alone. If inconclusive, state uncertainty.")


def terms(text):
    return [word for word in re.findall(r"[a-z]{3,}", text.lower()) if word not in STOP]


@lru_cache(maxsize=4)
def _index(path, mtime):
    from rank_bm25 import BM25Okapi
    docs, tokens = [], []
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            meta = row["metadata"]
            caption = row["page_content"].partition("VISUAL_DESC:")[2].strip("* \n")
            if meta.get("engine") != "vision_caption" or not caption:
                continue
            words = terms(caption)
            if words:
                docs.append({**{k: meta.get(k) for k in ("source", "page", "visuals", "engine")},
                             "content": caption, "provider_source": "Atlas"})
                tokens.append(words)
    return (BM25Okapi(tokens), docs, tokens) if docs else (None, [], [])


def search_atlas(description, path, limit=3):
    words = list(dict.fromkeys(terms(description)))
    if len(words) < 2 or limit < 1:
        return []
    path = Path(path)
    try:
        index, docs, tokens = _index(path, path.stat().st_mtime_ns)
        if not docs:
            return []
        scores = index.get_scores(words)
        matches = []
        for i in scores.argsort()[::-1]:
            if scores[i] <= 0:
                break
            if len(set(words).intersection(tokens[i])) >= 2:
                matches.append(dict(docs[i]))
                if len(matches) == limit:
                    break
        return matches
    except FileNotFoundError:
        return []
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError):
        logger.warning("Atlas captions unavailable or invalid")
        return []
