# AI Agent Assistant

基于 [AgentScope](https://github.com/agentscope-ai/agentscope) 2.0.13 的命令行助手。模型使用 DeepSeek。一次提问走 ReAct 循环：按需调用本地工具、Skill 或高德地图 MCP，并以 `AgentResponse` 固定 JSON 返回。成功的对话自动写入 `sessions/`，之后可以按名称切换。

## 能做什么

- 四则运算，以及当前时间、星期、日期推算。这类问题必须走已注册工具。
- 按 Skill 拆解复杂任务：目标、约束、步骤、依赖。
- 查询地点经纬度和行政区。高德 MCP 默认只放行地理编码和逆地理编码。
- 多轮上下文，以及会话的自动保存、切换、重命名和删除。
- 流式或非流式回复。两种模式的最终结果都经过 Pydantic 校验。

## 环境

当前虚拟环境：

| 项 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.15.3 | 64 位，Windows / PowerShell |
| agentscope | 2.0.13 | Agent、模型、工具、Skill、MCP |
| mcp | 2.3.0 | MCP SDK，随 agentscope 锁定 |
| python-dotenv | 1.2.4 | 读取环境配置文件 |
| pydantic | 2.14.4 | `AgentResponse` 结构校验 |

`requirements.txt` 锁定了 `agentscope==2.0.13` 及其传递依赖，其中已经包含 `python-dotenv`。安装时不要手改其中的版本号。

接口以本机 2.0.13 的实际签名为准。AgentScope 1.x 文档里的类名和方法不能直接套用，当时的核对记录在 [测试与版本说明](docs/04-testing-troubleshooting.md)。

## 初始化

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 环境配置

项目使用 `.env` 系列文件管理环境变量，支持开发、测试和生产三种环境。

### 重要：必须自行配置 API Key

**使用本项目之前，必须自行申请并配置以下两个 API Key。项目不会提供默认密钥，也不能在未配置密钥的情况下正常启动。**

| 配置项 | 用途 | 是否必须 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 调用 DeepSeek 模型 | 必须 |
| `GAODE_API_KEY` | 连接高德地图 MCP | 必须 |
| `DEEPSEEK_MODEL` | 指定 DeepSeek 模型名称 | 可选，默认 `deepseek-chat` |

请自行前往对应平台申请密钥：

- DeepSeek：<https://platform.deepseek.com/>
- 高德开放平台：<https://console.amap.com/>

申请完成后，将密钥填写到本地环境配置文件中。

**请勿将真实 API Key 上传到 Git 仓库，也不要将密钥提交到代码、README 或其他公开文件中。**

### 环境配置文件

项目根目录下使用以下文件：

```text
demo/
├── .env.example                 # 环境变量模板，提交 Git
├── .env.development.local       # 本地开发环境配置
├── .env.test.local              # 本地测试环境配置
├── .env.production.local        # 本地生产环境配置
├── .gitignore
└── config/
    └── settings.py
```

其中：

- `.env.example`：环境变量模板，不包含真实密钥，可以提交 Git。
- `.env.development.local`：开发环境配置，保存开发环境 API Key。
- `.env.test.local`：测试环境配置，保存测试环境 API Key。
- `.env.production.local`：生产环境配置，保存生产环境 API Key。

后三个文件只保存在本机，不提交 Git。

### 创建环境变量模板

在项目根目录创建 `.env.example`：

```dotenv
# 当前运行环境
APP_ENV=development

# DeepSeek
DEEPSEEK_API_KEY=
DEEPSEEK_MODEL=deepseek-chat

# 高德地图
GAODE_API_KEY=
```

### 配置本地环境文件

分别创建 `.env.development.local`、`.env.test.local` 和 `.env.production.local`。

每个文件使用相同的变量结构，根据实际环境填写对应密钥。

例如 `.env.development.local`：

```dotenv
DEEPSEEK_API_KEY=填写自己的DeepSeek_API_Key
DEEPSEEK_MODEL=deepseek-chat
GAODE_API_KEY=填写自己的高德地图_API_Key
```

其他环境文件同理，填写对应环境的密钥。

**注意：上面的内容只是格式示例，不能直接使用。请务必替换成自己申请的真实 API Key。**

### 切换运行环境

通过 PowerShell 的 `APP_ENV` 环境变量指定当前运行环境。

开发环境：

```powershell
$env:APP_ENV = "development"
python main.py
```

测试环境：

```powershell
$env:APP_ENV = "test"
python main.py
```

生产环境：

```powershell
$env:APP_ENV = "production"
python main.py
```

如果没有设置 `APP_ENV`，程序默认使用 `development` 环境。

查看当前环境：

```powershell
echo $env:APP_ENV
```

恢复默认环境：

```powershell
Remove-Item Env:APP_ENV
```

PowerShell 中设置的环境变量只对当前终端会话及其启动的子进程有效。关闭终端后需要重新设置。

### 配置加载规则

`config/settings.py` 根据 `APP_ENV` 自动选择配置文件：

| APP_ENV | 加载文件 |
| --- | --- |
| `development` | `.env.development.local` |
| `test` | `.env.test.local` |
| `production` | `.env.production.local` |

配置加载规则：

1. 首先读取系统环境变量 `APP_ENV`。
2. 未设置时默认使用 `development`。
3. 根据环境名称加载对应的 `.env.{APP_ENV}.local` 文件。
4. 系统环境变量优先级高于文件中的配置，不会被本地配置文件覆盖。
5. 不支持的环境名称会直接报错。

DeepSeek 和高德地图密钥均从当前环境配置文件中读取。

未配置 `DEEPSEEK_API_KEY` 时，创建模型会报错；未配置 `GAODE_API_KEY` 时，创建 Toolkit 会报错。启动阶段就会连接高德 MCP，因此即使只是普通对话，也需要配置高德地图 API Key。

生产环境部署时，建议使用服务器环境变量、部署平台 Secret 或密钥管理服务，不要依赖本地 `.env.production.local` 文件。

### Git 忽略规则

`.gitignore` 配置如下：

```gitignore
# Python
__pycache__/
*.py[cod]
.venv/

# 环境配置
.env
.env.*
!.env.example

# 会话数据
sessions/

# 临时文件
*.tmp
```

该配置会忽略所有本地 `.env` 环境文件，但保留 `.env.example`。

`sessions/` 用于保存本机会话记录，也不会提交到 Git。

注意：如果某个 `.env` 文件之前已经被 Git 跟踪，仅添加 `.gitignore` 不会自动取消跟踪，需要执行：

```powershell
git rm --cached .env
```

该命令只取消 Git 跟踪，不会删除本地文件。

## 启动

在项目根目录执行：

```powershell
python main.py
```

启动后输入自然语言，或输入 `/help`。退出命令是 `/exit`。不带斜杠的 `exit`、`quit` 会进入普通对话。

示例：

```text
请计算 128 乘以 256
今天是几号，星期几
三天后是哪一天
帮我把「上线一个内部知识库」拆成可执行步骤
查询天安门广场的经纬度和所属行政区
```

默认流式输出：文本增量直接打印，本轮结束后再打印结构化 JSON。`/mode normal` 改为等整轮结束再给结果。

## 命令

| 命令 | 作用 |
| --- | --- |
| `/new` | 新建临时会话。不会自动保存离开前的会话 |
| `/load "名称"` | 切换到已保存会话，并重建 Agent |
| `/sessions` | 列出文件名、消息条数、session id。读不了的文件会跳过 |
| `/rename "新名称"` | 重命名当前已保存会话 |
| `/rename "旧名称" "新名称"` | 重命名指定会话 |
| `/delete "名称"` | 删除指定会话，需输入 `y` 确认 |
| `/delete` | 删除全部会话，需输入 `y` 确认，然后进入新的临时会话 |
| `/clear` | 清空当前上下文。会话已经保存时，会把清空后的状态写回原文件 |
| `/mode` | 查看当前调用模式 |
| `/mode stream` | 流式，走 `reply_stream()` |
| `/mode normal` | 非流式，走 `reply()` |
| `/help` | 打印命令说明 |
| `/exit` | 退出，并关闭 MCP 连接 |

名称含空格时使用双引号。可以省略 `.json`。只接受纯文件名：拒绝路径、Windows 保留设备名和非法字符，长度不超过 100。

## 会话

第一次成功回复后自动保存，文件名是时间戳；同一秒内重名会加序号。之后每次成功回复覆盖同一文件。失败回复不写盘。

保存的是聊天上下文（`Msg` 列表），不包括正在执行的工具任务。`/clear` 清空内存中的上下文，并保留 MCP 权限配置；它不删除磁盘文件。`/new` 直接换一个新 Agent，离开前的临时会话如果还没成功过，磁盘上不会有记录。

文件放在 `sessions/`，格式为 version `1` 的 JSON：`session_id` + `context`。写入时先落 `.tmp`，再替换目标文件。

`sessions/` 已加入 `.gitignore`，本机会话记录不会提交到 Git。

## 目录

```text
main.py                     命令行循环与自动保存
commands/                   命令解析、会话命令、调用模式
session_manager.py          会话保存、加载、重命名、列表、删除
config/settings.py          路径与环境变量
models/model_factory.py     DeepSeek 模型
agents/assistant.py         创建 Agent、MCP 授权、一次回复
tools/                      计算器、日期时间、Toolkit 与高德 MCP
prompts/system_prompt.txt   系统提示词
schemas/response.py         结构化输出
skills/                     Skill 文档，按子目录扫描
sessions/                   运行时会话文件
test/                       按模块运行的检查脚本
requirements.txt            锁定依赖
docs/                       开发实践记录原文
```

## 一次请求怎么跑

`create_assistant()` 是异步的：创建模型、读取提示词、创建 Toolkit（此时连接高德 MCP），再把 `maps_geo` 和 `maps_regeocode` 写成 ALLOW 规则，最后创建 Agent。

```python
model = DeepSeekChatModel(credential=credential, model=MODEL_NAME, stream=True)

toolkit = Toolkit(
    tools=[...],                          # FunctionTool，ALLOW，只读，可并发
    skills_or_loaders=[LocalSkillLoader(directory=SKILLS_DIR, scan_subdir=True)],
    mcps=[mcp_client],                    # HttpMCPConfig，is_stateful=False
)

agent = Agent(
    name="AI Agent Assistant",
    system_prompt=system_prompt,          # prompts/system_prompt.txt
    model=model,
    toolkit=toolkit,
    state=state,                          # 含 MCP allow_rules；加载会话时复用
    react_config=ReActConfig(max_iters=10),
)
```

`max_iters=10`：单次提问最多 10 轮推理或工具调用。流式模式消费 `reply_stream(..., yield_final_msg=True)`，只把 `TextBlockDeltaEvent` 打到终端，并用最后一条 `Msg` 读取 `structured_output`。

## 工具

计算和日期必须走对应工具。地点查询优先使用 `maps_geo`；它已经返回经纬度或行政区时，不再调用 `maps_regeocode`。

| 函数 | 作用 |
| --- | --- |
| `add` / `subtract` / `multiply` / `divide` | 四则运算；除数为 0 会失败 |
| `get_current_datetime` | 本地当前时间，含星期和时区 |
| `get_today_date` | 今天，`YYYY-MM-DD` |
| `get_weekday` | 指定日期是星期几，参数 `YYYY-MM-DD` |
| `calculate_date_after_days` | 从今天起加减天数 |
| `maps_geo` | 地址转经纬度。Agent 可直接调用 |
| `maps_regeocode` | 经纬度转行政区。Agent 可直接调用 |

高德 MCP 连接后还会发现其余地图工具（连接测试里一共 15 个）。它们保持默认的 ASK。当前命令行没有权限确认，因此 Agent 能稳定调用的是上面两个已授权工具。接入过程见 [高德 MCP 实践记录](docs/05-接入高德MCP实践记录.md)。

## Skill

`skills/` 下每个子目录一份 `SKILL.md`，启动时由 `LocalSkillLoader` 扫描。名称使用小写字母、数字和连字符。命中场景时，Agent 先用内置 `Skill` 工具读取全文，再按文档执行。

| Skill | 目录 | 何时使用 |
| --- | --- | --- |
| calculator | `skills/calculator/` | 数学计算，并选择上面的四则工具 |
| task-analyzer | `skills/task-analyzer/` | 复杂任务拆解：目标、约束、步骤、依赖 |

新增 Skill：在 `skills/<name>/SKILL.md` 写好 frontmatter（`name`、`description`）和执行规则即可，无需改注册代码。

## 返回结构

每轮普通对话都会给出 `AgentResponse`：

| 字段 | 含义 |
| --- | --- |
| `success` | 任务是否真正成功 |
| `intent` | `calculation`、`task_analysis`、`general` |
| `result` | 结果文本；失败时为空字符串 |
| `error` | 失败原因；成功时为 `null` |

`extra` 为 `forbid`，多余字段会被拒绝。工具失败时，由模型按提示词填写失败 JSON。程序抛错时，`success` 为 `false`，`intent` 为 `general`，`error` 只包含异常类型名。

这个 JSON 来自 AgentScope 在启用 `structured_schema` 后动态注册的 `GenerateStructuredOutput` 工具，内部用 `model_validate` 校验。提示词要求先给出自然语言，再调用该工具。当时的排查记录见 [MCP 与流式输出](docs/调mcp导致无法流式输出.md)。

## 测试

在项目根目录按模块运行，例如：

```powershell
python -m test.test_agent_memory
```

这样 Python 才能把项目根目录放进模块搜索路径。

## 实践记录

`docs/` 里是开发过程中的原始记录，正文保持原样：

- [01-tools-skills-prompts.md](docs/01-tools-skills-prompts.md)
- [02-model-agent-schema.md](docs/02-model-agent-schema.md)
- [03-memory-session.md](docs/03-memory-session.md)
- [04-testing-troubleshooting.md](docs/04-testing-troubleshooting.md)
- [05-接入高德MCP实践记录](docs/05-接入高德MCP实践记录.md)
- [调mcp导致无法流式输出](docs/调mcp导致无法流式输出.md)
