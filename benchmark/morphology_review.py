"""Build a blinded EADL morphology review packet and score reviewer agreement."""
import argparse
import asyncio
import base64
from hashlib import sha256
import io
import json
from pathlib import Path

from PIL import Image, ImageOps

from eadl_image_memory import FEATURES, observations

REVIEW_OPTIONS = {field: (*values, "other", "unknown") for field, values in FEATURES.items()}


def images(root):
    root = root.resolve()
    if root.name != "val":
        raise ValueError("Use the frozen EADL val folder")
    cases = {}
    for path in sorted(root.glob("*/*")):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png"} or path.is_symlink() or path.parent.is_symlink():
            continue
        with Image.open(path) as original:
            rgb = ImageOps.exif_transpose(original).convert("RGB")
        pixels = rgb.tobytes()
        case_id = sha256(str(rgb.size).encode() + pixels).hexdigest()[:20]
        if case_id in cases:
            raise ValueError("Repeated pixels in review packet")
        cases[case_id] = Image.frombytes("RGB", rgb.size, pixels)
    if not cases:
        raise ValueError("No review images found")
    return dict(sorted(cases.items()))


def packet(cases):
    rows = []
    for case_id, picture in cases.items():
        buffer = io.BytesIO()
        picture.save(buffer, format="PNG")
        rows.append({"id": case_id, "src": "data:image/png;base64,"
                     + base64.b64encode(buffer.getvalue()).decode("ascii")})
    template = Path(__file__).with_name("morphology_review.html").read_text(encoding="utf-8")
    return template.replace("__REVIEW_DATA__", json.dumps({"cases": rows, "options": REVIEW_OPTIONS}))


def score(model, first, second=None):
    """Count agreement on known features, keeping missing and contested fields separate."""
    if set(model) != set(first) or (second is not None and set(model) != set(second)):
        raise ValueError("Files must include exactly the same case IDs")
    report = {field: dict(agreed=0, wrong=0, model_unknown=0, expert_unknown=0,
                          reviewer_disagreement=0, outside_vocabulary=0) for field in FEATURES}
    findings = {}
    for case_id, output in model.items():
        labels = [first[case_id]] if second is None else [first[case_id], second[case_id]]
        for label in labels:
            if not isinstance(label, dict) or set(label) - {"notes"} != set(FEATURES) or any(
                    label[f] not in REVIEW_OPTIONS[f] for f in FEATURES):
                raise ValueError("Each review needs one valid annotation per feature")
            notes = label.get("notes", {})
            if not isinstance(notes, dict) or any(
                    field not in FEATURES or label[field] != "other"
                    or not isinstance(note, str) or not 1 <= len(note.strip()) <= 160
                    for field, note in notes.items()):
                raise ValueError("Notes must describe features marked outside the options")
        predicted = observations(output)
        for field in FEATURES:
            reference = labels[0][field]
            if any(label[field] != reference for label in labels[1:]):
                result = "reviewer_disagreement"
            elif reference == "unknown":
                result = "expert_unknown"
            elif reference == "other":
                result = "outside_vocabulary"
            elif field not in predicted:
                result = "model_unknown"
            else:
                result = "agreed" if predicted[field] == reference else "wrong"
            report[field][result] += 1
            if result != "agreed":
                findings.setdefault(case_id, {})[field] = result
    return {"cases": len(model), "reviewers": 2 if second is not None else 1,
            "features": report, "case_flags": findings}


async def predict(cases):
    from config import EADL_ENABLED, EADL_IMAGE_SHADOW
    from ai_models import analyze_image_for_rag

    if not EADL_ENABLED or not EADL_IMAGE_SHADOW:
        raise ValueError("Enable the frozen EADL morphology extractor before running inference")
    slots = asyncio.Semaphore(3)

    async def extract(case_id, image):
        async with slots:
            result = await analyze_image_for_rag(image, expected_category="HEMATOLOGY")
            return case_id, observations(result.get("morphology"))

    return dict(await asyncio.gather(*(extract(i, im) for i, im in cases.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("packet", "predict"):
        op = commands.add_parser(command)
        op.add_argument("val", type=Path)
        op.add_argument("output", type=Path)
        if command == "predict":
            op.add_argument("--live", action="store_true", required=True)
    compare = commands.add_parser("score")
    compare.add_argument("model", type=Path)
    compare.add_argument("review", type=Path)
    compare.add_argument("--second-review", type=Path)
    args = parser.parse_args()
    if args.command == "score":
        def read(path):
            return json.loads(path.read_text(encoding="utf-8"))
        second = read(args.second_review) if args.second_review else None
        print(json.dumps(score(read(args.model), read(args.review), second), indent=2))
    else:
        cases = images(args.val)
        if args.output.exists():
            raise FileExistsError(args.output)
        content = packet(cases) if args.command == "packet" else json.dumps(
            asyncio.run(predict(cases)), indent=2)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(content)


if __name__ == "__main__":
    main()
