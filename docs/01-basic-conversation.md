# AgentScope 2.0.13：基础对话与核心组件

> 文档路径：`doc/01-basic-conversation.md`  
> 项目版本：AgentScope 2.0.13  
> 模型：DeepSeek `deepseek-chat`  
> 主要组件：Agent、Toolkit、FunctionTool、LocalSkillLoader、Pydantic

## 一、模块概述

本模块记录 AI Agent Assistant 基础能力的开发过程。

基础能力不是简单地调用大模型，而是将模型、工具、技能指导、系统提示词和结构化输出组合起来，让 Agent 能够根据用户任务选择合适的处理方式。

本模块涉及的主要组件：

| 组件 | 项目中的实现 | 主要职责 |
|---|---|---|
| Agent | `agents/assistant.py` | 组织模型推理、工具调用和最终回复 |
| Model | `models/model_factory.py` | 创建 DeepSeek 模型 |
| Toolkit | `tools/toolkit.py` | 统一管理本地工具、Skills 和 MCP |
| Tool | `tools/calculator.py`、`tools/datetime_tools.py` | 执行具体功能 |
| Skill | `skills/` | 提供特定任务的执行指导 |
| Prompt | `prompts/` | 约束 Agent 的身份和行为 |
| Schema | `schemas/response.py` | 约束最终结构化输出 |

基础执行流程：

```text
用户问题
   │
   ▼
Agent
   │
   ▼
DeepSeek Model
   │
   ├── 普通对话
   │
   ├── 计算任务
   │      ├── 读取 calculator Skill
   │      └── 调用计算器 Tool
   │
   ├── 任务分析
   │      └── 读取 task-analyzer Skill
   │
   └── 日期时间任务
          └── 调用日期时间 Tool
   │
   ▼
根据执行结果组织回复
   │
   ▼
AgentResponse
   │
   ▼
Pydantic 校验
   │
   ▼
统一结构化结果
```

需要区分三个概念：

- **Tool**：真正执行具体操作。
- **Skill**：告诉 Agent 在特定任务下应该如何执行。
- **Prompt**：定义 Agent 的总体身份和行为规范。

例如，用户要求计算 `128 × 256`：

1. Prompt 规定 Agent 不得编造计算结果。
2. Calculator Skill 指导 Agent 选择乘法工具。
3. `multiply` Tool 实际执行乘法。
4. Agent 根据工具返回结果组织回答。
5. 最终结果按照 `AgentResponse` 输出。

---

## 二、开发过程

### 2.1 开发四则运算 Tool

基础工具从四则运算开始。

首先将计算逻辑独立放在 `tools/calculator.py`，不直接写在 Agent 中。

初始实现：

```python
def add(a: float, b: float) -> float:
    """计算两个数字的和。"""
    return a + b


def subtract(a: float, b: float) -> float:
    """计算两个数字的差。"""
    return a - b


def multiply(a: float, b: float) -> float:
    """计算两个数字的乘积。"""
    return a * b


def divide(a: float, b: float) -> float:
    """计算两个数字的商。"""
    if b == 0:
        raise ValueError("除数不能为 0")

    return a / b
```

其中，除法增加了除数为零的检查，避免无效计算。

#### 2.1.1 检查 Toolkit

在注册工具之前，先检查 AgentScope 2.0.13 中的 `Toolkit`。

当时的实际测试输出：

```text
Toolkit 导入成功！

Toolkit 类型：
<class 'agentscope.tool._toolkit.Toolkit'>

Toolkit 可用方法：
add_tool
builtin_meta_tool
builtin_skill_viewer
call_tool
check_tool_available
clear
get_skill_instructions
get_tool
get_tool_schemas
meta_tool_response_template
remove_tool
skill_instruction_template
tool_groups
```

由此确认了几个主要接口：

| 方法 | 作用 |
|---|---|
| `add_tool()` | 注册工具 |
| `call_tool()` | 执行工具 |
| `get_tool_schemas()` | 获取工具 Schema |
| `get_tool()` | 获取已注册工具 |
| `get_skill_instructions()` | 获取 Skill 使用说明 |

Toolkit 是工具管理器，不是 Agent 本身。

#### 2.1.2 使用 FunctionTool 注册计算器

普通 Python 函数需要通过 `FunctionTool` 包装后交给 Toolkit。

当时的测试核心代码：

```python
toolkit = Toolkit(
    tools=[
        FunctionTool(add),
        FunctionTool(subtract),
        FunctionTool(multiply),
        FunctionTool(divide),
    ]
)
```

工具执行测试使用 `ToolCallBlock` 构造工具调用请求：

