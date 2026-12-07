"""健康检查的回归测试：kb_docs 只数真正进索引的文档。"""

from __future__ import annotations


def test_health_kb_docs_matches_index(client):
    from kbqa import server

    body = client.get("/api/health").json()
    indexed_docs = len(server.service().index.docs_meta)
    assert body["kb_docs"] == indexed_docs
