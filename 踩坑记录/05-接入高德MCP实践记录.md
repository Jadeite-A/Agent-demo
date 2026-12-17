# AgentScope 2.0.13 接入高德地图 MCP 完整实践记录

> 日期：2026-12-17  
> 项目：AI Agent Assistant  
> 技术栈：Python + AgentScope 2.0.13 + DeepSeek + 高德地图 MCP  
> 项目路径：`E:\A-work\demo`  
> 文档范围：MCP 环境准备、连接配置、工具发现、工具调用、权限控制、Agent 集成、流式输出和结构化输出测试。  
> **不包含会话命令及会话管理功能的重构内容。**

---

# 一、项目目标

本次工作的目标是在已有 AgentScope 2.0.13 项目中接入高德地图 MCP，让 AI Agent 能够通过 MCP 获取地图相关能力。

接入完成后，期望实现：

1. Agent 能够识别用户的地图查询需求。
2. Agent 可以自主决定是否调用 MCP 工具。
3. Agent 能够调用高德地图提供的地理编码、逆地理编码、路线规划等工具。
4. 可以控制 MCP 工具的调用权限。
5. MCP 工具调用过程能够与 AgentScope 流式输出兼容。
6. 最终回答必须符合 `AgentResponse` Pydantic Schema。
7. 普通工具、Skills 和 MCP 工具能够在同一个 Toolkit 中协同工作。

## 1.1 技术环境

| 项目 | 实际配置 |
|---|---|
| 操作系统 | Windows |
| Python | 3.15 |
| AgentScope | 2.0.13 |
| MCP SDK | 2.3.0 |
| 大模型服务 | DeepSeek |
| 模型名称 | deepseek-chat |
| MCP 服务 | 高德地图 MCP |
| 项目路径 | `E:\A-work\demo` |
| 虚拟环境 | `.venv` |

本次实践以本机安装的 AgentScope 2.0.13 为准，不混用 AgentScope 1.x 的 API。

---

# 二、准备高德地图 MCP

## 2.1 申请高德地图 Key

首先需要准备高德地图 API Key。

申请完成后，使用高德地图提供的 MCP 服务地址：

```text
https://mcp.amap.com/mcp?key=你的高德地图Key
```

这里使用的是高德地图提供的 HTTP MCP 服务。

注意：

- Key 属于敏感配置。
- 不要直接写入 Python 源代码。
- 不要提交到 Git 仓库。
- 统一通过 `.env` 和项目配置模块读取。

## 2.2 配置环境变量

项目根目录创建或修改 `.env`：

```dotenv
DEEPSEEK_API_KEY=你的DeepSeek_Key
GAODE_API_KEY=你的高德地图_Key
```

项目原本已经使用 DeepSeek，因此这里是在原有配置基础上增加 `GAODE_API_KEY`。

同时确保 `.env` 已加入 `.gitignore`：

```gitignore
.env
```

## 2.3 统一读取配置

本项目采用统一配置管理方式：

```text
.env
  ↓
config/settings.py
  ↓
其他业务模块
```

不要在 MCP 测试文件中直接调用 `load_dotenv()` 或 `os.getenv()`。

统一由 `config/settings.py` 负责读取和分发环境变量。

例如：

```python
# config/settings.py

import os
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
GAODE_API_KEY = os.getenv("GAODE_API_KEY")
```

以上是配置管理方式的示意。实际项目应以已有 `settings.py` 为准，不要重复创建配置入口。

---

# 三、了解 AgentScope 2.0.13 的 MCP API

这是本次接入过程中非常重要的一步。

我们没有直接按照其他版本的示例编写代码，而是先检查本机 AgentScope 实际提供的 API。

## 3.1 检查 MCP 模块导出

实际检查发现：

```python
from agentscope.mcp import (
    MCPClient,
    HttpMCPConfig,
    StdioMCPConfig,
)
```

当前版本使用的是：

- `MCPClient`
- `HttpMCPConfig`
- `StdioMCPConfig`

