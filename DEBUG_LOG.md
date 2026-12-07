# DEBUG_LOG

记录第一轮的排障过程。每个问题一条：现象 → 假设（含被排除的）→ 验证 → 根因（文件+行）→ 修复（commit）→ 回归测试（修复前为红的证据）。

## 环境与基线

- 本机：Windows，Python 3.12.4（Anaconda），未装 `uv` / `make`，用 `python -m venv` + pip 安装依赖，`make` 目标用等价的 `python -m ...` 命令执行。
- 依赖：`fastapi 0.165.2` / `uvicorn 0.55.0` / `httpx 0.29.0` / `pytest 9.2.0`。
- 重建命令（Windows 等价）：`python -m kbqa.rebuild`
- 启动命令：`python -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8000`
- 评测命令（作业包根目录）：`python eval/run_eval.py --base-url http://127.0.0.1:8000 --questions eval/public_questions.jsonl --out reports/round1_baseline`

### 初始得分（2026-12-07）

| 类别 | 得分 | 满分 |
|---|---|---|
| metrics | 2.00 | 6.00 |
| retrieval | 5.00 | 15.00 |
| health | 0.00 | 1.00 |
| **总分** | **7.00** | **22.00（31.8%）** |

- starter 自带测试：`17 passed`（与交接文档"测试全绿"一致，但公开评测只有 7/22，说明测试没有覆盖真实口径）。
- 重建输出：原始 18506 行，保留 17839 行（销售 17802 + 退款 37）；索引 25 篇文档、25 个片段。
- `/api/health` 实际返回：`kb_docs=36`、`kb_chunks=25`、`valid_sales_rows=17839`。

### 基线失败清单

| 题号 | 现象 |
|---|---|
| M01 | 6 月汇总：net_revenue 少 1635、refund_amount 为 0（期望 711）、orders 少 7、qty 少 72 |
| M02 | 7 月 S02：net_revenue 少 455、refund_amount 为 0（期望 214）、orders 少 1、qty 少 14 |
| M03 | 8 月 P21：net_revenue 少 96、orders 少 6、qty 少 6 |
| M06 | 6/12 单日：net_revenue 少 22、aov 少 0.82 |
| R01/R02/R03/R04/R05/R08/R10/R11/R13/R15 | 目标文档完全不在 top-5 |
| N01 | `kb_docs` 36（期望 35）、`valid_sales_rows` 17839（期望 18168） |

### 初步假设（待逐条验证）

- H1：`.cache/index.json` 被提交进仓库，`rebuild` 可能读取旧缓存，导致知识库文档没有被重新索引（当前索引 25 篇，知识库有 35 篇 KB 文档）。
- H2：清洗阶段没有保留/计入退款行，导致 `refund_amount` 恒为 0、汇总行数偏少。
- H3：去重规则过严（429 行被当作重复删除），把合法的同日同店同商品订单也删掉了，导致 orders/qty/net_revenue 偏少。
- H4：`kb_docs` 把 `README.md` 等无编号文件也计入（36 = 35 + 1）。
- H5：`valid_sales_rows` 的口径与 KB-001 不一致（17839 vs 18168，差 329）。

> 以上只是初始假设，验证过程和结论见下方逐条记录。

---

## 问题条目

（随修复逐条补充）
