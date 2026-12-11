# 每一类先复现、后修复的凭证（2026-12-11 10:00）

要求是"每一类先自己构造用例复现，弄清楚原因再改"。做法是把仓库切回修复前的提交，
把**今天的**测试文件拷进去跑 —— 用例先红，修完再绿，这个顺序可以复验。

## 怎么复验

```bash
git worktree add --detach /tmp/before 39cd1f0        # 或 dd3f571
cd /tmp/before && git checkout 71fd27e -- starter/tests
cd starter && python -m pytest tests -q --continue-on-collection-errors
```

`--continue-on-collection-errors` 是必须的：有些用例 import 的函数在旧版本里还不存在，
pytest 遇到收集错误默认会中断，后面的文件根本不跑。

## 两个版本的结果

| 版本 | 结果 | 含义 |
|---|---|---|
| `39cd1f0`（第二轮起点，第一轮结束） | **9 failed + 3 收集错误**，34 passed | 五类的用例全部红 |
| `dd3f571`（今天上午修复前） | **3 failed + 1 收集错误**，60 passed | 只剩今天新增的两类红 |
| `71fd27e`（当前 HEAD） | **67 passed** | 全绿 |

原始输出：`before_fix_39cd1f0.txt`、`before_fix_dd3f571.txt`。

### `39cd1f0` 上红在哪

| 类别 | 红态 | 根因所在的层 |
|---|---|---|
| 0 金额明细 | `test_round2_amount_zero.py` 4 条全红：`assert 5 == 2`、`assert 4 == 1`、`{'aov': 19.0} == {'aov': 38.0}`、`KeyError: '7_zero_amount'` | 清洗层没剔，查询层也不认识 |
| 文件头 `doc_id` | `test_round2_doc_id.py` 4 条红：`{'KB-901'} == {'KB-901','KB-902'}`（两篇撞号，少一篇文档） | 加载器文件头优先 |
| 问过去某个时间 | `test_round2_as_of_endpoint.py` 收集失败：`cannot import name 'search_scope'` | 接口层没把时间传下去 |
| 「第一版/初版」 | `test_round2_old_version_phrasing.py` 收集失败：同上 | 词表只认「旧版」 |
| 「当时有效 ≠ 当时才发布」 | `test_round2_window_boost.py` 红：`assert 2.329… > 2.329…` | 加权只看生效日是否落在窗口内 |
| 「之前的 X」「还能退吗」 | `test_round2_refund_intent.py` 收集失败：`cannot import name 'expand_query'` | 今天新增，见下 |

### `dd3f571` 上红在哪（今天新增的两处）

```
FAILED test_old_version_phrasing_ranks_the_repealed_version_first[之前的退款政策怎么规定]
FAILED test_old_version_phrasing_ranks_the_repealed_version_first[原先的退款政策是什么]
FAILED test_previous_before_a_policy_noun_means_the_old_version
ERROR  test_round2_refund_intent.py   (ImportError: expand_query)
```

`3 failed, 60 passed` —— 其余 60 条在这个版本上是绿的，说明今天只动了这两处，
没有顺手改坏别的。改完 `71fd27e` 是 67 passed。

「还能退吗」那一类在小测试库里测不出（只有两篇相关文档，怎么排都是第一），
它的红态用真实知识库的排名证明：`check_refund.txt` 里"修复前（原句）"一行 ——
目标文档 `KB-013` 排第 7（5.8 分），前 6 名里 `KB-011` 靠单字 `8`/`月`/`1` 拿到 11.2 分。

## 有没有把编号、日期、数字写死

扫 `starter/kbqa/*.py`：

```
grep -rn "KB-[0-9]" *.py        → 全部出现在注释里（引用 KB-001 口径、KB-013 举例、KB-062 是 GBK）
grep -rn "[0-9]{4}-[0-9]{2}-[0-9]{2}" *.py
    config.py:12  DEFAULT_TODAY = "2026-09-01"   ← 契约 §0 规定的"今天"，允许环境变量覆盖
    其余全是注释
grep -rn "2026" *.py            → 只有上面那一行是代码，其余是注释
```

没有一处判断依赖具体文档编号、日期或数值。判断依据都在数据与元数据里：

- 0 金额：`cents == 0`，来自 KB-001 §4 的定义（`amount > 0` 是销售行、`amount < 0` 是退款行）。
- `doc_id`：`_DOC_ID.match(path.name)`，文件名里的编号。
- 当时有效：`meta["effective_from"]` 与 `superseded_by` 构成的版本链。
- 「之前的 X」：正则匹配句式，不是匹配某句话。
- 「还能退吗」：概念词表（退款/退货/能退…），补的是"退款政策 退货规则"两个通用说法，
  不含任何编号。
