# 烘焙工艺答疑搜索验收 · 业务规格

职校烘焙教研组提交工艺问题相关性标注。按判定快照组装对照评测，以可持续的宏平均和薄弱切片检查阻断回归。

最终输出为低覆盖切片阻断的搜索发布结论。决策状态以 `result.decision` 为准，`stages` 按计算顺序保留输入与结果摘要。

## 决策阶段

### `question_judgments`

金标冻结时点只使用已作出的最新判定，并阻断同版评分矛盾。

输入字段 `judgments`（rows）、`freeze`（int）。

可复算核对项 `frozen_grades.sugar`、`query_slices.crumb`。

### `search_runs`

首屏按文档身份去重，记录每条查询的重复损耗和可对照排名。

输入字段 `frozen_grades`（obj）、`reference`（obj）、`challenger`（obj）、`top_k`（int）。

可复算核对项 `aligned_runs.candidate.crumb.ranking`、`aligned_runs.candidate.crumb.dupes`。

### `graded_metrics`

计算分级 NDCG 与标注覆盖，无正例查询单计而不计入均值。

输入字段 `frozen_grades`（obj）、`aligned_runs`（obj）、`rank_cutoff`（int）。

可复算核对项 `query_scores.crumb.candidate.ndcg`、`query_scores.salt.candidate.ndcg`。

### `workshop_slices`

按查询等权汇总各教研组差分。没有正例的组继续记录但不作为零分。

输入字段 `query_scores`（obj）、`query_slices`（obj）。

可复算核对项 `workshop_rollup.bread.coverage`、`unscored`。

### `quality_verdict`

按切片覆盖、允许退化和全局改进逐层裁决，保留所有阻断原因。

输入字段 `workshop_rollup`（obj）、`aggregate_gain`（json）、`unscored`（int）、`minimum_coverage`（int）、`minimum_gain`（num）、`max_slice_loss`（num）。

可复算核对项 `decision`、`coverage_blocks`、`unscored`。

## 单据与核对

`rows` 是由对象组成的数组，`obj` 是键值对象，`words` 是字符串数组，`ints` 是整数数组。数值须有限。快照中的后续字段由前序模块派生。

单据时点使用业务输入约定的分钟或日序，具体单位见阶段规则。运行指纹以按键排序的 UTF-8 JSON 计算 SHA-256。相同单据与策略重跑生成同一指纹。

下游动作由 `result.handoff` 记录。业务状态与请求错误分别处理。字段缺失或无效返回 422。有效单据依据模块输出给出签发、冻结、转派或保留证据的结论。
