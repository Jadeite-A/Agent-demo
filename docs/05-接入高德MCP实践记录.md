# AgentScope 2.0.13：MCP 工具调用与结构化输出导致流式输出异常的排查与解决

> 项目环境：AgentScope 2.0.13 + DeepSeek + 高德地图 MCP  
> Python：3.15.3  
> 模型：`deepseek-chat`  
> 记录日期：2026-12-17

---

## 1. 项目背景

### 1.1 项目技术架构

项目使用 AgentScope 2.0.13 构建命令行 AI Agent，模型使用 DeepSeek，通过 Toolkit 接入本地工具、Skills 和高德地图 MCP。

一次用户请求由 Agent 自主判断是否需要调用工具，通过 ReAct 循环完成任务，最终返回符合 Pydantic Schema 的结构化结果。

主要技术配置：

| 项目 | 配置 |
|---|---|
| Python | 3.15.3 |
| AgentScope | 2.0.13 |
| MCP SDK | 2.3.0 |
| 模型服务 | DeepSeek |
| 模型名称 | `deepseek-chat` |
| MCP 服务 | 高德地图 MCP |
| Agent | `Agent` |
| 推理配置 | `ReActConfig(max_iters=10)` |
| 流式调用 | `reply_stream()` |
| 非流式调用 | `reply()` |
| 结构化输出 | `structured_schema=AgentResponse` |
| 数据校验 | Pydantic 2.x |

项目目录中与本次问题相关的文件：

```text
demo/
├── agents/
│   └── assistant.py
│
├── models/
│   └── model_factory.py
│
├── tools/
│   ├── calculator.py
│   ├── datetime_tools.py
│   └── toolkit.py
│
├── prompts/
│   ├── system_prompt.txt
│   └── prompt_manager.py
│
├── schemas/
│   └── response.py
│
├── skills/
│   ├── calculator/
│   │   └── SKILL.md
│   └── task-analyzer/
│       └── SKILL.md
│
├── test/
│   └── ...
│
└── main.py
```

### 1.2 项目对 Agent 的要求

项目要求：

1. Agent 根据用户问题自主判断是否需要调用工具。
2. 涉及数学计算时，调用已经注册的计算器工具。
3. 涉及复杂任务拆解时，按需读取对应 Skill。
4. 涉及地点查询时，能够调用高德地图 MCP。
5. 工具执行过程中，尽可能向用户展示自然语言流式输出。
6. 最终回答必须符合 `AgentResponse` Pydantic Schema。
7. 不允许为了恢复流式输出而移除结构化输出约束。
8. 流式和非流式两种模式都必须能够获得经过校验的结构化结果。

其中最重要的约束是：

**无论是否调用 MCP、Skill 或本地工具，都必须保留 `structured_schema=AgentResponse`。**

---

## 2. AgentResponse 结构化输出

### 2.1 Schema 定义

项目使用 Pydantic 定义统一的返回格式。

`schemas/response.py`：

```python
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AgentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool

    intent: Literal[
        "calculation",
        "task_analysis",
        "general",
    ]

    result: str

    error: str | None
```

字段说明：

| 字段 | 类型 | 说明 |
|---|---|---|
| `success` | `bool` | 任务是否成功 |
| `intent` | `Literal` | 任务类型 |
| `result` | `str` | 最终结果 |
| `error` | `str \| None` | 错误信息 |

`extra="forbid"` 表示不允许出现 Schema 未定义的额外字段。

例如，以下字段不能被额外添加：

```json
{
  "success": true,
  "intent": "general",
  "result": "查询完成",
  "error": null,
  "debug": "some information"
}
```

### 2.2 为什么不能移除 structured_schema

项目的结构化输出并不是简单地让模型在普通回答末尾输出 JSON。

AgentScope 2.0.13 会在启用 `structured_schema` 后动态注册特殊工具，要求模型通过该工具生成符合 Schema 的结果。

因此，下面的参数是项目核心要求：

```python
structured_schema=AgentResponse
```

不能因为 MCP 场景下出现流式输出异常，就直接移除这个参数。

否则虽然可能恢复普通文本输出，但项目也会失去当前使用的 AgentScope 结构化输出机制。

---

## 3. 最初的问题现象

### 3.1 普通问答可以正常流式输出

用户输入：

```text
你好，请介绍一下自己。
```

最初测试发现：

- Agent 能够正常回复。
- 可以观察到 `TextBlockDeltaEvent`。
- 自然语言内容逐步输出。
- 最终可以获得结构化结果。

说明普通问答在启用：

```python
structured_schema=AgentResponse
```

时，并不会必然关闭流式输出。

### 3.2 MCP 查询时没有正常输出自然语言增量

用户输入：

```text
告诉我故宫的经纬度。
```

最初观察到：

- MCP 工具能够正常执行。
- 最终能够获取地点查询结果。
- `AgentResponse` 能够正常生成。
- 但控制台没有观察到预期的自然语言文本增量。
- 最终直接显示结构化 JSON。

当时怀疑 MCP 与结构化输出之间存在兼容性问题。

### 3.3 对照测试

通过不同调用场景进行比较：

| 测试场景 | 结构化输出 | 流式文本表现 |
|---|---|---|
| 普通问答 | 启用 | 正常 |
| MCP 查询 | 不启用 | 正常 |
| MCP 查询 | 启用 | 最初未观察到预期文本增量 |

由此得到一个初步判断：

MCP 本身并不必然导致流式输出异常，问题更可能出现在 MCP、结构化输出和模型执行行为的组合过程中。

这个阶段还不能直接确定根因，需要进一步检查框架源码和模型适配器。

---

## 4. 首先检查 reply_stream() 的调用方式

### 4.1 项目中的调用方式

