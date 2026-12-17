"""Paired evaluation of image-only, caption, and visual-atlas evidence."""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import re

from PIL import Image

from atlas_search import search_atlas
from morphology_atlas import _load, compare_image, comparison_text
from visual_index import describe as describe_pixels

LABELS = ("normal", "reactive", "abnormal", "suspicious", "uncertain")
ARMS = ("image_only", "with_caption", "with_visual_and_caption")


async def compare(cases, describe, respond, captions, manifest, images):
    outcomes = {a: Counter() for a in ARMS}
    available = Counter()
    for i, (gold, image) in enumerate(cases):
        cues = await describe(image, expected_category="HEMATOLOGY")
        description = f"{cues.get('keywords', '')} {cues.get('findings', '')}".strip()
        text_refs = search_atlas(description, captions)
        available["caption"] += bool(text_refs)
        specimen = (cues.get("atlas_morphology") or {}).get("specimen")
        visual = compare_image(image, manifest, images, specimen)
        available["visual"] += bool(visual)
        # All cases enter all arms, even when evidence is missing.
        for step in range(len(ARMS)):
            arm = ARMS[(i + step) % len(ARMS)]
            prompt = (
                "For an educational benchmark describe directly visible morphology, separate any "
                "atlas comparison from observations, and state uncertainty. Start with one line "
                "GROUP: normal|reactive|abnormal|suspicious|uncertain. "
                "Suspicious means morphology warrants review without a definitive clinical diagnosis."
            )
            if arm != "image_only":
                prompt += f"\nPreliminary image cues: {description}"
                prompt += "\n".join(f"\nAtlas caption, page {r['page']}: {r['content']}" for r in text_refs)
            payload = [prompt, image]
            if arm == "with_visual_and_caption" and visual:
                ref, ref_image = visual
                payload[0] += "\n" + comparison_text(ref)
                payload.append(ref_image)
            answer = await respond(payload)
            m = re.search(r"(?im)^GROUP:\s*(\w+)", answer or "")
            predicted = m[1].lower() if m and m[1].lower() in LABELS else "unparseable"
            outcomes[arm][(gold, predicted)] += 1
    return {
        "cases": len(cases), "available": dict(available),
        "metrics": {a: review_metrics(c) for a, c in outcomes.items()},
        "confusion": {a: {f"{gold}->{pred}": n for (gold, pred), n in c.items()}
                      for a, c in outcomes.items()},
    }


def review_metrics(counts):
    suspicious = sum(n for (gold, _), n in counts.items() if gold == "suspicious")
    controls = sum(n for (gold, _), n in counts.items() if gold in {"normal", "reactive"})
    false_alerts = sum(n for (gold, pred), n in counts.items()
                       if gold in {"normal", "reactive"} and pred == "suspicious")
    return {
        "suspicious_detected": counts["suspicious", "suspicious"],
        "suspicious_cases": suspicious,
        "false_alerts_on_normal_or_reactive": false_alerts,
        "normal_or_reactive_cases": controls,
        "abstentions": sum(n for (_, pred), n in counts.items() if pred == "uncertain"),
        "invalid_outputs": sum(n for (_, pred), n in counts.items() if pred == "unparseable"),
    }


def read_cases(folder, cases_file):
    root = Path(folder).resolve(strict=True)
    rows = json.loads(Path(cases_file).read_text(encoding="utf-8"))
    slides, pixels = set(), set()
    result = []
    try:
        for row in rows:
            slide = row.get("slide_id")
            label = row.get("group")
            if not slide or slide in slides or row.get("reviewed") is not True or label not in LABELS:
                raise ValueError("Expected one independently reviewed image per slide with a supported group")
            path = (root / row["image"]).resolve(strict=True)
            if not path.is_relative_to(root):
                raise ValueError("Image path is outside the case folder")
            with Image.open(path) as img:
                digest, _ = describe_pixels(img)
                if digest in pixels:
                    raise ValueError("Identical pixels in the evaluation cohort")
                result.append((label, img.convert("RGB")))
            slides.add(slide)
            pixels.add(digest)
        if not result:
            raise ValueError("No reviewed cases")
        return result
    except Exception:
        for _, image in result:
            image.close()
        raise


async def _run(args):
    import ai_models
    from config import HEMATOLOGY_ATLAS, ROUTER

    cases = read_cases(args.folder, args.cases)
    try:
        refs = _load(str(args.manifest), str(args.atlas_images), args.manifest.stat().st_mtime_ns)
        if len(refs) < 2:
            raise ValueError("At least two reviewed atlas references are required for the visual arm")
        ref_hashes = {r[2] for r in refs}
        if any(describe_pixels(image)[0] in ref_hashes for _, image in cases):
            raise ValueError("Evaluation images must be independent of the reference gallery")
        async def respond(payload):
            return await ai_models.generate_response(
                user_id=-1, api_payload=payload, admin_id=0, model=ROUTER["vision"], _fallback=True)

        return await compare(cases, ai_models.analyze_image_for_rag, respond,
                             HEMATOLOGY_ATLAS, args.manifest, args.atlas_images)
    finally:
        for _, image in cases:
            image.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("cases", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("atlas_images", type=Path)
    parser.add_argument("--live", required=True, action="store_true",
                        help="Send authorized, de-identified images and atlas evidence to the configured provider")
    print(json.dumps(asyncio.run(_run(parser.parse_args())), indent=2))
