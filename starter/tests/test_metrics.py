"""指标口径的回归测试：对应 KB-001 §4。"""

from __future__ import annotations

import sqlite3

from kbqa.tools import DataTools


def _make_tools(tmp_path) -> DataTools:
    db = tmp_path / "clean.db"
    conn = sqlite3.connect(db)
    conn.execute(
        """
        CREATE TABLE sales_clean (
            order_id TEXT, date TEXT, store_id TEXT, product_id TEXT,
            qty INTEGER, amount_cents INTEGER, payment TEXT, is_refund INTEGER
        )
        """
    )
    conn.executemany(
        "INSERT INTO sales_clean VALUES (?,?,?,?,?,?,?,?)",
        [
            # 一张订单两行明细：订单数仍按 1 单算
            ("O1", "2026-06-01", "S01", "P01", 2, 2000, "现金", 0),
            ("O1", "2026-06-01", "S01", "P02", 1, 1500, "现金", 0),
            ("O2", "2026-06-01", "S01", "P01", 2, 3000, "微信", 0),
            # 退款行：冲减营业额、单独统计退款金额、销量扣减
            ("O1", "2026-06-02", "S01", "P01", 1, -1000, "现金", 1),
        ],
    )
    conn.commit()
    conn.close()
    return DataTools(db)


def test_summary_follows_kb001(tmp_path):
    tools = _make_tools(tmp_path)
    result = tools.query_metrics("2026-06-01", "2026-06-30")
    assert result["net_revenue"] == 55.00  # 20 + 15 + 30 - 10
    assert result["refund_amount"] == 10.00
    assert result["orders"] == 2  # O1 + O2，不是明细行数 3
    assert result["qty"] == 4  # 2 + 1 + 2 - 1
    assert result["aov"] == 27.50  # 55 / 2


def test_daily_includes_refund_day(tmp_path):
    tools = _make_tools(tmp_path)
    days = tools.daily_metrics("2026-06-01", "2026-06-02")["days"]
    assert days[0] == {
        "date": "2026-06-01",
        "net_revenue": 65.00,
        "orders": 2,
        "aov": 32.50,
    }
    assert days[1] == {
        "date": "2026-06-02",
        "net_revenue": -10.00,
        "orders": 0,
        "aov": None,
    }


def test_empty_range_returns_zeros(tmp_path):
    tools = _make_tools(tmp_path)
    result = tools.query_metrics("2026-09-01", "2026-09-30")
    assert result["net_revenue"] == 0
    assert result["refund_amount"] == 0
    assert result["orders"] == 0
    assert result["qty"] == 0
    assert result["aov"] is None