AgentScope 2.0.13 使用：

```python
async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):
    ...
```

主要参数：

| 参数 | 作用 |
|---|---|
| `user_msg` | 用户消息 |
| `structured_schema` | 指定最终结构化输出的 Schema |
| `yield_final_msg` | 是否在事件流中返回最终消息 |

需要注意：

`reply_stream()` 返回的是事件流，不是一个直接包含完整回答的字符串。

不同阶段可能返回不同事件：

- 模型调用事件。
- 文本增量事件。
- 工具调用事件。
- 工具执行结果事件。
- 用户确认事件。
- 外部执行请求事件。
- 最终 `Msg`。

### 4.2 项目最初的流式处理方式

当时 `run_assistant()` 的核心代码：

```python
response = None

async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):
    if isinstance(event, TextBlockDeltaEvent):
        print(
            event.delta,
            end="",
            flush=True,
        )

    elif isinstance(event, Msg):
        response = event

print()
```

这段代码只处理两类内容：

1. `TextBlockDeltaEvent`：输出自然语言增量。
2. `Msg`：保存最终消息。

它并没有打印所有工具调用和工具返回事件。

因此，工具即使已经执行，用户也不一定能从终端看到工具执行过程。

这一点在后续分析计算过程没有显示的问题时非常重要。

---

## 5. 检查 AgentScope 2.0.13 源码

本次排查没有直接猜测 AgentScope 的内部行为，而是使用 Python `inspect` 检查本机安装的 AgentScope 2.0.13 源码。

### 5.1 检查 Agent.reply_stream()

PowerShell 执行：

```powershell
@'
import inspect
from agentscope.agent import Agent

print("========== Agent.reply_stream 签名 ==========")
print(inspect.signature(Agent.reply_stream))

print("\n========== Agent.reply_stream 源码 ==========")
print(inspect.getsource(Agent.reply_stream))
'@ | python
```

检查到的核心逻辑：

```python
async with aclosing(
    self._reply(
        inputs=inputs,
        structured_schema=structured_schema,
    ),
) as stream:

    async for chunk in stream:

        if isinstance(chunk, Msg) and not yield_final_msg:
            continue

        yield chunk
```

由此确认：

`reply_stream()` 主要负责调用 `_reply()` 并转发内部产生的事件。

当 `yield_final_msg=False` 时，会过滤最终的 `Msg`。

当 `yield_final_msg=True` 时，最终消息也会通过事件流返回。

没有发现 `reply_stream()` 主动关闭文本流式输出的逻辑。

### 5.2 检查 Agent._reply()

执行：

```powershell
@'
import inspect
from agentscope.agent import Agent

print("========== Agent._reply 签名 ==========")
print(inspect.signature(Agent._reply))

print("\n========== Agent._reply 源码 ==========")
print(inspect.getsource(Agent._reply))
'@ | python
```

检查发现：

`Agent._reply()` 会继续调用 `_reply_impl()`，并传递 `structured_schema` 等参数。

因此，结构化输出的主要处理需要继续检查 `_reply_impl()`。

### 5.3 检查 Agent._reply_impl()

执行：

```powershell
@'
import inspect
from agentscope.agent import Agent

print("========== Agent._reply_impl 签名 ==========")
print(inspect.signature(Agent._reply_impl))

print("\n========== Agent._reply_impl 源码 ==========")
print(inspect.getsource(Agent._reply_impl))
'@ | python
```

检查发现，启用结构化输出后，AgentScope 会动态注册一个特殊工具：

```text
_GenerateStructuredOutput
```

关键逻辑：

```python
await self.toolkit.remove_tool(
    _GenerateStructuredOutput.name,
)

if self.state.reply_context.structured_schema:

    await self.toolkit.add_tool(
        _GenerateStructuredOutput(
            schema=self.state.reply_context.structured_schema,
        ),
    )
```

这说明：

**`structured_schema` 会影响 Agent 的工具调用流程，而不是简单地在普通文本回答完成后提取 JSON。**

---

## 6. GenerateStructuredOutput 的内部机制

### 6.1 特殊工具的作用

AgentScope 在结构化输出模式下动态注册：

```text
GenerateStructuredOutput
```

它不是项目业务工具，也不是高德 MCP 工具。

它负责将模型提供的参数转换为符合指定 Schema 的结构化结果。

业务工具和特殊工具的区别：

| 工具 | 作用 |
|---|---|
| `maps_geo` | 地点转经纬度 |
| `maps_regeocode` | 经纬度转行政区 |
| `add` | 加法计算 |
| `multiply` | 乘法计算 |
| `Skill` | 读取 Skill 文档 |
| `GenerateStructuredOutput` | 生成最终结构化结果 |

### 6.2 Pydantic 校验

源码检查确认，特殊工具内部会执行：

```python
validated = schema.model_validate(kwargs)
```

校验成功后，将结果序列化为 JSON 兼容数据：

```python
validated.model_dump(mode="json")
```

随后将结果写入：

```python
_agent_state.reply_context.structured_output
```

工具执行成功后会返回类似：

```text
Structured output generated successfully.
```

因此，结构化输出的执行过程可以概括为：

```text
模型生成结构化参数
        |
        v
GenerateStructuredOutput
        |
        v
schema.model_validate(kwargs)
        |
        v
validated.model_dump(mode="json")
        |
        v
reply_context.structured_output
        |
        v
最终 Msg
```

### 6.3 关键结论

AgentScope 2.0.13 的结构化输出通过特殊 Function Tool Call 实现。

不能将它理解成：

```text
模型先输出普通文本
        |
        v
程序从文本中提取 JSON
```

实际机制是：

