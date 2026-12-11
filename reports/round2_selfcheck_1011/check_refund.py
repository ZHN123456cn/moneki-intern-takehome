"""第二轮自检：真实知识库上的词面缺口（问题 12）。

`8月1日下的订单现在还能退吗` 的时间处理是对的（有"现在"，按今天判生效），
但送进检索的原句匹配不到《退款政策 v2》：修复前第 7，不在 top-5。
这里把"补概念词前后"的排名打印出来，作为问题 12 的复现证据。

    cd starter && python -m ../reports/... 不合适，直接：
    cd starter && ../starter/.venv/Scripts/python.exe ../reports/round2_selfcheck_1011/check_refund.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "starter"))

from kbqa.entities import expand_query, wants_historical  # noqa: E402
from kbqa.retriever import build_retriever, search_scope  # noqa: E402

TODAY = date(2026, 9, 1)
retriever = build_retriever(ROOT / "knowledge_base", ROOT / "starter/.cache/index.json", TODAY)

QUERIES = (
    "8月1日下的订单现在还能退吗",
    "这个单子还能退吗",
    "之前的退款政策",
)


def show(query: str) -> None:
    scope = search_scope(query, TODAY)
    expanded = expand_query(query)
    print("问句：%s" % query)
    print("  scope：as_of=%s year=%s window=%s historical=%s"
          % (scope["as_of"], scope["year"], scope["window"], scope["historical"]))
    for label, text in (("修复前（原句）", query), ("修复后（补概念词）", expanded)):
        if text != query:
            print("  送进检索：%s" % text)
        hits = retriever.search(text, top_k=10, **scope).hits
        ranked = " ".join(
            "%d.%s(%.1f)" % (index + 1, hit.doc_id, hit.score)
            for index, hit in enumerate(hits)
            if hit.score > 0
        )
        print("  %s %s" % (label, ranked))
    print()


def main() -> None:
    print("== 真实知识库：%s 篇文档 ==" % len(retriever.index.docs_meta))
    print()
    for query in QUERIES:
        show(query)

    # 修复前的 `wants_historical` 只认 `HISTORICAL_WORDS` 那张表（“之前的规定/之前怎么”），
    # 不认“之前的退款政策”。等价于 historical=False 走今天判生效——这里直接按那个参数跑。
    print("“之前的退款政策”按修复前的判定（historical=False）跑：")
    hits = retriever.search(
        "之前的退款政策", top_k=10, as_of=TODAY, year=None, window=None, historical=False
    ).hits
    print("  " + " ".join("%d.%s(%.1f)" % (i + 1, h.doc_id, h.score) for i, h in enumerate(hits) if h.score > 0))
    print()

    print("wants_historical：")
    for query in ("之前的退款政策", "8月1日之前的订单能退吗", "上个月之前的营业额是多少"):
        print("  %-24s %s" % (query, wants_historical(query)))


if __name__ == "__main__":
    main()