实际环境中：

```text
agentscope==2.0.13
mcp==2.3.0
```

注意不要将其他版本中的客户端类名直接套用到当前项目。

## 3.2 MCPClient 的连接方式

本项目使用：

```python
MCPClient(
    name="amap_maps",
    is_stateful=False,
    mcp_config=HttpMCPConfig(
        url="https://mcp.amap.com/mcp?key=你的高德地图Key"
    ),
)
```

参数说明：

| 参数 | 说明 |
|---|---|
| `name` | MCP 客户端名称 |
| `is_stateful` | 是否使用有状态连接 |
| `mcp_config` | MCP 连接配置 |
| `HttpMCPConfig` | HTTP MCP 服务配置 |
| `url` | MCP 服务地址 |

本项目实际采用：

```python
is_stateful=False
```

连接成功后，可以通过客户端发现服务端提供的工具。

---

# 四、连接高德地图 MCP

## 4.1 创建 MCPClient

建议在项目的工具初始化模块中统一创建 MCP 客户端。

本项目对应文件：

```text
tools/toolkit.py
```

核心连接代码：

```python
from agentscope.mcp import MCPClient, HttpMCPConfig

from config.settings import GAODE_API_KEY


mcp_client = MCPClient(
    name="amap_maps",
    is_stateful=False,
    mcp_config=HttpMCPConfig(
        url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}"
    ),
)

await mcp_client.connect()
```

注意：

`connect()` 是异步操作，需要使用 `await`。

## 4.2 测试 MCP 连接

单独建立测试文件：

```text
test/test_mcp_connection.py
```

通过连接测试确认：

1. 能否成功连接高德 MCP。
2. 能否发现服务端工具。
3. 能否获取工具名称。
4. 能否正常关闭客户端。

执行：

```powershell
python -m test.test_mcp_connection
```

实际测试结果：

```text
高德 MCP 连接成功！
```

成功发现了 15 个高德地图工具。

其中包含：

```text
mcp__amap_maps__maps_geo
```

还包括路线规划、地点搜索、天气查询等地图相关能力。

**结论：高德地图 MCP 的 HTTP 连接和工具发现均已验证成功。**

---

# 五、MCP 工具发现与调用

## 5.1 MCPClient 没有 call_tool()

连接成功后，我们尝试检查 MCPClient 的工具调用接口。

最初容易想到：

```python
await client.call_tool(...)
```

但实际检查发现：

**AgentScope 2.0.13 的 MCPClient 没有 `call_tool()` 方法。**

检查其公开方法后，发现当前版本提供：

```text
get_tool
list_raw_tools
list_tools
```

因此，需要使用 AgentScope 封装后的 MCPTool 进行调用。

## 5.2 使用 get_tool 获取工具

例如，获取高德地图地理编码工具：

```python
tool = await client.get_tool("maps_geo")
```

这里传入的是原始工具名称：

```text
maps_geo
```

而不是完整名称：

```text
mcp__amap_maps__maps_geo
```

AgentScope 在 Toolkit 中会使用带 MCP 客户端前缀的名称。

## 5.3 直接调用 MCPTool

获取工具后，可以直接执行：

```python
result = await tool(
    address="天安门广场",
    city="北京市",
)
```

注意：

- `get_tool()` 是异步方法。
- 获取工具需要 `await`。
- 调用 MCPTool 同样需要 `await`。
- 参数需要符合对应工具的输入 Schema。

## 5.4 实际测试结果

测试地点：

```text
天安门广场
```

实际返回的主要信息：

| 字段 | 结果 |
|---|---|
| 经度 | 116.397755 |
| 纬度 | 39.903182 |
| 行政区 | 东城区 |
| 行政区划代码 | 110101 |

这证明 MCP 不仅连接成功，而且已经能够实际执行地图查询。

---

# 六、将 MCP 接入 Toolkit

前面已经完成了 MCPClient 的连接和独立工具调用。