```text
模型调用特殊工具
        |
        v
特殊工具执行 Schema 校验
        |
        v
写入 structured_output
        |
        v
最终消息返回
```

这也是为什么需要关注模型何时调用 `GenerateStructuredOutput`。

---

## 7. 检查 DeepSeek 模型适配器

为了排除 DeepSeek 适配层不支持流式文本增量的可能性，本次检查了 AgentScope 中的 DeepSeek 模型实现。

重点方法：

```text
_call_api()
_parse_stream_response()
_format_tools()
```

### 7.1 检查方法签名与源码

可以使用：

```powershell
@'
import inspect
from agentscope.model import DeepSeekChatModel

for name in (
    "_call_api",
    "_parse_stream_response",
    "_format_tools",
):
    method = getattr(DeepSeekChatModel, name, None)

    if method is None:
        print(f"{name}: 未找到")
        continue

    print(f"\n========== {name} ==========")
    print(inspect.signature(method))
    print(inspect.getsource(method))
'@ | python
```

注：该命令用于检查本机安装版本的方法。如果后续版本调整了模块导出路径，应先根据本机实际导入位置调整。

### 7.2 检查结果

检查发现：

`_call_api()` 会将流式请求和工具相关参数传递给模型服务，包括：

```text
stream
tools
tool_choice
```

`_parse_stream_response()` 能够处理：

1. 普通文本增量。
2. 工具调用增量。

因此，没有证据表明 DeepSeek 适配器本身完全不支持文本流式输出。

需要注意：

源码检查没有证明模型在每次请求中都一定会产生文本增量。模型实际生成的是普通文本还是工具调用，仍然取决于模型当前的生成行为。

另外，检查到的适配器代码中没有看到直接设置 `response_format`，但不能据此推断 DeepSeek 服务端不支持其他结构化输出能力。

---

## 8. 检查流式事件类型

### 8.1 为什么需要区分事件

`reply_stream()` 返回的不是单一类型的数据。

如果只打印：

```python
TextBlockDeltaEvent
```

那么工具调用、工具返回、确认请求等事件就不会被显示。

因此，在排查流式问题时，需要先观察事件类型。

### 8.2 本次排查涉及的事件

| 事件 | 作用 |
|---|---|
| `ReplyStartEvent` | 一次回复开始 |
| `ReplyEndEvent` | 一次回复结束 |
| `ModelCallStartEvent` | 模型调用开始 |
| `TextBlockStartEvent` | 文本块开始 |
| `TextBlockDeltaEvent` | 自然语言文本增量 |
| `TextBlockEndEvent` | 文本块结束 |
| `ThinkingBlockDeltaEvent` | 思考块增量 |
| `DataBlockDeltaEvent` | 数据块增量 |
| `ToolCallStartEvent` | 工具调用开始 |
| `ToolCallDeltaEvent` | 工具参数增量 |
| `ToolCallEndEvent` | 工具调用结束 |
| `ToolResultStartEvent` | 工具返回开始 |
| `ToolResultTextDeltaEvent` | 工具返回文本增量 |
| `ToolResultEndEvent` | 工具返回结束 |
| `RequireUserConfirmEvent` | 需要用户确认 |
| `RequireExternalExecutionEvent` | 需要外部执行 |
| `Msg` | 消息对象，最终消息可包含结构化输出 |

具体事件的实际产生顺序取决于请求，不保证每次都出现全部事件。

### 8.3 检查事件签名

此前调试中曾经尝试使用：

```python
event.tool_call.name
event.tool_call.input
```

但本机 AgentScope 2.0.13 的 `ToolCallStartEvent` 没有 `tool_call` 属性，直接访问会产生 `AttributeError`。

实际检查得到的字段包括：

```text
reply_id
tool_call_id
tool_call_name
```

`ToolCallDeltaEvent` 的关键字段包括：

```text
reply_id
tool_call_id
delta
```

其中 `delta` 表示工具参数的增量片段。

可以使用以下命令检查：

```powershell
@'
import inspect

from agentscope.event._event import (
    ToolCallStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
)

for event_cls in (
    ToolCallStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
):
    print(f"\n========== {event_cls.__name__} ==========")
    print(inspect.signature(event_cls))
    print(inspect.getsource(event_cls))
'@ | python
```

结论：

**不要根据其他 AgentScope 版本或其他事件类型猜测字段名称，应该直接检查本机事件类的签名和源码。**

---

## 9. MCP 工具权限与等待确认问题

这部分是之前排查过程中发现的另一个问题，需要与文本流式输出异常区分。

### 9.1 曾经出现的现象

在测试高德 MCP 工具时，曾经出现：

```text
RequireUserConfirmEvent
```

Agent 并没有继续执行工具，而是进入等待用户确认的状态。

这不是文本流式输出关闭，而是 MCP 工具权限策略导致的执行等待。

如果只观察最终结果，很容易把它误认为 Agent 没有正确执行 MCP。

### 9.2 检查确认事件

本机 AgentScope 2.0.13 中检查到：

`RequireUserConfirmEvent` 和 `RequireExternalExecutionEvent` 均包含：

```text
reply_id
tool_calls
```

确认结果使用：

```text
UserConfirmResultEvent
ExternalExecutionResultEvent
```

相关字段：

| 事件或对象 | 字段 |
|---|---|
| `RequireUserConfirmEvent` | `reply_id`、`tool_calls` |
| `RequireExternalExecutionEvent` | `reply_id`、`tool_calls` |
| `UserConfirmResultEvent` | `reply_id`、`confirm_results` |
| `ExternalExecutionResultEvent` | `reply_id`、`execution_results` |
| `ConfirmResult` | `confirmed`、`tool_call`、可选 `rules` |

因此，遇到工具等待时，需要观察：

