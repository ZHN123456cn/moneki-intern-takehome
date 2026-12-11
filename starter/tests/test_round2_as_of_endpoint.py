"""第二轮复现用例 3：`POST /api/retrieve` 要按问句里的时间点取当时生效的那一版。

knowledge_base/README.md 第二节第 4 条：制度换版不删旧版，状态改为已废止，
要查"当时有效"的规定，看各版本的生效日期。

这里直接打契约规定的接口，不测内部函数：问答链路早就传了时间，
只漏了检索接口这一条路。所以断言的是接口返回，不是 `Retriever` 的参数。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from kbqa import retriever as retriever_module
from kbqa.retriever import search_scope

from round2_support import build_service, client_for, doc_ids

#: conftest 的 client 夹具会把 Retriever.search 换成固定返回且不还原。
_REAL_SEARCH = retriever_module.Retriever.search

TODAY = date(2026, 9, 1)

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
#: 六篇无关文档：排除新版之后片段仍然够 5 条，契约要求恰好给 top_k 条。
FILLER = {
    "reference/KB-92{0}_门店资料_{0}.md".format(index): (
        "---\ndoc_id: KB-92{0}\ntitle: 门店资料 {0}\ntype: 档案\n"
        "effective_from: 2025-01-01\n---\n\n本店地址与营业时间见门店公告，值班表另行发布。\n".format(index)
    )
    for index in range(1, 7)
}


@pytest.fixture(autouse=True)
def _restore_real_search(monkeypatch):
    monkeypatch.setattr(retriever_module.Retriever, "search", _REAL_SEARCH)


def _client(tmp_path: Path, monkeypatch):
    kb = dict(FILLER)
    kb["policies/KB-911_退款政策_v1.md"] = OLD
    kb["policies/KB-912_退款政策_v2.md"] = NEW
    service = build_service(tmp_path, monkeypatch, kb)
    return service, client_for(service, monkeypatch)


def _retrieve(client, query: str, top_k: int = 5) -> list[str]:
    response = client.post("/api/retrieve", json={"query": query, "top_k": top_k})
    assert response.status_code == 200
    return doc_ids(response.json()["results"])


def test_dated_question_returns_the_version_in_force_then(tmp_path, monkeypatch):
    _, client = _client(tmp_path, monkeypatch)
    results = _retrieve(client, "2026年5月的时候外卖订单的退款期限是多久")
    assert results[0] == "KB-911"
    assert "KB-912" not in results
    assert len(results) == 5


def test_dated_range_question_also_picks_the_old_version(tmp_path, monkeypatch):
    _, client = _client(tmp_path, monkeypatch)
    results = _retrieve(client, "2026年5月1日到5月31日期间外卖订单的退款政策")
    assert "KB-911" in results
    assert "KB-912" not in results


def test_current_question_returns_the_current_version(tmp_path, monkeypatch):
    _, client = _client(tmp_path, monkeypatch)
    results = _retrieve(client, "现在外卖订单多久内可以退款")
    assert "KB-912" in results
    assert "KB-911" not in results


def test_question_with_past_date_but_asking_now_uses_today(tmp_path, monkeypatch):
    """"8 月 1 日下的订单现在还能退吗"——提到过去的日期，问的却是现行规定。

    不只要"在结果里"，还要排第一：真实知识库里这句话原本命中不到《退款政策 v2》，
    排到第 7 位。小库没有干扰文档时不排名次，就测不出这个问题。
    """
    _, client = _client(tmp_path, monkeypatch)
    results = _retrieve(client, "8月1日下的订单现在还能退吗")
    assert results[0] == "KB-912"
    assert "KB-911" not in results


def test_question_without_time_matches_plain_search(tmp_path, monkeypatch):
    """不带时间的问句：行为要和现在完全一样，不能因为这次改动被重新排序。"""
    service, client = _client(tmp_path, monkeypatch)
    query = "外卖订单退款"
    expected = doc_ids([hit.as_result() for hit in service.retriever.search(query, 5).hits])
    assert _retrieve(client, query) == expected


def test_scope_of_dated_question_points_at_that_time():
    scope = search_scope("2026年5月的时候外卖订单的退款期限是多久", TODAY)
    assert scope["as_of"] == date(2026, 5, 31)
    assert scope["year"] == 2026
    assert scope["window"] == ("2026-05-01", "2026-05-31")
    assert scope["historical"] is False


def test_scope_of_undated_question_is_today_without_year():
    """没带时间就不能给年份：带了年份，标题年份不符的文档分数只剩 0.25。"""
    scope = search_scope("外卖订单多久内可以退款", TODAY)
    assert scope["as_of"] == TODAY
    assert scope["year"] is None
    assert scope["window"] is None


def test_scope_of_past_date_but_asking_now_uses_today():
    scope = search_scope("8月1日下的订单现在还能退吗", TODAY)
    assert scope["as_of"] == TODAY
    assert scope["window"] is None
