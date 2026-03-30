---
head:
  - - meta
    - name: description
      content: OpenAPI V2 说明，草料开放平台 API 2.0，包含 Base URL、OpenAPI JSON 文档地址、典型场景入口及接口索引。
  - - meta
    - name: keywords
      content: 草料开放平台, OpenAPI V2, openapi.json, 活码API, 表单记录, 典型场景, 状态, API 2.0
---

# OpenAPI V2 说明

本文介绍草料开放平台 **API 2.0（OpenAPI V2）** 的通用约定、OpenAPI 文档地址、典型场景入口及接口索引。

## Base URL

- **Base URL**：`https://open.cli.im`
- **路径前缀**：`/api/v2/rpc/`，即完整地址形如 `https://open.cli.im/api/v2/rpc/{服务}/{方法}`。

鉴权方式见单独页面 [鉴权（OpenAPI V2）](auth.md)。

所有 V2 接口均为 **POST**，请求体为 **application/json**。

## OpenAPI JSON 文档地址

V2 的 OpenAPI 3.x 规范可通过以下地址获取，用于代码生成、接口调试或导入 Swagger/Postman 等工具：

- **地址**：`https://open.cli.im/openapi.json`

该接口不要求鉴权，可直接 GET 请求获取 JSON 文档。文档包含所有 `/api/v2/rpc/*` 接口的路径、请求体 Schema、响应及错误码说明。

MCP 接入说明见单独页面 [MCP（OpenAPI V2）](mcp.md)。

## 从哪里开始

- 首次接入：先阅读 [鉴权（OpenAPI V2）](auth.md)，确认 API Key 与请求方式
- 需要导入到 Swagger/Postman 或生成 SDK：直接使用 `https://open.cli.im/openapi.json`
- 需要按业务目标看调用顺序：阅读 [典型场景](scenarios/overview.md)
- 需要按接口逐个查字段与示例：继续查看下方“接口分类索引”

## 接口分类索引

### 活码

| 接口 | 路径 | 说明 |
|------|------|------|
| [活码列表](/openapi/v2/api/qrcodes-list) | `POST /api/v2/rpc/qrcodes/list` | 返回当前账号下的活码列表，支持时间与分页筛选 |
| [活码内容](/openapi/v2/api/qrcodes-get-content) | `POST /api/v2/rpc/qrcodes/getContent` | 根据活码 coding 或 URL 获取展示内容（元信息与字段列表） |
| [活码关联操作项列表](/openapi/v2/api/qrcodes-get-operation) | `POST /api/v2/rpc/qrcodes/getOperation` | 根据活码 coding 或 URL 获取关联的操作项元素列表（扁平化结构） |

### 模板与子码

| 接口 | 路径 | 说明 |
|------|------|------|
| [模板列表](/openapi/v2/api/templates-list) | `POST /api/v2/rpc/templates/list` | 返回当前账号下的模板（占位码）列表 |
| [模板内容](/openapi/v2/api/templates-get) | `POST /api/v2/rpc/templates/get` | 根据占位码获取模板元信息与字段定义 |
| [模板下子码列表](/openapi/v2/api/templates-list-qrcodes) | `POST /api/v2/rpc/templates/listQrcodes` | 列出指定模板下的所有子码 |
| [子码内容](/openapi/v2/api/templates-get-subcode) | `POST /api/v2/rpc/templates/getSubcode` | 根据模板与子码标识获取单个子码的展示内容 |

### 表单与记录

| 接口                                                    | 路径 | 说明 |
|-------------------------------------------------------|------|------|
| [获取表单结构](/openapi/v2/api/record/forms-get-template)   | `POST /api/v2/rpc/forms/getTemplate` | 根据表单模板 ID（tpl_id）获取表单结构定义（表单名、模板 ID、字段列表） |
| [获取单条记录](/openapi/v2/api/record/record-get-record)    | `POST /api/v2/rpc/record/getRecord` | 根据记录 ID 或记录 URL 获取单条记录详情 |
| [获取记录列表](/openapi/v2/api/record/record-get-records)   | `POST /api/v2/rpc/record/getRecords` | 根据 filters（record_template.id / qrcode.id）、关键字、筛选条件、时间、分页等获取记录列表 |
| [获取表单列表](/openapi/v2/api/record/record-get-form-list) | `POST /api/v2/rpc/record/getFormList` | 根据企业获取表单列表（list + 分页） |
| [添加记录](/openapi/v2/api/record/record-add-record)      | `POST /api/v2/rpc/record/addRecord` | 根据 code_id + tpl_id 提交一条填写记录 |
| [核销记录凭证](/openapi/v2/api/record/certificates-verify)  | `POST /api/v2/rpc/certificates/verify` | 对凭证类记录执行核销（推进下一状态或设置为指定状态） |

#### 共享参考
- [表单组件类型总览](/openapi/v2/api/record/components-field-types)：统一说明 `field_type` 的名称、分类、共性语义与命名约定；配置结构看“表单结构”，记录值结构看“获取单条记录”

### 状态

| 接口 | 路径 | 说明 |
|------|------|------|
| [状态信息](/openapi/v2/api/states-get) | `POST /api/v2/rpc/states/get` | 获取指定活码当前已设置的状态列表 |
| [状态选项列表](/openapi/v2/api/states-get-options) | `POST /api/v2/rpc/states/getOptions` | 获取活码关联的所有状态项及其可选项 |
| [修改状态](/openapi/v2/api/states-update) | `POST /api/v2/rpc/states/update` | 将指定活码的某一状态切换为目标选项 |

## 典型场景
- [查询二维码关联表单和记录](/openapi/v2/scenarios/query-qrcode-records)
- [向指定二维码下的表单提交记录](/openapi/v2/scenarios/add-record-by-qrcode)
- [Excel 批量新增记录](/openapi/v2/scenarios/bulk-import-records)