1. 哪个工具需要确认。
2. 工具调用参数是什么。
3. 当前 AgentState 中是否存在授权规则。
4. 授权规则是否正确写入。
5. 后续是否正确返回确认结果事件。

### 9.3 项目当前使用的授权策略

项目目前明确授权：

```python
authorized_tools = [
    await client.get_tool("maps_geo"),
    await client.get_tool("maps_regeocode"),
]
```

通过：

```python
PermissionRule(
    tool_name=tool.name,
    rule_content=None,
    behavior=PermissionBehavior.ALLOW,
    source="userSettings",
)
```

将对应工具写入：

```python
state.permission_context.allow_rules
```

当前明确授权的工具是：

```text
maps_geo
maps_regeocode
```

其余高德 MCP 工具保持默认 ASK。

因此：

- 地理编码和逆地理编码可以由 Agent 稳定调用。
- 其他未授权工具不会因为连接成功就自动获得执行权限。
- MCP 连接成功不代表所有 MCP 工具都获得了 ALLOW 权限。

### 9.4 权限问题与流式输出问题的区别

| 现象 | 应优先检查 |
|---|---|
| 文本增量没有出现 | Prompt、模型事件、结构化输出流程 |
| MCP 工具进入等待确认 | PermissionContext、PermissionRule、确认事件 |
| 工具参数没有正确生成 | ToolCallDeltaEvent |
| 工具返回异常 | ToolResult 事件及工具执行结果 |
| 没有最终 Msg | reply_stream 的最终消息处理 |
| 最终 Msg 没有 structured_output | GenerateStructuredOutput 是否成功 |

不要把这些不同问题统一归结为“流式输出异常”。

---

## 10. 原始 System Prompt 的问题

检查 `prompts/system_prompt.txt` 后，发现原有规则虽然要求模型：

```text
根据工具返回结果组织自然语言回答。
```

但是没有明确规定：

**工具执行完成后，必须先生成自然语言回答，然后再调用 GenerateStructuredOutput。**

这意味着模型可能在完成业务工具调用后，直接进入最终结构化输出工具调用流程，没有产生预期的自然语言文本增量。

需要注意：

这属于结合源码检查与后续实验得出的行为层面判断，不是已经通过底层模型日志证明的唯一原因。

---

## 11. 修改 Prompt 的解决方案

### 11.1 修改原则

本次解决方案没有修改：

- AgentScope 源码。
- DeepSeek 模型适配器。
- MCP 服务端。
- `AgentResponse` Schema。
- `structured_schema` 调用方式。

只修改：

```text
prompts/system_prompt.txt
```

### 11.2 新增规则

在原有 Prompt 中增加：

```text
7. 当任务需要调用工具时：
   - 先调用所需工具。
   - 工具执行完成后，根据工具结果组织简洁的自然语言回答。
   - 然后调用 GenerateStructuredOutput 工具生成最终结构化结果。
   - 不得跳过 GenerateStructuredOutput。
   - 自然语言回答和结构化结果必须保持一致。
```

### 11.3 修改后的预期执行顺序

```text
用户输入
    |
    v
Agent 理解任务
    |
    v
判断是否需要调用工具
    |
    v
执行业务工具
    |
    v
获得工具返回结果
    |
    v
根据工具结果组织自然语言回答
    |
    v
调用 GenerateStructuredOutput
    |
    v
Pydantic AgentResponse 校验
    |
    v
最终 Msg
    |
    v
程序读取 structured_output
```

### 11.4 为什么不直接修改 Python 流式代码

因为本次主要问题并不是 Python 代码不支持打印文本。

普通问答已经证明：

```python
TextBlockDeltaEvent
```

可以正常产生和打印。

DeepSeek 适配器也能够处理文本增量。

因此，本次首先选择调整 Prompt，让模型明确自然语言回答与结构化输出之间的顺序，而不是改动整个流式事件处理逻辑。

### 11.5 修改后的限制

Prompt 是模型行为约束，不是确定性的程序控制流程。

它可以改善模型的执行行为，但不能保证所有请求、所有模型输出都严格遵守相同顺序。

因此，修改后仍然需要使用实际任务进行回归测试。

---

## 12. 修改后的正式 Agent 实现

以下代码保留项目当时使用的主要实现逻辑。

文件：

```text
agents/assistant.py
```

### 12.1 创建 Agent

```python
from agentscope.agent import Agent, ReActConfig
from agentscope.message import Msg
from agentscope.state import AgentState
from agentscope.permission import (
    PermissionBehavior,
    PermissionRule,
)
from agentscope.event._event import TextBlockDeltaEvent

from config.settings import AGENT_NAME
from models.model_factory import create_model
from prompts.prompt_manager import load_system_prompt
from tools.toolkit import create_toolkit, get_mcp_client
from schemas.response import AgentResponse


async def create_assistant(
    state: AgentState | None = None,
) -> Agent:
    """
    创建 AI Agent。

    主要步骤：
    1. 创建 DeepSeek 模型。
    2. 加载系统提示词。
    3. 创建 Toolkit。
    4. 连接高德 MCP。
    5. 配置 MCP 工具权限。
    6. 创建 Agent。
    """

    model = create_model()

    system_prompt = load_system_prompt()

    toolkit = await create_toolkit()

    client = get_mcp_client()

    # 获取需要明确授权的 MCP 工具
    authorized_tools = [
        await client.get_tool("maps_geo"),
        await client.get_tool("maps_regeocode"),
    ]

    if state is None:
        state = AgentState()

    # 获取当前 AgentState 的权限规则
    allow_rules = state.permission_context.allow_rules

    # 为指定工具设置 ALLOW
    for tool in authorized_tools:

        allow_rules[tool.name] = [
            PermissionRule(
                tool_name=tool.name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="userSettings",
            )
        ]

    agent = Agent(
        name=AGENT_NAME,
        system_prompt=system_prompt,
        model=model,
        toolkit=toolkit,
        state=state,
        react_config=ReActConfig(
            max_iters=10,
        ),
    )

    return agent
```

