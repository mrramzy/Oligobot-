from rank_fusion import fuse_search_results


def test_repeated_support_promotes_passage_without_duplicate_votes():
    a = {"content": "First result", "source": "Book", "page": 8}
    b = {"content": "Relevant in both searches", "source": "Book", "page": 9}
    c = {"content": "Top rewrite", "source": "Book", "page": 10}
    hits = fuse_search_results([[a, b, b], [], [c, b]])
    assert [r["page"] for r in hits] == [9, 8, 10]
    assert hits[0]["query_ranks"] == {0: 2, 2: 2}
    assert "query_ranks" not in b


def test_identical_text_from_distinct_editions_retains_both_citations():
    a = {"content": "Same excerpt", "source": "Book", "page": 9, "edition": "1"}
    b = {**a, "edition": "2"}
    assert [r["edition"] for r in fuse_search_results([[a], [b]])] == ["1", "2"]
