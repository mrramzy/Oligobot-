"""Offline integration checks with tiny, locally created FAISS and BM25 indexes."""
import pytest

pytest.importorskip("faiss")
pytest.importorskip("rank_bm25")
pytest.importorskip("langchain_community")

from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.embeddings import Embeddings

from async_rag_search import FaissKnowledgeProvider


class FixedEmbeddings(Embeddings):
    def embed_query(self, text):
        return [1.0, 0.0]

    def embed_documents(self, texts):
        return [[1.0, float(i)] for i in range(len(texts))]


def test_dense_leader_reuse_and_missing_terms(tmp_path):
    model = FixedEmbeddings()
    texts = ["first passage", "second passage", "third passage"]
    index = FAISS.from_texts(texts, model)
    index.save_local(str(tmp_path))
    provider = FaissKnowledgeProvider(str(tmp_path), "index.faiss", "index.pkl", model)
    provider.bm25_retrievers = [BM25Retriever.from_texts(texts + ["other book"])]
    assert provider.stored_embeddings(texts[::-1]).tolist() == model.embed_documents(texts)[::-1]
    assert provider.stored_embeddings(["absent"]) is None
    assert [d["content"] for d in provider.search("غایب", 5)] == texts
    result = provider.search("third", 3)
    assert [d["content"] for d in result] == [texts[0], texts[2], texts[1]]
    assert result[1]["hybrid_score"] > result[0]["hybrid_score"]
    with pytest.raises(ValueError):
        provider.search_vector("x", [0.1], 3)