这里有两个需要注意的地方：

1. `state` 允许外部传入，因此会话恢复时可以继续使用已有 AgentState。
2. MCP 权限规则写入当前 State，而不是仅在创建 Toolkit 时配置。

### 12.2 执行一次用户请求

```python
async def run_assistant(
    agent: Agent,
    question: str,
    mode: str = "stream",
) -> AgentResponse:
    """
    执行一次用户请求。

    mode:
        normal：非流式调用。
        stream：流式调用。

    两种模式都启用 AgentResponse。
    """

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

        response = None

        if mode == "normal":

            response = await agent.reply(
                user_msg,
                structured_schema=AgentResponse,
            )

        elif mode == "stream":

            async for event in agent.reply_stream(
                user_msg,
                structured_schema=AgentResponse,
                yield_final_msg=True,
            ):

                if isinstance(
                    event,
                    TextBlockDeltaEvent,
                ):

                    print(
                        event.delta,
                        end="",
                        flush=True,
                    )

                elif isinstance(event, Msg):

                    response = event

            print()

        else:

            raise ValueError(
                f"不支持的调用模式：{mode}"
            )

        if response is None:

            raise RuntimeError(
                "Agent 没有返回最终消息。"
            )

        if response.structured_output is None:

            raise RuntimeError(
                "Agent 没有返回结构化结果。"
            )

        # 对 AgentScope 返回的数据再次执行 Pydantic 校验
        result = AgentResponse.model_validate(
            response.structured_output
        )

        return result

    except Exception as exc:

        return AgentResponse(
            success=False,
            intent="general",
            result="",
            error=(
                "Agent 执行失败，异常类型："
                f"{type(exc).__name__}"
            ),
        )
```

### 12.3 为什么最终还要执行 model_validate()

AgentScope 的特殊工具已经执行了 Schema 校验。

项目在读取最终结果时又执行一次：

```python
AgentResponse.model_validate(
    response.structured_output
)
```

这是项目自身对返回数据的再次校验。

最终仍然保证：

- 字段完整。
- 字段类型正确。
- `intent` 只能取允许的值。
- 不允许额外字段。

---

## 13. 修改后的测试记录

### 13.1 普通问答测试

测试问题：

```text
你好，请用两句话介绍一下你自己。
```

测试目标：

1. 普通问答可以正常产生自然语言文本增量。
2. 结构化输出仍然正常。
3. 最终返回 `AgentResponse`。

测试结果：

- 普通问答产生 `TextBlockDeltaEvent`。
- 自然语言内容逐步输出。
- 最终结构化输出成功。

结论：通过。

### 13.2 故宫经纬度查询

测试问题：

```text
告诉我故宫的经纬度。
```

修改后观察到的关键事件顺序：

```text
ModelCallStartEvent

TextBlockStartEvent
TextBlockDeltaEvent

ToolCallStartEvent
ToolCallEndEvent

ToolResultStartEvent
ToolResultEndEvent

ModelCallStartEvent

TextBlockStartEvent
TextBlockDeltaEvent
...
TextBlockEndEvent

ToolCallStartEvent
ToolCallEndEvent

ToolResultStartEvent
ToolResultEndEvent

ReplyEndEvent
Msg
```

最重要的变化：

MCP 工具执行完成后，模型重新产生了自然语言文本增量。

最终结构化结果：

```json
{
  "success": true,
  "intent": "general",
  "result": "故宫位于中国北京市东城区，经纬度为：经度 116.397029，纬度 39.917839。",
  "error": null
}
```

结论：通过。

注意：以上是当时记录的关键事件顺序，不是完整逐事件原始日志。

### 13.3 南京经纬度查询

测试问题：

```text
告诉我南京的经纬度。
```

自然语言回答：

```text
南京的经纬度约为：

东经 118.796624°，
北纬 32.059344°。
```

最终结构化结果：

```json
{
  "success": true,
  "intent": "general",
  "result": "南京（江苏省南京市）的经纬度约为：东经118.796624°，北纬32.059344°。",
  "error": null
}
```

结论：通过。

### 13.4 八达岭长城站多步骤查询

测试问题：

```text
请查询八达岭长城高铁站的经纬度，
然后根据经纬度查询它所属的详细行政区信息，
最后总结查询结果。
```

自然语言回答：

```text
八达岭长城站（八达岭长城高铁站）的坐标为：

东经 116.011135°，
北纬 40.359328°。

行政区信息：

国家：中国
省：北京市
市：北京市
区：延庆区

行政区划代码：110119
```

最终结构化结果：

```json
{
  "success": true,
  "intent": "general",
  "result": "八达岭长城站（八达岭长城高铁站）的经纬度为东经116.011135°、北纬40.359328°。根据经纬度反查，所属行政区为：中国 北京市 延庆区（省市均为北京市，行政区划代码110119）。",
  "error": null
}
```

结论：通过。

需要注意：

该测试没有保留 DEBUG 事件记录，因此只能确认最终任务结果符合预期，不能仅凭回答确认 Agent 实际调用了几次工具及其具体执行顺序。

---

## 14. 后续回归测试：西安查询与连续加法

前面的修改已经改善了 MCP + `structured_schema` 时的自然语言输出问题。

但在后续实际运行中，又发现了另一个问题：

**流式输出已经恢复，但计算任务的过程仍然不够详细。**

这两个问题必须分开分析。

### 14.1 西安经纬度和行政区查询

