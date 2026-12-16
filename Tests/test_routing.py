import pytest
from benchmark.routing import evaluate
from routing import image_domain, interleave_providers
from utils import detect_clinical_domain


def test_benchmark():
    result = evaluate()
    assert result["n"] >= 47
    assert result["by_label"]["hematology"]["exact"] >= 12
    assert result["by_label"]["urinalysis"]["exact"] >= 5


def test_image_domain():
    assert image_domain(detect_clinical_domain("تحلیل تصویر"), "HEMATOLOGY") == ("hematology", False)
    assert image_domain(detect_clinical_domain("لام پاتو"), "HEMATOLOGY") == ("pathology", True)
    assert image_domain("diagnostic_protocol", "unknown") == ("diagnostic_protocol", False)
    assert detect_clinical_domain("لام هماتو") == "hematology"
    assert detect_clinical_domain("اسلاید مغز استخوان") == "hematology"


@pytest.mark.parametrize("distance", [0.4, 1.4])
def test_scale_independent(distance):
    first = [dict(provider_source="FAISS", distance=distance, id=i) for i in range(11)]
    second = [dict(provider_source="ChromaDB", id=i) for i in range(10)]
    assert interleave_providers(first + second, 8) == [x for pair in zip(first[:4], second) for x in pair]
    assert interleave_providers(first + second[:1], 5) == first[:1] + second[:1] + first[1:4]
