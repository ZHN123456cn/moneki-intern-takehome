# Moneki.ai 全栈开发实习生实操任务

一个给连锁餐饮运营使用的查询服务：一条线按 KB-001 口径查 POS 销售数据，一条线检索公司知识库。
本仓库在原 `starter/` 服务上完成排障与修复。

- **第一轮（48 小时）**：公开题库评测从 **7/22** 提升到 **22/22**，7 处根因逐条修复。
- **第二轮（24 小时）**：换一套数据与知识库后，补掉公开题覆盖不到的问题——0 金额明细被计入销售行与有效订单、
  `doc_id` 取文件头而不是文件名、`/api/retrieve` 不按问句里的时间点选版本、「当时有效」被实现成「当时才发布」、
  「第一版 / 初版 / 之前的」没被认成问旧版、问「还能退吗」时词面匹配不到退款政策。
  公开评测仍是 **22/22**，测试从 30 条增加到 67 条；另用一套自建的数据与知识库核对四个接口等于手算值。

完整排障过程见根目录 [DEBUG_LOG.md](DEBUG_LOG.md)，两轮学到的东西见 [LEARNING.md](LEARNING.md)，
每轮评测报告见 `reports/`。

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

- 第一轮：`reports/round1_baseline/report.md`（初始 7/22）、`reports/round1_all_green/report.md`（22/22）
- 第二轮：`reports/round2_baseline/report.md`（22/22 基线），四处修复各一份
  （`round2_after_zero_amount` / `round2_after_doc_id` / `round2_after_as_of` / `round2_after_old_version`），
  以及换库验证后在公开库上重建复跑的 `reports/round2_final/report.md`

## 本次修复的问题

第一轮（公开题 7/22 → 22/22）：

1. 清洗去重按 `order_id` 而不是 KB-001 的七个字段，误删多行订单与退款行。
2. 指标查询排除退款、退款金额写死 0、订单数按明细行、销量不减退款。
3. 知识库加载只支持 `.md`，`.txt` / `.html` 完全不进索引。
4. 索引缓存键不包含知识库内容，换文档后仍命中旧索引。
5. 建索引时按 `doc_id` 去重片段，每篇文档只剩最后一块。
6. 中文按空白分词，没有空格的中文问句整句变成一个 token。
7. `/api/health` 的 `kb_docs` 统计目录文件，把 `README.md` 也算成文档。

第二轮（换数据、换知识库后暴露的问题）：

8. 金额恰好为 0 的明细行被当成销售行：进 `valid_sales_rows`、订单数、销量，客单价被摊薄。改为清洗阶段剔到 `7_zero_amount`。
9. `doc_id` 优先取文件头的值，与文件名编号不一致时文档被挂错号，版本链跟着断开。改为只按文件名编号取，不一致时进 `kb_warnings`。
10. `/api/retrieve` 从不解析问句里的时间，一律按"今天"判生效，问"2026 年 5 月的规定"返回的是现行版。改为按问句时间点选当时有效的版本。
11. "第一版、初版、首版"没被认成问旧版，旧版被过滤掉。词表补上这类说法，`v1` 则要求同时出现政策类名词。

每条的验证输出、根因文件和行号、对应 commit、回归测试红转绿证据都在 [DEBUG_LOG.md](DEBUG_LOG.md)。

## 口径与假设

- 经营数字一律以 `knowledge_base/handbook/KB-001_指标口径手册_v3.md` 为准；KB-002、KB-010、KB-012 已废止，不作为现行答案。
- 退款行计入净营业额，按退款行自己的日期归属；有效订单数按销售行不同 `order_id` 统计。
- 金额恰好为 0 的明细行既不是销售行也不是退款行（KB-001 §4：销售行 `amount > 0`、退款行 `amount < 0`），清洗阶段直接剔除，台账记 `7_zero_amount`。
- `doc_id` 一律取知识库文件名开头的编号（契约 §0）；文件头写了 `doc_id` 且不一致时只告警，不影响编号。
- 带日期的检索问句按"当时有效"选版本：问"2026 年 5 月的规定"返回 2026-05-31 当时在效的那一版。同一句里提到过去的日期、问的却是现行规定（"8 月 1 日下的订单现在还能退吗"）仍按今天判。
- 周报、会议纪要、活动复盘里的数字是人工估算，只作为背景，不当作答案。
- 商品金额以 `amount` 实收为准，不用 `products.unit_price` 反推或覆盖。
- 检索对已废止版本按 `effective_from` / `superseded_by` 过滤；问“以前那一版”（含"第一版、初版、首版"）时保留旧版。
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
| `reports/` | 各阶段评测报告；`round2_swap_check/` 是换库验证 |
| `DEBUG_LOG.md` | 排障记录与 AI 用法 |
| `LEARNING.md` | 两轮下来的复盘：学会了什么、判断错在哪、下一步做什么 |

## 范围外

`/api/chat`、`/api/trace` 等接口不属于本轮评测范围，保持原状；没有配置大模型 Key 时服务照常以 mock 模式启动。
