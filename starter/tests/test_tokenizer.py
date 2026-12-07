"""中文分词的回归测试：没有空格的中文问句也要能命中。"""

from __future__ import annotations

from kbqa.index import build_index
from kbqa.tokenizer import tokenize


def test_chinese_query_is_segmented():
    tokens = tokenize("外卖订单多久内可以申请退款")
    assert "外卖" in tokens
    assert "退款" in tokens
    assert len(tokens) > 1


def test_index_scores_the_matching_document(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "KB-900_退款政策.md").write_text(
        "---\ndoc_id: KB-900\ntitle: 退款政策\n---\n\n# 退款政策\n\n"
        "外卖订单在送达后 24 小时内可以申请退款。\n",
        encoding="utf-8",
    )
    (kb / "KB-901_营业时间.md").write_text(
        "---\ndoc_id: KB-901\ntitle: 营业时间\n---\n\n# 营业时间\n\n"
        "门店标准营业时间为 10:30 到 21:30。\n",
        encoding="utf-8",
    )

    query = "外卖订单多久内可以申请退款"
    index = build_index(kb)
    scores = index.score_terms({token: 1.0 for token in tokenize(query)}, allowed=None)
    ranked = sorted(
        ((score, index.chunks[position].doc_id) for position, score in scores.items()),
        reverse=True,
    )

    assert ranked
    assert ranked[0][0] > 0
    assert ranked[0][1] == "KB-900"
