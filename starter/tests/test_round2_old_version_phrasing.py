"""第二轮复现用例 4："第一版、初版、首版"是在问旧版。

评审反馈的主题就是"取不到当时有效的版本"。"退款政策第一版怎么规定"
是最自然的问法之一，但 `HISTORICAL_WORDS` 只认"旧版、以前、上一版"，
已废止的那一版会被整体过滤掉，返回的是现行版。

`v1` 这种写法要限定上下文：反例"v1 版本的门店列表"并不是问旧版，
放宽了会把三篇已废止文档顶到前三位。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kbqa import retriever as retriever_module
from kbqa.entities import wants_historical
from kbqa.retriever import search_scope

from round2_support import build_service, client_for, doc_ids

#: conftest 的 client 夹具会把 Retriever.search 换成固定返回且不还原。
_REAL_SEARCH = retriever_module.Retriever.search

OLD = (
    "---\ndoc_id: KB-911\ntitle: 退款政策 v1\ntype: 政策\nstatus: 已废止\n"
    "effective_from: 2025-10-01\nsuperseded_by: KB-912\n---\n\n"
    "顾客在购买后 7 天内凭小票可以申请退款，外卖订单同样适用。\n"
)
NEW = (
    "---\ndoc_id: KB-912\ntitle: 退款政策 v2\ntype: 政策\nstatus: 现行\n"
    "effective_from: 2026-06-15\n---\n\n"
    "外卖订单在送达后 24 小时内提出退款申请，超过 24 小时不再受理。\n"
)
MENU = (
    "---\ndoc_id: KB-920\ntitle: 菜单第一版\ntype: 档案\n"
    "effective_from: 2025-01-01\n---\n\n"
    "豚骨拉面 38 元，冷萃乌龙茶 12 元，紫米布丁 9 元。\n"
)
STORES = (
    "---\ndoc_id: KB-921\ntitle: 门店列表\ntype: 档案\n"
    "effective_from: 2025-01-01\n---\n\n"
    "S01 徐汇，S02 静安，S03 浦东。\n"
)

KB = {
    "policies/KB-911_退款政策_v1.md": OLD,
    "policies/KB-912_退款政策_v2.md": NEW,
    "reference/KB-920_菜单第一版.md": MENU,
    "reference/KB-921_门店列表.md": STORES,
}

#: 五种问旧版的说法，都要把已废止的那一版排到第一。
OLD_VERSION_PHRASINGS = (
    "退款政策第一版怎么规定",
    "退款政策第1版是怎么写的",
    "退款政策初版",
    "退款政策首版",
    "退款政策 v1",
    "之前的退款政策怎么规定",
    "原先的退款政策是什么",
)

#: 三种带"版"字但并不问旧版的问句，结果不能变。
NOT_HISTORICAL = (
    "第一版菜单有哪些菜",
    "v1 版本的门店列表",
    "S01 初版培训资料",
)

#: “之前”不带制度类名词时是在划时间边界，不是问旧版。
NOT_HISTORICAL_PREVIOUS = (
    "8月1日之前的订单能退吗",
    "上个月之前的营业额是多少",
)


@pytest.fixture(autouse=True)
def _restore_real_search(monkeypatch):
    monkeypatch.setattr(retriever_module.Retriever, "search", _REAL_SEARCH)


def _client(tmp_path: Path, monkeypatch):
    service = build_service(tmp_path, monkeypatch, KB)
    return service, client_for(service, monkeypatch)


def _retrieve(client, query: str, top_k: int = 5) -> list[str]:
    response = client.post("/api/retrieve", json={"query": query, "top_k": top_k})
    assert response.status_code == 200
    return doc_ids(response.json()["results"])


@pytest.mark.parametrize("query", OLD_VERSION_PHRASINGS)
def test_old_version_phrasing_ranks_the_repealed_version_first(query, tmp_path, monkeypatch):
    _, client = _client(tmp_path, monkeypatch)
    results = _retrieve(client, query)
    assert results[0] == "KB-911", "%s -> %s" % (query, results)


@pytest.mark.parametrize("query", NOT_HISTORICAL)
def test_phrasing_with_version_word_does_not_change_the_answer(query, tmp_path, monkeypatch):
    """带"版"字但不是问旧版的问句，答案不能变。

    `historical=True` 会把已废止的文档放回检索范围、并给非答案文档降权，
    凑数的空格（score 0）因此可能换人。这里比的是真正命中的片段及其顺序。
    """
    service, client = _client(tmp_path, monkeypatch)
    plain = [hit for hit in service.retriever.search(query, 5, historical=False).hits if hit.score > 0]
    scoped = [
        hit
        for hit in service.retriever.search(query, 5, **search_scope(query, service.settings.today)).hits
        if hit.score > 0
    ]
    assert [hit.doc_id for hit in scoped] == [hit.doc_id for hit in plain]
    assert _retrieve(client, query)[0] == plain[0].doc_id


def test_v1_needs_a_document_kind_context():
    # 带"政策/制度/规定"这类词时，v1 是在问旧版。
    assert wants_historical("退款政策 v1") is True
    # 只说 v1 版本的门店列表，不是在问旧版。
    assert wants_historical("v1 版本的门店列表") is False


def test_previous_before_a_policy_noun_means_the_old_version():
    """“之前的退款政策”是问旧版；“8 月 1 日之前的订单”只是划时间边界。"""
    for query in ("之前的退款政策", "原先的退款政策", "之前的外卖退款政策"):
        assert wants_historical(query) is True, query
    for query in NOT_HISTORICAL_PREVIOUS:
        assert wants_historical(query) is False, query
