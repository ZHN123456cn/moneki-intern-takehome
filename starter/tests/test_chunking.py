"""切块与建索引的回归测试：一篇长文档不能只剩一个片段。"""

from __future__ import annotations

from kbqa.index import build_index


def test_all_chunks_of_a_document_are_indexed(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    sections = "\n\n".join(
        "## 第%d节\n\n%s" % (index, ("这是第%d节的正文内容。" % index) * 20)
        for index in range(1, 4)
    )
    (kb / "KB-900_长文档.md").write_text(
        "---\ndoc_id: KB-900\ntitle: 长文档\ntype: 手册\n---\n\n# 长文档\n\n%s\n" % sections,
        encoding="utf-8",
    )

    index = build_index(kb)
    assert len(index.chunks) > 1
    chunk_ids = [chunk.chunk_id for chunk in index.chunks]
    assert len(chunk_ids) == len(set(chunk_ids))
    joined = "".join(chunk.source_text for chunk in index.chunks)
    assert "第1节" in joined
    assert "第3节" in joined