```python
async def execute_tool(toolkit, tool_name, arguments):
    """统一执行 Toolkit 中的工具。"""

    tool_call = ToolCallBlock(
        id=f"call_{tool_name}",
        name=tool_name,
        input=json.dumps(arguments),
    )

    state = AgentState()

    async for chunk in toolkit.call_tool(tool_call, state):
        if isinstance(chunk, ToolResponse):
            if chunk.content:
                return chunk.content[0].text

    return None
```

这里有几个值得注意的地方：

- `ToolCallBlock` 表示一次工具调用请求。
- `input` 使用 JSON 字符串传递工具参数。
- `AgentState` 用于提供工具执行所需的状态。
- `Toolkit.call_tool()` 使用异步生成器返回执行过程。

#### 2.1.3 四则运算测试结果

实际终端输出：

```text
add({'a': 10, 'b': 5}) = 15
subtract({'a': 10, 'b': 5}) = 5
multiply({'a': 10, 'b': 5}) = 50
divide({'a': 10, 'b': 5}) = 2.0
```

四个函数均成功执行。

这一步只验证 Toolkit 能够注册和执行工具，还没有涉及模型自主选择工具。

### 2.2 开发 Skills

四则运算 Tool 完成后，开始引入 Skills。

Skill 采用 Markdown 文件保存，而不是 Python 函数。

最终项目包含两个 Skill：

```text
skills/
├── calculator/
│   └── SKILL.md
└── task-analyzer/
    └── SKILL.md
```

#### 2.2.1 Calculator Skill

首先创建 `skills/calculator/SKILL.md`。

主要内容：

```markdown
---
name: calculator
description: 当用户需要进行数学计算时，指导 Agent 使用计算器工具完成计算。
---

# Calculator Skill

## 适用场景

当用户提出数学计算需求时，使用本技能。

## 执行规则

1. 理解用户的计算需求。
2. 判断需要使用哪种运算。
3. 根据运算类型选择对应工具：
   - 加法：add
   - 减法：subtract
   - 乘法：multiply
   - 除法：divide
4. 将用户提供的数字作为工具参数。
5. 获取工具执行结果。
6. 根据计算结果回答用户。

## 注意事项

- 不要编造计算结果。
- 除数为 0 时，不允许执行除法。
- 缺少必要参数时，应先询问用户。
```

Skill 文件包含 YAML 元数据和 Markdown 指导内容。

其中：

- `name` 用于标识 Skill。
- `description` 用于描述 Skill 的适用场景。
- 正文用于指导 Agent 如何完成对应任务。

#### 2.2.2 检查 LocalSkillLoader

为了确认本地安装版本的接口，检查了 `LocalSkillLoader` 的构造参数。

实际输出：

```text
LocalSkillLoader 导入成功！

LocalSkillLoader 构造参数：
(directory: str, scan_subdir: bool = False) -> None
```

项目的 Skill 文件放在 `skills` 的下一级目录，因此使用：

```python
loader = LocalSkillLoader(
    directory="skills",
    scan_subdir=True,
)
```

`scan_subdir=True` 让 Loader 扫描子目录中的 Skill。

#### 2.2.3 通过 Toolkit 加载 Skill

```python
loader = LocalSkillLoader(
    directory="skills",
    scan_subdir=True,
)

toolkit = Toolkit(
    skills_or_loaders=[loader],
)

instructions = await toolkit.get_skill_instructions()

print(instructions)
```

测试时成功发现 `calculator` Skill。

当时还确认了一个重要细节：

`get_skill_instructions()` 返回的是可用 Skill 信息和使用说明，不等于已经读取完整的 `SKILL.md`。

#### 2.2.4 使用内置 Skill 工具读取完整文档

随后使用 Toolkit 内置的 `Skill` 工具读取完整文件。

核心代码：

```python
tool_call = ToolCallBlock(
    id="call_skill_001",
    name="Skill",
    input=json.dumps({
        "skill": "calculator",
    }),
)

state = AgentState()

async for chunk in toolkit.call_tool(tool_call, state):
    if isinstance(chunk, ToolResponse):
        print("Skill 读取状态：", chunk.state)

        if chunk.content:
            print(chunk.content[0].text)
```

关键参数：

| 参数 | 含义 |
|---|---|
| `name="Skill"` | 调用内置 Skill 查看工具 |
| `skill="calculator"` | 指定读取的 Skill |
| `input` | JSON 格式的工具参数 |

历史测试中，用户确认已经看到预期的完整 Skill 内容，读取过程验证通过。

#### 2.2.5 新增 Task Analyzer Skill

随后增加复杂任务分析能力。

Skill 名称最终使用：

```text
task-analyzer
```

而不是下划线形式。

创建 `skills/task-analyzer/SKILL.md`，元数据：

