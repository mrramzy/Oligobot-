
from PIL import Image
import pytest

from benchmark.morphology_review import images, packet, score


def test_packet_strips_class_path_and_embeds_pixels(tmp_path):
    folder = tmp_path / "val" / "secret-class"
    folder.mkdir(parents=True)
    Image.new("RGB", (8, 8), "purple").save(folder / "clinical-name.png")
    cases = images(folder.parent)
    page = packet(cases)
    case_id = next(iter(cases))
    assert case_id in page and "data:image/png;base64," in page
    assert "secret-class" not in page and "clinical-name" not in page
    assert "__REVIEW_DATA__" not in page
    (folder / "second.png").write_bytes((folder / "clinical-name.png").read_bytes())
    with pytest.raises(ValueError, match="Repeated pixels"):
        images(folder.parent)


def test_model_omissions_disagreement_and_other_count_separately():
    first = {"x": {"nuclear_shape": "bilobed", "granules": "other", "cytoplasm": "unknown"},
             "y": {"nuclear_shape": "round", "granules": "fine_pale", "cytoplasm": "narrow_blue_rim"}}
    second = {case: dict(row) for case, row in first.items()}
    second["y"]["nuclear_shape"] = "kidney_shaped"
    model = {"x": {"nuclear_shape": "bilobed"},
             "y": {"granules": "dense_dark_purple"}}
    results = score(model, first, second)
    assert results["case_flags"]["y"]["granules"] == "wrong"
    assert results["case_flags"]["y"]["nuclear_shape"] == "reviewer_disagreement"
    assert results["features"] == {
        "nuclear_shape": {"agreed": 1, "wrong": 0, "model_unknown": 0, "expert_unknown": 0,
                          "reviewer_disagreement": 1, "outside_vocabulary": 0},
        "granules": {"agreed": 0, "wrong": 1, "model_unknown": 0, "expert_unknown": 0,
                     "reviewer_disagreement": 0, "outside_vocabulary": 1},
        "cytoplasm": {"agreed": 0, "wrong": 0, "model_unknown": 1, "expert_unknown": 1,
                      "reviewer_disagreement": 0, "outside_vocabulary": 0},
    }
    with pytest.raises(ValueError, match="same case IDs"):
        score({"x": {}}, first)


def test_review_notes_are_backward_compatible_and_not_exposed_by_score():
    model = {"x": {}}
    reviewed = {"x": {"nuclear_shape": "unknown", "granules": "other",
                      "cytoplasm": "unknown", "notes": {"granules": "no visible granules"}}}
    report = score(model, reviewed)
    assert report["features"]["granules"]["outside_vocabulary"] == 1
    assert "no visible granules" not in str(report)
    reviewed["x"]["notes"]["cytoplasm"] = "unexpected"
    with pytest.raises(ValueError, match="outside the options"):
        score(model, reviewed)
