# AI Agent Assistant

基于 [AgentScope](https://github.com/agentscope-ai/agentscope) 的命令行助手。模型使用 DeepSeek，通过 ReAct 循环调用本地工具和 Skill，并以固定 JSON 结构返回结果。会话可保存到 `sessions/` 后再次加载。

## 环境版本

当前虚拟环境实测：

| 项 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.15.3 | 64 位，Windows |
| agentscope | 2.0.13 | Agent、模型、工具、Skill |
| python-dotenv | 1.2.4 | 读取根目录 `.env` |
| pydantic | 2.14.4 | `AgentResponse` 结构校验 |

代码直接依赖以上三项。`requirements.txt` 是 `agentscope==2.0.13` 及其传递依赖的完整锁定清单（aiohttp、openai、mcp 等），安装时不要手改其中的版本号。

`python-dotenv` 未写入 `requirements.txt`，初始化时需要单独安装。

## 初始化

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install python-dotenv==1.2.4
```

在根目录创建 `.env`（已被 `.gitignore` 忽略）：

```env
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_MODEL=deepseek-chat
```

`DEEPSEEK_MODEL` 可省略，默认 `deepseek-chat`。未配置 `DEEPSEEK_API_KEY` 时，创建模型会直接报错。

## 启动

```powershell
python main.py
```

启动后输入自然语言提问，或输入 `/help` 查看命令。退出：`/exit` 或 `/quit`。

示例：

```text
请计算 128 乘以 256
今天是几号，星期几
三天后是哪一天
帮我把「上线一个内部知识库」拆成可执行步骤
```

## 交互命令

| 命令 | 作用 |
| --- | --- |
| `/new` | 新建空会话（丢弃当前内存中的上下文） |
| `/save` | 保存到 `sessions/default.json` |
| `/save 文件名` | 保存到 `sessions/` 下指定文件，缺 `.json` 会自动补上 |
| `/load 文件名` | 读取会话并重建 Agent |
| `/sessions` | 列出已保存会话的文件名、session id、消息条数 |
| `/delete 文件名` | 删除指定会话文件 |
| `/clear` | 清空当前 Agent 的上下文 |
| `/help` | 打印命令说明 |
| `/exit` | 退出 |

会话文件只允许纯文件名，不能带目录。格式为 version `1` 的 JSON：`session_id` + `context`（AgentScope `Msg` 列表）。

## 目录

```text
main.py                  命令行入口
session_manager.py       会话保存、加载、列表、删除
config/settings.py       路径与环境变量
models/model_factory.py  DeepSeek 模型
agents/assistant.py      Agent 创建与一次回复
tools/                   计算器、日期时间、Toolkit 组装
prompts/system_prompt.txt  系统提示词
schemas/response.py      结构化输出
skills/                  Skill 文档（按子目录扫描）
sessions/                运行时生成的会话文件
requirements.txt         锁定依赖
```

## 一次请求怎么跑

`create_assistant()` 按下面顺序组装，再交给 `run_assistant()`：

```python
credential = DeepSeekCredential(api_key=DEEPSEEK_API_KEY)
model = DeepSeekChatModel(credential=credential, model=MODEL_NAME, stream=True)

toolkit = Toolkit(
    tools=[...],                          # FunctionTool，本地只读，权限 ALLOW
    skills_or_loaders=[LocalSkillLoader(directory=SKILLS_DIR, scan_subdir=True)],
)

agent = Agent(
    name="AI Agent Assistant",
    system_prompt=system_prompt,          # prompts/system_prompt.txt
    model=model,
    toolkit=toolkit,
    state=state,                          # 加载会话时传入，否则新建
    react_config=ReActConfig(max_iters=10),
)

response = await agent.reply(user_msg, structured_schema=AgentResponse)
```

`max_iters=10`：单次提问最多 10 轮推理/工具调用。工具权限为自动允许，且标记为只读、可并发。

## 工具

计算类问题必须走计算器，日期时间必须走对应工具，不使用模型自行推算。

| 函数 | 作用 |
| --- | --- |
| `add` / `subtract` / `multiply` / `divide` | 四则运算；除数为 0 会失败 |
| `get_current_datetime` | 本地当前时间，含星期和时区 |
| `get_today_date` | 今天，`YYYY-MM-DD` |
| `get_weekday` | 指定日期是星期几，参数 `YYYY-MM-DD` |
| `calculate_date_after_days` | 从今天起加减天数 |

## Skill

`skills/` 下每个子目录一份 `SKILL.md`，启动时由 `LocalSkillLoader` 扫描。命中场景时，Agent 先读该文档再执行。

| Skill | 目录 | 何时使用 |
| --- | --- | --- |
| calculator | `skills/calculator/` | 数学计算，并选择上面的四则工具 |
| task-analyzer | `skills/task-analyzer/` | 复杂任务拆解：目标、约束、步骤、依赖 |

新增 Skill：在 `skills/<name>/SKILL.md` 写好 frontmatter（`name`、`description`）和执行规则即可，无需改注册代码。

## 返回结构

每轮普通对话打印 `AgentResponse`：

| 字段 | 含义 |
| --- | --- |
| `success` | 任务是否真正成功 |
| `intent` | `calculation`、`task_analysis`、`general` |
| `result` | 结果文本；失败时为空字符串 |
| `error` | 失败原因；成功时为 `null` |

多余字段会被拒绝。工具或 Agent 抛错时，`success` 为 `false`，`intent` 为 `general`。