```yaml
---
name: task-analyzer
description: 当用户提出复杂任务或需要拆解任务时，指导 Agent 分析任务目标、步骤和依赖关系。
---
```

这个 Skill 用于指导 Agent：

1. 分析任务目标。
2. 提取关键要求。
3. 拆解执行步骤。
4. 分析步骤之间的依赖关系。
5. 整理执行顺序。
6. 识别注意事项和信息缺口。

两个 Skill 使用同一个 Loader 加载。

历史测试确认 `Available Skills` 中同时出现：

```text
calculator
task-analyzer
```

并且用户确认两个 Skill 均能被正常发现。

后续还使用内置 `Skill` 工具将读取目标切换为 `task-analyzer`，验证第二个 Skill 的读取能力。

#### 2.2.6 Tool 与 Skill 合并

分别验证完成后，将四个计算器 Tool 和 Skill Loader 注册到同一个 Toolkit：

```python
toolkit = Toolkit(
    tools=[
        FunctionTool(add),
        FunctionTool(subtract),
        FunctionTool(multiply),
        FunctionTool(divide),
    ],
    skills_or_loaders=[loader],
)
```

这样 Agent 就可以同时获得：

- 实际执行计算的工具。
- 指导计算任务的 Skill。
- 读取 Skill 文档的内置工具。

---

### 2.3 开发 Prompt 管理

Tool 和 Skill 已经具备基本能力，接下来需要定义 Agent 的总体行为规范。

创建：

```text
prompts/
└── system_prompt.txt
```

早期 Prompt 的主要内容：

```text
你是一个名为 AI Agent Assistant 的智能助手。

你的职责：
1. 理解用户提出的问题和任务。
2. 根据任务判断是否需要使用工具。
3. 当任务符合某个 Skill 的适用场景时，先读取对应的 Skill 文档。
4. 严格遵循 Skill 文档中的执行规则。
5. 如果需要执行计算，必须调用已经注册的计算器工具。
6. 根据工具返回结果组织自然语言回答。

行为规范：
1. 不要编造工具执行结果。
2. 不要在缺少必要参数时擅自猜测。
3. 如果用户提供的信息不完整，应先询问用户。
4. 回答应准确、清晰、简洁。
5. 不要向用户暴露内部工具调用细节，除非用户主动询问。
```

这份 Prompt 后续随着日期时间工具和地图 MCP 接入继续扩展。

当前最终版本还增加了：

- 日期时间任务必须调用对应工具。
- 不得根据模型自身知识猜测当前日期和时间。
- 地理位置查询优先使用 `maps_geo`。
- 已经获得经纬度和行政区信息时，不重复调用逆地理编码。
- 工具执行后必须调用 `GenerateStructuredOutput` 生成最终结构化结果。
- 自然语言回答与结构化结果必须保持一致。

#### 2.3.1 最初的 Prompt 读取测试

早期先使用 `Path` 读取文件，验证中文编码和文件路径。

实际终端输出包含：

```text
========== 系统提示词 ==========

你是一个名为 AI Agent Assistant 的智能助手。

你的职责：
1. 理解用户提出的问题和任务。
2. 根据任务判断是否需要使用工具。
3. 当任务符合某个 Skill 的适用场景时，先读取对应的 Skill 文档。
4. 严格遵循 Skill 文档中的执行规则。
5. 如果需要执行计算，必须调用已经注册的计算器工具。
6. 根据工具返回结果组织自然语言回答。

行为规范：
1. 不要编造工具执行结果。
2. 不要在缺少必要参数时擅自猜测。
3. 如果用户提供的信息不完整，应先询问用户。
4. 回答应准确、清晰、简洁。
5. 不要向用户暴露内部工具调用细节，除非用户主动询问。
```

用户确认读取成功，没有中文乱码。

#### 2.3.2 抽取 Prompt Manager

随后将读取逻辑抽取到 `prompts/prompt_manager.py`。

最终实现：

```python
from config.settings import SYSTEM_PROMPT_PATH


def load_system_prompt() -> str:
    """加载系统提示词。"""

    if not SYSTEM_PROMPT_PATH.exists():
        raise FileNotFoundError(
            f"系统提示词文件不存在：{SYSTEM_PROMPT_PATH}"
        )

    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
```

Agent 不需要直接处理文件路径，只需要调用：

```python
system_prompt = load_system_prompt()
```

当前最终源码仍然使用这套方式。

---

### 2.4 定义 Pydantic 响应 Schema

为了避免 Agent 只返回不固定格式的自然语言文本，开始定义统一响应结构。

创建：

```text
schemas/
└── response.py
```

#### 2.4.1 初始 Schema

最初定义四个字段：

