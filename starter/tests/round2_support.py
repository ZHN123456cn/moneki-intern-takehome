"""第二轮用例共用的夹具：造源库、造知识库、在临时目录上起一个 Service / TestClient。

三个复现用例各写一份会很啰嗦，而且容易写出不一样的"临时目录"。
这里集中一处，顺带处理两个坑：

1. `conftest.py` 的 `client` 夹具在 session 级把 `Retriever.search` 换成固定返回且不还原，
   只要它先跑，后面所有用例用的都是假检索。需要真实检索的文件自己在模块导入时留住
   真实现、再用 autouse 夹具还原（见各文件顶部 `_REAL_SEARCH`）。
2. `Settings.index_path` 固定指向 `starter/.cache/index.json`。临时知识库必须把这一项
   指到临时目录，否则测试会用测试文档覆盖仓库里的真实索引缓存。
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

#: 契约固定"今天"为 2026-09-01，测试跟着契约走。
TODAY = date(2026, 9, 1)

SALES_SCHEMA = """
CREATE TABLE stores (store_id TEXT, store_name TEXT, category TEXT, district TEXT);
CREATE TABLE products (product_id TEXT, product_name TEXT, product_category TEXT, unit_price REAL);
CREATE TABLE sales (order_id TEXT, date TEXT, store_id TEXT, product_id TEXT,
                    qty TEXT, amount TEXT, payment TEXT);
"""

DEFAULT_STORES = (("S01", "Super Souper", "拉面", "上海·徐汇"),)
DEFAULT_PRODUCTS = (("P01", "豚骨拉面", "主食", 38.0),)


def write_source_db(
    path: Path,
    rows=(),
    stores=DEFAULT_STORES,
    products=DEFAULT_PRODUCTS,
) -> Path:
    """按 KB-001 的源表结构造一个 pos.db。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SALES_SCHEMA)
        conn.executemany("INSERT INTO stores VALUES (?,?,?,?)", stores)
        conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
        conn.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?)", rows)
        conn.commit()
    finally:
        conn.close()
    return path


def write_kb_file(kb_dir: Path, name: str, text: str) -> Path:
    path = kb_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_kb(kb_dir: Path, files: dict[str, str]) -> Path:
    """`files` 的键支持 `policies/xxx.md` 这种子目录写法。"""
    kb_dir.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        write_kb_file(kb_dir, name, text)
    return kb_dir


def build_service(tmp_path: Path, monkeypatch, kb_files: dict[str, str], rows=(), today=TODAY):
    """在临时目录上起一个完整 Service：临时源库、临时知识库、临时索引缓存。"""
    from kbqa.config import Settings
    from kbqa.service import Service

    data_dir = tmp_path / "data"
    kb_dir = tmp_path / "kb"
    var_dir = tmp_path / "var"
    index_path = tmp_path / "cache" / "index.json"
    var_dir.mkdir(parents=True, exist_ok=True)

    write_source_db(data_dir / "pos.db", rows)
    write_kb(kb_dir, kb_files)

    # frozen dataclass 的实例属性改不了，改类属性；monkeypatch 会在用例结束时还原。
    monkeypatch.setattr(Settings, "index_path", property(lambda self: index_path))
    settings = Settings(
        data_dir=data_dir,
        kb_dir=kb_dir,
        var_dir=var_dir,
        today=today,
        llm_base_url="",
        llm_api_key="",
        llm_model="",
        llm_timeout=120.0,
        chat_budget=150.0,
    )
    return Service(settings)


def client_for(service, monkeypatch):
    """把这个 Service 挂到接口层上，返回 TestClient。"""
    from fastapi.testclient import TestClient

    from kbqa import server

    monkeypatch.setattr(server, "_service", service)
    return TestClient(server.app)


def doc_ids(results) -> list[str]:
    return [item["doc_id"] for item in results]