但独立调用并不是最终目标。

最终希望 Agent 自己判断是否需要使用 MCP 工具，因此需要将 MCPClient 接入 AgentScope Toolkit。

## 6.1 Toolkit 的作用

Toolkit 是 AgentScope 中管理工具的组件。

可以将其理解为 Agent 的工具箱。

本项目中的工具包括：

- 计算器工具。
- 日期时间工具。
- Skills 对应的能力。
- 高德地图 MCP 工具。

接入 MCP 后，Agent 可以通过统一的 Toolkit 获取可用工具。

## 6.2 创建 Toolkit

AgentScope 2.0.13 中使用：

```python
from agentscope.tool import Toolkit
```

接入 MCP：

```python
toolkit = Toolkit(
    mcps=[mcp_client],
)
```

本项目最终是在原有 Toolkit 创建逻辑中整合 MCP，而不是单独创建一个与业务工具分离的 Agent。

## 6.3 Toolkit.add_tool 是异步方法

在检查 API 的过程中，还确认了：

```python
await toolkit.add_tool(...)
```

是当前版本的正确调用方式。

不要直接按照其他版本示例使用不存在的方法。

本次实际确认的 Toolkit 接口包括：

```python
await toolkit.add_tool(...)
await toolkit.get_tool(...)
await toolkit.get_tool_schemas()
await toolkit._get_available_tools()
```

其中 `_get_available_tools()` 属于内部方法，主要用于源码分析和调试，不建议在正式业务代码中依赖它。

## 6.4 MCP 工具的完整名称

接入 Toolkit 后，工具名称会带上 MCP 客户端名称前缀。

例如：

```text
mcp__amap_maps__maps_geo
```

名称组成：

```text
mcp__ + MCP客户端名称 + __ + 原始工具名称
```

因此：

```text
maps_geo
```

和：

```text
mcp__amap_maps__maps_geo
```

在不同 API 场景下用途不同：

- `client.get_tool()` 使用原始名称。
- Toolkit 中的工具标识使用完整名称。

---

# 七、MCP 工具权限控制

这是本次 MCP 接入中非常重要的一部分。

MCP 工具能够被 Agent 发现，不代表 Agent 就一定拥有调用权限。

AgentScope 2.0.13 提供了权限控制机制。

## 7.1 检查默认权限

首先检查 MCP 工具的默认权限。

本次测试：

```text
授权目标：
mcp__amap_maps__maps_geo

未授权工具：
mcp__amap_maps__maps_direction_bicycling
```

测试发现：

```text
maps_geo:
PermissionBehavior.ASK
```

说明默认情况下，工具调用需要用户确认。

这是一种权限保护机制。

## 7.2 权限相关 API

实际使用的导入路径：

```python
from agentscope.permission import (
    PermissionBehavior,
    PermissionRule,
)

from agentscope.state import AgentState
```

本次还检查了：

- `PermissionContext`
- `PermissionRule`
- `PermissionBehavior`
- `AgentState`

其中：

| 类型 | 作用 |
|---|---|
| `PermissionContext` | 保存权限上下文 |
| `PermissionRule` | 定义具体权限规则 |
| `PermissionBehavior` | 定义权限行为 |
| `AgentState` | 保存 Agent 状态 |

## 7.3 PermissionBehavior

本次实际关注的权限行为：

```python
PermissionBehavior.ASK
PermissionBehavior.ALLOW
```

含义：

| 权限 | 说明 |
|---|---|
| ASK | 调用前需要确认 |
| ALLOW | 允许调用 |

## 7.4 为指定工具配置 ALLOW

项目希望自动允许地理编码和逆地理编码工具调用，而不是默认放开所有 MCP 工具。

使用：

```python
PermissionRule(
    tool_name=tool.name,
    rule_content=None,
    behavior=PermissionBehavior.ALLOW,
    source="userSettings",
)
```

将规则加入：

```python
state.permission_context.allow_rules
```

完整逻辑：