```python
from pydantic import BaseModel, Field
from typing import Literal


class AgentResponse(BaseModel):
    success: bool = Field(
        description="任务是否执行成功"
    )

    intent: Literal[
        "calculation",
        "task_analysis",
        "general",
    ] = Field(
        description="用户请求的任务类型"
    )

    result: str = Field(
        description="任务处理结果"
    )

    error: str | None = Field(
        default=None,
        description="执行失败时的错误信息"
    )
```

字段说明：

| 字段 | 类型 | 含义 |
|---|---|---|
| `success` | `bool` | 是否成功 |
| `intent` | `Literal` | 任务类型 |
| `result` | `str` | 任务结果 |
| `error` | `str \| None` | 错误信息 |

`intent` 只允许：

- `calculation`
- `task_analysis`
- `general`

#### 2.4.2 测试合法和非法数据

历史测试使用：

```python
response = AgentResponse(
    success=True,
    intent="calculation",
    result="125 × 36 = 4500",
    error=None,
)

print(response.model_dump_json(indent=2))
```

同时使用非法的 `intent="unknown"` 测试校验。

实际输出：

```text
========== 合法数据 ==========

{
  "success": true,
  "intent": "calculation",
  "result": "125 × 36 = 4500",
  "error": null
}

========== 非法数据 ==========

数据校验失败：

1 validation error for AgentResponse
intent
Input should be 'calculation', 'task_analysis' or 'general'
[type=literal_error, input_value='unknown', input_type=str]
```

这一步验证了：

- Pydantic 对象可以序列化为 JSON。
- `Literal` 能够限制字段的取值范围。
- 非法数据会触发校验异常。

#### 2.4.3 禁止额外字段

随后增加严格模式：

```python
class AgentResponse(BaseModel):
    model_config = {
        "extra": "forbid",
    }

    # 保留原来的四个字段定义
```

增加这项配置后，未定义字段不允许进入响应对象。

例如：

```python
AgentResponse(
    success=True,
    intent="calculation",
    result="4500",
    error=None,
    debug="不允许的字段",
)
```

实际测试输出：

```text
========== 额外字段测试 ==========

数据校验失败：

1 validation error for AgentResponse
debug
Extra inputs are not permitted
[type=extra_forbidden, input_value='不允许的字段', input_type=str]
```

当前最终源码继续使用 `extra="forbid"`。

---

### 2.5 接入 DeepSeek 模型

前面的 Tool、Skill、Prompt 和 Schema 都不依赖真实模型请求。

进入 Agent 整合阶段后，开始接入 DeepSeek。

最终模型工厂位于：

```text
models/model_factory.py
```

当前实现：

```python
from agentscope.credential import DeepSeekCredential
from agentscope.model import DeepSeekChatModel

from config.settings import DEEPSEEK_API_KEY, MODEL_NAME


def create_model() -> DeepSeekChatModel:
    """创建 DeepSeek 模型实例。"""

    if not DEEPSEEK_API_KEY:
        raise ValueError(
            "未配置 DEEPSEEK_API_KEY，请检查项目根目录下的 .env 文件"
        )

    credential = DeepSeekCredential(
        api_key=DEEPSEEK_API_KEY
    )

    model = DeepSeekChatModel(
        credential=credential,
        model=MODEL_NAME,
        stream=True
    )

    return model
```

这里将模型凭证和模型实例创建封装在一个函数中。

Agent 不需要知道 API Key 如何读取，也不需要关心模型凭证对象的构造过程。

当前项目使用：

- `DeepSeekCredential`：模型凭证。
- `DeepSeekChatModel`：DeepSeek 模型。
- `deepseek-chat`：模型名称。

API Key 通过本地环境配置提供，不写入源码。

---

### 2.6 创建基础 Agent

完成模型、Prompt、Toolkit 和 Schema 后，开始将这些组件组合起来。

#### 2.6.1 检查 Agent 的异步接口

当时先检查了 Agent 的实际方法类型：

```python
import inspect

from agentscope.agent import Agent


print(
    "reply 是否为协程函数：",
    inspect.iscoroutinefunction(Agent.reply),
)

print(
    "reply_stream 是否为异步生成器：",
    inspect.isasyncgenfunction(Agent.reply_stream),
)
```

实际输出：

```text
========== Agent.reply 检查 ==========

reply 是否为协程函数： True
reply_stream 是否为协程函数： True
```

因此确定：

- `agent.reply()` 必须使用 `await`。
- `agent.reply_stream()` 使用 `async for`。

这是后续 Agent 执行方式的基础。

#### 2.6.2 第一次消息构造问题

第一次真实对话测试时，使用字符串作为 `Msg.content`：

