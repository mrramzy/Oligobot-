"""Build a blinded EADL morphology review packet and score reviewer agreement."""
import argparse
import asyncio
import base64
from hashlib import sha256
import io
import json
from pathlib import Path

from PIL import Image, ImageOps

from eadl_image_memory import FEATURES, observations, parse_guide

REVIEW_OPTIONS = {field: (*values, "other", "unknown") for field, values in FEATURES.items()}

# v3 options can include multiple observations. Only the component present in the
# original model vocabulary is comparable. None means no direct projection.
MATURE_V3 = {
    "nuclear_shape": {
        "multilobed_neutrophil": "multilobed",
        "bilobed_eosinophil": "bilobed",
        "round_clumped_lymphocyte": "round",
        "obscured_lobulated_basophil": None,
        "indented_kidney_horseshoe_monocyte": None,
        "convoluted_lacy_monocyte": None,
        "round_indented_reactive_lymphocyte": None,
    },
    "granules": {
        "fine_pale_neutrophilic": "fine_pale",
        "coarse_orange_red_eosinophilic": "coarse_orange_red",
        "dense_dark_purple_basophilic": "dense_dark_purple",
        "agranular": None,
        "azurophilic_fine_monocytic": None,
        "azurophilic_coarse_lymphocytic": None,
        "toxic_prominent_granulation": None,
    },
    "cytoplasm": {
        "narrow_blue_rim": "narrow_blue_rim",
        "abundant_gray_blue_ground_glass": "abundant_gray_blue",
        "moderate_pale_blue_scalloped": None,
        "abundant_vacuolated_blebbing": None,
        "colorless_pale_pink": None,
        "deep_basophilic_perinuclear_halo": None,
    },
}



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


def review_options(schema):
    if schema == "legacy":
        return REVIEW_OPTIONS
    if schema == "mature-v3":
        return {f: (*mapping, "other", "unknown", "obscured") for f, mapping in MATURE_V3.items()}
    raise ValueError("Unrecognized review schema")


def packet(cases, *, schema="legacy"):
    rows = []
    for case_id, picture in cases.items():
        buffer = io.BytesIO()
        picture.save(buffer, format="PNG")
        rows.append({"id": case_id, "src": "data:image/png;base64,"
                     + base64.b64encode(buffer.getvalue()).decode("ascii")})
    template = Path(__file__).with_name("morphology_review.html").read_text(encoding="utf-8")
    return template.replace("__REVIEW_DATA__", json.dumps({
        "cases": rows, "options": review_options(schema), "schema": schema,
    }))


def validate_review(label, options):
    if not isinstance(label, dict) or set(label) - {"notes"} != set(FEATURES) or any(
            label[f] not in options[f] for f in FEATURES):
        raise ValueError("Each review needs one valid annotation per feature in the selected form schema")
    notes = label.get("notes", {})
    if not isinstance(notes, dict) or any(
            field not in FEATURES or label[field] != "other"
            or not isinstance(note, str) or not 1 <= len(note.strip()) <= 160
            for field, note in notes.items()):
        raise ValueError("Notes must describe features marked outside the options")


def score(model, first, second=None, *, schema="legacy", guide=None):
    """Compare mature morphology and optionally replay a guide against human annotations."""
    options = review_options(schema)
    if set(model) != set(first) or (second is not None and set(model) != set(second)):
        raise ValueError("Files must include exactly the same case IDs")
    if guide is not None and (parsed := parse_guide(guide)) is None:
        raise ValueError("Guide must contain valid requires and guidance fields")
    mature = schema == "mature-v3"
    report = {field: dict(agreed=0, wrong=0, model_unknown=0, expert_unknown=0,
                          reviewer_disagreement=0, outside_vocabulary=0) for field in FEATURES}
    if mature:
        for counts in report.values():
            counts["not_projectable"] = 0
    findings = {}
    guide_report = {k: dict.fromkeys(("supported", "contradicted", "indeterminate"), 0)
                    for k in ("model_match", "model_no_match")}
    for case_id, output in model.items():
        labels = [first[case_id]] if second is None else [first[case_id], second[case_id]]
        for label in labels:
            validate_review(label, options)
        predicted = observations(output)
        comparable = {}
        for field in FEATURES:
            reference = labels[0][field]
            projected = MATURE_V3[field].get(reference) if mature else reference
            if any(label[field] != reference for label in labels[1:]):
                result = "reviewer_disagreement"
            elif reference in {"unknown", "obscured"}:
                result = "expert_unknown"
            elif reference == "other":
                result = "outside_vocabulary"
            elif projected is None:
                result = "not_projectable"
            else:
                comparable[field] = projected
                if field not in predicted:
                    result = "model_unknown"
                else:
                    result = "agreed" if predicted[field] == projected else "wrong"
            report[field][result] += 1
            if result != "agreed":
                findings.setdefault(case_id, {})[field] = result
        if guide is not None:
            required, _ = parsed
            matched = required.items() <= predicted.items()
            if required.items() <= comparable.items():
                verdict = "supported"
            elif any(field in comparable and comparable[field] != value for field, value in required.items()):
                verdict = "contradicted"
            else:
                verdict = "indeterminate"
            guide_report["model_match" if matched else "model_no_match"][verdict] += 1
    result = {"cases": len(model), "reviewers": 2 if second is not None else 1,
              "features": report, "case_flags": findings}
    if mature:
        result["schema"] = schema
        result["comparable_features"] = sum(v["agreed"] + v["wrong"] + v["model_unknown"] for v in report.values())
    if guide is not None:
        result["guide_replay"] = guide_report
    return result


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
        else:
            op.add_argument("--schema", choices=("legacy", "mature-v3"), default="legacy")
    compare = commands.add_parser("score")
    compare.add_argument("model", type=Path)
    compare.add_argument("review", type=Path)
    compare.add_argument("--second-review", type=Path)
    compare.add_argument("--schema", choices=("legacy", "mature-v3"), default="legacy")
    compare.add_argument("--guide", type=Path, help="Replay a structured image guide using a private fixture")
    args = parser.parse_args()
    if args.command == "score":
        def read(path):
            return json.loads(path.read_text(encoding="utf-8"))
        second = read(args.second_review) if args.second_review else None
        guide = args.guide.read_text(encoding="utf-8") if args.guide else None
        print(json.dumps(score(read(args.model), read(args.review), second,
                               schema=args.schema, guide=guide), indent=2))
    else:
        cases = images(args.val)
        if args.output.exists():
            raise FileExistsError(args.output)
        content = packet(cases, schema=args.schema) if args.command == "packet" else json.dumps(
            asyncio.run(predict(cases)), indent=2)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(content)


if __name__ == "__main__":
    main()
