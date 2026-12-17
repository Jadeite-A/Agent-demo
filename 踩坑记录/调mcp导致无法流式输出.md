# AgentScope 2.0.13：MCP 工具调用导致流式输出异常的问题排查与解决

## 1. 问题背景

项目使用 AgentScope 2.0.13、DeepSeek 和高德地图 MCP，实现 AI Agent 的工具调用与结构化输出。

项目要求：

1. Agent 根据用户问题自主判断是否需要调用工具。
2. 需要调用 MCP 时，正常执行对应工具。
3. 工具执行过程中能够产生自然语言流式输出。
4. 最终回答必须符合 `AgentResponse` Pydantic Schema。
5. 不允许为了恢复流式输出而移除结构化输出约束。

主要技术配置：

| 项目 | 配置 |
|---|---|
| Python | 3.15 |
| AgentScope | 2.0.13 |
| 模型服务 | DeepSeek |
| 模型名称 | deepseek-chat |
| MCP 服务 | 高德地图 MCP |
| Agent | Agent |
| 流式调用 | `reply_stream()` |
| 结构化输出 | `structured_schema=AgentResponse` |

## 2. 问题现象

### 2.1 普通问答正常

用户输入：

```text
你好，请介绍一下自己。
```

模型能够正常产生 `TextBlockDeltaEvent`，自然语言内容逐步输出。

### 2.2 MCP 查询时出现异常

用户输入：

```text
告诉我故宫的经纬度。
```

最初观察到：

- MCP 工具能够正常执行。
- 最终能够获取正确的查询结果。
- `AgentResponse` 能够正常生成。
- 但控制台没有观察到自然语言文本增量。
- 最终直接显示结构化 JSON。

因此，最初怀疑 MCP 与结构化输出之间存在兼容性问题。

## 3. 问题排查过程

### 3.1 排除普通流式调用异常

分别测试：

- 直接调用 `agent.reply_stream()`。
- 通过 `run_assistant()` 封装方法调用。
- 通过 `main.py` 交互入口调用。

结果表明，普通问答在启用 `structured_schema=AgentResponse` 的情况下，也能够正常产生文本增量。

因此，不能认为 `structured_schema` 会直接关闭流式输出。

### 3.2 对比 MCP 是否支持流式输出

进行了以下对照测试：

| 测试场景 | 结构化输出 | 文本流式输出 |
|---|---|---|
| 普通问答 | 启用 | 正常 |
| MCP 查询 | 不启用 | 正常 |
| MCP 查询 | 启用 | 最初未观察到 |

说明 MCP 本身并不必然导致流式输出异常。

问题更可能与 MCP、结构化输出以及模型的执行行为有关。

### 3.3 检查 AgentScope 2.0.13 源码

通过 Python `inspect` 检查本地 AgentScope 源码。

#### （1）Agent.reply_stream()

核心逻辑：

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

`reply_stream()` 主要负责转发 `_reply()` 产生的事件，没有发现主动关闭文本流式输出的逻辑。

#### （2）Agent._reply_impl()

发现启用结构化输出时，AgentScope 会动态注册一个特殊工具：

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

该工具名称为：

```text
GenerateStructuredOutput
```

#### （3）检查 GenerateStructuredOutput

该特殊工具的描述要求模型必须调用它完成最终结构化输出。

其内部通过：

```python
schema.model_validate(kwargs)
```

执行 Pydantic 数据校验。

校验成功后，将结果写入：

```python
_agent_state.reply_context.structured_output
```

由此确认：

**AgentScope 2.0.13 的结构化输出是通过特殊 Function Tool Call 实现的，而不是简单地从自然语言中提取 JSON。**

### 3.4 检查 DeepSeek 模型适配器

检查了以下方法：

- `_call_api()`
- `_parse_stream_response()`
- `_format_tools()`

发现：

`_call_api()` 会向 DeepSeek API 传递：

- `stream`
- `tools`
- `tool_choice`

`_parse_stream_response()` 可以处理：

1. 普通文本增量。
2. 工具调用增量。

因此，没有证据表明 DeepSeek 适配器本身不支持流式文本和工具调用。

需要注意：检查到的适配器代码中没有看到直接设置 `response_format`，但不能据此推断 DeepSeek 服务端不支持其他结构化输出方式。

## 4. 原因定位

检查原始 `prompts/system_prompt.txt` 后，发现原有规则虽然要求模型：

```text
根据工具返回结果组织自然语言回答。
```

但没有明确规定：

**工具执行完成后，必须先生成自然语言回答，然后再调用 GenerateStructuredOutput。**

因此，在 MCP 与结构化输出同时启用时，模型可能直接进入结构化输出工具调用流程，而没有产生预期的自然语言文本增量。