```python
user_msg = Msg(
    name="user",
    content="你好，请介绍一下你自己。",
    role="user",
)
```

实际报错：

```text
ValidationError: 1 validation error for Msg

content
Input should be a valid list
[type=list_type, input_value='你好，请介绍一下你自己。', input_type=str]
```

问题在于 AgentScope 2.0.13 的 `Msg.content` 需要内容块列表，不能直接传字符串。

修改后：

```python
user_msg = Msg(
    name="user",
    content=[
        {
            "type": "text",
            "text": "你好，请介绍一下你自己。",
        }
    ],
    role="user",
)
```

这里的内容块通过 `type="text"` 标记文本类型。

#### 2.6.3 第一次真实对话

消息格式修正后，完成第一次真实的 DeepSeek 对话。

实际测试确认：

```text
========== AI Agent Assistant ==========

Agent 创建成功！

用户：
你好，请介绍一下你自己。

AI：
你好！我是 AI Agent Assistant 智能助手，可以帮你……
```

用户和模型之间的第一次真实交互成功。

这证明模型请求、消息构造和 Agent 基础回复链路已经打通。

---

### 2.7 排查工具调用权限

第一次让 Agent 自动调用计算器时，出现了一个重要问题。

用户要求：

```text
请计算 128 乘以 256，并告诉我计算结果。
```

实际输出：

```text
AI：

I'm waiting for your permission or the external execution to finish.
```

随后继续发送任务时，出现：

```text
ValueError:

Agent is waiting for 1 tool calls and external execution
results for 0 tool calls, but received no event.
```

#### 2.7.1 排查 Agent 的执行流程

这次没有修改计算器函数，也没有通过修改 Prompt 绕开问题。

而是进一步查看 AgentScope 2.0.13 的工具执行源码。

排查过程中确认：

- Agent 在工具执行阶段会进入顺序或并发工具执行流程。
- 工具执行过程中可能产生权限确认或外部执行事件。
- 当执行暂停时，Agent 需要收到对应的事件才能继续。
- 没有提供恢复事件时，后续执行可能出现等待状态或异常。

这说明模型已经发出了工具调用请求，但工具执行没有正常完成。

#### 2.7.2 检查权限枚举

随后检查：

```python
from agentscope.permission._types import PermissionBehavior

for item in PermissionBehavior:
    print(item.name, "=", item.value)
```

实际输出：

```text
========== PermissionBehavior ==========

ALLOW = allow
DENY = deny
ASK = ask
PASSTHROUGH = passthrough
```

同时确认 AgentScope 公开了：

```text
PermissionBehavior
PermissionContext
PermissionDecision
PermissionEngine
PermissionMode
PermissionRule
```

其中：

| 枚举 | 含义 |
|---|---|
| `ALLOW` | 允许执行 |
| `DENY` | 拒绝执行 |
| `ASK` | 请求用户确认 |
| `PASSTHROUGH` | 交由外部权限流程处理 |

#### 2.7.3 为本地计算工具设置权限

对于四则运算工具，使用：

```python
PermissionDecision(
    behavior=PermissionBehavior.ALLOW,
    message="允许执行本地数学计算",
)
```

并将工具声明为只读、可并发执行：

```python
FunctionTool(
    add,
    permission=calculator_permission,
    is_read_only=True,
    is_concurrency_safe=True,
)
```

其他计算器工具采用相同配置。

这里的权限设置只针对已确认风险较低的本地计算工具。

不能因为计算器需要自动执行，就将所有未来工具都无条件设置为自动允许。

#### 2.7.4 最终项目中的权限配置

当前 `tools/toolkit.py` 中，本地计算器和日期时间工具统一使用 `PermissionDecision` 配置。

当前实现还包含：

- 本地工具自动允许策略。
- 只读和并发安全标记。
- 高德 MCP Client。
- Skill Loader。
- Toolkit 缓存和复用。

MCP 工具的授权则在 `agents/assistant.py` 中另外处理。

MCP 的连接、工具授权和具体执行流程放在 `04-mcp-integration.md` 详细说明。

---

### 2.8 接入结构化输出和统一异常处理

普通 `agent.reply()` 返回消息对象。

为了让调用方得到稳定的数据结构，后续将 `AgentResponse` 作为结构化输出 Schema 传入 Agent。

核心调用：

```python
response = await agent.reply(
    user_msg,
    structured_schema=AgentResponse,
)
```

然后获取：

```python
response.structured_output
```

再使用：

```python
AgentResponse.model_validate(
    response.structured_output
)
```

进行 Pydantic 校验。

这里需要区分：

- `structured_schema`：传入 Agent 的输出结构约束。
- `structured_output`：Agent 返回消息中的结构化数据。
- `model_validate()`：程序再次校验结构化数据。

