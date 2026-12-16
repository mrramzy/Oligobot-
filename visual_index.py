"""Experimental retrieval of similar single-cell crops, never a clinical classifier."""
import argparse
import hashlib
from functools import lru_cache
import os
from pathlib import Path
import re
import tempfile

import numpy as np
from PIL import Image, ImageOps

LABELS = ("neutrophil", "lymphocyte", "monocyte", "eosinophil", "basophil")
SCHEMA = "appearance-1"


def describe(image):
    """Represent radial colour, structure and texture without an external service."""
    rgb = ImageOps.exif_transpose(image).convert("RGB")
    digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
    x = np.asarray(rgb.resize((96, 96), Image.Resampling.BILINEAR), dtype=np.float32)
    y, z = np.indices(x.shape[:2]) - 47.5
    radius = np.hypot(y, z)
    # Normalize each channel relative to the surrounding field.
    x = x / np.maximum(np.percentile(x, 95, axis=(0, 1)), 1)
    r, g, b = x.transpose(2, 0, 1)
    contrast = (b - g) + (1 - g) * 0.35
    edge = np.hypot(*np.gradient(g))
    values = []
    for lo, hi in [(0, 14), (14, 22), (22, 30), (30, 42)]:
        mask = (radius >= lo) & (radius < hi)
        for feature in (r, g, b, r - b, contrast, edge):
            values.extend(np.percentile(feature[mask], [10, 25, 50, 75, 90]))
    # Compactness and local variation of dark stained regions at several scales.
    for threshold in (0.38, 0.55, 0.72):
        selection = (contrast > threshold) & (radius < 37)
        area = selection.sum()
        boundary = sum(np.count_nonzero(np.diff(selection, axis=i)) for i in (0, 1))
        values.extend((area, boundary, boundary ** 2 / max(1, area)))
    return digest, np.asarray(values, dtype=np.float32)


def build(train, target):
    root = Path(train).resolve()
    target = Path(target)
    if root.name.lower() != "train":
        raise ValueError("Expected the train directory")
    rows, seen = [], {}
    for folder in sorted(root.iterdir()):
        label = re.sub(r"^[0-9 _-]+", "", folder.name.lower())
        if label not in LABELS or not folder.is_dir() or folder.is_symlink():
            continue
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in {".jpg", ".jpeg", ".png"} or path.is_symlink():
                continue
            with Image.open(path) as image:
                digest, vector = describe(image)
            if digest in seen:
                if seen[digest] != label:
                    raise ValueError("Identical pixels have conflicting labels")
                continue
            rows.append((digest, label, vector))
            seen[digest] = label
    if set(seen.values()) != set(LABELS):
        raise ValueError("All five cell groups are required")
    ids, labels, features = zip(*rows)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        np.savez_compressed(stream, schema=SCHEMA, ids=ids, labels=labels, features=features)
    try:
        os.link(stream.name, target)
    finally:
        os.unlink(stream.name)
    return len(rows)


@lru_cache(maxsize=2)
def _load(path, stamp):
    with np.load(path, allow_pickle=False) as bundle:
        if str(bundle["schema"]) != SCHEMA:
            raise ValueError("Rebuild the visual gallery")
        matrix = bundle["features"]
        ids, labels = bundle["ids"], bundle["labels"]
    if (ids.ndim != 1 or labels.shape != ids.shape or matrix.shape != (len(ids), 129)
            or set(labels) != set(LABELS) or len(set(ids)) != len(ids)
            or not np.isfinite(matrix).all()):
        raise ValueError("Invalid visual gallery")
    scale = np.maximum(matrix.std(axis=0), 0.0001)
    return ids, labels, matrix, scale


def retrieve(image, path, k=5):
    path = Path(path)
    ids, labels, matrix, scale = _load(path, path.stat().st_mtime_ns)
    digest, query = describe(image)
    distance = np.mean(np.minimum(((matrix - query) / scale) ** 2, 9), axis=1)
    order = np.argsort(distance, kind="stable")
    return [{"reference": str(ids[i]), "label": str(labels[i]), "distance": float(distance[i])}
            for i in order[ids[order] != digest][:max(0, k)]]


def shadow(image, path):
    """Diagnostic output for offline comparison only. Never included in prompts."""
    try:
        hits = retrieve(image, path)
        return {"schema": SCHEMA, "labels": [hit["label"] for hit in hits]}
    except Exception:
        return {"schema": SCHEMA, "unavailable": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("--output", default="visual_index/cells.npz", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output path to retain your previous gallery")
    print("Unique reference crops:", build(args.train, args.output))


def review_flag(answer, result):
    """Weak queue signal only. Do not infer a diagnosis from free text."""
    names = {
        "neutrophil": "نوتروفیل", "monocyte": "مونوسیت",
        "lymphocyte": "لنفوسیت", "eosinophil": "ائوزینوفیل",
        "basophil": "بازوفیل",
    }
    labels = result.get("labels", [])
    if len(labels) != 5 or not set(labels).issubset(names):
        return False
    answer = answer.lower().replace("ي", "ی").replace("\u200c", "")
    mentions = [label for label, fa in names.items()
                if fa in answer or re.search(r"\b" + label + r"s?\b", answer)]
    return len(mentions) == 1 and any(
        labels.count(label) >= 4 and label != mentions[0] for label in names)
