# AgentScope AI Agent Assistant

基于 AgentScope 2.0.13 和 DeepSeek 的命令行智能体。一次提问走 ReAct 循环：按需要调用本地工具、Skill 或高德地图 MCP，并以 `AgentResponse` 固定结构返回。成功的对话可以写入 `sessions/`，之后按名称切换。

当前入口和命令的实际状态：

- `agents/assistant.py` 里的 `create_assistant()`、`run_assistant()` 是创建 Agent 和执行一次提问的函数。
- `commands/` 里的命令函数已经实现，包括会话切换和流式 / 非流式切换。
- `main.py` 现在是一份较早的 `CustomAgent` 类，里面没有读取用户输入的循环，也没有调用这些命令。
- 因此现在执行 `python main.py` 不会进入对话，也不能在终端里输入 `/new`。
- 带预处理和回复检查的自定义智能体在 `agents/custom_agent.py`。通过 `create_assistant(agent_class=CustomAgent)` 创建。

## 文档

复盘按搭建顺序分成五篇，放在 `docs/`。每篇开头是该模块的流程，后面是当时的实现、问题、AgentScope 2.0.13 源码和测试输出。

| 文档 | 内容 |
|---|---|
| [01 基础对话与工具调用](docs/01-basic-conversation.md) | 计算器、日期时间、Skill、Prompt、结构化输出、DeepSeek |
| [02 状态持久化](docs/02-persistent-state.md) | `AgentState`、消息序列化、会话文件、命令 |
| [03 流式输出](docs/03-streaming-output.md) | `reply` 与 `reply_stream`、事件、结构化输出下的文本增量 |
| [04 MCP 接入](docs/04-mcp-integration.md) | 高德地图 MCP、工具注册、调用权限 |
| [05 自定义智能体](docs/05-custom-agent.md) | 继承 `Agent`、输入预处理、回复后处理 |

## 运行前要准备的密钥

两把密钥都要有，否则创建模型和 Toolkit 时会直接报错。

