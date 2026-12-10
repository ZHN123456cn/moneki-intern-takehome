"""第二轮复现用例 1：金额为 0 的明细行不该算销售行/退款行。

KB-001 §4：销售行 = 保留行中 amount > 0；退款行 = amount < 0。
amount 恰好为 0 的行两者都不是，不应计入 valid_sales_rows、订单数、销量，
也不能让某一天凭空出现订单（那样客单价会变成 0 而不是空）。

修复后的落点：清洗阶段就把它剔掉，台账记在 `7_zero_amount`。
留在清洗表里再让每条 SQL 自己过滤是不行的——读这张表的 SQL 有 8 处。
"""

from __future__ import annotations

from kbqa.cleaning import build_clean_db
from kbqa.tools import DataTools

from round2_support import write_source_db

ROWS = [
    ("O1", "2026-06-01", "S01", "P01", "2", "38.00", "现金"),   # 正常销售
    ("O2", "2026-06-01", "S01", "P01", "1", "0.00", "现金"),     # 0 元，不是销售行
    ("O3", "2026-06-02", "S01", "P01", "3", "¥0.00", "微信"),    # 0 元，不是销售行
    ("O4", "2026-06-02", "S01", "P01", "1", "0", "现金"),       # 0 元，不是销售行
    ("O5", "2026-06-03", "S01", "P01", "1", "-10.00", "现金"),   # 退款行
]


def _tools(tmp_path, rows=ROWS):
    report = build_clean_db(write_source_db(tmp_path / "pos.db", rows), tmp_path / "clean.db")
    return DataTools(tmp_path / "clean.db"), report


def test_zero_amount_rows_are_dropped_at_cleaning(tmp_path):
    tools, report = _tools(tmp_path)
    # 5 行原始明细：1 条正常销售 + 1 条退款留下，3 条 0 元剔除。
    assert report.kept_rows == 2
    assert report.removed["7_zero_amount"] == 3
    assert report.kept_sales_rows == 1
    assert report.kept_refund_rows == 1
    assert tools.valid_sales_rows() == 2


def test_zero_amount_rows_do_not_add_orders_or_qty(tmp_path):
    tools, _ = _tools(tmp_path)
    result = tools.query_metrics("2026-06-01", "2026-06-30")
    assert result["net_revenue"] == 28.00      # 38 - 10
    assert result["refund_amount"] == 10.00
    assert result["orders"] == 1               # O2/O3/O4 的订单号不算
    assert result["qty"] == 1                  # 2 - 1，0 元行的 qty 不算
    assert result["aov"] == 28.00


def test_day_with_only_zero_amount_rows_has_no_orders(tmp_path):
    tools, _ = _tools(tmp_path)
    days = tools.daily_metrics("2026-06-01", "2026-06-03")["days"]
    assert days[0] == {"date": "2026-06-01", "net_revenue": 38.00, "orders": 1, "aov": 38.00}
    # 6/2 只有 0 元明细：这一天真没有订单，客单价为空（null），不是 0。
    assert days[1] == {"date": "2026-06-02", "net_revenue": 0.00, "orders": 0, "aov": None}
    assert days[2] == {"date": "2026-06-03", "net_revenue": -10.00, "orders": 0, "aov": None}


def test_zero_amount_with_non_positive_qty_counts_as_qty_rule(tmp_path):
    """剔除顺序不变：数量先判；金额为 0 只说明它不是销售行，不改变数量违规的归类。"""
    _, report = _tools(tmp_path, ROWS + [("O6", "2026-06-04", "S01", "P01", "0", "0.00", "现金")])
    assert report.removed["3_qty_le_zero"] == 1
    assert report.removed["7_zero_amount"] == 3