启动命令：

```powershell
(.venv) PS E:\A-work\demo> python main.py
```

控制台输出：

```text
========================================
       AI Agent Assistant
========================================
高德 MCP 连接成功！
Toolkit 创建成功！

Agent 创建成功！
当前会话：临时会话
当前调用模式：流式
输入 /help 查看支持的命令。

【临时会话 | 流式】请输入问题：
告诉我西安的经纬度，并将当地所属的行政划分找出来
最后整理给我

我现在为西安市查询经纬度和行政区划。

========== 结构化结果 ==========
{
  "success": true,
  "intent": "general",
  "result": "西安市经纬度为 108.939645, 34.343207（东经108.939645°，北纬34.343207°）；所属行政区划：中国 陕西省 西安市（行政代码 610100，市级）。",
  "error": null
}
================================
```

这次测试确认：

1. 高德 MCP 连接成功。
2. Toolkit 创建成功。
3. Agent 创建成功。
4. 流式模式正常启动。
5. 模型产生了自然语言提示。
6. 最终生成了结构化 JSON。
7. `AgentResponse` 字段符合预期。

查询结果：

| 项目 | 结果 |
|---|---|
| 地点 | 西安市 |
| 经度 | 108.939645 |
| 纬度 | 34.343207 |
| 国家 | 中国 |
| 省级行政区 | 陕西省 |
| 市级行政区 | 西安市 |
| 行政区划代码 | 610100 |

需要注意：

这次正式运行只打印了 `TextBlockDeltaEvent` 和最终结构化结果，没有打印完整 MCP 工具事件。

因此，不能单凭这段控制台输出判断 Agent 实际调用了几次地图工具。

### 14.2 连续加法测试

继续输入：

```text
1+1+2+4+5+6+4+5+7
```

控制台关键原始输出：

```text
【20261217_174200 | 流式】请输入问题：
1+1+2+4+5+6+4+5+7

这是一个数学计算任务，我先读取计算器技能文档。
我已读取计算器技能文档，现在按顺序进行加法运算。

========== 结构化结果 ==========
{
  "success": true,
  "intent": "calculation",
  "result": "1+1+2+4+5+6+4+5+7 = 35",
  "error": null
}
================================
```

测试结果：

```text
1+1+2+4+5+6+4+5+7 = 35
```

计算结果正确，结构化输出正常。

但是没有看到完整的中间计算步骤。

例如用户希望看到：

```text
1 + 1 = 2
2 + 2 = 4
4 + 4 = 8
8 + 5 = 13
13 + 6 = 19
19 + 4 = 23
23 + 5 = 28
28 + 7 = 35
```

而实际只看到：

```text
这是一个数学计算任务，我先读取计算器技能文档。
我已读取计算器技能文档，现在按顺序进行加法运算。
```

随后直接输出最终 JSON。

### 14.3 这是不是流式输出再次失效？

不是同一个问题。

最新测试已经能够观察到自然语言输出：

```text
这是一个数学计算任务，我先读取计算器技能文档。
我已读取计算器技能文档，现在按顺序进行加法运算。
```

这说明已经有可见的文本内容。

最终 JSON 也正常生成。

现在的问题是：

**模型没有展示足够详细的计算过程，而不是流式输出完全没有工作。**

---

## 15. 为什么计算过程没有完整显示

需要从三个层面区分。

### 15.1 流式输出不等于自动展示工具执行过程

当前正式代码：

```python
if isinstance(event, TextBlockDeltaEvent):

    print(
        event.delta,
        end="",
        flush=True,
    )

elif isinstance(event, Msg):

    response = event
```

只会打印模型自然语言文本。

如果 Agent 内部执行：

```text
Skill
  |
  v
add
  |
  v
add
  |
  v
add
  |
  v
GenerateStructuredOutput
```

程序没有处理对应工具事件的话，用户也不会看到这些执行过程。

因此：

- Agent 执行了工具，不等于终端会显示工具调用。
- 工具返回了结果，不等于模型会逐条解释结果。
- 最终 JSON 正确，不等于中间过程已经完整展示。

### 15.2 模型生成的自然语言内容可能很少

模型可能只生成：

```text
我将使用计算器进行计算。
```

也可能生成：

```text
1 + 1 = 2
2 + 2 = 4
4 + 4 = 8
...
```

这取决于当前 Prompt、Skill 内容以及模型的实际生成行为。

如果只要求模型完成计算并返回结果，它可能直接执行工具并给出最终答案，而不会主动展开每一步。

### 15.3 工具执行事件和自然语言事件不是一回事

例如：

```text
ToolCallStartEvent
ToolCallDeltaEvent
ToolCallEndEvent
ToolResultStartEvent
ToolResultTextDeltaEvent
ToolResultEndEvent
```

这些事件反映的是工具执行过程。

而：

```text
TextBlockDeltaEvent
```

反映的是自然语言文本增量。

二者不能混为一谈。

如果需要向用户展示详细计算过程，需要分别考虑：

1. 如何观察工具实际调用。
2. 如何展示工具返回结果。
3. 如何要求模型组织自然语言解释。
4. 如何保证最终结构化输出不受影响。

### 15.4 当前仍缺少的证据

最新连续加法测试没有保留完整 DEBUG 事件日志。

所以目前不能确认：

- `add` 工具是否被调用。
- `add` 工具被调用了几次。
- 每次调用的参数是什么。
- 每次调用返回了什么。
- 模型是否执行了多次计算但没有展示。
- 还是模型直接调用了一次工具完成整个计算。

这些问题需要通过独立事件调试测试验证。

不能仅凭最终结果 `35` 推断工具执行次数。

---

## 16. 后续调试：观察完整事件流

