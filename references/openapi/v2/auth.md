---
head:
  - - meta
    - name: description
      content: OpenAPI V2 鉴权说明：如何在草料开放平台 API 2.0 请求中完成鉴权，包括创建 API Key、Bearer Token 使用及多语言代码示例。
  - - meta
    - name: keywords
      content: OpenAPI V2, API鉴权, API Key, Bearer Token, 草料开放平台, 编程示例, Python, Java, PHP, curl
---

# 鉴权（OpenAPI V2）

本文说明如何在 **OpenAPI V2** 请求中完成鉴权。V2 与活码 API 鉴权方式一致，后续若有 V2 专属调整会在此文档更新。

## 创建 API Key

在使用草料开放平台 API 之前，您需要创建并获取 API Key。

**创建方式如下：**

1. [访问数据 API 页面](https://user.cli.im/opendata?withNav=1)，创建您的 API Key
2. 点击 `添加配置`，找到 `OpenAPI` 并点击 `开通`
3. 输入 API Key 的 `名称`，点击 `保存`
4. 在列表中找到新创建的配置，点击 `复制` 图标获取 Key

> 通常 API Key 的名称用于区分不同应用。

## 接口鉴权方式

OpenAPI V2 鉴权当前仅支持 **Bearer Token** 方式。

### Bearer Token

在请求头（Header）中添加 `Authorization` 字段，值为 `Bearer <API Key>`。

例如 API Key 为 `Abc123456`，则携带的 Header 为：

```
Authorization: Bearer Abc123456
```