```python
allow_rules = state.permission_context.allow_rules

allow_rules[tool.name] = [
    PermissionRule(
        tool_name=tool.name,
        rule_content=None,
        behavior=PermissionBehavior.ALLOW,
        source="userSettings",
    )
]
```

注意：以上代码展示的是单个工具的授权逻辑。

## 7.5 权限测试结果

实际测试：

| 工具 | 授权前 | 授权后 |
|---|---|---|
| maps_geo | ASK | ALLOW |
| maps_direction_bicycling | ASK | ASK |

测试证明：

**可以只授权指定 MCP 工具，而不影响其他工具的默认权限。**

这符合项目的最小权限原则。

---

# 八、将 MCP 与权限配置集成到 Agent

前面的工作分别完成了：

1. MCP 连接。
2. 工具发现。
3. 工具独立调用。
4. Toolkit 集成。
5. MCP 权限控制。

接下来将这些内容整合到正式 Agent 创建流程中。

本项目对应：

```text
agents/assistant.py
```

## 8.1 创建 Agent 的基本思路

Agent 创建过程：

```text
创建 DeepSeek Model
        ↓
加载 System Prompt
        ↓
创建 Toolkit
        ↓
获取 MCP Client
        ↓
获取需要授权的 MCP 工具
        ↓
配置 AgentState 权限
        ↓
创建 Agent
```

## 8.2 授权地图工具

项目选择授权：

```python
authorized_tools = [
    await client.get_tool("maps_geo"),
    await client.get_tool("maps_regeocode"),
]
```

这两个工具分别用于：

- `maps_geo`：地理编码，地址转经纬度。
- `maps_regeocode`：逆地理编码，根据经纬度查询行政区等地址信息。

## 8.3 创建 AgentState

如果外部没有传入状态：

```python
if state is None:
    state = AgentState()
```

然后获取权限规则：

```python
allow_rules = state.permission_context.allow_rules
```

逐个添加授权规则：

```python
for tool in authorized_tools:
    allow_rules[tool.name] = [
        PermissionRule(
            tool_name=tool.name,
            rule_content=None,
            behavior=PermissionBehavior.ALLOW,
            source="userSettings",
        )
    ]
```

## 8.4 创建 Agent

最终创建 Agent：

```python
agent = Agent(
    name=AGENT_NAME,
    system_prompt=system_prompt,
    model=model,
    toolkit=toolkit,
    state=state,
    react_config=ReActConfig(max_iters=10),
)
```

其中：

| 参数 | 作用 |
|---|---|
| `name` | Agent 名称 |
| `system_prompt` | 系统提示词 |
| `model` | DeepSeek 模型 |
| `toolkit` | 工具集合，包含 MCP |
| `state` | Agent 状态及权限配置 |
| `react_config` | ReAct 执行配置 |

这里的 `max_iters=10` 是本项目使用的实际配置。

## 8.5 当前 Agent 的能力

整合完成后，Agent 能够使用：

- 原有计算器工具。
- 日期时间工具。
- calculator Skill。
- task-analyzer Skill。
- 高德地图 MCP 工具。

Agent 不需要由用户明确指定每次调用哪个工具，而是根据任务和 Prompt 自行判断。

---

# 九、MCP 独立调用测试

在正式使用 Agent 之前，先通过独立测试验证 MCP 工具本身。

本次实际完成了天安门广场和故宫等地点的查询。

## 9.1 地理编码测试

测试问题：

```text
请查询天安门广场的经纬度、
所属行政区，并告诉我查询结果。
```

核心调用：

```python
tool = await client.get_tool("maps_geo")

result = await tool(
    address="天安门广场",
    city="北京市",
)
```

实际查询结果包括：

```text
经度：116.397755
纬度：39.903182
行政区：东城区
行政区划代码：110101
```

## 9.2 故宫查询

测试地点：

```text
北京故宫
```

实际查询结果：

```text
经度：116.397029
纬度：39.917839
```