在继续修改计算 Skill 或正式 Prompt 前，应该先观察 Agent 实际产生了哪些事件。

### 16.1 事件调试的目标

针对：

```text
1+1+2+4+5+6+4+5+7
```

需要记录：

| 检查项 | 需要确认的内容 |
|---|---|
| Skill | 是否调用 Calculator Skill |
| 工具调用 | 是否调用 `add` |
| 调用次数 | `add` 实际执行几次 |
| 调用参数 | 每次加法传入什么参数 |
| 工具结果 | 每次调用返回什么结果 |
| 自然语言 | 是否产生中间计算过程 |
| 结构化输出 | 是否调用 GenerateStructuredOutput |

### 16.2 先检查事件类

不要直接猜测事件字段。

使用：

```powershell
@'
import inspect

from agentscope.event._event import (
    ToolCallStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolResultStartEvent,
    ToolResultTextDeltaEvent,
    ToolResultEndEvent,
)

event_classes = [
    ToolCallStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolResultStartEvent,
    ToolResultTextDeltaEvent,
    ToolResultEndEvent,
]

for event_cls in event_classes:

    print(f"\n========== {event_cls.__name__} ==========")

    print("签名：")
    print(inspect.signature(event_cls))

    print("源码：")
    print(inspect.getsource(event_cls))
'@ | python
```

本机已验证的字段：

```python
event.tool_call_name
event.tool_call_id
event.reply_id
event.delta
```

不要使用未经检查的：

```python
event.tool_call.name
event.tool_call.input
```

### 16.3 事件调试代码结构

下面是后续调试时可以采用的代码结构。

它用于观察事件，不应直接替换正式 `run_assistant()`。

```python
async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):

    print(
        f"\n[EVENT] {type(event).__name__}"
    )

    if isinstance(event, TextBlockDeltaEvent):

        print(
            f"[TEXT] {event.delta}",
            end="",
            flush=True,
        )

    elif isinstance(event, ToolCallStartEvent):

        print(
            f"[TOOL START] "
            f"name={event.tool_call_name}, "
            f"id={event.tool_call_id}"
        )

    elif isinstance(event, ToolCallDeltaEvent):

        print(
            f"[TOOL DELTA] "
            f"id={event.tool_call_id}, "
            f"delta={event.delta}"
        )

    elif isinstance(event, ToolCallEndEvent):

        print(
            f"[TOOL END] "
            f"id={event.tool_call_id}"
        )

    elif isinstance(event, Msg):

        response = event

        print(
            "\n[FINAL STRUCTURED OUTPUT]"
        )

        print(
            response.structured_output
        )
```

说明：

- 上面展示的是事件观察代码结构。
- 不同事件的字段需要先根据本机签名确认。
- `ToolResultTextDeltaEvent` 的具体字段也应先检查。
- 如果需要观察确认事件，还应增加 `RequireUserConfirmEvent` 和 `RequireExternalExecutionEvent` 的处理。

### 16.4 为什么建议使用独立测试脚本

不要直接在正式 `main.py` 中加入大量 DEBUG 输出。

建议在：

```text
test/
```

目录下创建独立测试脚本。

例如：

```text
test/
├── test_agent_reply_modes.py
├── test_agent_mcp.py
└── test_agent_stream_events.py
```

其中 `test_agent_stream_events.py` 专门观察：

- 文本事件。
- 工具调用事件。
- 工具返回事件。
- 最终结构化结果。

这样不会影响正式命令行交互输出。

---

## 17. 两类问题的最终区别

经过本次排查，必须将问题分成两个阶段。

### 17.1 第一阶段：MCP + structured_schema 时自然语言增量异常

现象：

- 普通问答可以流式输出。
- MCP 不启用结构化输出时可以流式输出。
- MCP 启用结构化输出时最初未观察到预期文本增量。

处理：

- 检查 `reply_stream()`。
- 检查 `_reply()`。
- 检查 `_reply_impl()`。
- 检查 `_GenerateStructuredOutput`。
- 检查 DeepSeek 适配器。
- 修改 System Prompt，明确业务工具、自然语言回答和结构化输出的顺序。

结果：

故宫、南京、八达岭等 MCP 测试均能够正常得到自然语言结果和结构化结果。

### 17.2 第二阶段：计算过程不够详细

现象：

- 流式输出已经恢复。
- Calculator Skill 能够被读取。
- 模型产生了少量自然语言提示。
- 最终计算结果正确。
- 但没有展示完整的逐步计算过程。

处理方向：

- 先记录完整事件流。
- 确认工具实际调用次数和参数。
- 确认工具返回结果。
- 再检查 Skill 和 Prompt 对过程展示的要求。
- 保持 `structured_schema=AgentResponse` 不变。

结果：

截至当前记录，详细计算过程展示问题仍待进一步验证。

---

## 18. 最终测试汇总

| 测试场景 | 结果 | 说明 |
|---|---|---|
| 普通问答流式输出 | 通过 | 能产生自然语言文本增量 |
| 普通问答结构化输出 | 通过 | 返回 AgentResponse |
| MCP 不启用结构化输出 | 通过 | 曾经确认可以流式输出 |
| 故宫经纬度查询 | 通过 | 自然语言和 JSON 正常 |
| 南京经纬度查询 | 通过 | 自然语言和 JSON 正常 |
| 八达岭长城站多步骤查询 | 通过 | 坐标、行政区和 JSON 正常 |
| 西安经纬度查询 | 通过 | 最新运行正常 |
| 连续加法计算 | 通过 | 最终结果 35 |
| MCP 工具权限 | 部分工具已授权 | maps_geo、maps_regeocode 为 ALLOW |
| 未授权 MCP 工具 | 保持默认 ASK | 不代表连接失败 |
| 详细计算过程展示 | 待验证 | 需要完整事件日志 |

