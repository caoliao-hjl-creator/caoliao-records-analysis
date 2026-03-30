# `record/getRecord` 配套资源

## 配套资源说明

- `./schema/response.schema.json`：完整接口响应 schema，覆盖 `json`、`json-ld`、`markdown` 三种成功响应，以及错误响应。
- `./schema/content-json-v1.schema.json`：`format=json` 时 `data.data` 的 payload schema。
- `./schema/content-jsonld-v1.schema.json`：`format=json-ld` 时 `data.data` 的 payload schema。
- `./schema/content-markdown-v1.schema.json`：`format=markdown` 时 `data.data` 的 payload schema。
- `./examples/json/`：JSON 格式的完整响应与 payload 示例。
- `./examples/jsonld/`：JSON-LD 格式的完整响应与 payload 示例。
- `./examples/markdown/`：Markdown 格式的完整响应与 payload 示例。

## 示例分类

- `normal`：普通记录示例。
- `child-qrcode-edit`：子码编辑记录示例。
- `payload-*`：仅包含 `data.data` 的业务内容。
- `success-*.response.json`：包含 `code`、`message`、`data` 包装层的完整成功响应。

## 脱敏说明

本目录中的所有示例均已做脱敏处理，包含但不限于人名、手机号、身份证号、地址、坐标、鉴权参数和真实业务链接。示例仅用于文档展示、结构说明与联调参考。
