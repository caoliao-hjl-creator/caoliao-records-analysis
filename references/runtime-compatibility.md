# 运行兼容性

## 目标

- 让不同客户端优先走稳定 wrapper，而不是直接硬编码本机 Python 路径
- 把 PATH 差异、沙箱审批和解释器发现收敛到统一入口
- 让业务脚本只关心参数和输出，不关心当前客户端怎么找到 Python

## 优先入口

- Windows PowerShell：`scripts/test_connection.ps1` 或 `scripts/run_python.ps1`
- Windows `cmd.exe`：`scripts\\run_python.cmd`
- POSIX shell：`scripts/run_python.sh`
- 只有 wrapper 明确不可用时，才回退成当前 shell 能识别的 `python3` / `python` 直接调用 `.py`

## wrapper 用法

- 第一个参数传脚本名、文件名或绝对路径，例如 `api_client`、`api_client.py`、`resolve_entry.py`
- 其余参数原样透传给目标 Python 脚本
- 示例：`scripts/run_python.ps1 api_client.py --config <path> ping`
- 示例：`sh scripts/run_python.sh resolve_entry.py --form-number D351`

## 解释器发现顺序

- 环境变量：`CAOLIAO_SKILLS_PYTHON`、`CAOLIAO_RECORDS_PYTHON`、`SKILL_PYTHON`、`PYTHON`、`PYTHON3`
- 当前 shell 可见命令：`python3`、`python`
- Windows launcher：`py -3`
- 常见 Windows 安装目录：`%LOCALAPPDATA%\\Programs\\Python\\...`、`%ProgramFiles%\\Python*`

## 审批和沙箱

- 如果客户端会拦截外部运行时，优先为稳定 wrapper 前缀申请一次可复用授权
- 不要为 `py.exe some_script.py ...` 这种一次性完整命令逐条申请授权
- 如果客户端支持持久化规则，优先持久化 wrapper 前缀，而不是某个具体业务参数组合

## 失败判定

- wrapper 找不到 Python：运行时问题，先修解释器或审批
- wrapper 能跑、接口返回 401 / 403：API Key 无效、过期或权限不足
- wrapper 能跑、二维码解不出来：再回到图片路径、图片内容和候选筛选逻辑排查
