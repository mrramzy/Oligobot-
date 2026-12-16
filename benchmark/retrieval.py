"""Run against an installed index with python -m benchmark.retrieval.

The target is a lexical proxy for topic coverage, not a clinical relevance grade.
No retrieved book excerpts are emitted. Query embeddings are batched once.
"""
import json
import re
import time
from statistics import median

CASES = [
    ("MCV classification of anemia", "طبقه بندی کم خونی بر اساس حجم متوسط گلبول قرمز", r"\bmcv\b|mean corpuscular volume"),
    ("iron deficiency anemia ferritin", "فریتین در کم خونی فقر آهن", r"ferritin"),
    ("schistocytes in microangiopathic hemolysis", "شیستوسیت در همولیز میکروآنژیوپاتیک", r"schistocyt|red cell fragment"),
    ("hypersegmented neutrophils", "نوتروفیل های هایپرسگمانته", r"hypersegment"),
    ("Howell-Jolly bodies", "اجسام هاول جولی", r"howell.{0,4}jolly"),
    ("acute promyelocytic leukemia Auer rods", "اجسام آئور در لوسمی پرومیلوسیتی", r"auer"),
    ("thyroid stimulating hormone", "هورمون محرک تیروئید", r"\btsh\b|thyrotropin"),
    ("glycated hemoglobin HbA1c", "هموگلوبین گلیکوزیله در دیابت", r"a1c|glycated h[ae]+moglobin"),
    ("urinary red blood cell casts", "کست گلبول قرمز در ادرار", r"\bcasts?\b"),
    ("prothrombin time INR", "زمان پروترومبین و نسبت نرمال شده بین المللی", r"prothrombin time|\binr\b"),
]


def metrics(rows):
    ranks = [row for row in rows if row]
    return dict(n=len(rows), hit1=rows.count(1), hit5=len(ranks),
                mrr5=round(sum(1 / rank for rank in ranks) / len(rows), 3))


def evaluate(provider):
    queries = [q for en, fa, _ in CASES for q in (en, fa)]
    vectors = provider.embeddings.embed_documents(queries)
    if len(vectors) != len(queries):
        raise ValueError("Incomplete embedding batch")
    results = {}
    for lang, offset in (("en", 0), ("fa", 1)):
        for method in ("vector", "hybrid"):
            ranks, elapsed = [], []
            for i, (_, _, pattern) in enumerate(CASES):
                index = 2 * i + offset
                start = time.perf_counter()
                docs = provider.search_vector(queries[index], vectors[index], 5, hybrid=method == "hybrid")
                elapsed.append(time.perf_counter() - start)
                if not docs:
                    raise RuntimeError("Empty retrieval result")
                rank = next((j for j, doc in enumerate(docs, 1)
                             if re.search(pattern, doc["content"], re.I)), 0)
                ranks.append(rank)
            results[f"{lang}_{method}"] = dict(**metrics(ranks), median_ms=round(median(elapsed)*1000, 2))
    return results


if __name__ == "__main__":
    from async_rag_search import knowledge_base_orchestrator

    print(json.dumps(evaluate(knowledge_base_orchestrator.provider), indent=2))
