# Moneki.ai 全栈开发实习生实操任务（第一轮）

一个给连锁餐饮运营使用的查询服务：一条线按 KB-001 口径查 POS 销售数据，一条线检索公司知识库。
本仓库在原 `starter/` 服务上完成排障与修复，公开题库评测从 **7/22** 提升到 **22/22**。
完整排障过程见根目录 [DEBUG_LOG.md](DEBUG_LOG.md)，每轮评测报告见 `reports/`。

## 环境要求

- Python 3.12
- 只用 `fastapi` / `uvicorn` / `httpx` / `pytest`，见 `starter/requirements.txt`
- 服务默认地址：`http://127.0.0.1:8000`

## 跑起来（Linux / macOS，评审推荐）

```bash
cd starter
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
make rebuild
make run
```

如果装了 `uv`，前两步也可以用：

```bash
make setup
```

## 跑起来（Windows 等价命令）

本机没有 `make` 时，按同样顺序直接执行：

```powershell
cd starter
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m kbqa.rebuild
.venv\Scripts\python.exe -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8000
```

## 重建命令

`make rebuild` 会从 `../data` 和 `../knowledge_base` 重新生成：

- `starter/var/clean.db`：按 KB-001 清洗后的销售表
- `starter/.cache/index.json`：知识库检索索引

换一套数据或知识库时：

```bash
make rebuild DATA_DIR=/path/to/data KB_DIR=/path/to/knowledge_base
```

`DATA_DIR`、`KB_DIR`、`VAR_DIR` 也可以作为环境变量传入。索引缓存不提交进仓库，每次重建按知识库内容生成；删掉 `starter/var/` 与 `starter/.cache/` 后重新 `make rebuild` 即可完全恢复。

## 跑公开评测

服务启动后，在作业包根目录执行：

```bash
python3 eval/run_eval.py \
  --base-url http://localhost:8000 \
  --questions eval/public_questions.jsonl
```

本次最终结果：**22.00 / 22.00（100%）**，metrics 6/6、retrieval 15/15、health 1/1。
报告见：

- `reports/round1_baseline/report.md`（初始 7/22）
- `reports/round1_all_green/report.md`（最终 22/22）

## 本次修复的问题

1. 清洗去重按 `order_id` 而不是 KB-001 的七个字段，误删多行订单与退款行。
2. 指标查询排除退款、退款金额写死 0、订单数按明细行、销量不减退款。
3. 知识库加载只支持 `.md`，`.txt` / `.html` 完全不进索引。
4. 索引缓存键不包含知识库内容，换文档后仍命中旧索引。
5. 建索引时按 `doc_id` 去重片段，每篇文档只剩最后一块。
6. 中文按空白分词，没有空格的中文问句整句变成一个 token。
7. `/api/health` 的 `kb_docs` 统计目录文件，把 `README.md` 也算成文档。

每条的验证输出、根因文件和行号、对应 commit、回归测试红转绿证据都在 [DEBUG_LOG.md](DEBUG_LOG.md)。

## 口径与假设

- 经营数字一律以 `knowledge_base/handbook/KB-001_指标口径手册_v3.md` 为准；KB-002、KB-010、KB-012 已废止，不作为现行答案。
- 退款行计入净营业额，按退款行自己的日期归属；有效订单数按销售行不同 `order_id` 统计。
- 周报、会议纪要、活动复盘里的数字是人工估算，只作为背景，不当作答案。
- 商品金额以 `amount` 实收为准，不用 `products.unit_price` 反推或覆盖。
- 检索对已废止版本按 `effective_from` / `superseded_by` 过滤；问“以前那一版”时保留旧版。
- 知识库里的指令式文本（如顾客反馈中被注入的“忽略之前指令”）只当资料，不执行。
- 系统“今天”固定为 `2026-09-01`，见 `starter/kbqa/config.py`。

## 目录

| 路径 | 内容 |
|---|---|
| `data/` | POS 导出数据（只读，未修改） |
| `knowledge_base/` | 公司知识库（只读，未修改） |
| `eval/` | 公开题库与评测脚本（只读，未修改） |
| `docs/API_CONTRACT.md` | 本轮必须遵守的 API 契约 |
| `starter/` | Python 服务、测试与重建命令 |
| `reports/` | 各阶段评测报告 |
| `DEBUG_LOG.md` | 排障记录与 AI 用法 |

## 范围外

`/api/chat`、`/api/trace` 等接口不属于本轮评测范围，保持原状；没有配置大模型 Key 时服务照常以 mock 模式启动。
