"""第二轮复现用例 3 的补充：问过去某段时间时，当时仍在用的那一版要拿得到加权。

knowledge_base/README.md 第二节第 4 条：要查「当时有效」的规定，看各版本的
生效日期。「当时有效」不等于「当时才发布」——问 2026 年 6 月的储值政策，
1 月生效、7 月才被取代的那一版才是答案，它的生效日并不在 6 月里。

原来的加权只认「生效日正好落在窗口内」，于是这段区间里发布的周报、通知反而
排在政策前面，答案被挤到第 4、第 5 条，材料一换就掉出 top_k。这里断言两条：
版本链上覆盖窗口的那一版确实被加权，与版本链无关的文档不受影响。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from kbqa import retriever as retriever_module
from kbqa.retriever import WINDOW_BOOST

from round2_support import build_service

#: conftest 的 client 夹具会把 Retriever.search 换成固定返回且不还原。
_REAL_SEARCH = retriever_module.Retriever.search

TODAY = date(2026, 9, 1)
JUNE = ("2026-06-01", "2026-06-30")

#: v1 于 2025-03 生效、2026-07 被 v2 取代：整个 6 月都在用，生效日不在 6 月里。
V1 = (
    "---\ndoc_id: KB-930\ntitle: 储值政策 v1\ntype: 政策\nstatus: 已废止\n"
    "effective_from: 2025-03-01\nsuperseded_by: KB-931\n---\n\n"
    "充 500 送 50，充 1000 送 120。储值卡余额不可退，可转赠。\n"
)
V2 = (
    "---\ndoc_id: KB-931\ntitle: 储值政策 v2\ntype: 政策\nstatus: 现行\n"
    "effective_from: 2026-07-01\n---\n\n"
    "充 500 送 30，充 1000 送 80。储值卡余额可退。\n"
)
#: 与版本链无关的档案，同样覆盖 6 月，不该因为这次改动被加权。
PLAIN = (
    "---\ndoc_id: KB-932\ntitle: 门店档案\ntype: 档案\n"
    "effective_from: 2025-01-01\n---\n\n"
    "储值卡相关问题请咨询门店值班经理。\n"
)


@pytest.fixture(autouse=True)
def _restore_real_search(monkeypatch):
    monkeypatch.setattr(retriever_module.Retriever, "search", _REAL_SEARCH)


def _retriever(tmp_path: Path, monkeypatch):
    kb = {
        "policies/KB-930_储值政策_v1.md": V1,
        "policies/KB-931_储值政策_v2.md": V2,
        "reference/KB-932_门店档案.md": PLAIN,
    }
    return build_service(tmp_path, monkeypatch, kb).retriever


def _score(retriever, query: str, doc_id: str, **kwargs) -> float:
    for hit in retriever.search(query, 5, **kwargs).hits:
        if hit.doc_id == doc_id:
            return hit.score
    raise AssertionError("检索结果里没有 %s：%s" % (doc_id, kwargs))


def test_version_in_effect_then_gets_the_boost(tmp_path, monkeypatch):
    """1 月生效、7 月被取代的那一版，问 6 月时必须拿到 WINDOW_BOOST。"""
    retriever = _retriever(tmp_path, monkeypatch)
    query = "储值政策 充 500 送多少"
    plain = _score(retriever, query, "KB-930", as_of=date(2026, 6, 30))
    timed = _score(retriever, query, "KB-930", as_of=date(2026, 6, 30), window=JUNE)
    assert timed > plain, "问 6 月时这一版应该比不问时间时更靠前"
    assert timed == pytest.approx(plain * WINDOW_BOOST, rel=0.02)


def test_next_version_is_not_boosted_for_the_old_window(tmp_path, monkeypatch):
    """7 月才生效的 v2 在问 6 月时已被排除，不该出现在结果里。"""
    retriever = _retriever(tmp_path, monkeypatch)
    results = retriever.search("储值政策 充 500 送多少", 5, as_of=date(2026, 6, 30), window=JUNE)
    assert "KB-931" not in [hit.doc_id for hit in results.hits]


def test_document_outside_the_version_chain_is_untouched(tmp_path, monkeypatch):
    """不在版本链上的文档，加权与否分数一样——改动只作用于换版场景。"""
    retriever = _retriever(tmp_path, monkeypatch)
    query = "储值卡 门店值班经理"
    plain = _score(retriever, query, "KB-932", as_of=date(2026, 6, 30))
    timed = _score(retriever, query, "KB-932", as_of=date(2026, 6, 30), window=JUNE)
    assert timed == pytest.approx(plain, rel=1e-6)