#### 2.8.1 历史阶段的统一执行入口

早期将 Agent 调用逻辑封装为 `run_assistant()`。

当时的核心代码：

```python
async def run_assistant(
    agent: Agent,
    question: str,
) -> AgentResponse:
    """统一执行 Agent 请求，并返回标准结构化结果。"""

    try:
        user_msg = Msg(
            name="user",
            content=[
                {
                    "type": "text",
                    "text": question,
                }
            ],
            role="user",
        )

        response = await agent.reply(
            user_msg,
            structured_schema=AgentResponse,
        )

        structured_data = response.structured_output

        result = AgentResponse.model_validate(
            structured_data
        )

        return result

    except Exception as exc:
        return AgentResponse(
            success=False,
            intent="general",
            result="",
            error=(
                f"Agent 执行失败，"
                f"异常类型：{type(exc).__name__}"
            ),
        )
```

这段代码代表的是历史阶段的非流式实现。

它将程序级异常转换为统一的失败响应，避免单次调用异常直接中断上层测试流程。

#### 2.8.2 区分业务失败和程序级异常

项目测试了除数为零的情况。

这里需要区分两种情况：

**工具业务失败**

例如：

```text
128 / 0
```

计算器抛出 `ValueError`，Agent 应根据工具结果返回 `success=false`，并说明错误原因。

**程序级异常**

例如模型请求异常、最终消息缺失或结构化输出校验失败。

这些异常由 `run_assistant()` 的异常兜底处理。

`except` 不能代替 Agent 对工具业务错误的识别，必须分别测试。

#### 2.8.3 正常计算测试

历史测试实际输入：

```text
请计算 128 乘以 256，并告诉我计算结果。
```

实际输出：

```json
{
  "success": true,
  "intent": "calculation",
  "result": "128 乘以 256 的结果是 32768。",
  "error": null
}
```

Pydantic 校验通过。

#### 2.8.4 除数为零测试

历史测试实际输入：

```text
请计算 128 除以 0，并告诉我计算结果。
```

实际输出：

```json
{
  "success": false,
  "intent": "calculation",
  "result": "",
  "error": "除数不能为 0，因此 128 除以 0 无法计算，结果无定义。"
}
```

Pydantic 校验通过。

#### 2.8.5 Task Analyzer 测试

历史测试实际输入：

```text
我想开发一个个人博客网站，请帮我分析这个任务，
拆解开发步骤，并说明各阶段的依赖关系。
```

实际输出记录：

```json
{
  "success": true,
  "intent": "task_analysis",
  "result": "。。。。。。。",
  "error": null
}
```

历史导出记录中，这个测试的 `result` 正文没有完整保留，因此这里不补写任务分析内容。

该轮测试确认了：

- `intent` 正确识别为 `task_analysis`。
- 返回符合统一 Schema。
- Pydantic 校验通过。

三种测试场景均通过。

---

### 2.9 增加日期时间 Tool

计算器工具完成后，项目进一步增加日期时间工具。

新增文件：

```text
tools/datetime_tools.py
```

四个工具：

| 工具名称 | 功能 |
|---|---|
| `get_current_datetime` | 获取当前本地日期和时间 |
| `get_today_date` | 获取今天的日期 |
| `get_weekday` | 获取指定日期对应的星期 |
| `calculate_date_after_days` | 计算指定天数后的日期 |

当前源码：

```python
from datetime import datetime, date, timedelta


def get_current_datetime() -> str:
    """获取当前本地日期和时间，返回年月日、星期和时分秒。"""
    return datetime.now().astimezone().strftime(
        "%Y-%m-%d %A %H:%M:%S %Z"
    )


def get_today_date() -> str:
    """获取当前本地日期，返回 YYYY-MM-DD 格式。"""
    return date.today().isoformat()


def get_weekday(date_str: str) -> str:
    """获取指定日期是星期几。"""

    target_date = date.fromisoformat(date_str)

    weekdays = [
        "星期一",
        "星期二",
        "星期三",
        "星期四",
        "星期五",
        "星期六",
        "星期日",
    ]

    return weekdays[target_date.weekday()]


def calculate_date_after_days(days: int) -> str:
    """计算从今天开始，指定天数之后的日期。"""

    target_date = date.today() + timedelta(days=days)

    return target_date.isoformat()
```

这些工具使用 Python 标准库 `datetime`，不需要增加第三方依赖。

#### 2.9.1 日期时间工具注册

在 `tools/toolkit.py` 中注册：

