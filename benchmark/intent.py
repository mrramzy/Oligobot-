"""Run a provider-free regression benchmark for the text intent rules."""
import json
from collections import Counter
from pathlib import Path

from intent_rules import Intent, fast_intent


def cases():
    return json.loads(Path(__file__).with_name("intent_cases_fa.json").read_text(encoding="utf-8"))


def evaluate():
    rows = cases()
    score = Counter()
    errors = {}
    for row in rows:
        history = [{"role": "user", "content": row["history"]}] if "history" in row else []
        observed = (fast_intent(row["text"], history) or Intent.EDUCATIONAL).name
        expected = row["intent"]
        score["correct" if expected == observed else "incorrect"] += 1
        if observed != expected:
            errors[row["id"]] = {"expected": expected, "observed": observed}
    return {"examples": len(rows), "results": dict(score), "errors": errors}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