## 9.3 逆地理编码测试

逆地理编码工具：

```text
maps_regeocode
```

用途：

根据经纬度反查地址和行政区信息。

项目最终将它与 `maps_geo` 一起接入 Agent，并对两个工具分别配置权限。

---

# 十、Agent 调用 MCP 测试

独立 MCP 调用成功后，开始验证 Agent 是否能够自主调用 MCP。

## 10.1 非流式调用

AgentScope 2.0.13 中：

```python
response = await agent.reply(
    user_msg,
    structured_schema=AgentResponse,
)
```

`reply()` 是异步方法，需要 `await`。

非流式调用会等待本次 Agent 回复流程完成，再获得最终消息。

## 10.2 流式调用

流式调用：

```python
async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):
    ...
```

本项目使用：

```python
yield_final_msg=True
```

是为了在事件流结束前也能获取最终 `Msg`。

## 10.3 MCP 调用测试

测试问题：

```text
请查询天安门广场的经纬度、
所属行政区，并告诉我查询结果。
```

测试确认：

- Agent 能够理解地点查询任务。
- 能够调用高德 MCP 工具。
- 能够获得实际查询结果。
- 最终能够返回结构化结果。

这证明 MCP 不仅能独立调用，也已经成功集成到 Agent 的工具调用流程中。

---

# 十一、流式输出事件分析

在验证 Agent 调用 MCP 的过程中，我们专门检查了 AgentScope 的流式事件。

## 11.1 主要事件类型

本次测试涉及：

| 事件 | 说明 |
|---|---|
| `ReplyStartEvent` | 回复开始 |
| `HintBlockEvent` | 提示信息 |
| `ModelCallStartEvent` | 模型调用开始 |
| `TextBlockStartEvent` | 文本块开始 |
| `TextBlockDeltaEvent` | 文本增量 |
| `TextBlockEndEvent` | 文本块结束 |
| `ToolCallStartEvent` | 工具调用开始 |
| `ToolCallDeltaEvent` | 工具调用参数增量 |
| `ToolCallEndEvent` | 工具调用结束 |
| `ToolResultStartEvent` | 工具结果开始 |
| `ToolResultTextDeltaEvent` | 工具结果文本增量 |
| `ToolResultEndEvent` | 工具结果结束 |
| `ModelCallEndEvent` | 模型调用结束 |
| `ReplyEndEvent` | 回复结束 |
| `Msg` | 最终消息 |

## 11.2 一般 MCP 调用过程

不考虑结构化输出时，典型过程为：

```text
ReplyStartEvent
    ↓
ModelCallStartEvent
    ↓
TextBlockDeltaEvent
    ↓
ToolCallStartEvent
    ↓
ToolCallDeltaEvent
    ↓
ToolCallEndEvent
    ↓
ToolResultStartEvent
    ↓
ToolResultTextDeltaEvent
    ↓
ToolResultEndEvent
    ↓
ModelCallStartEvent
    ↓
TextBlockDeltaEvent
    ↓
ReplyEndEvent
    ↓
Msg
```

需要注意：

实际事件数量和顺序取决于模型的执行过程，并不保证每次都完全一致。

## 11.3 MCP 流式测试

本项目建立了独立测试：

```text
test/test_mcp_stream.py
```

测试结果证明：

在不启用结构化输出的情况下，MCP 调用过程中能够正常产生文本增量。

实际测试统计：

- 1 次 `ToolCallStartEvent`。
- 40 次文本增量事件。
- 最终 Msg 正常返回。

---

# 十二、MCP + 结构化输出的流式问题及解决

这是本次工作中花费时间较多的一个问题。

## 12.1 问题现象

普通问答可以正常产生自然语言流式输出。

但是在同时启用：

```python
structured_schema=AgentResponse
```

并调用 MCP 时，最初发现部分场景没有自然语言增量。

最终 JSON 却能够正常返回。

## 12.2 检查 AgentScope 结构化输出机制

通过本地源码检查发现：

