import json

from eadl_image_memory import extend_vision_prompt, match_reviewed_guides, observations, parse_guide

FEATURES = {"nuclear_shape": "bilobed", "granules": "coarse_orange_red"}
COMMENT = json.dumps({"requires": FEATURES, "guidance": "Verify the shape and staining."})


def reviewed(comment=COMMENT, **overrides):
    return {
        "status": "REVIEWED",
        "domain": "hematology",
        "verdict": "REJECT",
        "meta": {"case_type": "IMAGE"},
        "comment": comment,
        "reviews": {str(i): {"verdict": "REJECT", "comment": comment} for i in range(2)},
        **overrides,
    }


def test_requires_exact_positive_observations():
    assert match_reviewed_guides([reviewed()], FEATURES, 2) == {
        "matches": 1, "conflicting": False,
    }
    for observed in ({}, {"nuclear_shape": "bilobed"},
                     {"nuclear_shape": "bilobed", "granules": "uncertain"},
                     {"nuclear_shape": "bilobed", "granules": "fine_pale"}):
        assert match_reviewed_guides([reviewed()], observed, 2)["matches"] == 0


def test_validates_consensus_and_discloses_conflicts():
    candidates = [
        reviewed(status="PENDING"), reviewed(status="DISPUTED"),
        reviewed(meta={"case_type": "TEXT"}), reviewed(domain="pathology"),
        reviewed(reviews={}), reviewed("free text"),
        reviewed(reviews={"1": {"verdict": "REJECT", "comment": COMMENT},
                          "2": {"verdict": "REJECT", "comment": "different"}}),
    ]
    assert match_reviewed_guides(candidates, FEATURES, 2)["matches"] == 0
    assert match_reviewed_guides([reviewed()], FEATURES, 3)["matches"] == 0
    conflicting = reviewed(COMMENT.replace("Verify", "Recheck"))
    result = match_reviewed_guides([reviewed(), conflicting], FEATURES, 2)
    assert result == {"matches": 2, "conflicting": True}
    assert "guidance" not in result


def test_structured_correction_validation():
    assert parse_guide(COMMENT)[0] == FEATURES
    assert observations({**FEATURES, "identifier": "abc"}) == FEATURES
    for invalid in ('[]', 'plain text', json.dumps({"requires": {**FEATURES, "cell": "eosinophil"},
                                                    "guidance": "word"})):
        assert parse_guide(invalid) is None


def test_vision_schema_includes_morphology_fields():
    prompt = extend_vision_prompt('Return JSON only:\n{"category":"HEMATOLOGY"}\n')
    schema = json.loads(prompt.splitlines()[-1])
    assert schema["category"] == "HEMATOLOGY"
    assert schema["morphology"] == {"nuclear_shape": None, "granules": None, "cytoplasm": None}
    assert "coarse_orange_red" in prompt


def test_focused_prompt_preserves_unknowns_and_canonicalizes_spacing():
    from eadl_image_memory import hematology_vision_prompt

    schema = json.loads(hematology_vision_prompt().splitlines()[-1])
    assert observations(schema["morphology"]) == {}
    assert observations({"nuclear_shape": " BILOBED ", "granules": "coarse-orange red",
                         "cytoplasm": "not narrow blue rim"}) == FEATURES
