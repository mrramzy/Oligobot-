import pytest
from PIL import Image
from benchmark.cells import LABELS, load_sample, parse_answer, metrics


def test_pixels_only(tmp_path):
    root = tmp_path / "train"
    for i, name in enumerate(LABELS):
        folder = root / f"{i:02d} - {name.title()}"
        folder.mkdir(parents=True)
        for j in range(2):
            Image.new("RGB", (8, 8), (i, j, 0)).save(folder / f"{name}-{j}.png")
    sample = load_sample(root, 2, 42)
    assert len(sample) == 10
    assert all(not im.info and not getattr(im, "filename", "") for _, im in sample)
    assert metrics(sample, ["unknown"] * 10)["correct"] == 0
    assert parse_answer("**Neutrophil**\nDetails") == "neutrophil"
    assert parse_answer("monocyte or lymphocyte") == "unparsed"
    with pytest.raises(ValueError):
        load_sample(tmp_path / "val", 2, 42)


def test_val_requires_explicit_eval_split(tmp_path):
    from benchmark.cells import LABELS, load_sample
    from PIL import Image
    import pytest

    root = tmp_path / "val"
    for idx, label in enumerate(LABELS):
        cls = root / label
        cls.mkdir(parents=True)
        for i in range(2):
            Image.new("RGB", (8, 8), (idx * 20, i, 10)).save(cls / f"{i}.png")
    with pytest.raises(ValueError, match="train"):
        load_sample(root, 2, 1)
    assert len(load_sample(root, 2, 1, split="val")) == 10
