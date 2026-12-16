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
