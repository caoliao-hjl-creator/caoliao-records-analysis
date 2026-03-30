# API 映射

## 图片码入口

- `read-qr-code`
- `qrcodes/getContent`
- `qrcodes/getOperation`
- `forms/getTemplate`
- `record/getRecords`

## 表单入口

- `record/getFormList`
- `forms/getTemplate`
- `record/getRecords`

## 脚本映射

- `qr_decoder.py` -> `read-qr-code`
- `resolve_entry.py` -> `qrcodes/getContent` / `qrcodes/getOperation` / `record/getFormList` / `forms/getTemplate`
- `sync_records.py` -> `record/getRecords`
- `build_context.py` -> 本地快照统计与样本裁剪
- `field_stats.py` -> 本地快照字段聚合、填写/漏填、异常次数统计
- `summarize_scope.py` -> 本地上下文摘要
