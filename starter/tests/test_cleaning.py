"""清洗口径的回归测试：对应 KB-001 §3 的去重规则。"""

from __future__ import annotations

import sqlite3

from kbqa.cleaning import build_clean_db


def _make_source(tmp_path, sales_rows):
    db = tmp_path / "pos.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE stores (store_id TEXT, store_name TEXT, category TEXT, district TEXT);
        CREATE TABLE products (product_id TEXT, product_name TEXT, product_category TEXT, unit_price REAL);
        CREATE TABLE sales (order_id TEXT, date TEXT, store_id TEXT, product_id TEXT,
                            qty TEXT, amount TEXT, payment TEXT);
        """
    )
    conn.execute("INSERT INTO stores VALUES ('S01', 'Super Souper', '拉面', '上海·徐汇')")
    conn.execute("INSERT INTO products VALUES ('P01', '豚骨拉面', '主食', 38.0)")
    conn.execute("INSERT INTO products VALUES ('P02', '味增拉面', '主食', 35.0)")
    conn.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?)", sales_rows)
    conn.commit()
    conn.close()
    return db


def _clean(tmp_path, sales_rows):
    source = _make_source(tmp_path, sales_rows)
    target = tmp_path / "clean.db"
    report = build_clean_db(source, target)
    conn = sqlite3.connect(target)
    rows = conn.execute(
        "SELECT order_id, date, store_id, product_id, qty, amount_cents, payment, is_refund "
        "FROM sales_clean ORDER BY rowid"
    ).fetchall()
    conn.close()
    return report, rows


def test_multi_line_order_rows_are_all_kept(tmp_path):
    """同一订单的不同商品行都必须保留，订单数仍按 1 单算。"""
    report, rows = _clean(
        tmp_path,
        [
            ("O1", "2026-06-01", "S01", "P01", "1", "10.00", "现金"),
            ("O1", "2026-06-01", "S01", "P02", "1", "20.00", "现金"),
        ],
    )
    assert len(rows) == 2
    assert {row[3] for row in rows} == {"P01", "P02"}
    assert report.kept_sales_rows == 2
    assert report.removed["6_duplicate_row"] == 0


def test_exact_duplicate_rows_are_removed(tmp_path):
    """七个字段完全相同的行只保留 1 条。"""
    row = ("O1", "2026-06-01", "S01", "P01", "1", "10.00", "现金")
    report, rows = _clean(tmp_path, [row, row])
    assert len(rows) == 1
    assert report.removed["6_duplicate_row"] == 1


def test_refund_rows_are_kept(tmp_path):
    """退款行与原订单共用 order_id，但日期/金额不同，不能被当成重复行删掉。"""
    report, rows = _clean(
        tmp_path,
        [
            ("O2", "2026-06-01", "S01", "P01", "1", "10.00", "现金"),
            ("O2", "2026-06-02", "S01", "P01", "1", "-10.00", "现金"),
        ],
    )
    assert len(rows) == 2
    assert report.kept_sales_rows == 1
    assert report.kept_refund_rows == 1


def test_normalisation_and_recoverable_values(tmp_path):
    """大小写/空格、DD-MM-YYYY、带 ¥ 的金额都是可恢复写法，必须保留。"""
    report, rows = _clean(
        tmp_path,
        [("O3", "25-07-2026", " s01 ", " p02 ", "2", "¥30.00", " 现金 ")],
    )
    assert len(rows) == 1
    order_id, day, store_id, product_id, qty, cents, payment, is_refund = rows[0]
    assert (order_id, day, store_id, product_id, qty, cents, is_refund) == (
        "O3",
        "2026-07-25",
        "S01",
        "P02",
        2,
        3000,
        0,
    )
    assert report.removed["1_unparseable_date"] == 0
