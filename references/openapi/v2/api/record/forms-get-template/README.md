# `forms/getTemplate` 配套资源

## 配套资源说明

- `./schema/response.schema.json`：完整接口响应 schema，覆盖成功响应与错误响应。
- `./schema/content-json-v1.schema.json`：`data.data` 的 payload schema。
- `./examples/json/`：JSON 格式的完整响应与 payload 示例。

## 示例分类

- `normal`：普通表单结构示例。
- `payload-*`：仅包含 `data.data` 的业务内容。
- `success-*.response.json`：包含 `code`、`message`、`data` 包装层的完整成功响应。

## 脱敏说明

本目录中的所有示例均已做脱敏或示例化处理，包含但不限于人名、手机号、身份证号、地址、证照信息、鉴权参数和真实业务链接。示例仅用于文档展示、结构说明与联调参考。