AgentScope 2.0.13 在启用结构化输出时，会动态添加特殊工具：

```text
GenerateStructuredOutput
```

该工具的作用是让模型通过工具调用生成最终结构化结果。

内部使用：

```python
schema.model_validate(kwargs)
```

完成 Pydantic 校验。

因此，结构化输出并不是简单地要求模型在文本中输出 JSON，而是 AgentScope 的特殊工具调用机制。

## 12.3 检查 DeepSeek 流式适配器

检查了：

```text
_call_api()
_parse_stream_response()
_format_tools()
```

确认适配器能够处理文本增量和工具调用增量。

没有发现适配器本身主动关闭流式输出的逻辑。

## 12.4 检查 System Prompt

原始 Prompt 中虽然要求：

```text
根据工具返回结果组织自然语言回答。
```

但没有明确规定：

工具执行完成后，先生成自然语言回答，再调用结构化输出工具。

因此，调整 System Prompt，增加：

```text
当任务需要调用工具时：
- 先调用所需工具。
- 工具执行完成后，根据工具结果组织简洁的自然语言回答。
- 然后调用 GenerateStructuredOutput 工具生成最终结构化结果。
- 不得跳过 GenerateStructuredOutput。
- 自然语言回答和结构化结果必须保持一致。
```

## 12.5 修改后的测试

修改 Prompt 后，重新测试：

1. 普通问答。
2. 故宫经纬度查询。
3. 南京经纬度查询。
4. 八达岭长城高铁站经纬度及行政区查询。

测试结果：

- 普通问答正常产生文本增量。
- MCP 查询前能够产生自然语言提示。
- MCP 工具执行后能够再次产生自然语言增量。
- 最终 `AgentResponse` 正常生成。

说明 Prompt 调整对当前模型行为产生了有效改善。

需要说明：这是基于实际对照实验得出的行为层面结论，不代表已经证明它是所有情况下唯一的底层原因。

---

# 十三、最终项目文件组织

本次 MCP 接入涉及的主要文件如下：

```text
demo/
│
├── .env
├── .gitignore
├── main.py
│
├── agents/
│   └── assistant.py
│
├── config/
│   └── settings.py
│
├── models/
│   └── model_factory.py
│
├── prompts/
│   ├── system_prompt.txt
│   └── prompt_manager.py
│
├── schemas/
│   └── response.py
│
├── tools/
│   ├── toolkit.py
│   ├── calculator.py
│   └── datetime_tools.py
│
├── skills/
│   ├── calculator/
│   └── task-analyzer/
│
└── test/
    ├── test_mcp_connection.py
    ├── test_mcp_stream.py
    ├── test_agent_mcp.py
    └── ...
```

说明：

- `tools/toolkit.py`：创建 Toolkit、连接和管理高德 MCP Client。
- `agents/assistant.py`：创建 Agent、配置 MCP 工具权限、执行 Agent。
- `config/settings.py`：统一读取环境变量。
- `prompts/system_prompt.txt`：定义 Agent 的行为和工具调用规则。
- `schemas/response.py`：定义结构化输出 Schema。
- `test/`：存放 MCP 连接、独立调用、Agent 集成及流式测试。

以上是本次实践涉及的主要文件结构，不代表所有文件都在今天新建。

---

# 十四、本次实际遇到的问题及解决方式

| 问题 | 原因或实际情况 | 解决方式 |
|---|---|---|
| 找不到预期 MCP 客户端类 | 当前版本实际导出名称不同 | 使用 `MCPClient` |
| MCPClient 没有 `call_tool()` | 当前版本没有该方法 | 使用 `get_tool()` 获取 MCPTool，再调用 |
| 不清楚工具名称 | 原始工具名和 Toolkit 名称不同 | 区分 `maps_geo` 与 `mcp__amap_maps__maps_geo` |
| Toolkit 添加工具调用方式不确定 | `add_tool()` 为异步方法 | 使用 `await toolkit.add_tool()` |
| 工具默认无法直接调用 | 默认权限为 ASK | 通过 PermissionRule 为指定工具授权 |
| 不希望所有 MCP 工具自动放行 | 需要最小权限控制 | 只为 `maps_geo`、`maps_regeocode` 配置 ALLOW |
| MCP + Schema 时没有文本增量 | 模型输出行为和 Prompt 约束有关 | 调整 Prompt，明确自然语言回答与结构化输出的顺序 |
| 不清楚流式过程 | 只看最终结果无法判断中间执行情况 | 通过事件类型进行 DEBUG 分析 |

