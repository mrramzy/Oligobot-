"""Run against an installed index with python -m benchmark.retrieval.

The target is a lexical proxy for topic coverage, not a clinical relevance grade.
No retrieved book excerpts are emitted. Query embeddings are batched once.
"""
import argparse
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


def evaluate_query_fusion(provider):
    """Compare the two orderings on identical bilingual search result lists."""
    from rank_fusion import fuse_search_results

    queries = [q for en, fa, _ in CASES for q in (en, fa)]
    vectors = provider.embeddings.embed_documents(queries)
    if len(vectors) != len(queries):
        raise ValueError("Incomplete embedding batch")
    measured = {key: [] for key in ("en_first_concat", "fa_first_concat",
                                     "en_first_rrf", "fa_first_rrf")}
    for index, (en, fa, pattern) in enumerate(CASES):
        pair = [
            provider.search_vector(q, vectors[2 * index + offset], 15)
            for offset, q in enumerate((en, fa))
        ]
        if not all(pair):
            raise RuntimeError("Empty retrieval result")
        for lang, ranks in (("en", pair), ("fa", pair[::-1])):
            concatenated = {}
            for group in ranks:
                for doc in group:
                    concatenated.setdefault(doc["content"], doc)
            for name, docs in (("concat", list(concatenated.values())),
                               ("rrf", fuse_search_results(ranks))):
                rank = next((j for j, doc in enumerate(docs[:5], 1)
                             if re.search(pattern, doc["content"], re.I)), 0)
                measured[f"{lang}_first_{name}"].append(rank)
    return {key: metrics(ranks) for key, ranks in measured.items()}


if __name__ == "__main__":
    from async_rag_search import knowledge_base_orchestrator

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-fusion", action="store_true",
                        help="Compare multi-query fusion with concatenation")
    args = parser.parse_args()
    run = evaluate_query_fusion if args.query_fusion else evaluate
    print(json.dumps(run(knowledge_base_orchestrator.provider), indent=2))
