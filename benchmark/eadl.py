"""Measure paired changes from adding a reviewed morphology guide to image prompts."""
import argparse
import asyncio
import json
from pathlib import Path

from benchmark.cells import QUESTION, load_sample, metrics, parse_answer

GUIDE_DELIMITER = "\n\nMorphology review guidance (verify against the image):\n"


async def compare(sample, prepare, answer, guide):
    """Keep the image and evidence fixed across both answers."""
    scored = []
    current, guided = [], []
    skipped = 0
    for index, (label, image) in enumerate(sample):
        prompt = await prepare(image)
        if not prompt:
            skipped += 1
            continue
        # Alternate order to limit bias from service load or request order.
        predictions = {}
        for use_guide in ((False, True) if index % 2 == 0 else (True, False)):
            instruction = prompt + GUIDE_DELIMITER + guide if use_guide else prompt
            predictions[use_guide] = parse_answer(await answer(instruction, image) or "")
        scored.append((label, None))
        current.append(predictions[False])
        guided.append(predictions[True])

    transitions = [(a == label, b == label) for (label, _), a, b
                   in zip(scored, current, guided, strict=True)]
    return {
        "requested": len(sample),
        "skipped_prep": skipped,
        "current": metrics(scored, current),
        "with_guide": metrics(scored, guided),
        "wrong_to_right": sum(not a and b for a, b in transitions),
        "right_to_wrong": sum(a and not b for a, b in transitions),
    }


async def run(args):
    from config import ROUTER
    from rag_engine import RAGSystem
    from ai_models import generate_response

    guide = args.guide.read_text(encoding="utf-8").strip()
    if not guide or len(guide) > 2000:
        raise ValueError("Use a general morphology guide of 1 to 2000 characters")
    sample = load_sample(args.root, args.per_class, args.seed, split=args.split)
    engine = RAGSystem()
    strategy = dict(use_rag=True, mode="image", intent="DIAGNOSTIC", show_references=False)

    async def prepare(image):
        payload, _, meta = await engine._prepare_llm_payload(
            -1, QUESTION, [], strategy, image, {})
        if meta.get("domain_conflict") or meta.get("domain") != "hematology":
            return None
        return payload[0]

    async def answer(instruction, image):
        return await generate_response(
            user_id=-1, api_payload=[instruction, image], admin_id=0,
            model=ROUTER["text_gen"])

    return await compare(sample, prepare, answer, guide)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Labeled split folder without visible labels")
    parser.add_argument("guide", type=Path, help="Reviewed guidance with no case details or labels from the study set")
    parser.add_argument("--split", choices=("train", "val"), default="train",
                        help="Use val only for a frozen EADL evaluation")
    parser.add_argument("--per-class", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--live", required=True, action="store_true",
                        help="Send authorized de-identified evaluation images and the guide to the configured API")
    print(json.dumps(asyncio.run(run(parser.parse_args())), indent=2))
