"""Evaluate a disjoint local train-only pilot. Match labels only after retrieval."""
from collections import Counter
import argparse
import json
from pathlib import Path

from benchmark.cells import load_sample
from visual_index import retrieve, describe, _load


def evaluate(sample, path):
    path = Path(path)
    ids = set(_load(path, path.stat().st_mtime_ns)[0])
    counts, first, five = Counter(), Counter(), Counter()
    for label, image in sample:
        if describe(image)[0] in ids:
            raise ValueError("Overlapping gallery and evaluation images")
        labels = [hit["label"] for hit in retrieve(image, path)]
        counts[label] += 1
        first[label] += int(bool(labels) and labels[0] == label)
        five[label] += int(label in labels)
    return {"n": sum(counts.values()), "gallery": len(ids), "counts": counts,
            "top1": sum(first.values()), "hit_at_5": sum(five.values()),
            "first_by_group": first, "hit_at_5_by_group": five}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("index", type=Path)
    parser.add_argument("--per-class", type=int, default=6)
    args = parser.parse_args()
    print(json.dumps(evaluate(load_sample(args.train, args.per_class, 42), args.index), indent=2))
