# 快照生命周期

本文说明 `caoliao-records-analysis` 中本地快照的组成、生成方式、复用逻辑，以及会话隔离和远端更新的当前行为。

## 快照产物

一次记录同步通常会产出四类本地数据：

- `manifest`：本次同步的索引文件，记录范围、完整性、原始数据路径和模板快照信息
- `raw jsonl`：原始记录快照，一行一条记录，适合顺序读取和复查
- `sqlite`：共享的规范化记录库，保存常用元字段和 `raw_json`
- `template snapshot`：按 `tpl_id` 存储的表单模板快照

它们的关系如下：

- `manifest` 指向本次同步对应的 `raw jsonl`
- 大多数分析脚本先读 `manifest`，再按 `raw_jsonl_path` 读取记录
- `sqlite` 是共享索引层，不等同于当前分析范围
- `template snapshot` 用于字段解析、异常规则和模板感知统计

## 生成时机

- 每次调用 `sync_records_to_snapshot()`，都会生成新的 `run_id`
- 同步结果会写出新的 `manifest` 和新的 `raw jsonl`
- 即使范围相同，也不会自动覆盖旧快照
- 旧快照默认保留，便于复查、导出和回溯

换句话说，快照粒度是"一次同步任务"，不是"单条记录缓存"。

## Manifest 是什么

`manifest` 是这次快照的索引文件和口径说明，通常包含：

- `run_id`
- `created_at`
- `entry`
- `scope`
- `record_count`
- `page_count`
- `total`
- `partial`
- `completeness`
- `template_snapshots`
- `warnings`
- `raw_jsonl_path`
- `sqlite_path`

后续分析脚本应优先围绕 `manifest` 工作，而不是自己猜当前要读哪份快照。

## 默认复用逻辑

- 如果脚本显式传入 `--manifest`，则复用指定快照
- 如果脚本重新给出新的查询范围，通常会重新同步并生成新快照
- 如果既没有显式传 `--manifest`，也没有重新指定范围，脚本默认会读取 `manifests_dir` 中最新的 `manifest`

这里的"最新"是按文件修改时间判定，不按会话、线程或用户上下文判定。

## 会话隔离现状

当前实现没有按会话隔离快照：

- `.runtime/snapshots/` 是共享目录
- 不同会话生成的 `manifest`、`jsonl` 和模板快照都写入同一套目录
- 每次同步的 `run_id` 唯一，因此不同同步结果不会直接互相覆盖

需要注意的风险点是：

- 如果后续分析依赖显式的 `manifest_path`，通常不会串
- 如果后续分析只是默认读取"最新 manifest"，则可能取到别的会话刚生成的快照

因此，多轮追问里应尽量沿用本轮同步返回的 `manifest_path`。

## 过期与清理

当前实现没有内建的 TTL、自动过期或自动清理机制：

- 快照文件不会因时间流逝自动失效
- 模板快照默认也不会自动刷新
- 旧快照是否保留，取决于本地文件管理，而不是程序内的生命周期规则

因此，"是否继续使用某份快照"取决于当前显式或隐式选择了哪份 `manifest`，而不是它是否过期。

## 远端记录更新后怎么办

远端记录变化不会自动刷新本地旧快照：

- 已生成的旧 `manifest` 和旧 `raw jsonl` 仍然代表旧视图
- 如需看到最新记录，应重新同步并生成新的快照
- 如果远端变化的是模板结构，且需要最新模板快照，应显式使用 `--refresh-templates`

重新同步不会删除旧快照，而是新增一份新的快照产物。

## SQLite 的特殊行为

`sqlite` 是共享库，不是单次快照独占文件：

- 不同同步任务会把记录写进同一个 `records.sqlite`
- 记录以 `record_id` 为主键做 upsert
- 同一条记录再次同步时，会更新库中的对应行
- 已存在于历史同步中的旧行不会因新快照范围缩小而自动删除

因此：

- `sqlite` 更适合做共享索引、留档和后续扩展
- 当前分析口径仍应以 `manifest` 指向的 `raw jsonl` 为准

## 推荐实践

- 多轮追问中，优先复用本轮同步返回的 `manifest_path`
- 用户切换统计范围时，重新同步，生成新的快照
- 需要全量结论前，先检查 `partial`、`has_more`、`max_pages_reached` 和 `completeness.status`
- 需要最新记录时，不要假设旧快照会自动更新
- 需要最新模板结构时，不要假设旧模板快照会自动刷新
- 如果问题需要引用旧分析结果和新分析结果，明确区分两份 `manifest`
