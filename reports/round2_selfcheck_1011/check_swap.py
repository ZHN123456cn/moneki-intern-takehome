"""第二轮自检：在最终代码上重跑一次"换库 + 三类问题"。

评审只给了三类问题的文字描述，不给数据。这里在仓库外复制一份 data/ 与 knowledge_base/，
按文字原样改动，再用同一套代码起服务、核对四个接口。

关键断言不是手算值，而是**插入前后完全相同**：0 元明细如果被剔除，各项指标就不会变。

    cd starter && ../starter/.venv/Scripts/python.exe ../reports/round2_selfcheck_1011/check_swap.py
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT.parent / "moneki_selfcheck_tmp"

sys.path.insert(0, str(ROOT / "starter"))

from fastapi.testclient import TestClient  # noqa: E402

from kbqa import server  # noqa: E402
from kbqa.config import Settings  # noqa: E402
from kbqa.service import Service  # noqa: E402

TODAY = date(2026, 9, 1)

ZERO_ROWS = (
    ("FZ-1", "2026-08-30", "S01", "P01", "2", "0.00", "现金"),
    ("FZ-2", "2026-08-30", "S01", "P02", "1", "¥0.00", "微信"),
    ("FZ-3", "2026-08-30", "S01", "P03", "3", "0", "支付宝"),
    ("FZ-4", "2026-04-30", "S01", "P01", "1", "0.00", "现金"),
    ("FZ-5", "2026-04-30", "S01", "P02", "2", "¥0.00", "微信"),
    ("FZ-6", "2026-04-30", "S01", "P03", "1", "0", "支付宝"),
)

AC_DOC = (
    "---\ndoc_id: KB-047\ntitle: 门店空调使用规范\ntype: 通知\n"
    "effective_from: 2026-01-01\n---\n\n夏季空调设定 26 度，冬季 20 度，闭店前 15 分钟关闭。\n"
)
NEW_REFUND = (
    "---\ndoc_id: KB-076\ntitle: 退款政策 v3\ntype: 政策\nstatus: 现行\n"
    "effective_from: 2026-08-15\n---\n\n外卖订单在送达后 48 小时内可申请退款，超过 48 小时不再受理。\n"
)


def prepare() -> tuple[Path, Path]:
    if TMP.exists():
        shutil.rmtree(TMP)
    data = TMP / "data"
    kb = TMP / "kb"
    shutil.copytree(ROOT / "data", data)
    shutil.copytree(ROOT / "knowledge_base", kb)
    (TMP / "var").mkdir(parents=True)
    return data, kb


def insert_rows(db: Path, rows) -> None:
    conn = sqlite3.connect(db)
    try:
        conn.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?)", rows)
        conn.commit()
    finally:
        conn.close()


def drop_kb_side(kb: Path) -> None:
    (kb / "notices/KB-074_门店空调使用规范.md").write_text(AC_DOC, encoding="utf-8")
    (kb / "policies/KB-076_退款政策_v3.md").write_text(NEW_REFUND, encoding="utf-8")
    old = kb / "policies/KB-013_退款政策_v2.md"
    text = old.read_text(encoding="utf-8")
    assert "status: 现行" in text
    text = text.replace("status: 现行", "status: 已废止").replace(
        "effective_from: 2026-06-15", "effective_from: 2026-06-15\nsuperseded_by: KB-076"
    )
    old.write_text(text, encoding="utf-8")


def make_service(data: Path, kb: Path, var: Path) -> Service:
    var.mkdir(parents=True, exist_ok=True)
    Settings.index_path = property(lambda self: var / "index.json")  # type: ignore[assignment]
    settings = Settings(
        data_dir=data,
        kb_dir=kb,
        var_dir=var,
        today=TODAY,
        llm_base_url="",
        llm_api_key="",
        llm_model="",
        llm_timeout=120.0,
        chat_budget=150.0,
    )
    return Service(settings)


def snapshot(service: Service) -> dict:
    server._service = service
    client = TestClient(server.app)
    out = {
        "health": client.get("/api/health").json(),
        "830": client.get("/api/metrics/summary", params={"start": "2026-08-30", "end": "2026-08-30",
                                                          "store_id": "S01"}).json(),
        "430": client.get("/api/metrics/summary", params={"start": "2026-04-30", "end": "2026-04-30",
                                                          "store_id": "S01"}).json(),
        "daily": client.get("/api/metrics/daily", params={"start": "2026-04-29", "end": "2026-05-01",
                                                          "store_id": "S01"}).json(),
    }
    return out


def retrieve(client, query: str, top_k: int = 5) -> list[str]:
    body = client.post("/api/retrieve", json={"query": query, "top_k": top_k})
    return [item["doc_id"] for item in body.json()["results"]]


def main() -> None:
    data, kb = prepare()
    before = snapshot(make_service(data, kb, TMP / "var_before"))

    insert_rows(data / "pos.db", ZERO_ROWS)
    drop_kb_side(kb)
    # 换一个干净的 var 目录：沙箱会拦截删除旧的 clean.db，重新建一遍更省事。
    service = make_service(data, kb, TMP / "var_after")
    after = snapshot(service)
    client = TestClient(server.app)

    print("== 一、0 金额明细（插入 6 行，3 种写法）==")
    cleaning = after["health"]["cleaning_report"]
    print("  raw_rows %s → %s" % (before["health"]["cleaning_report"]["raw_rows"],
                                  cleaning["raw_rows"]))
    print("  7_zero_amount = %s" % cleaning["removed"].get("7_zero_amount"))
    print("  valid_sales_rows %s → %s（必须不变）" % (before["health"]["valid_sales_rows"],
                                                     after["health"]["valid_sales_rows"]))
    for key, label in (("830", "2026-08-30 当天另有真实销售"), ("430", "2026-04-30 只有 0 元明细")):
        same = {k: before[key][k] for k in ("net_revenue", "refund_amount", "orders", "aov", "qty")}
        now = {k: after[key][k] for k in same}
        print("  %s：插入前 %s" % (label, same))
        print("  %s：插入后 %s → %s" % (label, now, "不变 ✔" if same == now else "变了 ✘"))
    print("  daily(4/29–5/1)：%s" % [
        (row["date"], row["orders"], row["aov"]) for row in after["daily"]["days"]
    ])

    print()
    print("== 二、文件头 doc_id 写错（KB-074 写成 KB-047）==")
    print("  检索“门店空调夏季设定多少度” → %s" % retrieve(client, "门店空调夏季设定多少度"))
    print("  kb_warnings：%s" % after["health"]["kb_warnings"])

    print()
    print("== 三、问过去某个时间（KB-013 已废止，现行改为 KB-076）==")
    for query in (
        "2026年5月的时候外卖订单的退款期限是多久",
        "今年7月的时候退款政策怎么规定",
        "现在退款政策怎么规定",
        "之前的退款政策",
    ):
        print("  %-28s → %s" % (query, retrieve(client, query)))

    print()
    print("== 四、健康检查与重建台账 ==")
    print(json.dumps({"kb_docs": after["health"]["kb_docs"], "kb_chunks": after["health"]["kb_chunks"],
                      "removed": cleaning["removed"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
