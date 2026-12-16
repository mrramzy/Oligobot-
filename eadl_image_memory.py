"""Match reviewed morphology criteria without exposing notes to generation."""
import json
import re

FEATURES = {
    "nuclear_shape": ("bilobed", "multilobed", "round", "kidney_shaped"),
    "granules": ("coarse_orange_red", "dense_dark_purple", "fine_pale"),
    "cytoplasm": ("narrow_blue_rim", "abundant_gray_blue"),
}

def extend_vision_prompt(prompt):
    """Advertise morphology in the JSON schema as well as the instructions."""
    empty = json.dumps(dict.fromkeys(FEATURES))
    prompt = prompt.replace("}\n", ', "morphology": ' + empty + "}\n", 1)
    return (
        "Include the morphology object in the final JSON. For a clearly visible single "
        "central white blood cell, choose only positively observed values from "
        + json.dumps(FEATURES)
        + ". Keep fields null when uncertain, obscured or inapplicable. Report visible "
        "features independently of the suspected cell type.\n" + prompt
    )


def hematology_vision_prompt():
    """Elicit directly observed features of a central cell, including normal findings."""
    schema = {"category": "HEMATOLOGY", "keywords": "", "findings": "",
              "morphology": {key: "unknown" for key in FEATURES}}
    options = "\n".join(f"{key}: {' | '.join(values)} | unknown"
                        for key, values in FEATURES.items())
    return (
        "Inspect the most central visible white blood cell in this microscope image. "
        "Assess each feature separately, including normal morphology. Use the option code "
        "exactly as written. Use unknown if a feature cannot be resolved or none of the "
        "options fits. If this is not a hematology image, mark category OTHER and leave all "
        "features unknown. Do not infer a feature from the suspected cell class.\n"
        + options + "\n"
        + "Return only JSON with the following keys. Describe visible findings briefly.\n"
        + json.dumps(schema)
    )


def observations(raw):
    if not isinstance(raw, dict):
        return {}
    observed = {}
    for key, allowed in FEATURES.items():
        value = raw.get(key)
        if isinstance(value, str):
            value = re.sub(r"[ -]+", "_", value.strip().lower())
            if value in allowed:
                observed[key] = value
    return observed


def parse_guide(comment):
    """An explicit structured correction, as approved by the reviewers."""
    if not isinstance(comment, str) or len(comment) > 1800:
        return None
    try:
        guide = json.loads(comment)
    except ValueError:
        return None
    if not isinstance(guide, dict) or guide.keys() != {"requires", "guidance"}:
        return None
    required = observations(guide["requires"])
    text = guide["guidance"]
    if (len(required) < 2 or required != guide["requires"]
            or not isinstance(text, str) or not 0 < len(text.strip()) <= 1000):
        return None
    return required, text.strip()


def reviewed_image_guide(case, minimum_votes):
    """Return structured guidance only for eligible, active reviewed image cases."""
    if not isinstance(case, dict):
        return None
    meta = case.get("meta")
    if (not isinstance(meta, dict) or meta.get("case_type") != "IMAGE"
            or case.get("domain") != "hematology" or case.get("status") != "REVIEWED"
            or case.get("verdict") != "REJECT" or "image_guide_withdrawal" in case):
        return None
    comment = case.get("comment")
    votes = case.get("reviews")
    if not isinstance(votes, dict) or len(votes) < max(2, minimum_votes) or any(
        not isinstance(v, dict) or v.get("verdict") != "REJECT" or v.get("comment") != comment
        for v in votes.values()
    ):
        return None
    return parse_guide(comment)


def match_reviewed_guides(cases, observed, minimum_votes):
    """Return a count and whether all matched reviewers' guides agree."""
    observed = observations(observed)
    if len(observed) < 2:
        return {"matches": 0, "conflicting": False}
    matched = []
    for case in cases:
        guide = reviewed_image_guide(case, minimum_votes)
        if guide is None:
            continue
        required, note = guide
        if required.items() <= observed.items():
            matched.append(note)
    return {"matches": len(matched), "conflicting": len(set(matched)) > 1}
