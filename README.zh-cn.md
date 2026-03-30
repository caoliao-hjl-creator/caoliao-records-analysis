# 草料企业动态档案分析 Skill

[English](README.md) | 中文

一个面向草料二维码企业动态记录的 Agent Skill。它可以通过对话式 AI 帮你分析二维码或表单关联的数据，支持趋势分析、异常排查、字段统计、归档摘要和快照导出，适用于 OpenClaw、Codex、CoWork、QoderWork 等支持 Skills 的工具。

---

> [!IMPORTANT]
> 使用前请先注意：
>
> 1. `API Key` 安全：草料 OpenAPI Key 具备真实数据访问权限，请不要泄露、不要提交到公开仓库。
> 2. 结果口径：分析结果依赖你当前 API Key 可见的数据范围，企业权限不同，看到的数据也会不同。
> 3. 大数据量场景：当记录很多时，Skill 会优先同步到本地快照，再生成分析结果，而不是把全量记录直接塞进模型。

## 这是什么

`caoliao-records-analysis` 是一个专门用于分析草料企业动态记录的 Skill。你可以把它理解为一个“懂草料表单、懂二维码记录、懂统计和异常分析”的 AI 助手。

你只需要给它下面任意一种输入：

- 二维码图片
- 二维码 URL
- 表单名称
- 表单编号，例如 `D351`

它就会自动完成：

1. 检查 API Key
2. 识别输入类型
3. 解析对应表单或二维码
4. 拉取记录并生成本地快照
5. 输出统计、异常样本和结论摘要

## 可以做什么

这个 Skill 适合以下场景：

- 分析某个表单最近 7 天、30 天或指定时间范围的记录趋势
- 统计异常记录、失败记录、驳回记录和漏填情况
- 按填表人、设备、门店、班组等维度做分组统计
- 统计某个字段的空值率、高频值和异常分布
- 生成适合周报、月报、复盘或归档的摘要
- 导出快照数据用于复查和留档

## 支持哪些工具

支持能够加载 Agent Skills / Skills 的客户端或桌面工具，例如：

- OpenClaw
- Codex
- CoWork
- QoderWork

## 安装方式

### 方式一：去 ClawHub 搜索安装

访问 [ClawHub](https://clawhub.ai/) 后搜索 `caoliao-records-analysis`，按页面提示安装即可。

### 方式二：使用 `skills install`

如果你当前的 AI 桌面工具支持 `skills install`，可直接执行：

```bash
skills install caoliao-records-analysis
```

有些工具底层也兼容 ClawHub 标准安装方式：

```bash
npx clawhub@latest install caoliao-records-analysis
```

```bash
pnpm dlx clawhub@latest install caoliao-records-analysis
```

```bash
bunx clawhub@latest install caoliao-records-analysis
```

### 方式三：下载 ZIP 包手动安装

如果你所在环境不方便联网安装，也可以下载 ZIP 包后手动解压：

- `****.zip`

解压后，把整个 `caoliao-records-analysis` 目录放到本地 Skills 目录中即可。

## 快速开始

### 1. 安装 Python 依赖

在 Skill 根目录执行：

```bash
pip install -r requirements.txt
```

### 2. 配置草料 API Key

先复制配置模板：

- `config/config.example.yaml` -> `config/config.yaml`
- `config/profile.example.yaml` -> `config/profile.yaml`

然后编辑 `config/config.yaml`：

```yaml
api:
  api_key: YOUR_API_KEY
```

草料 OpenAPI Key 获取地址：

- [https://user.cli.im/opendata?withNav=1](https://user.cli.im/opendata?withNav=1)

如果你的客户端支持环境变量，也可以使用：

```bash
CAOLIAO_API_KEY=你的真实Key
```

### 3. 验证连接

Windows PowerShell：

```powershell
pwsh -File .\scripts\test_connection.ps1
```

macOS / Linux：

```bash
sh ./scripts/run_python.sh api_client.py --config ./config/config.yaml ping
```

## 常见提问方式

安装完成后，你可以直接像平时和 AI 对话一样使用：

- 分析设备巡检表单最近 30 天异常记录
- 分析表单 D4646 最近 7 天新增趋势
- 统计下上周记录的填写情况
- 分析这个码 URL 最近一个月的动态数据
- 分析这张二维码图片最近 7 天记录
- 统计按填表人姓名分组的填写/漏填情况
- 统计某个设备的异常次数
- 把最近 90 天该表单的记录整理成归档摘要

## 默认行为

- 如果你没有指定二维码或表单，默认按当前 API Key 可见的企业范围分析
- 如果你提供表单名称或表单编号，Skill 会自动识别对应表单
- `D351` 或 `d351` 会按表单编号处理，不会误当成模板 ID
- 记录很多时，Skill 会优先同步到本地快照，再生成精简统计和代表性样本

## 目录说明

```text
caoliao-records-analysis/
├── SKILL.md
├── README.md
├── README.zh-cn.md
├── requirements.txt
├── agents/
├── config/
├── scripts/
└── references/
```

## 数据保存在哪里

运行过程中，Skill 默认会把本地运行数据写到：

- `.runtime/snapshots/`
- `.runtime/logs/`

这些数据用于：

- 快照复查
- 重复分析
- 导出和归档

## 更多安装细节

如果你需要查看 OpenClaw、Codex、CoWork、QoderWork 的更具体安装方式，请继续阅读：

- [INSTALL.md](../INSTALL.md)
