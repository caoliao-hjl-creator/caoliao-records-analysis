# 入口流程与分析工作流

## 通用前置：检查配置

- 任何分析前先检查当前 skill 下 `config/config.yaml` 中的 `api.api_key`
- 优先运行 `scripts/test_connection.ps1` 验证 Key；如果当前 shell 不便运行 PowerShell，再用当前 shell 对应的 `run_python` wrapper 调 `api_client.py ping`
- 占位值至少包括：空值、`YOUR_API_KEY`、`your-caoliao-api-key-here`
- 如果 Key 缺失、无效、401、403 或权限不足，先引导用户去修正 Key，不要继续做范围猜测或业务分析
- 草料 API Key 页面：`https://user.cli.im/opendata?withNav=1`
- 只有 Key 正常后，才进入入口解析、同步和分析

## 未指定范围

- 默认按当前 API Key 可见的企业范围统计
- 未指定时间范围时，默认拉取全部可见记录，不要自动限定最近 30 天或最近一个月
- 不要要求用户提供 `org_id`
- 如果用户想限定到单个表单，再让用户提供"表单名称"或"表单编号（如 `D4646`）"
- 不要追问"表单类型"

## 二维码图片

- 包括用户在对话里直接上传的二维码图片附件
- 先通过 `run_python` wrapper 调 `qr_decoder.py` 读取二维码内容
- 结果再交给 `run_python` wrapper 调 `resolve_entry.py --qrcode ...`
- 如果当前客户端没有把附件直接暴露为 shell 可读的文件路径或图片 URL，先通过 `run_python` wrapper 调 `scripts/find_image_candidates.py`，从工作区和常见临时目录里找最近的图片候选
- 可结合文件名、修改时间、尺寸过滤候选，再把候选路径传给 `run_python` wrapper 调 `qr_decoder.py`
- 不要直接回复"看不到附件"；只有确认运行环境确实拿不到图片输入时，才要求用户补充图片路径或图片 URL

## 二维码 URL 或 coding

- 直接通过 `run_python` wrapper 调 `resolve_entry.py --qrcode ...`
- 如果用户是在问"这个码的记录"但没指定表单，后续记录查询默认按 `qrcode.id` 做范围过滤，不要先逼用户选表单
- 如果用户随后指定了表单名称或表单编号，查询记录时仍要保留这个 `qrcode.id`，再额外叠加 `record_template.id`
- 只有用户明确要求单个表单视角，或字段/结构分析必须绑定模板时，才继续确认具体表单

## 表单名称

- 用 `run_python` wrapper 调 `resolve_entry.py --form-query "设备巡检"`
- 如果命中多个候选，列出 `name` + `number` 让用户选
- 如果用户只说"统计下上周记录的填写情况"，不要先要求表单信息；可以先按企业范围统计，或在确实需要限定时只追问表单名称/编号

## 表单编号

- 用 `run_python` wrapper 调 `resolve_entry.py --form-number D4646`
- 优先按编号精确匹配
- `D351`、`d351` 这类输入是表单编号 `number`，不是 `tpl_id`
- 传给脚本前应规范成大写编号，例如 `d351` -> `D351`
- 用户说"看下表单D351的提交情况"时，应先抽取 `D351`，再执行 `run_python` wrapper 调 `resolve_entry.py --form-number D351`
- 不要把 `351` 当成 `tpl_id`，也不要执行 `run_python` wrapper 调 `resolve_entry.py --tpl-id 351`

## 码入口分析工作流

1. 解码图片或直接解析码 URL / `coding`
2. 获取 `code_id`
3. 先判断用户要的是"这个码的全部记录"还是"这个码下某个表单的记录"
4. 如果用户未指定表单，直接按 `qrcode.id` 同步这个码的全部记录，不要先要求确认表单
5. 如果用户指定了表单，先解析出 `tpl_id`，再按 `qrcode.id + record_template.id` 双过滤同步记录
6. 只有用户明确要单个表单，但码下命中多个候选表单时，才要求用户确认目标表单
7. 优先直接运行 `analyze_scope.py`
8. 如果脚本输出 `partial=true` 或 `completeness.status=partial`，明确说明当前只是部分快照
9. 再输出分析结论

## 表单入口分析工作流

1. 根据名称或编号找到候选表单
2. 如果用户给的是 `D351`、`d351` 这类"字母+数字"值，按表单编号 `number` 处理，不要当成 `tpl_id`
3. 要求用户确认目标表单（单一候选时可跳过确认）
4. 优先直接运行 `analyze_scope.py`
5. 如果是字段维度统计，改用 `analyze_field.py`
6. 输出趋势、异常、归档摘要

## 字段维度分析工作流

1. 先明确统计维度字段，例如"填表人姓名""设备名称""组件内容"
2. 如果字段名称可能有歧义，先查看表单结构并让用户确认
3. 同步目标范围记录到本地快照
4. 优先通过 `run_python` wrapper 调 `analyze_field.py`
5. 如果字段冲突，脚本会返回候选路径或字段 id，此时先让用户确认，不要静默猜字段
6. 再由模型解释结果、比较差异、提炼问题

## 推荐输出结构

- 分析范围
- 关键发现
- 异常样本
- 风险或注意点
- 后续建议