---

## 19. 本次排查中的技术经验

### 19.1 不要仅根据最终 JSON 判断流式是否正常

最终 JSON 成功，只能说明结构化输出完成。

不能证明自然语言增量一定产生，也不能证明工具执行过程已经展示。

需要同时观察：

- `TextBlockDeltaEvent`
- 工具调用事件
- 工具返回事件
- 最终 `Msg`

### 19.2 不要认为 MCP 本身不支持流式输出

MCP 工具调用、模型文本增量和结构化输出是不同的执行环节。

工具调用不意味着模型一定无法继续产生文本增量。

### 19.3 不要把 GenerateStructuredOutput 当作业务工具

它是 AgentScope 在结构化输出模式下动态注册的特殊工具。

业务工具负责完成用户任务。

`GenerateStructuredOutput` 负责生成最终符合 Schema 的结果。

### 19.4 不要随意移除 structured_schema

项目需要严格结构化输出，因此始终保留：

```python
structured_schema=AgentResponse
```

最终仍然通过：

```python
AgentResponse.model_validate(
    response.structured_output
)
```

校验。

### 19.5 不要将工具事件和文本事件混为一谈

工具调用事件不会自动显示成自然语言。

如果程序只打印：

```python
TextBlockDeltaEvent
```

那么工具调用和工具返回事件不会被显示。

### 19.6 不要根据其他版本猜测事件字段

AgentScope 1.x 和 2.x 的 API 不能直接混用。

本项目使用 AgentScope 2.0.13，遇到不确定的类、方法和属性，应使用：

```python
inspect.signature()
inspect.getsource()
```

检查本机安装版本。

### 19.7 Prompt 是行为约束，不是确定性流程控制

Prompt 可以让模型更倾向于按照指定顺序执行：

```text
业务工具
    |
    v
自然语言回答
    |
    v
GenerateStructuredOutput
```

但不能保证所有情况下都完全遵守。

需要结合实际事件日志验证。

---

## 20. 最终结论

本次排查解决的是 AgentScope 2.0.13 中 MCP 工具调用与结构化输出同时启用时，曾经出现的自然语言流式输出异常。

通过本机源码检查，确认：

1. `reply_stream()` 主要负责转发内部事件。
2. `structured_schema` 会动态注册 `_GenerateStructuredOutput`。
3. `GenerateStructuredOutput` 通过 Pydantic 校验结构化参数。
4. DeepSeek 适配器能够解析文本增量和工具调用增量。
5. 原始 Prompt 没有明确约束业务工具执行后自然语言回答与结构化输出工具之间的顺序。

最终通过修改：

```text
prompts/system_prompt.txt
```

明确规定：

```text
先调用业务工具
    |
    v
根据工具结果组织自然语言回答
    |
    v
调用 GenerateStructuredOutput
    |
    v
返回最终 AgentResponse
```

在不修改 AgentScope 源码、不修改 DeepSeek 适配器、不移除 `structured_schema` 的前提下，完成了普通问答、故宫、南京、八达岭和西安等测试。

但后续又发现计算任务虽然能够正常流式输出并返回正确 JSON，仍然没有展示完整的中间计算过程。

这属于新的问题，需要通过完整事件日志确认实际工具调用情况，再进一步调整 Skill、Prompt 或终端事件展示逻辑。

**最终原则：保留 AgentScope 的严格结构化输出机制，同时分别处理自然语言流式输出、工具执行过程展示和最终结构化结果，不能将三者混为一谈。**

---

## 21. 后续回归测试清单

### 基础功能

- [ ] 启动 `python main.py`，确认 MCP 连接成功。
- [ ] 普通问答能够产生文本增量。
- [ ] 普通问答能够返回 AgentResponse。
- [ ] 非流式 `reply()` 能正常返回结构化结果。
- [ ] 流式 `reply_stream()` 能正常返回最终 Msg。

### MCP 功能

- [ ] 查询故宫经纬度。
- [ ] 查询南京经纬度。
- [ ] 查询西安经纬度及行政区划。
- [ ] 查询八达岭长城站经纬度及详细行政区。
- [ ] 检查 maps_geo 和 maps_regeocode 授权规则。
- [ ] 确认未授权工具仍保持默认 ASK。

### 结构化输出

- [ ] 保留 `structured_schema=AgentResponse`。
- [ ] 确认 GenerateStructuredOutput 正常执行。
- [ ] 确认 `structured_output` 不为空。
- [ ] 确认 Pydantic 校验成功。
- [ ] 确认自然语言与 JSON 内容一致。

### 计算任务

- [ ] 测试 `128*23`。
- [ ] 测试连续加法。
- [ ] 观察 Calculator Skill 是否被读取。
- [ ] 观察 `add` 工具实际调用次数。
- [ ] 观察每次工具调用参数。
- [ ] 观察每次工具返回结果。
- [ ] 确认模型是否生成逐步计算说明。
- [ ] 确认最终结果仍然符合 AgentResponse。

### 调试输出

- [ ] 单独运行事件调试脚本。
- [ ] 记录 TextBlockDeltaEvent。
- [ ] 记录 ToolCallStartEvent。
- [ ] 记录 ToolCallDeltaEvent。
- [ ] 记录 ToolCallEndEvent。
- [ ] 记录 ToolResult 相关事件。
- [ ] 记录最终 Msg。
- [ ] 不在正式交互入口长期保留无关 DEBUG 输出。

---

文档版本：2.0

适用环境：AgentScope 2.0.13 + DeepSeek + 高德地图 MCP

记录依据：2026-12-17 项目实际源码检查、Prompt 修改、工具调用测试及命令行运行记录。