```python
datetime_tools = [
    FunctionTool(
        get_current_datetime,
        permission=local_permission,
        is_read_only=True,
        is_concurrency_safe=True,
    ),
    FunctionTool(
        get_today_date,
        permission=local_permission,
        is_read_only=True,
        is_concurrency_safe=True,
    ),
    FunctionTool(
        get_weekday,
        permission=local_permission,
        is_concurrency_safe=True,
    ),
    FunctionTool(
        calculate_date_after_days,
        permission=local_permission,
        is_read_only=True,
        is_concurrency_safe=True,
    ),
]
```

随后与计算器工具一起注册到 Toolkit。

#### 2.9.2 更新 Prompt

增加日期时间任务规则：

```text
当用户询问当前时间、日期、星期或日期计算时，
必须调用对应的日期时间工具。

不要凭模型自身知识猜测当前日期和时间。
```

#### 2.9.3 日期工具测试

历史测试使用以下场景：

```python
print("========== 日期时间工具测试 ==========")

print("\n当前日期时间：")
print(get_current_datetime())

print("\n今天的日期：")
print(get_today_date())

print("\n2027-01-01 是星期几：")
print(get_weekday("2027-01-01"))

print("\n30 天后的日期：")
print(calculate_date_after_days(30))
```

历史记录确认日期时间工具阶段已完成，用户回复“已完成 下一步”。

但导出的历史记录没有保留这次完整的实际终端输出，因此不在文档中编造具体运行时间和日期。

需要注意：

- 当前时间与日期取决于运行机器。
- `get_weekday()` 的输入格式为 `YYYY-MM-DD`。
- `calculate_date_after_days()` 支持正数、零和负数。

---

## 三、最终源码实现

本模块结束时，计算器、日期时间、Skill、Prompt、DeepSeek 模型和结构化输出已经接到 Agent 工厂。后面的会话持久化、流式输出和高德 MCP 又改过同一批文件。下面列出的是这些文件在全部对话结束时的职责和实现，避免把中途版本写成最终版本。

### 3.1 当前 Toolkit

最终 `tools/toolkit.py` 不再是最初的简单计算器工具集合，而是整合了：

1. 四则运算 Tool。
2. 日期时间 Tool。
3. 本地 Skill Loader。
4. 高德地图 MCP Client。
5. Toolkit 缓存与复用。
6. 本地工具权限配置。

当前工厂函数是异步函数：

```python
async def create_toolkit() -> Toolkit:
    ...
```

因此调用时必须：

```python
toolkit = await create_toolkit()
```

不能沿用历史早期同步调用方式。

当前还使用模块级变量：

```python
_mcp_client: MCPClient | None = None
_toolkit: Toolkit | None = None
```

当 Toolkit 已创建时直接复用，避免重复创建连接。

Toolkit 的关闭和资源释放由：

```python
async def close_toolkit() -> None:
    ...
```

负责。

MCP 的详细执行过程放在 `04-mcp-integration.md`。

### 3.2 当前 Agent 工厂

最终 `agents/assistant.py` 中的 Agent 创建函数：

```python
async def create_assistant(
    state: AgentState | None = None,
    agent_class: type[Agent] = Agent,
) -> Agent:
    """创建 Agent，支持传入已有会话状态。"""

    model = create_model()
    system_prompt = load_system_prompt()
    toolkit = await create_toolkit()

    client = get_mcp_client()

    authorized_tools = [
        await client.get_tool("maps_geo"),
        await client.get_tool("maps_regeocode"),
    ]

    if state is None:
        state = AgentState()

    allow_rules = state.permission_context.allow_rules

    for tool in authorized_tools:
        allow_rules[tool.name] = [
            PermissionRule(
                tool_name=tool.name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="userSettings",
            )
        ]

    agent = agent_class(
        name=AGENT_NAME,
        system_prompt=system_prompt,
        model=model,
        toolkit=toolkit,
        state=state,
        react_config=ReActConfig(max_iters=10),
    )

    return agent
```

与早期版本相比，最终工厂有以下变化：

| 早期阶段 | 当前源码 |
|---|---|
| 同步创建 Agent | 异步创建 Agent |
| 直接创建 Toolkit | `await create_toolkit()` |
| 只组合本地工具和 Skills | 同时接入 MCP |
| 不传入外部状态 | 支持传入已有 `AgentState` |
| 固定创建 `Agent` | 支持传入 `agent_class` |
| 简单工具注册 | 增加 MCP 工具授权 |

`agent_class` 参数为后续自定义 Agent 提供了扩展入口，具体内容见 `05-custom-agent.md`。

### 3.3 当前统一执行入口

当前 `run_assistant()` 同时支持普通和流式两种调用模式：

