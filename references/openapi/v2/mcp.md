---
head:
  - - meta
    - name: description
      content: OpenAPI V2 的 MCP（Model Context Protocol）接入说明：服务地址、认证方式及在 Cursor、Claude Desktop 等客户端中的使用。
  - - meta
    - name: keywords
      content: OpenAPI V2, MCP, Model Context Protocol, 草料开放平台, Cursor, Claude Desktop, 认证
---

# MCP（OpenAPI V2）

草料开放平台 V2 提供 **MCP（Model Context Protocol）** 接入方式，能力与 REST 接口一致，便于在支持 MCP 的客户端（如 Cursor、Claude Desktop 等）中调用。

## 地址

- **MCP 服务地址**：`https://open.cli.im/mcp`

服务挂载在 Base URL 的 `/mcp` 路径下。具体连接方式以客户端要求的 MCP over HTTP 配置为准（如 SSE 端点等）。

## 认证

与 REST 一致，使用 **Bearer Token**。

在 MCP 客户端中配置或发起请求时，携带请求头：

```
Authorization: Bearer <你的API Key>
```

服务端会将 MCP 请求中的该 Header 转发到内部接口，因此：

- 使用的 API Key 与 [鉴权（OpenAPI V2）](auth.md) 中创建的相同
- 需具备相应接口的读/写权限
