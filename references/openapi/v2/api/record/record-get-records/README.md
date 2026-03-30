# `record/getRecords` 配套资源

## 配套资源说明

- `./manifest.json`：列表接口的资源索引，声明 `data.list[]` 在不同 `format` 下复用 `record/getRecord` 的 item schema。
- `./examples/json/success-normal.response.json`：`format=json` 的完整成功响应示例，包含 `code`、`message`、`data.list`、`data.next_page_token`、`data.total`。

## 复用关系

`record/getRecords` 只新增列表层包装，不单独维护记录内容 schema。

- `format=json` 时，`data.list[]` 复用 `../record-get-record/schema/content-json-v1.schema.json`
- `format=json-ld` 时，`data.list[]` 复用 `../record-get-record/schema/content-jsonld-v1.schema.json`
- `format=markdown` 时，`data.list[]` 复用 `../record-get-record/schema/content-markdown-v1.schema.json`

如果需要查看单条记录的完整字段定义、组件类型映射和更多格式示例，请直接参考 `../record-get-record/` 下的资源，或阅读 `../record-get-record/README.md`。

## 脱敏说明

本目录中的示例均已做脱敏处理，包含但不限于人名、手机号、地址、坐标和真实业务链接。示例仅用于文档展示、结构说明与联调参考。
