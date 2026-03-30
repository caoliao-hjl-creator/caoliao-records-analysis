# 排障

## Python 运行时或客户端审批问题

- 优先运行 `scripts/test_connection.ps1`、`scripts/run_python.ps1`、`scripts\\run_python.cmd` 或 `scripts/run_python.sh`，不要把某台机器上的 `py.exe` / `python.exe` 绝对路径写死在指令里
- wrapper 会先看 `CAOLIAO_SKILLS_PYTHON`、`CAOLIAO_RECORDS_PYTHON`、`SKILL_PYTHON`、`PYTHON`、`PYTHON3`，再尝试当前 shell 能识别的 `python3`、`python`、`py`
- 如果客户端要求审批、沙箱放行或持久授权，优先为稳定 wrapper 前缀申请复用权限，不要为每条 `py.exe xxx.py ...` 单独申请
- 如果 wrapper 能启动但 API 返回 401 / 403，这是 Key 或权限问题；如果 wrapper 连 Python 都找不到，这是运行时问题，不要混淆
- 如果客户端只能跑当前 shell 的原生命令，再回退成该 shell 的 `python3` / `python` 直接调用 `.py` 脚本

## 路径误判或目录读取不准

- 先确认当前工作目录，再确认当前 skill 根目录；默认配置文件在当前 skill 下的 `config/config.yaml`
- 在说“没有 `config.yaml`”之前，先实际检查当前 skill 目录下的 `config/config.yaml`、`config/config.example.yaml`、`config/profile.yaml` 是否存在，不要凭目录名猜路径
- `scripts/config_loader.py` 默认把当前 skill 目录当包根目录，因此不显式传 `--config` 时，业务脚本优先读当前 skill 下的 `config/config.yaml`
- 不要臆造未经验证的绝对路径，例如 `/data/...`、`/workspace/...` 或别的客户端私有挂载路径
- 如果 `config/config.yaml` 确实缺失，但 `config/config.example.yaml` 存在，优先引用现有示例引导用户补配置，而不是在错误目录里新建模板

## API Key 未配置或还是占位值

- 常见占位值：空值、`YOUR_API_KEY`、`your-caoliao-api-key-here`
- 先打开 `config/config.yaml`，检查 `api.api_key`
- 获取或创建 API Key：`https://user.cli.im/opendata?withNav=1`
- 在 Key 修正前，不要继续尝试查询二维码、表单或记录

## API Key 无效 / 401 / 403 / 权限不足

- 当前 `api_key` 可能无效、已过期，或不属于目标企业
- 先让用户回到 `config/config.yaml` 核对并更新 `api.api_key`
- 获取或重建 API Key：`https://user.cli.im/opendata?withNav=1`
- 不要改走别的业务流程，不要继续猜测范围、表单或二维码

## 401

- API Key 无效
- `Authorization` 头缺失或格式错误

## 403

- API Key 权限不足
- 当前 Key 不属于目标企业数据范围

## 二维码图片无法识别

- 图片里没有可识别二维码
- 需要先确认图片可正常打开
- 如果是本地图片，优先检查路径是否正确
- 如果用户已经上传了图片附件，先按图片入口处理，不要直接回复“看不到任何附件”
- 如果附件没有直接暴露成文件路径或图片 URL，先通过 `run_python` wrapper 调 `scripts/find_image_candidates.py` 找最近图片候选，再把候选路径交给 `run_python` wrapper 调 `qr_decoder.py`
- 候选很多时，优先按修改时间、文件名片段、宽高过滤，不要一开始就要求用户重新上传

## 多表单冲突

- 不要默认猜测
- 先给用户列出候选 `name` + `number`
