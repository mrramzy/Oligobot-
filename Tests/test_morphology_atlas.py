import json

from PIL import Image, ImageDraw
import pytest

from benchmark.morphology_atlas import ARMS, compare
from morphology_atlas import compare_image, comparison_text, observations
from scripts.atlas_review_catalog import draft_rows


def image(size):
    canvas = Image.new("RGB", (96, 96), "white")
    ImageDraw.Draw(canvas).ellipse((48-size, 48-size, 48+size, 48+size), fill="#402066")
    return canvas


def gallery(tmp_path, reviewed=True):
    rows = []
    for i, size in enumerate((20, 36)):
        filename = f"ref_{i}.png"
        image(size).save(tmp_path / filename)
        rows.append({"id": f"r{i}", "image": filename, "source": "Synthetic atlas",
                     "page": str(i + 1), "figure": f"Figure 2.{i}", "reviewed": reviewed,
                     "specimen": "peripheral_blood", "observations": {"chromatin": "illustrative"}})
    path = tmp_path / "refs.jsonl"
    path.write_text("\n".join(map(json.dumps, rows)))
    return path


def test_comparison_uses_only_reviewed_same_specimen_and_rejects_identical_pixels(tmp_path):
    manifest = gallery(tmp_path)
    assert compare_image(image(20), manifest, tmp_path, "marrow") is None
    reference, _ = compare_image(image(20), manifest, tmp_path, "peripheral_blood")
    assert reference["id"] == "r1"
    assert "Figure 2.1" in comparison_text(reference)
    assert observations({"chromatin": "unknown", "nucleoli": None, "specimen": "marrow"}) == {"specimen": "marrow"}
    assert compare_image(image(20), gallery(tmp_path, reviewed=False), tmp_path, "peripheral_blood") is None


def test_draft_keeps_provenance_but_is_not_reviewed(tmp_path):
    p = tmp_path / "captions.jsonl"
    p.write_text(json.dumps({"page_content": "VISUAL_DESC: illustrative",
                            "metadata": {"image_path": r"atlas_images\ref.png",
                                         "source": "Atlas", "page": 72, "visuals": "Figure 2.1",
                                         "engine": "vision_caption"}}) + "\n")
    row, = draft_rows(p, tmp_path)
    assert (row["image"], row["page"], row["reviewed"], row["image_available"]) == ("ref.png", "72", False, False)


@pytest.mark.asyncio
async def test_three_arms_use_same_cohort_even_when_caption_missing(tmp_path):
    manifest = gallery(tmp_path)
    image_counts = []

    async def describe(*args, **kwargs):
        return {"atlas_morphology": {"specimen": "peripheral_blood"}}

    async def respond(payload):
        image_counts.append(len(payload) - 1)
        return "GROUP: uncertain"

    report = await compare([("suspicious", image(24))], describe, respond,
                           tmp_path / "absent.jsonl", manifest, tmp_path)
    assert image_counts == [1, 1, 2]
    assert report["available"] == {"caption": 0, "visual": 1}
    assert all(report["confusion"][arm] == {"suspicious->uncertain": 1} for arm in ARMS)
