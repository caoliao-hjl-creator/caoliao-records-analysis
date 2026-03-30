---
name: caoliao-records-analysis
description: >
  Analyze a company's Caoliao (草料) record activity through direct API calls and local snapshots,
  including QR image entry, QR URL entry, form-name entry, form-number entry, trend analysis,
  anomaly review, field-dimension statistics, and archive-ready summaries.
  Use when the user wants to: 分析表单记录、统计填写情况、二维码记录分析、异常记录排查、
  字段维度统计、归档摘要、趋势分析、填表人统计、设备异常统计、记录数据导出,
  or any task involving enterprise dynamic record data from Caoliao (草料二维码/草料活码).
---

# 草料企业档案分析

## 运行兼容性

- 优先使用 `scripts/run_python.ps1` (PowerShell) / `scripts\run_python.cmd` (cmd) / `scripts/run_python.sh` (POSIX) 作为统一 Python 入口
- `run_python` 的第一个参数传脚本名，其余原样透传
- 不要把 `python.exe`、`python3.exe`、`py.exe` 或绝对解释器路径写死在命令里
- 详细的解释器发现、审批策略和失败判定见 [runtime-compatibility.md](references/runtime-compatibility.md)

## 路径判定

- 当前 skill 根目录下有 `scripts/`、`references/`、`config/`
- 默认配置文件：`{baseDir}/config/config.yaml` 和 `{baseDir}/config/profile.yaml`
- 任何时候说"文件不存在"之前，必须先用 `Test-Path` / `Get-ChildItem` 等命令做真实路径校验
- 不要臆造 `/data/...`、`/workspace/...`、`D:\\...` 等未经验证的绝对路径

## 文档来源

- OpenAPI 说明以 `{baseDir}/references/openapi/` 下的本地副本为主
- `record/getRecords` 的最小配套阅读集合：`record-get-records.md`、`record-get-record.md`、`components-field-types.md`，以及 `record-get-record/schema/` 下的三份 schema
- 如果任务涉及字段配置或模板结构，再补读 `forms-get-template.md`

## 核心流程

1. **检查 API Key**：先确认 `config/config.yaml` 中的 `api.api_key`，再用 `scripts/test_connection.ps1` 或 `api_client.py ping` 验证。无效则只引导配置（链接 `https://user.cli.im/opendata?withNav=1`），不继续业务分析。
2. **识别入口类型**：二维码图片、二维码 URL、`coding`、表单名称、表单编号。通过 `resolve_entry.py` 得到 `code_id` / `tpl_id`。详细的入口处理流程见 [entry-flows.md](references/entry-flows.md)。
3. **确定查询范围**：遵循 [scope-rules.md](references/scope-rules.md) 中的规则决定是否附加 `record_template.id`、是否需要追问用户。核心原则：用户未指定范围时默认企业全量，不要擅自收窄。
4. **同步与分析**：范围分析用 `analyze_scope.py`，字段维度用 `analyze_field.py`，异常分析用 `analyze_anomaly.py`。分页和数据策略见 [data-strategy.md](references/data-strategy.md)。
5. **输出结论**：标注数据范围、时间范围、快照完整性。只有在需要深读少量关键记录时才使用 `format=markdown`。

## 关键约束

- 表单编号如 `D351`、`d351` 是 `number`，不是 `tpl_id`，不要把 `351` 当模板 ID
- 分页结果 `data.list` 是当前页，不得当全量；总量看 `data.total`
- `data.total > 1000` 且需要完整读取时，先告知用户成本并确认
- 部分快照（`partial=true`）不能包装成全量结论
- 用户没给时间范围时不要默认"最近 30 天"
- 完整的范围判定规则见 [scope-rules.md](references/scope-rules.md)

## 快照生命周期

- 快照按"每次同步任务"生成，不是按单条记录缓存；每次同步都会写出独立的 `manifest + raw jsonl`
- 旧快照默认保留，不会因为后续同步同一范围而自动覆盖
- 后续分析应基于某个 `manifest` 指向的 `raw jsonl`，不要把共享 `sqlite` 误当成当前分析范围的唯一真相
- 未显式传 `--manifest` 且未重新指定范围时，脚本默认会读取 `manifests_dir` 中最新的 `manifest`
- `.runtime/snapshots/` 是共享目录，不按会话隔离；不同会话若都依赖"最新 manifest"，可能误用彼此的快照
- 快照默认没有 TTL，也不会自动过期或清理；是否复用由当前 `manifest` 选择决定
- 远端记录更新后，如需最新数据应重新同步；模板结构更新后，如需最新模板快照应显式使用 `--refresh-templates`
- 多轮追问中，优先沿用本轮同步返回的 `manifest_path`；只有确认要切换范围时，才重新同步并生成新快照
- 详细机制见 [snapshot-lifecycle.md](references/snapshot-lifecycle.md)

## 优先调用的脚本

- `scripts/test_connection.ps1`：测试 API Key 是否可用
- `scripts/resolve_entry.py`：把用户输入解析成 `code_id`、`tpl_id` 或表单候选
- `scripts/analyze_scope.py`：端到端范围分析，输出快照完整性、上下文和异常概览
- `scripts/analyze_field.py`：端到端字段维度统计，模板感知字段解析
- `scripts/analyze_anomaly.py`：基于快照和模板规则做异常归因
- `scripts/find_image_candidates.py`：当附件路径不可见时扫描工作区近期图片候选
- `scripts/sync_records.py`：分页拉取记录并写入 `jsonl` + `sqlite`（调试用）
- `scripts/build_context.py`：从快照生成统计和代表性样本（调试用）
- `scripts/field_stats.py`：按字段标题或元字段做维度统计（调试用）
- `scripts/summarize_scope.py`：输出结构化摘要

## 需要时再读

- `references/entry-flows.md`：入口处理流程与分析工作流
- `references/scope-rules.md`：范围判定、分页、输出标注等防御性规则
- `references/data-strategy.md`：数据同步策略、分页口径、记录结构
- `references/snapshot-lifecycle.md`：快照产物、生命周期、复用逻辑与会话隔离现状
- `references/field-analysis.md`：字段维度分析适用场景与注意点
- `references/runtime-compatibility.md`：跨平台运行兼容性
- `references/api-mapping.md`：脚本到 API 的映射关系
- `references/common-prompts.md`：常见用户问法示例
- `references/troubleshooting.md`：排障指南
- `references/openapi/v2/api/record/record-get-records.md`
- `references/openapi/v2/api/record/record-get-record.md`
- `references/openapi/v2/api/record/components-field-types.md`
- `references/openapi/v2/api/record/forms-get-template.md`
- `references/openapi/v2/api/record/record-get-record/schema/content-json-v1.schema.json`
- `references/openapi/v2/api/record/record-get-record/schema/content-jsonld-v1.schema.json`
- `references/openapi/v2/api/record/record-get-record/schema/content-markdown-v1.schema.json`
- `references/openapi/v2/api/qrcodes-get-content.md`
- `references/openapi/v2/api/qrcodes-get-operation.md`
- `references/openapi/v2/api/record/record-get-form-list.md`
- `references/qrcode-api/read-qr-code.md`
