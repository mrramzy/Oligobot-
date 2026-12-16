"""Train-only balanced smoke benchmark. Use only de-identified, label-free pixels.

python -m benchmark.cells /path/to/images/train
Add --live only after verifying model access, consent and API budget.
"""
import argparse
import asyncio
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re

import numpy as np
from PIL import Image, ImageOps

LABELS = ("neutrophil", "lymphocyte", "monocyte", "eosinophil", "basophil")
QUESTION = ("لام خون محیطی. سلول سفید مرکزی را فقط با یکی از این واژه‌ها در خط اول مشخص کن. "
            + ", ".join(LABELS) + ". اگر تصویر کافی نیست unknown بنویس.")


def load_sample(root, n, seed, *, split="train"):
    root = root.resolve()
    if split not in {"train", "val"} or root.name.lower() != split or n < 2:
        raise ValueError(f"Provide the {split} directory and at least two samples per class")
    rng = random.Random(seed)
    seen = set()
    sample = []
    for label in LABELS:
        folders = [d for d in root.iterdir() if d.is_dir() and not d.is_symlink()
                   and re.sub(r"^[0-9 _-]+", "", d.name.lower()) == label]
        if len(folders) != 1:
            raise ValueError(f"Expected one folder for {label}")
        paths = sorted(p for p in folders[0].iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
                       and p.is_file() and not p.is_symlink())
        rng.shuffle(paths)
        count = 0
        for path in paths:
            with Image.open(path) as source:
                rgb = ImageOps.exif_transpose(source).convert("RGB")
                pixels = rgb.tobytes()
            digest = hashlib.sha256(pixels).digest()
            if digest in seen:
                continue
            seen.add(digest)
            sample.append((label, Image.frombytes("RGB", rgb.size, pixels)))
            count += 1
            if count == n:
                break
        if count != n:
            raise ValueError(f"Not enough unique images for {label}")
    rng.shuffle(sample)
    return sample


def color_baseline(sample):
    # Independent low-cost reference, not the bot's classifier.
    rows = []
    for _, im in sample:
        channels = np.asarray(im.resize((64, 64))).transpose(2, 0, 1)
        hist = np.concatenate([np.histogram(c, bins=16, range=(0, 256))[0] for c in channels])
        rows.append(hist / np.linalg.norm(hist))
    scores = np.array(rows) @ np.array(rows).T
    np.fill_diagonal(scores, -np.inf)
    return [sample[i][0] for i in scores.argmax(axis=1)]


def parse_answer(text):
    lines = text.strip().splitlines()
    first = lines[0].strip(" *._#-").lower() if lines else ""
    return first if first in LABELS or first == "unknown" else "unparsed"


async def predict_bot(sample, revisions=None):
    from rag_engine import RAGSystem
    engine = RAGSystem()
    predictions = []
    for i, (_, im) in enumerate(sample):
        answer, _, meta = await engine.process_query(
            user_id=-(1000000 + i), user_query=QUESTION, chat_history=[],
            strategy=dict(use_rag=True, mode="image", intent="DIAGNOSTIC", show_references=False),
            image_obj=im, metadata={})
        if not meta:
            raise RuntimeError("Pipeline unavailable. Check configuration before continuing.")
        if revisions is not None and meta.get("psl_revision"):
            revisions.add(meta["psl_revision"])
        predictions.append(parse_answer(answer))
    return predictions


def metrics(sample, predictions):
    matrix = {label: Counter() for label in LABELS}
    for (label, _), prediction in zip(sample, predictions, strict=True):
        matrix[label][prediction] += 1
    return {"n": len(sample), "correct": sum(matrix[k][k] for k in LABELS),
            "confusion_true_by_prediction": matrix}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--per-class", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    sample = load_sample(args.root, args.per_class, args.seed)
    method = "bot_train_only" if args.live else "color_leave_one_out"
    revisions = set()
    predictions = asyncio.run(predict_bot(sample, revisions)) if args.live else color_baseline(sample)
    report = {"method": method, **metrics(sample, predictions)}
    if args.live:
        report["psl_revisions"] = sorted(revisions)
    print(json.dumps(report, indent=2))