| 变量 | 用途 | 申请入口 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 调用 DeepSeek | [API Keys](https://platform.deepseek.com/api_keys) |
| `GAODE_API_KEY` | 高德地图 MCP 的 URL 参数 | [高德控制台](https://console.amap.com/) ，说明见 [高德 MCP 文档](https://lbs.gaode.com/api/mcp-server/create-project-and-key) |

模型名称默认 `deepseek-chat`，可用 `DEEPSEEK_MODEL` 覆盖。接口说明见 [DeepSeek API 文档](https://api-docs.deepseek.com/)。

把项目根目录的 `.env.example` 复制成下面三个文件之一，再填入密钥。`.env.example` 本身不会被加载。

| `APP_ENV` | 读取的文件 |
|---|---|
| `development`（默认） | `.env.development.local` |
| `test` | `.env.test.local` |
| `production` | `.env.production.local` |

`.env.example` 的字段：

```dotenv
APP_ENV=development
DEEPSEEK_API_KEY=
DEEPSEEK_MODEL=deepseek-chat
GAODE_API_KEY=
```

`APP_ENV` 在加载 dotenv 之前读取。切换环境要在启动 Python 之前设置。PowerShell：

```powershell
$env:APP_ENV = "test"
```

此时读取 `.env.test.local`。未设置时就是 `development`。取值只能是 `development`、`test`、`production`。

`.gitignore` 忽略 `.env` 和 `.env.*`，并保留 `.env.example`。真实密钥不要写入仓库。

## 技术栈

搭建环境时安装并核对过的版本是 Python 3.12.16。AgentScope 文档要求 Python 3.10 及以上。

| 技术 | 版本 | 作用 |
|---|---|---|
| Python | 3.12.16 | 运行环境 |
| AgentScope | 2.0.13 | Agent、Toolkit、状态、MCP 客户端 |
| Pydantic | 2.14.4 | `AgentResponse` 校验 |
| mcp | 2.3.0 | MCP 协议库，由 AgentScope 带入 |
| python-dotenv | 1.2.4 | 按环境加载配置文件 |
| aiohttp | 3.14.5 | 异步 HTTP |
| DeepSeek | 配置项默认 `deepseek-chat` | 对话模型，类名 `DeepSeekChatModel` |

其余传递依赖以 `requirements.txt` 为准。

## 安装与虚拟环境

在项目根目录执行。

创建虚拟环境：

```powershell
python -m venv .venv
```

激活：

```powershell
.\.venv\Scripts\Activate.ps1
```

CMD：

```cmd
.venv\Scripts\activate.bat
```

Linux / macOS：

```bash
source .venv/bin/activate
```

安装依赖：

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

退出当前环境：

```powershell
deactivate
```

换到另一个项目的虚拟环境时，先 `deactivate`，再执行那个项目自己的激活命令。回到本项目：

```powershell
.\.venv\Scripts\Activate.ps1
```

## 一次提问会经过什么

```text
create_assistant()
    ├── create_model()              DeepSeekChatModel，stream=True
    ├── load_system_prompt()
    ├── create_toolkit()            进程内复用
    │     ├── 计算器、日期时间
    │     ├── skills/ 下的 Skill
    │     └── 高德 MCPClient（无状态，Streamable HTTP）
    ├── allow_rules                 maps_geo、maps_regeocode 允许执行
    └── Agent 或传入的 agent_class

run_assistant(agent, question, mode="stream")
    ├── normal → agent.reply(..., structured_schema=AgentResponse)
    └── stream → agent.reply_stream(..., yield_final_msg=True)
                  只打印 TextBlockDeltaEvent 的 delta
    └── AgentResponse.model_validate(最终消息的 structured_output)
```

本地工具（加、减、乘、除，以及当前时间、今天日期、星期、日期加减）在注册时设为允许执行。高德工具默认会向用户要确认；工厂里额外允许了地理编码和逆地理编码。

系统提示词在 `prompts/system_prompt.txt`。和流式输出直接相关的一条是：工具完成之后先写自然语言，再调用 `GenerateStructuredOutput`。这条是排查「地图查询没有逐字输出」时加上的，过程见流式文档。

## 命令

下面是 `commands/parser.py`、`commands/session_commands.py`、`commands/mode_commands.py` 已经实现的行为。解析用 `shlex`，所以带空格的名字要加引号。名字可以省略 `.json`。

当前没有程序在循环里调用它们。下表说明的是函数被接上之后会做什么。

### 会话

会话文件在 `sessions/`。JSON 里是 `version`、`session_id` 和完整 `context`。写入时先写临时文件，再替换目标文件。

| 输入 | 行为 |
|---|---|
| `/new` | 不带参数。创建一个没有历史的临时会话，不立刻写 JSON。上一份会话不会被这条命令自动保存。 |
| `/load "会话名称"` | 必须带一个名称。读出该文件里的状态，创建新的 Agent，成功后才替换当前 Agent。已经处于该会话时会拒绝。文件不存在时会拒绝。 |
| `/sessions` | 不带参数。列出已保存会话的文件名、消息数和 Session ID。没有文件时提示当前没有已保存的会话。 |
| `/rename "新名称"` | 一个参数：重命名当前会话。当前还是临时会话时会拒绝，因为还没有文件。 |
| `/rename "旧名称" "新名称"` | 两个参数：重命名指定文件。只改文件名，不改文件里的 `AgentState`。空名、非法字符、保留设备名、路径、同名、目标不存在、新名已存在都会拒绝。 |
| `/delete "会话名称"` | 先要求输入 `y` 或 `n`。`y` 才删除该 JSON。删的是当前会话时，随后进入新的临时会话。 |
| `/delete` | 不带参数。警告即将删除全部 JSON，`y` 才执行，然后进入新的临时会话。`n` 或其他输入不删除。 |
| `/clear` | 不带参数。清空当前 Agent 的对话上下文，并保留已有的权限配置。当前会话已经有文件名时，立刻把清空后的状态写回该文件。 |

设计上，临时会话要等到一次成功回答之后，才按创建时间生成 `YYYYMMDD_HHMMSS.json`；之后每次成功回答覆盖这个文件。失败或没有最终消息时不写。`save_session()` 和 `generate_session_name()` 已经在 `session_manager.py` 里。调用它们的那段「回答成功后保存」循环不在当前的 `main.py` 中。

### 调用模式

`run_assistant()` 的默认 `mode` 是 `stream`。

| 输入 | 行为 |
|---|---|
| `/mode` | 打印当前是流式还是非流式。 |
| `/mode stream` | 改为流式：`reply_stream()`，终端只打印文本增量。 |
| `/mode normal` | 改为非流式：`reply()`，调用方等到最终消息。 |

两种模式都要求最终结果能通过 `AgentResponse`。已经处于目标模式时，会提示当前已经是该模式。

## 目录

```text
demo/
├── main.py                      较早的 CustomAgent，没有交互循环
├── session_manager.py           会话文件的保存、加载、重命名、删除
├── requirements.txt
├── .env.example
├── agents/
│   ├── assistant.py             create_assistant、run_assistant
│   └── custom_agent.py          带预处理和后处理的 CustomAgent
├── commands/
│   ├── parser.py
│   ├── session_commands.py
│   └── mode_commands.py
├── config/settings.py           按 APP_ENV 加载配置
├── models/model_factory.py
├── prompts/system_prompt.txt
├── schemas/response.py
├── skills/
│   ├── calculator/SKILL.md
│   └── task-analyzer/SKILL.md
├── tools/
│   ├── calculator.py
│   ├── datetime_tools.py
│   └── toolkit.py
├── sessions/                    运行后生成，已被 git 忽略
└── docs/                         五篇复盘
```

`test/` 里保留了搭建过程中各阶段的脚本。早期有的脚本仍按当时的同步写法调用工厂；当前 `create_assistant()` 和 `create_toolkit()` 都是异步函数。复盘正文按当时的控制台记录过程，不以最后一次签名回写早期输出。