---

# 十五、最终验证结果

| 验证项目 | 结果 |
|---|---|
| 高德 MCP HTTP 连接 | 通过 |
| MCP 工具发现 | 通过，发现 15 个工具 |
| maps_geo 独立调用 | 通过 |
| maps_regeocode 集成 | 已接入 Agent |
| Toolkit 接入 MCP | 通过 |
| MCP 工具权限控制 | 通过 |
| Agent 集成 MCP | 通过 |
| 普通问答流式输出 | 通过 |
| MCP 不带 Schema 的流式输出 | 通过 |
| MCP + AgentResponse 流式输出 | 已通过实际测试 |
| 多步骤地图查询任务 | 通过 |
| 最终 AgentResponse 输出 | 通过 |

---

# 十六、最终架构

本次 MCP 接入完成后，整体架构如下：

```text
                    用户输入
                       │
                       ▼
                AI Agent Assistant
                       │
                       ▼
                 DeepSeek Model
                       │
                       ▼
                 AgentScope Agent
                       │
                       ▼
                    Toolkit
                       │
          ┌────────────┼─────────────┐
          │            │             │
          ▼            ▼             ▼
      本地工具       Skills       高德 MCP
          │            │             │
          │            │             ▼
          │            │         MCPClient
          │            │             │
          │            │             ▼
          │            │        高德地图服务
          │            │             │
          └────────────┴─────────────┘
                       │
                       ▼
                 工具执行结果
                       │
                       ▼
                 自然语言回答
                       │
                       ▼
             GenerateStructuredOutput
                       │
                       ▼
             AgentResponse Schema
                       │
                       ▼
                  最终输出
```

---

# 十七、总结

本次工作完成了 AgentScope 2.0.13 与高德地图 MCP 的接入。

从最初的 MCP HTTP 连接，到工具发现、独立调用、Toolkit 集成，再到权限控制和 Agent 自动调用，最终完成了普通问答、单次地图查询和多步骤地图任务的测试。

本次实践中最重要的几个技术点：

1. **版本 API 必须以实际安装版本为准。** AgentScope 2.0.13 使用 `MCPClient`、`HttpMCPConfig`，不能直接套用其他版本的接口。
2. **MCPClient 与 Toolkit 分工不同。** MCPClient 负责连接和获取 MCP 工具，Toolkit 负责将工具统一提供给 Agent。
3. **工具发现不等于工具授权。** 通过 `PermissionRule` 可以控制具体 MCP 工具的调用权限。
4. **AgentState 可以承载权限配置。** 在创建 Agent 时通过 `state` 注入。
5. **流式输出需要结合事件分析。** 不能仅凭最终回答判断模型是否产生了文本增量。
6. **结构化输出必须保留。** 本项目使用 `GenerateStructuredOutput` 完成 `AgentResponse` 的校验，不能为了流式输出而移除 Schema。
7. **Prompt 会影响模型的执行行为。** 明确工具执行、自然语言回答和结构化输出的顺序，有助于改善当前场景下的流式表现。

最终，本项目已经具备：

**AgentScope 2.0.13 + DeepSeek + 本地工具 + Skills + 高德地图 MCP + 权限控制 + 流式输出 + Pydantic 严格结构化输出。**

文档版本：1.0  
整理日期：2026-12-17  
记录依据：当天实际开发、源码检查、测试输出及项目配置。