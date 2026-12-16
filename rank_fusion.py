"""Combine ranked search results while retaining document and citation metadata."""


def fuse_search_results(rankings):
    """Give each search one vote per passage using reciprocal rank fusion."""
    candidates, scores, ranks = {}, {}, {}
    for query_index, documents in enumerate(rankings):
        seen = set()
        for rank, doc in enumerate(documents, start=1):
            content = doc.get("content") or doc.get("page_content")
            if not content or not content.strip():
                continue
            metadata = doc.get("metadata") or {}
            locator = tuple(str(metadata.get(field) or doc.get(field) or "").strip()
                            for field in ("source", "edition", "version", "page", "visuals"))
            key = (content.strip(), locator)
            if key in seen:
                continue
            seen.add(key)
            candidates.setdefault(key, doc)
            scores[key] = scores.get(key, 0.0) + 1 / (60 + rank)
            ranks.setdefault(key, {})[query_index] = rank

    ordered = sorted(scores, key=lambda key: (-scores[key], min(ranks[key].values())))
    return [
        {**candidates[key], "query_rrf_score": scores[key], "query_ranks": ranks[key]}
        for key in ordered
    ]
