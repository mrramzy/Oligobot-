"""Paired prompt experiment, separate from the end-to-end bot benchmark.

Only run with authorized de-identified training data and an approved provider.
The same extracted cues go to both evidence arms. No chart data or IDs in reports.
"""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path

from atlas_search import COMPARE, search_atlas
from benchmark.cells import QUESTION, load_sample, metrics, parse_answer


async def compare(sample, describe, answer, prompt, path):
    without, with_refs = [], []
    compare_sample = []
    evidence = Counter()
    delta = Counter()
    for label, image in sample:
        cues = await describe(image, expected_category="HEMATOLOGY")
        description = f"{cues.get('keywords') or ''} {cues.get('findings') or ''}".strip()
        matches = search_atlas(description, path, limit=3)
        if not matches:
            reason = "no_match" if description else "description_unavailable"
            evidence[reason] += 1
            continue
        evidence["retrieved"] += 1
        compare_sample.append((label, None))
        base = f"{COMPARE}\nObservations: {description}\n"
        references = "\n".join(f"Atlas page {d['page']}: {d['content']}" for d in matches)
        answers = {}
        # Alternate order so that one arm isn't always served first.
        order = [False, True] if len(without) % 2 == 0 else [True, False]
        for use_atlas in order:
            instruction = base + (references if use_atlas else "") + "\n" + prompt
            answers[use_atlas] = parse_answer(await answer(instruction, image) or "")
        without.append(answers[False])
        with_refs.append(answers[True])
        delta[(answers[False] == label, answers[True] == label)] += 1

    return {
        "requested": len(sample), "evidence": evidence,
        "without_atlas": metrics(compare_sample, without),
        "with_atlas": metrics(compare_sample, with_refs),
        "wrong_to_right": delta[False, True], "right_to_wrong": delta[True, False],
    }


async def run(args):
    import ai_models
    from config import HEMATOLOGY_ATLAS, PSL_PATH, ROUTER
    from prompt_builder import build_system_prompt
    from prompt_provenance import psl_revision

    if not Path(HEMATOLOGY_ATLAS).is_file():
        raise FileNotFoundError("Configure HEMATOLOGY_ATLAS before requesting inference")
    prompts = {p.stem: p.read_text(encoding="utf-8") for p in Path(PSL_PATH).glob("*.md")}
    needed = {"system_core", "human_interaction", "prompt_injection_shield",
              "diagnostic_protocol", "hematology"}
    if not needed.issubset(prompts):
        raise ValueError("The clinical prompt set is incomplete")
    psl_sources = []
    messages = build_system_prompt("DIAGNOSTIC", prompts, mode="image", domain="hematology",
                                   load_specialized_prompt=prompts.get, psl_sources=psl_sources)
    prompt = "\n".join(m["content"] for m in messages) + "\n" + QUESTION
    prompt += "\nآزمون طبقه‌بندی آموزشی است. فقط یک برچسب انگلیسی با حروف کوچک بدون توضیح خروجی بده."

    async def answer(instruction, image):
        return await ai_models.generate_response(
            user_id=-1, api_payload=[instruction, image], admin_id=0,
            model=ROUTER["vision"], _fallback=True)

    sample = load_sample(args.root, args.per_class, args.seed)
    report = await compare(sample, ai_models.analyze_image_for_rag, answer, prompt, HEMATOLOGY_ATLAS)
    report["psl_revision"] = psl_revision(psl_sources)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--per-class", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--live", required=True, action="store_true",
                        help="Send images, prompts and candidate descriptions to the configured provider")
    print(json.dumps(asyncio.run(run(parser.parse_args())), indent=2))
