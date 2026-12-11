"""第二轮自检用例 5：问"还能退吗"，句子里却没有"政策"二字。

真实知识库上量过：`8月1日下的订单现在还能退吗` 的目标文档《退款政策 v2》排第 7。
时间那一层是对的（有"现在"，按今天判生效），坏在词面——分词只切出"能退""退吗"，
匹配不到标题里的"退款政策"。

修法不是给这句话写特例，是在送进检索前补两个概念词，且只在句子里
没有"政策/规定/期限"这类词时补：已经点明是哪一类条款的问句不需要兜底。
"""

from __future__ import annotations

from kbqa.entities import expand_query


def test_refund_intent_adds_policy_words():
    expanded = expand_query("8月1日下的订单现在还能退吗")
    assert "退款政策" in expanded
    assert expanded.startswith("8月1日下的订单现在还能退吗")


def test_specific_question_is_not_expanded():
    """已经点名词类的不补：多加的词会把专指的问句带偏。"""
    for query in (
        "外卖订单的退款期限是多久",
        "2026年5月的时候退款政策怎么规定",
        "退款流程要走几步",
        "退货规则在哪里写着",
    ):
        assert expand_query(query) == query, query


def test_metric_question_is_not_expanded():
    """问数据口径的不补：答案是口径手册，补“退款政策”会把政策文档顶上来。

    公开题 R06 就是这一句，答案 KB-001。
    """
    for query in (
        "净营业额怎么算，退款算不算进去",
        "退款金额怎么统计",
        "退款占营业额多少",
    ):
        assert expand_query(query) == query, query


def test_other_topics_are_not_expanded():
    for query in ("今天营业额多少", "S01 门店地址", "上次盘点差异怎么处理"):
        assert expand_query(query) == query, query
