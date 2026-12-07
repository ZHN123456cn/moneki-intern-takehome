"""索引缓存的回归测试：知识库变了，缓存必须失效。"""

from __future__ import annotations

from kbqa.index import load_index


def _write(path, text):
    path.write_text(text, encoding="utf-8")


def test_cache_invalidates_when_kb_changes(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    _write(
        kb / "KB-900_测试.md",
        "---\ndoc_id: KB-900\ntitle: 测试文档\n---\n\n# 测试文档\n\n第一版正文。\n",
    )
    cache = tmp_path / "index.json"

    first = load_index(kb, cache)
    assert set(first.docs_meta) == {"KB-900"}

    # 新增文档后，重新加载必须能看到新文档。
    _write(
        kb / "KB-901_新增.md",
        "---\ndoc_id: KB-901\ntitle: 新增文档\n---\n\n# 新增文档\n\n新增正文。\n",
    )
    second = load_index(kb, cache)
    assert set(second.docs_meta) == {"KB-900", "KB-901"}

    # 修改已有文档后，重新加载必须读到新内容。
    _write(
        kb / "KB-900_测试.md",
        "---\ndoc_id: KB-900\ntitle: 测试文档\n---\n\n# 测试文档\n\n第二版正文。\n",
    )
    third = load_index(kb, cache)
    assert "第二版正文" in third.texts["KB-900"]
