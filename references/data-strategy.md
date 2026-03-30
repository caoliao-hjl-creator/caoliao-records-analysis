# 数据策略

如需了解 `manifest`、`jsonl`、`sqlite`、默认复用逻辑和会话隔离现状，请同时阅读 [snapshot-lifecycle.md](snapshot-lifecycle.md)。

## 为什么不直接把全量记录塞进上下文

- 成本高
- 容易截断
- 复用差
- 无法稳定增量分析

## V1 固定策略

- 批量拉取使用 `format=json`
- 快照落地到 `jsonl` 和 `sqlite`
- 上下文只保留聚合统计、异常样本和少量代表性记录
- 深读记录时再转换到 `format=markdown`
- 字段维度统计优先在本地快照层做，不在模型上下文里做全量遍历

## 默认优先级

1. 本地快照
2. 精简上下文
3. 字段维度聚合
4. 深读样本

## 分页口径

- 企业维度、表单维度、码维度的记录统计，分页要求完全一致：先确认是否还有下一页，再决定能不能下全量结论
- `record/getRecords` 中，`data.list` 只代表当前页记录；不要把 `len(data.list)` 当成总量。需要总数时优先看 `data.total`；需要分析全部记录时，继续使用 `data.next_page_token` 翻页到底，或直接运行 `scripts/sync_records.py`
- `scripts/sync_records.py` 会持续翻页并在 manifest 中写出 `record_count`、`page_count`、`total`。做全量分析时，优先引用 manifest 或脚本输出里的这些字段，不要自己按第一页条数估算
- `record/getFormList` 中，`data.list` 也只是当前页候选；总数看 `data.page.total`，是否还有下一页看 `data.page.current_page < data.page.last_page`
- 如果当前结论只来自第一页或单页抽样，必须明确注明"仅当前页样本"，不能写成"只有 50 条记录""只有 20 个表单"这类全量表述

## 记录结构要点

`record/getRecords` 在 `format=json` 下返回完整记录对象，适合：

- 同步到本地
- 聚合统计
- 按字段筛选
- 按字段标题提取字段值后做维度统计

`format=markdown` 适合：

- 深读单条记录
- 归档阅读
- 给模型生成细节摘要

### 字段维度统计时关注的结构

- `tpl_groups[]`
- `tpl_groups[].fields[]`
- `tpl_groups[].fields[].field_title`
- `tpl_groups[].fields[].field_type`
- `tpl_groups[].fields[].field_value`

V1 的 `field_stats.py` 会优先从这些字段中提取值；部分常用元字段也支持直接统计，例如：

- `recorder_name`
- `process_status`
- `form_name`
- `form_number`
- `qrcode_name`

结构细节请优先参考：

- `openapi/v2/api/record/record-get-records.md`
- `openapi/v2/api/record/record-get-record.md`
- `openapi/v2/api/record/forms-get-template.md`
