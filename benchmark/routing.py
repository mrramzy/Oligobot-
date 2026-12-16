"""Run with python -m benchmark.routing. No model calls or patient data."""
import json
from collections import Counter
from pathlib import Path

from routing import detect_clinical_domain


def evaluate():
    questions = json.loads(Path(__file__).with_name("questions_fa.json").read_text(encoding="utf-8"))
    routes = Counter()
    by_label = {}
    for row in questions:
        predicted = detect_clinical_domain(row["question"])
        routes[predicted] += 1
        label = row["domain"]
        group = by_label.setdefault(label, {"total": 0, "exact": 0, "other_routes": {}})
        group["total"] += 1
        if label == predicted:
            group["exact"] += 1
        else:
            group["other_routes"][row["id"]] = predicted
    return {"n": len(questions), "routes": routes, "by_label": by_label}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
