"""Reviewed peripheral-blood reference images for experimental image comparison."""
from functools import lru_cache
import json
import logging
from pathlib import Path
import re

import numpy as np
from PIL import Image

from visual_index import describe

logger = logging.getLogger(__name__)
FEATURES = ("relative_size", "nuclear_contour", "chromatin", "nucleoli",
            "cytoplasm", "granules_or_inclusions")
SPECIMENS = ("peripheral_blood", "marrow", "unknown")


def vision_prompt():
    keys = {name: None for name in FEATURES}
    return (
        "\nFor hematology only, include atlas_morphology in the JSON output. "
        "Describe the central visible cell before naming it. Use null whenever a feature "
        "cannot be resolved and distinguish absent from not visible. "
        "Specimen must be peripheral_blood, marrow, or unknown. Prefer unknown if unsupported. "
        "Capture visible immature or reactive features with the same fields. "
        "Do not assign a leukemia diagnosis from an image. "
        f"Format: {json.dumps({'atlas_morphology': {'specimen': 'unknown', **keys}})}"
    )


def observations(raw):
    if not isinstance(raw, dict):
        return {}
    result = {}
    for name in FEATURES:
        value = raw.get(name)
        if isinstance(value, str) and value.strip() and value.strip().lower() not in {"unknown", "null", "n/a"}:
            result[name] = " ".join(value.split())[:120]
    specimen = raw.get("specimen")
    result["specimen"] = specimen if specimen in SPECIMENS else "unknown"
    return result


def comparison_text(reference, show_references=True):
    locator = (f"Atlas source: {reference['source']}, page {reference['page']}, {reference['figure']}. "
               if show_references else "Keep the atlas source and page out of the answer. ")
    return (
        "Image 1 is the user's sample. Image 2 is a reviewed atlas illustration for comparison. "
        "Report only directly visible findings in image 1, then similarities and differences "
        "with image 2, then uncertainty and what evidence would clarify it. "
        "Do not infer a leukemia subtype or diagnosis from similarity. "
        + locator +
        f"Atlas specimen: peripheral blood. Reviewed atlas features: {json.dumps(reference['observations'], ensure_ascii=False)}"
    )


def _paths(manifest, images):
    root = Path(images).resolve(strict=True)
    with Path(manifest).open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("reviewed") is not True or row.get("specimen") != "peripheral_blood":
                continue
            names = ("id", "image", "source", "page", "figure")
            if not all(isinstance(row.get(k), str) and row[k].strip() and len(row[k]) <= 240 for k in names):
                continue
            if not re.fullmatch(r"(?:Figure|Fig\.?)\s+\d+(?:[.-]\d+)*[A-Za-z]?", row["figure"], re.I):
                continue
            path = (root / row["image"]).resolve()
            if not path.is_relative_to(root) or path.suffix.lower() not in {".jpeg", ".jpg", ".png"} or not path.is_file():
                continue
            observed = observations(row.get("observations"))
            observed.pop("specimen", None)
            if observed:
                yield {**{k: row[k] for k in names}, "observations": observed}, path


@lru_cache(maxsize=2)
def _load(manifest, images, version):
    seen = set()
    references = []
    for data, path in _paths(manifest, images):
        try:
            with Image.open(path) as img:
                digest, features = describe(img)
        except OSError:
            continue
        if digest not in seen and np.isfinite(features).all():
            references.append((data, path, digest, features))
            seen.add(digest)
    return references


def compare_image(image, manifest, images, specimen):
    """Find one eligible reference. Appearance distance is only a retrieval heuristic."""
    if specimen != "peripheral_blood" or not manifest or not images:
        return None
    try:
        refs = _load(str(manifest), str(images), Path(manifest).stat().st_mtime_ns)
        if len(refs) < 2:
            return None
        digest, vector = describe(image)
        eligible = [r for r in refs if r[2] != digest]
        if not eligible:
            return None
        scale = np.maximum(np.std([r[3] for r in refs], axis=0), 0.01)
        data, path, _, _ = min(eligible, key=lambda r: float(np.mean(np.minimum(((r[3] - vector) / scale) ** 2, 9))))
        with Image.open(path) as asset:
            reference_image = asset.convert("RGB")
            reference_image.thumbnail((768, 768), Image.Resampling.LANCZOS)
        return data, reference_image
    except (OSError, ValueError, TypeError, AttributeError):
        logger.warning("Reviewed atlas reference unavailable")
        return None
