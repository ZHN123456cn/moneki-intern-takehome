# 第二轮自检（2026-12-11 上午）

评审反馈只给了三类问题的文字描述，不给数据包。这里是**在最终代码上**重新跑一遍的凭证，
不复用 12-10 晚上的报告：代码在那之后又改了两处（见下"自检发现"），旧报告证明不了新代码。

所有改动都在仓库外的副本上做，`data/`、`knowledge_base/`、`eval/` 未动。

## 怎么跑

```bash
cd starter
.venv/Scripts/python.exe -m pytest tests -q                 # 67 passed
.venv/Scripts/python.exe -m uvicorn kbqa.server:app --port 8010
.venv/Scripts/python.exe eval/run_eval.py --base-url http://127.0.0.1:8010 \
    --questions eval/public_questions.jsonl --kb knowledge_base \
    --out reports/round2_selfcheck_1011/eval_early             # 22.00 / 22.00
.venv/Scripts/python.exe ../reports/round2_selfcheck_1011/check_swap.py    # 三类问题
.venv/Scripts/python.exe ../reports/round2_selfcheck_1011/check_refund.py  # 词面缺口
```

`check_swap.py` / `check_refund.py` 的输出各存了一份 `.txt`，改动能复现。

## 结论

| 检查项 | 结果 | 证据 |
|---|---|---|
| 全量测试 | **67 passed** | `pytest tests -q` |
| 公开评测 | **22.00 / 22.00** | `eval_early/report.md`、修复后 `../round2_after_refund_intent/` |
| 一、0 金额明细 | 6 行全部剔除；插入前后四个指标逐字段相同 | `check_swap.txt` 第一节 |
| 二、文件头 `doc_id` 写错 | 检索首条 `KB-074`；`kb_warnings` 点名不一致 | `check_swap.txt` 第二节 |
| 三、问过去某个时间 | 5 月→`KB-012`、7 月→`KB-013`（已废止后仍第一）、现在→`KB-076` | `check_swap.txt` 第三节 |
| 受保护目录 | 全历史无改动（只有初始提交 `3af4d5c` 带这些路径） | `git log --name-only -- eval data knowledge_base docs` |
| 全新 clone | `67 passed`、`22.00 / 22.00`、rebuild 台账与主仓库一致 | `../clone_check_1211/report.md` |

## 自检发现并补修的两处

### 1. 「之前的退款政策」取不到旧版（问题 11 的漏网说法）

`HISTORICAL_WORDS` 里有「之前的规定」「之前怎么」，没有「之前的 + 制度类名词」。
所以这句按今天判生效，前 5 条全是现行 `KB-013` 的三个片段，`KB-012` 一条都不在。

修复前后排名见 `check_refund.txt`：

- 修复前（`historical=False`）：`1.KB-013 2.KB-013 3.KB-013 4.KB-001 5.KB-011`
- 修复后：`1.KB-012(34.9) 2.KB-013(17.3) 3.KB-002(16.1)`

反例守住了：「8 月 1 日之前的订单能退吗」「上个月之前的营业额是多少」里的「之前」是在划时间边界，
`wants_historical` 仍为 `False`（用例 `test_previous_before_a_policy_noun_means_the_old_version`）。

### 2. 「8 月 1 日下的订单现在还能退吗」答案排第 7（问题 12）

时间那一层是对的（有「现在」，按今天判生效），坏在词面：分词只切出「能退」「退吗」，
匹配不到《退款政策 v2》的标题，目标文档从第 7 位开始。

修复是给送进检索的查询串补两个概念词（`entities.expand_query`），且只在句子里
既没有「政策/规定/期限」、也没有「金额/营业额/怎么算」这类口径词时才补。
前者已经能命中，后者要的是口径手册——公开题 R06「净营业额怎么算，退款算不算进去」
就是这一类，补词会把政策文档顶上来。

- 修复前：`1.KB-011(11.2) … 7.KB-013(5.8)`
- 修复后：`1.KB-013(20.8) 2.KB-001(16.8) 3.KB-011(14.9)`

对公开题的影响：22/22 不变，21 题答案逐字相同；只有 R01（「外卖订单多久内可以申请退款」，
gold `KB-013`）由第 2 升到第 1。逐题比对见下。

## 公开题逐题比对

`reports/round2_final/report.json`（12-10 晚）vs `reports/round2_after_refund_intent/report.json`（今天）：

```
有差异的题: ['R01']
R01 before ["KB-011", "KB-013", "KB-061", "KB-001", "KB-040"]
R01 after  ["KB-013", "KB-011", "KB-001", "KB-061", "KB-020"]
```

gold 文档从第 2 升到第 1，其余 21 题答案与引用一字未变。

## 仍然没解决的

- **知识库里没有的时间点。** 问「去年储值政策」（2025 年）时，`KB-010` 是 2026-01-01 才生效，
  按当时判生效会被整体过滤，返回的是弱相关文档。库里确实没有 2025 年的储值政策，
  我没有让它"猜一个最近版本"——那等于编答案。这类问句应该由上层说"当时没有这份规定"。
- **「8 月 1 日之前的订单能退吗」的 `as_of`。** 句子里没有"现在"，会被当 dated 处理，
  `as_of` 取 8 月 1 日。本例答案不受影响（`KB-013` 6-15 生效），但若日期落在换版前就会取错版本。
  区分"用时间定位订单"和"用时间判生效"需要读懂句子在问什么，词面规则做不到。