这是根据源码分析和后续对照实验得出的行为层面判断，并非已经通过底层模型日志证明的唯一原因。

## 5. 解决方案

不修改 AgentScope 源码，不修改 DeepSeek 适配器，不移除结构化输出。

只调整：

```text
prompts/system_prompt.txt
```

在原有 Prompt 中增加以下规则：

```text
7. 当任务需要调用工具时：
   - 先调用所需工具。
   - 工具执行完成后，根据工具结果组织简洁的自然语言回答。
   - 然后调用 GenerateStructuredOutput 工具生成最终结构化结果。
   - 不得跳过 GenerateStructuredOutput。
   - 自然语言回答和结构化结果必须保持一致。
```

### 5.1 调整后的预期执行顺序

```text
用户输入
   ↓
Agent 理解任务
   ↓
判断是否需要调用工具
   ↓
执行 MCP / Skills 工具
   ↓
根据工具结果生成自然语言回答
   ↓
调用 GenerateStructuredOutput
   ↓
Pydantic AgentResponse 校验
   ↓
返回最终结构化结果
```

这项修改只是对模型行为进行约束，不能保证模型在所有情况下都严格遵守，因此仍然需要通过实际测试验证。

## 6. 修改后的测试记录

### 6.1 普通问答

测试问题：

```text
你好，请介绍一下自己。
```

测试结果：

- 正常产生 `TextBlockDeltaEvent`。
- 自然语言内容逐步输出。
- 随后完成结构化工具调用。
- 最终成功返回 `AgentResponse`。

结论：通过。

### 6.2 故宫经纬度查询

测试问题：

```text
告诉我故宫的经纬度。
```

修改后观察到的事件顺序：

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

### 6.3 南京经纬度查询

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

最终结构化结果正常：

```json
{
  "success": true,
  "intent": "general",
  "result": "南京（江苏省南京市）的经纬度约为：东经118.796624°，北纬32.059344°。",
  "error": null
}
```

结论：通过。

### 6.4 多步骤 MCP 任务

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

注意：该测试没有保留 DEBUG 事件记录，因此只能确认最终任务结果符合预期，不能仅凭回答确认 Agent 实际调用了几次工具及其具体执行顺序。

## 7. 最终测试汇总

| 测试场景 | 测试结果 |
|---|---|
| 普通问答流式输出 | 通过 |
| MCP 不启用结构化输出 | 通过 |
| 故宫经纬度查询 | 通过 |
| 南京经纬度查询 | 通过 |
| 多步骤 MCP 查询任务 | 通过 |
| AgentResponse 结构化输出 | 通过 |
| 自然语言与结构化结果一致性 | 已通过上述测试 |

## 8. 技术经验与注意事项

### 8.1 不要认为 MCP 本身不支持流式输出

MCP 工具调用、模型文本流式输出、结构化输出是不同的执行环节。

工具调用并不意味着模型一定不能产生文本增量。

### 8.2 不要为了恢复流式输出而移除结构化输出

本项目的核心要求是始终保留：

```python
structured_schema=AgentResponse
```

例如：

```python
async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):
    ...
```

这样才能保留 AgentScope 的结构化输出机制和 Pydantic 校验。

### 8.3 正确理解 GenerateStructuredOutput

它是 AgentScope 内部用于生成结构化输出的特殊工具。

不要把它的内部执行消息，例如：

```text
The required structured output is generated.
```

或：

```text
Structured output generated successfully.
```

直接展示给用户作为自然语言回答。

### 8.4 Prompt 是 Agent 行为控制的重要组成部分

对于同时使用 MCP、Skills 和结构化输出的 Agent，需要明确规定：

- 什么时候调用工具。
- 工具执行完成后如何组织回答。
- 什么时候生成结构化结果。
- 自然语言回答与结构化结果如何保持一致。

Prompt 是模型行为约束，不是确定性的程序控制流程，仍需结合事件日志和实际测试进行验证。

## 9. 最终结论

本次问题通过调整 System Prompt 得到了有效改善。

没有修改 AgentScope 源码，没有修改 DeepSeek 适配器，也没有移除 `structured_schema=AgentResponse`。

最终保留了原有架构，并在普通问答、单次 MCP 查询和多步骤 MCP 任务中验证了自然语言输出与严格结构化输出能够同时正常工作。

**核心经验：在 AgentScope 2.0.13 中使用 MCP + structured_schema 时，除了检查 Python 侧的流式调用代码，还需要关注 Prompt 如何约束模型安排文本生成与结构化工具调用的顺序。**

---

文档版本：1.0

适用项目：AgentScope 2.0.13 + DeepSeek + 高德地图 MCP

记录依据：本次项目排查过程中的源码检查、Prompt 修改及实际测试结果。