```python
async def run_assistant(
    agent: Agent,
    question: str,
    mode: str = "stream",
) -> AgentResponse:
    """
    执行用户请求。

    mode:
        stream：流式调用 reply_stream()
        normal：非流式调用 reply()
    """
```

消息构造方式：

```python
user_msg = Msg(
    name="user",
    content=[
        {
            "type": "text",
            "text": question,
        }
    ],
    role="user",
)
```

非流式执行：

```python
response = await agent.reply(
    user_msg,
    structured_schema=AgentResponse,
)
```

流式执行：

```python
async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):
    ...
```

最终通过：

```python
result = AgentResponse.model_validate(
    response.structured_output
)
```

得到统一响应对象。

当前默认模式是 `stream`，非流式模式需要明确传入：

```python
mode="normal"
```

流式事件和事件处理机制将在 `03-streaming-output.md` 详细介绍。

### 3.4 当前 AgentResponse

最终 `schemas/response.py`：

```python
from pydantic import BaseModel, Field
from typing import Literal


class AgentResponse(BaseModel):
    model_config = {
        "extra": "forbid"
    }

    """Agent 统一响应结构。"""

    success: bool = Field(
        description="任务是否执行成功"
    )

    intent: Literal[
        "calculation",
        "task_analysis",
        "general"
    ] = Field(
        description="用户请求的任务类型"
    )

    result: str = Field(
        description="任务处理结果"
    )

    error: str | None = Field(
        default=None,
        description="执行失败时的错误信息"
    )
```

最终字段没有发生根本变化，仍然使用四个统一字段，并禁止额外字段。

---

## 四、当前文件职责

基础模块涉及的文件：

```text
agents/
└── assistant.py

models/
└── model_factory.py

prompts/
├── prompt_manager.py
└── system_prompt.txt

schemas/
└── response.py

skills/
├── calculator/
│   └── SKILL.md
└── task-analyzer/
    └── SKILL.md

tools/
├── calculator.py
├── datetime_tools.py
└── toolkit.py
```

职责划分：

| 文件 | 职责 |
|---|---|
| `agents/assistant.py` | 创建 Agent、组织请求、处理结构化输出 |
| `models/model_factory.py` | 创建 DeepSeek 模型 |
| `prompts/prompt_manager.py` | 加载系统提示词 |
| `prompts/system_prompt.txt` | 定义 Agent 的身份与行为 |
| `schemas/response.py` | 定义最终响应数据结构 |
| `skills/calculator/SKILL.md` | 指导计算任务 |
| `skills/task-analyzer/SKILL.md` | 指导复杂任务分析 |
| `tools/calculator.py` | 四则运算 |
| `tools/datetime_tools.py` | 日期时间处理 |
| `tools/toolkit.py` | 注册、管理和复用工具、Skills、MCP |

### 4.1 工厂函数后来改成异步

本模块前半段的测试里，创建 Agent 曾写成同步调用：

```python
agent = create_assistant()
```

接入需要等待的 Toolkit 之后，`create_assistant()` 和 `create_toolkit()` 都变成异步函数。最后一版的调用方式是：

```python
agent = await create_assistant()
toolkit = await create_toolkit()
```

上文保留的是当时那一轮的测试输出。早期控制台不按最后一次函数签名回写。

---

## 五、阶段总结

本模块完成了基础 Agent 能力的开发和整合。

开发过程中的主要成果：

1. 将四则运算函数封装为 `FunctionTool`。
2. 使用 `Toolkit` 管理工具。
3. 使用 `LocalSkillLoader` 加载本地 Skill。
4. 通过内置 `Skill` 工具读取完整技能文档。
5. 创建 `calculator` 和 `task-analyzer` 两个 Skill。
6. 将 Prompt 独立保存并通过 Prompt Manager 加载。
7. 使用 Pydantic 定义 `AgentResponse`。
8. 使用 `extra="forbid"` 禁止额外字段。
9. 接入 `DeepSeekChatModel`。
10. 检查 AgentScope 2.0.13 的异步调用接口。
11. 排查工具权限等待问题。
12. 实现统一结构化输出和异常处理。
13. 增加日期时间工具。
14. 将基础组件整合到 Agent 工厂中。

最终形成的职责关系：

- Model 提供推理能力。
- Agent 组织任务执行。
- Toolkit 管理工具和 Skills。
- Tool 执行具体操作。
- Skill 提供任务指导。
- Prompt 规定总体行为。
- Schema 约束最终结果。
- AgentState 保存当前会话状态。

后续模块将在这套基础上继续扩展：

- `02-persistent-state.md`：会话状态与持久化。
- `03-streaming-output.md`：流式输出。
- `04-mcp-integration.md`：MCP 工具接入与权限。
- `05-custom-agent.md`：自定义 Agent。