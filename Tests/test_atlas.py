import json

from atlas_search import search_atlas


def test_caption_metadata_and_unavailable_atlas(tmp_path):
    path = tmp_path / "chunks.jsonl"
    assert search_atlas("lobulated nucleus coarse granules", path) == []
    texts = ["lobulated nucleus coarse granules", "round clear vacuole", "fine pale pink",
             "blue lobules small", "other tiny dots"]
    path.write_text("\n".join(json.dumps({
        "page_content": "**VISUAL_DESC:** " + text,
        "metadata": {"engine": "vision_caption", "source": "atlas", "page": i+1,
                     "visuals": f"Figure {i+1}", "image_path": "private"}})
        for i, text in enumerate(texts)), encoding="utf8")
    results = search_atlas("lobulated coarse granules", path)
    assert len(results) == 1
    assert results[0]["page"] == 1 and results[0]["visuals"] == "Figure 1"
    assert "image_path" not in results[0]
    assert not search_atlas("completely unrelated", path)
    assert not search_atlas("", path)
    path.write_text("bad data", encoding="utf8")
    assert not search_atlas("lobulated coarse granules", path)


def test_paired_evidence_only_changes_the_caption_context(monkeypatch):
    import asyncio
    from benchmark import atlas

    async def describe(image, **kwargs):
        return {"keywords": "shape color"} if image else {}

    calls = []

    async def answer(prompt, image):
        calls.append((prompt, image))
        return "neutrophil" if "Atlas page" in prompt else "monocyte"

    monkeypatch.setattr(atlas, "search_atlas", lambda q, *args, **kw:
                        [{"content": "example", "page": 1}] if q else [])
    sample = [("neutrophil", 1), ("monocyte", 2), ("eosinophil", 0)]
    report = asyncio.run(atlas.compare(sample, describe, answer, "question", "unused"))
    assert report["requested"] == 3 and len(calls) == 4
    assert report["with_atlas"]["n"] == 2
    assert report["evidence"]["description_unavailable"] == 1
    assert report["wrong_to_right"] == report["right_to_wrong"] == 1
    assert all("shape color" in text and "question" in text for text, _ in calls)
