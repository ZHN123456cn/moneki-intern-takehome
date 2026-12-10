"""第二轮复现用例 2：doc_id 以知识库文件名开头的编号为准。

契约开头约定：doc_id 指知识库文件名开头的编号，与文件格式无关。
文件头写错或缺失时都不能把文档挂到别的编号上。

这条还连着时间点检索：`superseded_by` 写的是文件名编号，文档挂错编号后
版本链就断了，"取当时有效的那一版"也跟着失效。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from kbqa import retriever as retriever_module
from kbqa.index import build_index
from kbqa.loader import load_knowledge_base
from kbqa.retriever import Retriever

from round2_support import TODAY, write_kb

#: conftest 的 client 夹具会把 Retriever.search 换成固定返回且不还原。
_REAL_SEARCH = retriever_module.Retriever.search


@pytest.fixture(autouse=True)
def _restore_real_search(monkeypatch):
    monkeypatch.setattr(retriever_module.Retriever, "search", _REAL_SEARCH)


def _kb(tmp_path: Path) -> Path:
    return write_kb(
        tmp_path / "kb",
        {
            "README.md": "# 目录说明\n",
            # 文件头把编号写错了：文件名才是 KB-902。
            "notices/KB-902_外卖退款临时通知.md": (
                "---\ndoc_id: KB-901\ntitle: 外卖退款临时通知\ntype: 通知\n"
                "status: 现行\neffective_from: 2026-07-01\n---\n\n"
                "外卖订单在送达后 30 天内可以申请退款。\n"
            ),
            # 文件头缺编号，靠文件名认出来。
            "policies/KB-901_退款政策_v2.md": (
                "---\ntitle: 退款政策 v2\ntype: 政策\nstatus: 现行\n"
                "effective_from: 2026-06-15\n---\n\n外卖订单 24 小时内可以退款。\n"
            ),
        },
    )


def test_doc_id_comes_from_filename_not_front_matter(tmp_path):
    documents, _ = load_knowledge_base(_kb(tmp_path))
    doc_ids = {document.doc_id for document in documents}
    assert doc_ids == {"KB-901", "KB-902"}


def test_mismatched_front_matter_is_reported(tmp_path):
    _, warnings = load_knowledge_base(_kb(tmp_path))
    joined = " ".join(warnings)
    # 三件事都要说清楚：写错的是哪个编号、以哪个为准、依据是文件名。
    assert "KB-901" in joined and "KB-902" in joined and "文件名" in joined
    # 改成按文件名取之后，两份文档不再撞号，不能再出现"重复"告警。
    assert "重复" not in joined


def test_index_keys_documents_by_filename_id(tmp_path):
    index = build_index(_kb(tmp_path))
    assert set(index.docs_meta) == {"KB-901", "KB-902"}
    assert index.docs_meta["KB-902"]["title"] == "外卖退款临时通知"


def test_txt_without_front_matter_is_not_a_warning(tmp_path):
    kb = write_kb(
        tmp_path / "kb",
        {"reference/KB-905_值班表.txt": "值班表\n\nS01 周一：早班 09:00-18:00。\n"},
    )
    documents, warnings = load_knowledge_base(kb)
    assert [document.doc_id for document in documents] == ["KB-905"]
    assert not any("不一致" in warning for warning in warnings)


def test_html_takes_doc_id_from_filename(tmp_path):
    kb = write_kb(
        tmp_path / "kb",
        {
            "notices/KB-906_门店公告.html": (
                "<html><head><title>门店公告</title></head>"
                "<body><p>S02 自 2026 年 8 月 1 日起调整营业时间。</p></body></html>"
            )
        },
    )
    documents, _ = load_knowledge_base(kb)
    assert [document.doc_id for document in documents] == ["KB-906"]


def test_miswritten_front_matter_keeps_version_chain_working(tmp_path):
    """两版的文件头都写错编号；按文件名取之后，版本链要能接上。"""
    kb = write_kb(
        tmp_path / "kb",
        {
            "policies/KB-902_退款政策_v1.md": (
                "---\ndoc_id: KB-901\ntitle: 退款政策 v1\ntype: 政策\nstatus: 已废止\n"
                "effective_from: 2025-10-01\nsuperseded_by: KB-903\n---\n\n"
                "顾客在购买后 7 天内凭小票可以申请退款，外卖订单同样适用。\n"
            ),
            "policies/KB-903_退款政策_v2.md": (
                "---\ndoc_id: KB-904\ntitle: 退款政策 v2\ntype: 政策\nstatus: 现行\n"
                "effective_from: 2026-06-15\n---\n\n"
                "外卖订单在送达后 24 小时内提出退款申请，超过 24 小时不再受理。\n"
            ),
        },
    )
    index = build_index(kb)
    assert set(index.docs_meta) == {"KB-902", "KB-903"}
    retriever = Retriever(index, TODAY)

    old = [hit.doc_id for hit in retriever.search("退款政策 外卖订单", 5, as_of=date(2026, 5, 31)).hits]
    assert "KB-902" in old and "KB-903" not in old

    current = [hit.doc_id for hit in retriever.search("退款政策 外卖订单", 5, as_of=TODAY).hits]
    assert "KB-903" in current and "KB-902" not in current
