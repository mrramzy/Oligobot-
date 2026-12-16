# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from citation_manager import CitationManager


def test_init():
    cm = CitationManager()
    assert cm is not None


def test_normalize_visual_terms():
    result = CitationManager._normalize_visual_terms("See Figure 3 and Table 1.2")
    assert "تصویر" in result
    assert "جدول" in result


def test_get_display_name():
    cm = CitationManager()
    result = cm.get_display_name("henry", "fa")
    assert isinstance(result, str)
    assert len(result) > 0


def test_paginated_citations_use_source_page_and_visual_metadata(tmp_path):
    cm = CitationManager(tmp_path / "missing-aliases.json")
    docs = [
        {"source": "Clinical Atlas", "page": "54", "visuals": "FIGURE 5.13"},
        {"metadata": {"source": "Clinical Atlas", "page": 55, "visuals": "TABLE 5.13"}},
    ]
    answer = (
        "یافته (Clinical Atlas، صفحه ۵۴، جدول ۵.۱۳). "
        "همان شماره (Clinical Atlas، صفحه ۵۵، شکل ۵.۱۳). "
        "ارجاع اشتباه (Clinical Atlas، صفحه 62)."
    )
    result = cm.format_answer_with_citations(docs, answer)
    assert "(Clinical Atlas، صفحه ۵۴، تصویر ۵.۱۳)" in result
    assert "(Clinical Atlas، صفحه ۵۵، جدول ۵.۱۳)" in result
    assert "صفحه 62" not in result


def test_paginated_citation_ambiguous_visual_keeps_page(tmp_path):
    cm = CitationManager(tmp_path / "missing-aliases.json")
    docs = [{"source": "Atlas", "page": 54, "visuals": "FIGURE 5.13, TABLE 5.13"}]
    assert cm.format_answer_with_citations(
        docs, "(Atlas، صفحه 54، جدول 5.13)"
    ) == "(Atlas، صفحه 54)"
