"""知识库加载的回归测试：md、txt、html 都要能进索引。"""

from __future__ import annotations

from kbqa.loader import load_knowledge_base


def _write(path, text, encoding="utf-8"):
    path.write_bytes(text.encode(encoding))


def test_loads_md_txt_and_html(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    _write(
        kb / "KB-900_测试手册.md",
        "---\ndoc_id: KB-900\ntitle: 测试手册\ntype: 手册\n---\n\n# 测试手册\n\n正文。\n",
    )
    _write(
        kb / "KB-901_旧OA导出.txt",
        "标题：营业时间调整通知\n正文：自 2026 年 8 月 15 日起，周五延长营业至 23:00。\n",
        encoding="gb18030",
    )
    _write(
        kb / "KB-902_常见问题.html",
        "<html><head><title>常见问题</title><style>.x{}</style></head>"
        "<body><h1>常见问题</h1><p>发票在小程序里自助开具。</p></body></html>",
    )
    _write(kb / "README.md", "# 目录说明\n\n这不是知识库文档。\n")

    documents, warnings = load_knowledge_base(kb)
    by_id = {document.doc_id: document for document in documents}

    assert set(by_id) == {"KB-900", "KB-901", "KB-902"}
    assert by_id["KB-901"].fmt == "txt"
    assert "营业时间调整" in by_id["KB-901"].text
    assert by_id["KB-902"].fmt == "html"
    assert "发票在小程序里自助开具" in by_id["KB-902"].text
    assert any("README.md" in warning for warning in warnings)
