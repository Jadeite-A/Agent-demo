# 03. 流式输出

> 项目版本：AgentScope 2.0.13
> 模型：DeepSeek `deepseek-chat`（`DeepSeekChatModel`，构造参数 `stream` 默认 `True`）
> 主要接口：`Agent.reply()`、`Agent.reply_stream()`、`TextBlockDeltaEvent`

## 一、模块概述

本模块记录两件事：怎样在一次提问里看到模型逐段写出的文字，以及高德地图查询在要求 `AgentResponse` 之后为什么终端不再逐字输出、后来又如何恢复。

最后一版的调用关系：

```text
用户问题
   │
   ▼
Msg(role="user")
   │
   ▼
run_assistant(agent, question, mode)
   │
   ├── mode="normal"
   │      await agent.reply(msg, structured_schema=AgentResponse)
   │      调用方只拿到最终 Msg
   │
   └── mode="stream"（默认）
          agent.reply_stream(msg, structured_schema=AgentResponse, yield_final_msg=True)
          │
          ├── TextBlockDeltaEvent → 立刻打印 event.delta
          └── Msg → 作为最终消息
   │
   ▼
AgentResponse.model_validate(response.structured_output)
```

`reply()` 和 `reply_stream()` 进入的是同一套 `Agent._reply()` / `_reply_impl()`。差别在调用方能不能看到中间事件。`yield_final_msg=True` 时，事件流的最后还会交出最终 `Msg`。

实际搭建顺序：

1. 第一版用 `hasattr(chunk, "delta")` 区分文本增量和最终消息。
2. 确认、外部执行这类事件没有 `delta`，会被误当成最终 `Msg`。随后改成按事件类型判断。
3. 用同一个天安门查询分别跑两种 API。权限上下文建了却没放进 `Agent` 时，两边都停在等待确认。
4. 正式入口加上 `structured_schema=AgentResponse` 之后，地图查询的终端不再逐字出现文字，但 JSON 结果仍然返回。
5. 对照 AgentScope 2.0.13 源码：`reply_stream()` 只转发事件；DeepSeek 适配器的 `stream` 默认就是 `True`；传入 schema 时，`_reply_impl` 会注册内置工具 `GenerateStructuredOutput`。
6. 同一句故宫查询，不传 schema 时有 40 次 `TextBlockDeltaEvent`；传入 `AgentResponse` 后变为 0 次，最终文字是 `The required structured output is generated.`。普通问候在启用 schema 时仍然可以逐字输出。
7. 系统提示词增加顺序：工具完成之后先写自然语言，再调用 `GenerateStructuredOutput`。故宫、南京、八达岭、西安的地点查询重新出现自然语言，然后再给出 JSON。
8. `/mode`、`/mode stream`、`/mode normal` 用来查看和切换 `run_assistant()` 的 `mode`。

对话里写明、并且没有被后续测试推翻的界限：

- 这次恢复自然语言，靠的是提示词里的执行顺序，没有改 AgentScope 源码，也没有关掉结构化输出。
- 助手把根因写成行为判断：模型可以在工具完成后直接调用 `GenerateStructuredOutput`，跳过面向用户的文字。这次没有模型底层日志证明它是唯一原因。
- `1+1+2+4+5+6+4+5+7` 的 JSON 结果是 35。终端只看到读技能和「按顺序进行加法运算」，没有逐步加法。对话把「展示完整计算过程」标成尚未验证。
- 全部对话结束时，`main.py` 里不再有交互循环。`【会话名 | 流式】` 只存在于当时的运行输出。

下面按对话顺序记录第一版、问题、源码、改法和当时的测试输出。

## 二、实现与排查记录


## 1. 目标

用户已经把运行逻辑从 `agent.reply()` 改成 `agent.reply_stream()`，并要求后面两种 API 都测：测试里默认流式，正式入口两种都要测。

用户原话：

> 还有一点，就是我需要知道流式返回和非流式的区别，因此在后面写真正的代码的时候需要把两种都测一下，再test中默认用流式输出，但真正该main.py的时候，就需要测试两种api

助手当时给出的预期（用户随后回复「下一步」，按接受记录）：

- 非流式 `agent.reply(user_msg, structured_schema=AgentResponse)`：等待执行结束，不逐步输出中间文本，最终得到 `Msg`，从 `response.structured_output` 取结构化结果。
- 流式 `agent.reply_stream(..., structured_schema=AgentResponse, yield_final_msg=True)`：实时接收文本增量，可以观察工具调用，处理确认和外部执行事件，最终得到 `Msg` 和结构化结果。
- 两种方式都要验证 MCP，不只测普通文本。
- 正式代码两种 API 都保留，共用 `AgentResponse`。
- 实施顺序：先完成 MCP 工具调用事件处理；实现流式 `run_assistant()` 并测完整 MCP；再实现非流式并测同一问题；对比执行过程、返回类型、耗时和使用场景；最后整理进正式入口，支持两种模式切换。
- 助手原话：「我们保留昨天的流式实现作为默认测试方式，同时增加非流式测试。正式代码则两种 API 都保留。」

同一轮助手还说，下一步先确认高德 MCP 是 Toolkit 内部执行，还是需要应用层处理外部执行事件。该确认本身不是上面两条 API 的实测结果。

稍后用户又回复「下一步」，接受「用同一个 MCP 查询分别跑两种 API」的计划。助手预期：

| 对比项目 | `reply()` | `reply_stream()` |
|---|---|---|
| 调用方式 | `await` | `async for` |
| 返回形式 | 最终 `Msg` | 事件流 |
| 中间事件 | 不直接暴露 | 可以获取 |
| 实时文本输出 | 不方便 | 支持 |
| 获取最终 Msg | 直接返回 | `yield_final_msg=True` |
| MCP 工具调用 | 支持 | 支持 |

助手原话：「两种 API 并不是两套不同的 Agent 执行机制。它们都运行 Agent 的推理和行动流程，主要区别在于调用方能否观察到执行过程中的事件。」耗时「只能作为本次测试记录，不能据此认定哪种 API 一定更快。」

再一次「下一步」出现在 Toolkit 检查之后。助手原话：「既然你回复“下一步”，我就按 Toolkit 测试已经通过处理」。该次预期是：高德 MCP 连接成功；能列出工具，包括 `maps_geo` 和 `maps_regeocode`；Toolkit 能取得工具 Schema；最后能关闭 MCP Client。对话记录里没有这次控制台原文。（对话未留下可核对记录）

---

## 2. 第一版

用户贴出的 `run_assistant()` 流式循环（`reply()` 已被注释）：

```python
response = None
async for chunk in agent.reply_stream(user_msg, structured_schema=AgentResponse, yield_final_msg=True):
    if hasattr(chunk, "delta"):
        print(chunk.delta, end="", flush=True)
    else:
        response = chunk

result = AgentResponse.model_validate(response.structured_output)
```

助手对这一版的说法：

- 「你昨天把 `agent.reply()` 改成了 `agent.reply_stream()`，这个方向本身没有问题。AgentScope 2.0.13 的流式接口可以让我们观察 Agent 执行过程中的事件，而不仅仅拿到最终消息。」
- 有 `delta` 的当文本增量，没有 `delta` 的直接当最终响应。
- 「没有 `delta` 属性，并不意味着它一定是最终的 `Msg`。」
- 「不要把所有没有 `delta` 属性的事件都当成最终 Msg。应当通过事件类型进行明确判断。」

两种 API 对比测试的第一份完整源码（实际跑出过控制台；这一份没有把 `permission_context` 传进 `Agent`，也没有传 `structured_schema`）：

```python
import asyncio
import time

from agentscope.agent import Agent, ReActConfig
from agentscope.message import Msg
from agentscope.mcp import MCPClient, HttpMCPConfig
from agentscope.tool import Toolkit

from config.settings import GAODE_API_KEY
from models.model_factory import create_model

from agentscope.permission import (
    PermissionBehavior,
    PermissionContext,
    PermissionRule,
)
from agentscope.state import AgentState

from agentscope.event._event import (
    TextBlockDeltaEvent,
    ToolCallStartEvent,
    ToolResultStartEvent,
    ToolResultTextDeltaEvent,
    ToolResultEndEvent,
    ReplyEndEvent,
)


QUESTION = (
    "请查询天安门广场的经纬度、所属行政区，"
    "并告诉我查询结果。"
)

SYSTEM_PROMPT = """
你是一个地图助手，可以使用高德地图 MCP 工具查询地理信息。

工作要求：
1. 当用户询问地点、地址、地理位置等信息时，
   优先使用高德地图工具获取真实数据。
2. 根据工具返回的结果回答用户。
3. 不要编造经纬度、行政区划等地理信息。
4. 如果工具没有返回相关信息，应如实说明。
5. 使用中文回答。
"""


def create_agent(toolkit, model):
    """创建一个独立的地图 Agent。"""

    return Agent(
        name="地图助手",
        system_prompt=SYSTEM_PROMPT,
        model=model,
        toolkit=toolkit,
        state=AgentState(),
        react_config=ReActConfig(
            max_iters=10,
        ),
    )


def create_user_msg():
    return Msg(
        name="user",
        role="user",
        content=[
            {
                "type": "text",
                "text": QUESTION,
            }
        ],
    )


async def test_reply(agent):
    """测试非流式 reply API。"""

    print("\n========== 非流式 reply() 测试 ==========")

    user_msg = create_user_msg()

    start_time = time.perf_counter()

    response = await agent.reply(user_msg)

    elapsed = time.perf_counter() - start_time

    print("\n========== 非流式执行结果 ==========")
    print("返回类型:", type(response))
    print("返回是否为 Msg:", isinstance(response, Msg))
    print("最终回答:", response.content)
    print(f"执行耗时: {elapsed:.2f} 秒")

    return response, elapsed


async def test_reply_stream(agent):
    """测试流式 reply_stream API。"""

    print("\n========== 流式 reply_stream() 测试 ==========")

    user_msg = create_user_msg()

    final_msg = None

    event_counts = {}

    start_time = time.perf_counter()

    async for event in agent.reply_stream(
        user_msg,
        yield_final_msg=True,
    ):

        event_name = type(event).__name__

        event_counts[event_name] = (
            event_counts.get(event_name, 0) + 1
        )

        if isinstance(event, TextBlockDeltaEvent):
            print(event.delta, end="", flush=True)

        elif isinstance(event, ToolCallStartEvent):
            print("\n\n[工具调用]")
            print("工具名称:", event.tool_call_name)

        elif isinstance(event, ToolResultStartEvent):
            print("\n[工具执行开始]")
            print("工具名称:", event.tool_call_name)

        elif isinstance(event, ToolResultTextDeltaEvent):
            print("\n[工具结果]", event.delta)

        elif isinstance(event, ToolResultEndEvent):
            print("\n[工具执行结束]")
            print("执行状态:", event.state)

        elif isinstance(event, ReplyEndEvent):
            print("\n[回复结束]")
            print("结束原因:", event.finished_reason)

        elif isinstance(event, Msg):
            final_msg = event

    elapsed = time.perf_counter() - start_time

    print("\n========== 流式执行结果 ==========")

    print("最终消息类型:", type(final_msg))
    print("是否获取到最终 Msg:", isinstance(final_msg, Msg))

    if final_msg is not None:
        print("最终回答:", final_msg.content)

    print("\n事件统计:")

    for name, count in event_counts.items():
        print(f"{name}: {count}")

    print(f"执行耗时: {elapsed:.2f} 秒")

    return final_msg, elapsed


async def main():
    client = MCPClient(
        name="amap_maps",
        is_stateful=False,
        mcp_config=HttpMCPConfig(
            url=f"https://mcp.amap.com/mcp?key={GAODE_API_KEY}",
        ),
    )

    try:
        await client.connect()
        print("高德 MCP 连接成功！")

        geo_tool = await client.get_tool("maps_geo")

        permission_context = PermissionContext(
            allow_rules={
                geo_tool.name: [
                    PermissionRule(
                        tool_name=geo_tool.name,
                        rule_content=None,
                        behavior=PermissionBehavior.ALLOW,
                        source="userSettings",
                    )
                ]
            }
        )

        toolkit = Toolkit(mcps=[client])

        print("MCP 工具权限配置完成！")
        print("Toolkit 创建成功！")

        model = create_model()

        print("DeepSeek 模型创建成功！")

        reply_agent = create_agent(toolkit, model)
        stream_agent = create_agent(toolkit, model)

        print("两个独立 Agent 创建成功！")

        reply_result, reply_time = await test_reply(
            reply_agent
        )

        stream_result, stream_time = await test_reply_stream(
            stream_agent
        )

        print("\n========== 两种 API 对比 ==========")

        print("reply() 返回类型:", type(reply_result))
        print("reply_stream() 最终结果类型:", type(stream_result))

        print(f"reply() 耗时: {reply_time:.2f} 秒")
        print(f"reply_stream() 耗时: {stream_time:.2f} 秒")

    finally:
        await client.close()
        print("\nMCP Client 已关闭！")


if __name__ == "__main__":
    asyncio.run(main())
```

助手随后要求把 `permission_context` 传入 `AgentState`。这是第二次对比运行前的修改，不是上面第一份全文的重复粘贴：

```python
def create_agent(toolkit, model, permission_context):
    return Agent(
        name="地图助手",
        system_prompt=SYSTEM_PROMPT,
        model=model,
        toolkit=toolkit,
        state=AgentState(
            permission_context=permission_context,
        ),
        react_config=ReActConfig(
            max_iters=10,
        ),
    )
```

再往后，助手要求同时授权 `maps_geo` 与 `maps_regeocode`，并在提示词中增加：若 `maps_geo` 已经返回经纬度和行政区，不必再调 `maps_regeocode`。用户称有一次输出是文件没保存；那次控制台不收录。用户标成「真正的输出」的那次，见第 7 节成功对比。

---

## 3. 问题

按对话里实际出现的顺序。

1. 只看 `hasattr(chunk, "delta")` 会把确认、外部执行等事件当成最终 `Msg`。用户之前的运行结果里出现过：

```text
I'm waiting for your permission or the external execution to finish.
```

助手当时说「有可能与 Agent 的外部执行等待机制有关」，「但现在还不能断定具体原因」。

2. 两种 API 第一次对比：两边都返回上面这句 waiting。流式统计有 `RequireUserConfirmEvent: 1`，`maps_geo` 只打印了工具名称，没有工具结果。助手结论：不是两种 API 的机制不同，而是 `permission_context` 建了却没传入 `Agent(state=AgentState())`，权限引擎要求确认，工具没有真正执行。

3. 把权限上下文传入之后再跑：流式里 `maps_geo` 执行成功，接着发起 `maps_regeocode`，再次 `RequireUserConfirmEvent: 1`，最终仍是 waiting。非流式也是 waiting，不是业务回答。助手结论：一次任务可以连续调用多个 MCP 工具，每个工具单独过权限检查；当时只授权了 `maps_geo`。

4. 两个工具都授权且文件已保存的那次：两种 API 都完成 MCP 并拿到最终 `Msg`。这一次流式有 `TextBlockDeltaEvent: 109`，没有 `RequireUserConfirmEvent`。该测试源码没有传 `structured_schema`。

5. 正式入口切到流式后，天安门查询和 `128 * 256` 都返回了 `AgentResponse` JSON，终端没有逐字文本。用户原话：「似乎没有流式输出」。调试后，计算题的事件流里没有 `TextBlockDeltaEvent`，只有工具调用/结果事件，然后 `ReplyEndEvent` 和 `Msg`。助手先说「监听了错误的事件类型」，紧接着根据同一份调试输出改口为：`reply_stream()` 有完整事件流，但全程没有 `TextBlockDeltaEvent`，所以只打印该事件的代码不会有输出；`ToolCallDeltaEvent` 是工具参数增量，不是回答文本。

6. 不传 `structured_schema` 的高德查询有 40 次文本增量。同一查询加上 `structured_schema=AgentResponse` 后，文本增量为 0，工具调用事件 2 次，最终回答是 `The required structured output is generated.`。主程序里普通问候可以有文本增量，MCP 查询在启用结构化输出时曾经没有。

7. 不传 `structured_schema`、但仍使用当时系统提示词时，自我介绍可以逐字输出，同时正文里又出现一段 JSON，且最终 `Msg.structured_output` 为 `None`。助手说：提示词里的 JSON 要求和 `structured_schema` 是两层机制。

8. 助手检查提示词后的判断（仍称还不能认定根因）：当时提示词要求「根据工具返回结果组织自然语言回答」，但没有规定自然语言必须出现在 `GenerateStructuredOutput` 之前。

9. 提示词加上执行顺序之后，故宫、南京、八达岭查询出现了自然语言再出 JSON。随后西安查询有一句自然语言；`1+1+2+4+5+6+4+5+7` 只有两句过程提示，结果是 35，没有逐步加法。用户原话：「这个流式输出为什么没有输出计算过程，流式还是不够详细」。

10. `/mode` 拆出之后，独立回归里普通问候有 50 个 `TextBlockDeltaEvent`；`run_assistant(..., mode="stream")` 也能逐段输出。有一次主程序交互没看到增量，紧接着同句问候又能逐段输出。助手称偶发不显示的原因没找到。

---

## 4. 源码路径 + 原文 + 解释

解释只引用助手原话。源码是用户贴回的 `inspect.getsource`（AgentScope 2.0.13）。与「文本为什么停或为什么还在」无关的大段已删，并标明。

### 4.1 `agentscope.agent.Agent.reply_stream`

签名（用户控制台原文，一行）：

```text
(self, inputs: agentscope.message._base.Msg | list[agentscope.message._base.Msg] | agentscope.event._event.UserConfirmResultEvent | agentscope.event._event.UserInterruptEvent | agentscope.event._event.ExternalExecutionResultEvent | None = None, structured_schema: Type[pydantic.main.BaseModel] | None = None, yield_final_msg: bool = False) -> AsyncGenerator[agentscope.event._event.ReplyStartEvent | agentscope.event._event.ReplyEndEvent | agentscope.event._event.ExceedMaxItersEvent | agentscope.event._event.RequireUserConfirmEvent | agentscope.event._event.RequireExternalExecutionEvent | agentscope.event._event.ModelCallStartEvent | agentscope.event._event.ModelCallEndEvent | agentscope.event._event.TextBlockStartEvent | agentscope.event._event.TextBlockDeltaEvent | agentscope.event._event.TextBlockEndEvent | agentscope.event._event.DataBlockStartEvent | agentscope.event._event.DataBlockDeltaEvent | agentscope.event._event.DataBlockEndEvent | agentscope.event._event.ThinkingBlockStartEvent | agentscope.event._event.ThinkingBlockDeltaEvent | agentscope.event._event.ThinkingBlockEndEvent | agentscope.event._event.HintBlockEvent | agentscope.event._event.ToolCallStartEvent | agentscope.event._event.ToolCallDeltaEvent | agentscope.event._event.ToolCallEndEvent | agentscope.event._event.ToolResultStartEvent | agentscope.event._event.ToolResultTextDeltaEvent | agentscope.event._event.ToolResultDataDeltaEvent | agentscope.event._event.ToolResultEndEvent | agentscope.event._event.UserConfirmResultEvent | agentscope.event._event.UserInterruptEvent | agentscope.event._event.ExternalExecutionResultEvent | agentscope.event._event.CustomEvent | agentscope.message._base.Msg, NoneType]
```

```python
    async def reply_stream(
        self,
        inputs: Msg
        | list[Msg]
        | UserConfirmResultEvent
        | UserInterruptEvent
        | ExternalExecutionResultEvent
        | None = None,
        structured_schema: Type[BaseModel] | None = None,
        yield_final_msg: bool = False,
    ) -> AsyncGenerator[AgentEvent | Msg, None]:
        """Reply to the given inputs and stream agent events.
        ...
            yield_final_msg (`bool`, defaults to `False`):
                If yield the final reply message. When requiring structured
                output, use this option to get the final message, and access
        ...
        .. note:: If requiring outside interaction for multiple tool calls
            and only receive partial confirmation or execution results, the
            agent won't re-send the requiring events for the unconfirmed
            or unexecuted tool calls.
        """
        async with aclosing(
            self._reply(inputs=inputs, structured_schema=structured_schema),
        ) as stream:
            async for chunk in stream:
                if isinstance(chunk, Msg) and not yield_final_msg:
                    continue
                yield chunk
```

文档字符串中间的 Args 说明在对话记录里是完整的；上面用 `...` 只省掉与转发逻辑重复的参数散文。控制流就是：转发给 `_reply`，`Msg` 在 `yield_final_msg` 为假时丢掉，其余 chunk 原样 yield。

助手解释：

- 「`reply_stream()` 的源码明确说明，它返回的不只是文本增量」，并列出工具事件、`RequireUserConfirmEvent`、`RequireExternalExecutionEvent`、`ReplyEndEvent`，以及「`Msg`：最终消息（设置 `yield_final_msg=True` 才会返回）」。
- 「这个循环不会自动替你处理确认请求或外部执行请求。遇到这些事件，需要按照事件携带的信息处理，再把对应的结果事件传回 `reply_stream()`，继续执行。」
- 后来排查结构化输出时：「`reply_stream()` 本身并不负责生成流式内容，它只是把内部 `_reply()` 产生的事件逐个转发出来。」
- 「没有发现它主动关闭文本流式输出的逻辑。」
- 「`Agent._reply()` 本身没有实现结构化输出逻辑，它只是负责处理中间件，并把任务交给 `_reply_impl()`。」`_reply()` 里对应交接是 `agen = self._reply_impl(inputs=inputs, structured_schema=structured_schema)`。`_reply()` 全文过长，此处不整段收录。

`dir(agentscope.event._event)` 里以 `Event` 结尾的名字（用户控制台）：

```text
AgentEvent
CustomEvent
DataBlockDeltaEvent
DataBlockEndEvent
DataBlockStartEvent
ExceedMaxItersEvent
ExternalExecutionResultEvent
HintBlockEvent
ModelCallEndEvent
ModelCallStartEvent
ReplyEndEvent
ReplyStartEvent
RequireExternalExecutionEvent
RequireUserConfirmEvent
TextBlockDeltaEvent
TextBlockEndEvent
TextBlockStartEvent
ThinkingBlockDeltaEvent
ThinkingBlockEndEvent
ThinkingBlockStartEvent
ToolCallDeltaEvent
ToolCallEndEvent
ToolCallStartEvent
ToolResultDataDeltaEvent
ToolResultEndEvent
ToolResultStartEvent
ToolResultTextDeltaEvent
UserConfirmResultEvent
UserInterruptEvent
```

### 4.2 `agentscope/event/_event.py`：确认与回传

```python
class RequireUserConfirmEvent(EventBase):
    """Require user confirm event."""

    type: Literal[
        EventType.REQUIRE_USER_CONFIRM
    ] = EventType.REQUIRE_USER_CONFIRM
    """Event type."""
    reply_id: str
    """ID of the reply message associated with this run."""
    tool_calls: List[ToolCallBlock]
    """Tool calls pending user confirmation."""
```

```python
class RequireExternalExecutionEvent(EventBase):
    """Require external execution event."""

    type: Literal[
        EventType.REQUIRE_EXTERNAL_EXECUTION
    ] = EventType.REQUIRE_EXTERNAL_EXECUTION
    reply_id: str
    """ID of the reply message associated with this run."""
    tool_calls: List[ToolCallBlock]
    """Tool calls to be executed externally."""
```

```python
class UserConfirmResultEvent(EventBase):
    """User confirm result event."""

    type: Literal[
        EventType.USER_CONFIRM_RESULT
    ] = EventType.USER_CONFIRM_RESULT
    """Event type."""
    reply_id: str
    """ID of the reply message associated with this run."""
    confirm_results: list[ConfirmResult]
    """Confirmation results for each pending tool call."""
```

```python
class ExternalExecutionResultEvent(EventBase):
    """External execution result event."""

    type: Literal[
        EventType.EXTERNAL_EXECUTION_RESULT
    ] = EventType.EXTERNAL_EXECUTION_RESULT
    """Event type."""
    reply_id: str
    """ID of the reply message associated with this run."""
    execution_results: List[ToolResultBlock]
    """Results returned by the external executor."""
```

```python
class ConfirmResult(BaseModel):
    """Confirm result for a tool call."""

    confirmed: bool
    """Whether the user confirmed the tool call."""
    tool_call: ToolCallBlock
    """The tool call that was confirmed or rejected."""
    rules: list[PermissionRule] | None = None
    """The allowed permission rules for this tool call. This field is only
    applicable when ``confirmed`` is True. In case user modification is
    needed, complete permission rules are used here instead of references to
    the suggested rules in ``RequireUserConfirmEvent``."""
```

助手解释：

| 事件 | 助手写的字段 | 助手写的用途 |
|---|---|---|
| `RequireUserConfirmEvent` | `reply_id`、`tool_calls` | 等待用户批准工具调用 |
| `RequireExternalExecutionEvent` | `reply_id`、`tool_calls` | 等待外部程序执行工具 |
| `UserConfirmResultEvent` | `reply_id`、`confirm_results` | 把批准或拒绝结果交还 Agent |
| `ExternalExecutionResultEvent` | `reply_id`、`execution_results` | 把外部执行结果交还 Agent |

- 「用户确认和外部执行不是同一件事。」确认是决定是否允许；外部执行是真正执行并把结果交还。
- 「不能简单地把所有 MCP 工具调用都自动批准，也不能只打印事件就结束。」
- 第一次对比之后：「Agent 发起了 MCP 工具调用，但是权限引擎要求用户确认，因此没有真正执行工具。」
- 「工具权限不是给 Agent 整体授权，而是针对具体工具进行授权。」

本次收录的控制台里出现的是 `RequireUserConfirmEvent`，没有出现 `RequireExternalExecutionEvent`。事件类存在，但是否会在别的 MCP 工具上发出，对话没有实测。（对话未留下可核对记录）

`Toolkit.call_tool` 签名（用户控制台）：

```text
(self, tool_call: agentscope.message._block.ToolCallBlock, state: agentscope.state._state.AgentState) -> AsyncGenerator[agentscope.tool._response.ToolChunk | agentscope.tool._response.ToolResponse, NoneType]
```

助手根据源码说：它能按 `ToolCallBlock` 执行工具；`ToolCallBlock` 含 `id`、`name`、`input`；结果用 `ToolResultBlock`；`ExternalExecutionResultEvent` 用来回传外部执行结果。`call_tool` 后半（未激活工具组、真正调用工具函数）在对话记录里还有，与「流式文本为何消失」不是同一条控制流，这里不整段收录。

### 4.3 文本与工具事件字段

```python
class TextBlockDeltaEvent(EventBase):
    """Text block delta event."""

    type: Literal[EventType.TEXT_BLOCK_DELTA] = EventType.TEXT_BLOCK_DELTA
    """Event type."""
    reply_id: str
    """ID of the reply message this block belongs to."""
    block_id: str
    """Unique identifier of the text block."""
    delta: str
    """Incremental text content."""
```

```python
class ToolCallStartEvent(EventBase):
    """Tool call start event."""

    type: Literal[EventType.TOOL_CALL_START] = EventType.TOOL_CALL_START
    """Event type."""
    reply_id: str
    """ID of the reply message this tool call belongs to."""
    tool_call_id: str
    """Unique identifier of the tool call."""
    tool_call_name: str
    """Name of the tool being called."""
```

```python
class ToolCallDeltaEvent(EventBase):
    """Tool call delta event."""

    type: Literal[EventType.TOOL_CALL_DELTA] = EventType.TOOL_CALL_DELTA
    """Event type."""
    reply_id: str
    """ID of the reply message this tool call belongs to."""
    tool_call_id: str
    """Unique identifier of the tool call."""
    delta: str
    """Incremental tool call arguments (JSON fragment)."""
```

```python
class ToolCallEndEvent(EventBase):
    """Tool call end event."""

    type: Literal[EventType.TOOL_CALL_END] = EventType.TOOL_CALL_END
    """Event type."""
    reply_id: str
    """ID of the reply message this tool call belongs to."""
    tool_call_id: str
    """Unique identifier of the tool call."""
```

```python
class ToolResultStartEvent(EventBase):
    """Tool result start event."""

    type: Literal[EventType.TOOL_RESULT_START] = EventType.TOOL_RESULT_START
    """Event type."""
    reply_id: str
    """ID of the reply message this tool result belongs to."""
    tool_call_id: str
    """ID of the corresponding tool call."""
    tool_call_name: str
    """Name of the tool that was called."""
```

```python
class ToolResultTextDeltaEvent(EventBase):
    """Tool result text delta event."""

    type: Literal[
        EventType.TOOL_RESULT_TEXT_DELTA
    ] = EventType.TOOL_RESULT_TEXT_DELTA
    """Event type."""
    reply_id: str
    """ID of the reply message this tool result belongs to."""
    tool_call_id: str
    """ID of the corresponding tool call."""
    delta: str
    """Incremental text content of the tool result."""
```

```python
class ToolResultEndEvent(EventBase):
    """Tool result end event."""

    model_config = ConfigDict(use_enum_values=True)

    type: Literal[EventType.TOOL_RESULT_END] = EventType.TOOL_RESULT_END
    """Event type."""
    reply_id: str
    """ID of the reply message this tool result belongs to."""
    tool_call_id: str
    """ID of the corresponding tool call."""
    state: ToolResultState
    """Final execution state of the tool call."""
    metadata: dict[str, Any] = Field(default_factory=dict)
    """Optional metadata attached to the tool result event."""
```

助手解释：

- `ToolCallStartEvent` 没有 `tool_call` 属性。访问 `event.tool_call.name` 会 `AttributeError`。可读的是 `tool_call_name`、`tool_call_id`。
- 「`ToolCallDeltaEvent.delta` 是工具参数片段，不是 AI 回复文本，不能直接当作回答输出。」
- 「`ToolCallStartEvent` 表示模型准备调用工具；`ToolResultStartEvent` 才表示工具开始执行。」
- 「这次 `ToolResultTextDeltaEvent` 返回了完整的 JSON 文本。虽然事件名称中有 Delta，但不意味着每次都必须拆成多个小片段。」

`ToolResultDataDeltaEvent` 的字段在同一次 inspect 里还有（`block_id`、`media_type`、`data`、`url` 等）。后面的流式结论没有用到它，类体不收录。

### 4.4 `Agent._reply_impl`：结构化工具如何进入循环

用户贴出的 `_reply_impl` 在注册工具和 HITL 处的原文：

```python
            await self.toolkit.remove_tool(_GenerateStructuredOutput.name)
            if self.state.reply_context.structured_schema:
                await self.toolkit.add_tool(
                    _GenerateStructuredOutput(
                        schema=self.state.reply_context.structured_schema,
                    ),
                )
            ...
            while True:
                next_action = self._next_action(final_msg)

                match next_action:
                    case Exit(exit_msg=exit_msg, exit_events=exit_events):
                        if not exit_events:
                            yield exit_msg
                            return
                        for exit_event in exit_events:
                            yield exit_event
                        if self._receive_reply_end:
                            yield exit_msg
                            return
                        ...
                    case Reasoning(hint=hint, tool_choice=tool_choice):
                        ...
                        async for evt in self._reasoning(
                            tool_choice=tool_choice,
                        ):
                            if isinstance(evt, Msg):
                                final_msg = evt
                                continue
                            ...
                            yield evt
                    case Acting(tool_calls=tool_calls):
                        ...
                            async for evt in evt_generator:
                                yield evt
                                if isinstance(
                                    evt,
                                    (
                                        RequireUserConfirmEvent,
                                        RequireExternalExecutionEvent,
                                    ),
                                ):
                                    break_execution_for_hitl = True
                            ...
                            if break_execution_for_hitl:
                                break
                if not self.state.get_unfinished_tool_calls(self.name):
                    self.state.cur_iter += 1
```

同一份源码里还有：输入若已是确认/中断/外部执行结果，则 `structured_schema` 被忽略并打日志「the parked reply's schema is used instead」；新回复把 `structured_schema` 写入 `ReplyContext`；`RequireUserConfirmEvent` / `RequireExternalExecutionEvent` 会打断本批工具执行。取消、中间件吞掉 `ReplyEndEvent`、`finally` 里的中断消息，与「文本增量消失」不是同一条结论，对话记录里有全文，这里不重复贴。

助手解释：

- 「AgentScope 2.0.13 并不是简单地要求模型按照 JSON 格式回答，而是把结构化输出包装成一个特殊工具，加入 Agent 的 Toolkit。」
- 传入 `structured_schema=AgentResponse` 后，Agent 会额外获得 `_GenerateStructuredOutput`。
- 「目前还不能断言结构化输出必然会关闭自然语言流式输出。」

### 4.5 `_GenerateStructuredOutput`

类在 `inspect.getmodule(Agent)` 上，名字 `GenerateStructuredOutput`。

```python
class _GenerateStructuredOutput(ToolBase):
    """The builtin tool used to generate structured output."""

    name = "GenerateStructuredOutput"

    description = """Generate the required structured output by this tool.

This tool is equipped only when you're required to generate structured output.
The input schema represents the required structured output.
When you are ready to generate a structured output, call this tool with the
structured output as input.
When you're equipped this tool, you MUST end your response with calling this
tool. Once this tool is called, your current response is finished and the
structured output is sent to the user.

# When to Use This Tool
- When you collect enough resources and information.
"""
    is_state_injected = True
    is_concurrency_safe = True
    is_read_only = True
```

`check_permissions` 始终 `PermissionBehavior.ALLOW`。

`call` 里和校验、写回、失败返回有关的原文：

```python
        schema = _agent_state.reply_context.structured_schema
        if not schema:
            return ToolChunk(
                content=[
                    TextBlock(
                        text="No structured output is required for now.",
                    ),
                ],
                state=ToolResultState.SUCCESS,
            )

        if isinstance(schema, type):
            try:
                validated = schema.model_validate(kwargs)
            except Exception as e:
                if isinstance(e, ValidationError):
                    message = "; ".join(
                        f"{'.'.join(str(_) for _ in err['loc'])}: "
                        f"{err['msg']}"
                        for err in e.errors()
                    )
                else:
                    message = str(e)
                return ToolChunk(
                    content=[
                        TextBlock(
                            text="ValidationError: Structured output "
                            f"validation failed with error: {message}",
                        ),
                    ],
                    state=ToolResultState.ERROR,
                )
            _agent_state.reply_context.structured_output = (
                validated.model_dump(mode="json")
            )
        else:
            validator = _DefaultFillingValidator(schema)
            errors = list(validator.iter_errors(kwargs))
            if errors:
                ...
                return ToolChunk(
                    content=[
                        TextBlock(
                            text="ValidationError: Structured output "
                            f"validation failed with error: {messages}",
                        ),
                    ],
                    state=ToolResultState.ERROR,
                )
            _agent_state.reply_context.structured_output = kwargs

        return ToolChunk(
            content=[
                TextBlock(
                    text="Structured output generated successfully.",
                ),
            ],
            state=ToolResultState.SUCCESS,
        )
```

JSON Schema 分支里拼 `messages` 的几行与上面 `ValidationError` 分支同类，对话记录里有，这里用 `...` 带过。`__call__` 是中间件洋葱，助手没有用它解释文本增量消失，不收录。

助手解释：

- 「AgentScope 2.0.13 的结构化输出实际上是通过一个特殊的 Function Tool Call 实现的，而不是简单地从自然语言文本中提取 JSON。」
- 校验成功写入 `state.reply_context.structured_output`，不是从最终回答正文里抠 JSON。
- 工具描述要求必须用该工具结束当前回复。「这意味着模型一旦决定调用 `GenerateStructuredOutput`，当前回复就结束了。」
- 「不是 `GenerateStructuredOutput` 的 Python 实现主动关闭了流式输出，而是它的工具调用协议改变了模型的回复行为。」
- 「因此，我们不能简单地修改这个工具的 `call()` 方法来恢复流式文本。」
- 助手画的校验分支是：成功则写入 `structured_output` 并结束当前回复；失败则「返回 ValidationError」。
- 对照实验之后：「启用 `structured_schema=AgentResponse` 后，MCP 查询的流式文本增量消失了。」同时说还不能断定这是框架限制，要区分「机制本身」和「模型多走了一次工具调用」。
- 最终文档里的定位是：原提示词没有规定「工具执行完成后，先生成自然语言，再调用 `GenerateStructuredOutput`」，「模型在面对 MCP 工具和结构化输出要求时，可能直接进入结构化输出工具调用流程，而没有产生预期的自然语言文本增量。」

校验失败后会不会再开一轮模型，对话没有对应控制台。源码只显示返回 `ToolResultState.ERROR` 的 `ToolChunk`，外层 `_reply_impl` 的 `while True` 仍在。是否形成重试，（对话未留下可核对记录）。

### 4.6 `agentscope.model.DeepSeekChatModel` 的 `stream`

构造签名（用户控制台）：

```text
(credential: agentscope.credential._deepseek.DeepSeekCredential, model: str, parameters: 'DeepSeekChatModel.Parameters | None' = None, stream: bool = True, max_retries: int = 3, retry_delay: float = 1.0, context_size: int = 65536, formatter: agentscope.formatter._formatter_base.FormatterBase | None = None, client_kwargs: dict[str, Any] | None = None, raise_on_content_filter: bool = False, *, max_continuations: int = 0) -> None
```

`stream` 默认 `True`，文档写明 “Whether to enable streaming output.” `raise_on_content_filter` 的文档提到 “compatibility, structured-output, and stream retry limits”，但这次 inspect 没有展开基类。（对话未留下可核对记录）

`_call_api` 里和流式开关、工具参数有关的原文：

```python
        kwargs: dict[str, Any] = {
            "model": model_name,
            "messages": formatted_messages,
            "stream": self.stream,
        }
        ...
        fmt_tools, fmt_tool_choice = self._format_tools(tools, tool_choice)

        if fmt_tools:
            kwargs["tools"] = fmt_tools

        if fmt_tool_choice is not None:
            kwargs["tool_choice"] = fmt_tool_choice

        if self.stream:
            kwargs["stream_options"] = {"include_usage": True}
        ...
        response = await client.chat.completions.create(**kwargs)

        if self.stream:
            return self._parse_stream_response(start_datetime, response)

        return self._parse_completion_response(start_datetime, response)
```

`_parse_stream_response` 里文本和工具增量：

```python
                delta = choice.delta

                if getattr(delta, "reasoning_content", None):
                    delta_res.append_thinking(
                        block_id=thinking_id,
                        thinking=delta.reasoning_content,
                    )

                if getattr(delta, "content", None):
                    delta_res.append_text(
                        block_id=text_id,
                        text=delta.content,
                    )

                for tool_call in getattr(delta, "tool_calls", None) or []:
                    ...
                    delta_res.append_tool_call(
                        block_id=tool_call.id or stored_id,
                        name=delta_name or stored_name,
                        input=delta_args or "",
                    )
```

`Parameters`、重试异常列表、非流式 `_parse_completion_response` 的后文在对话记录里还有。它们不决定「文本增量有没有被适配器丢掉」，不收录。

助手解释：

- `_call_api()` 会把 `stream`、`tools`、`tool_choice` 传给模型服务。
- `_parse_stream_response()` 能处理普通文本增量（`delta.content`）和工具调用增量。
- 「没有证据表明 DeepSeek 适配器本身不支持流式文本和工具调用。」
- 「不能简单地将问题归结为 DeepSeek 适配层完全不支持流式输出。」
- 「我们检查到的适配器代码中没有看到直接设置 `response_format`，但这不足以证明 DeepSeek 服务端不支持其他结构化输出方式。」
- 「因此，在目前这份适配器实现中，AgentScope 会把 `GenerateStructuredOutput` 作为工具交给 DeepSeek。」

---

## 5. 解决方案

对话里先出现过一个两阶段设想：第一阶段 `reply_stream()` 不传 `structured_schema`，第二阶段再生成 `AgentResponse`。助手同时说先不要改代码，并请用户在方案之间选择。后来的结论没有采用删掉 `structured_schema` 或再打一次模型。

采纳的做法，助手原文：

「本次问题的解决方式不是修改 AgentScope 源码，也不是关闭结构化输出，而是通过调整 System Prompt，明确自然语言回答和结构化输出之间的执行顺序。」

没有改：AgentScope 源码、DeepSeek 适配器、`structured_schema`、`AgentResponse`、自行拼接 JSON、MCP 工具实现。

增加的规则原文：

```text
7. 当任务需要调用工具时：
   - 先调用所需工具。
   - 工具执行完成后，根据工具结果组织简洁的自然语言回答。
   - 然后调用 GenerateStructuredOutput 工具生成最终结构化结果。
   - 不得跳过 GenerateStructuredOutput。
   - 自然语言回答和结构化结果必须保持一致。
```

助手同时写明：「这只是实验假设，Prompt 无法保证模型一定先输出文本再调用结构化工具。」以及：「这是本次实验中验证有效的 Prompt 调整，不代表它是所有模型、所有请求中流式行为的唯一根因，也不能保证任何复杂请求都一定按完全相同的事件顺序执行。」

更早一步，助手还要求删掉提示词末尾整节「结构化输出规范」（「所有最终结果必须符合 AgentResponse 定义的 JSON 结构」等），避免和 `structured_schema` 重复要求模型自己吐 JSON。不传 `structured_schema` 的自我介绍测试里，模型先说话再吐 JSON，被用来说明这两层不是一回事。

正式流式循环后来收成只打印 `TextBlockDeltaEvent`、用 `isinstance(event, Msg)` 接最终消息。助手对计算过程不够细的解释：

- 这段循环只打印自然语言，不打印工具事件。内部即使有多次 `add` 和最后的 `GenerateStructuredOutput`，不处理工具事件就看不见。
- 「不能仅仅通过在终端打印工具事件，就认为模型已经向用户解释了计算过程。」
- 模型可以只说「我将使用计算器进行计算」，也可以写出每一步。提示词若只要求执行并给出结果，模型可能只给最终结果。
- 工具事件不等于面向用户的自然语言。

### 最终实现

以下是当前磁盘上的 `agents/assistant.py` 与 `commands/mode_commands.py`，不是中间试验稿。

`run_assistant` 默认 `mode="stream"`：

- `normal`：`await agent.reply(user_msg, structured_schema=AgentResponse)`，没有逐事件打印。
- `stream`：`agent.reply_stream(user_msg, structured_schema=AgentResponse, yield_final_msg=True)`。只有 `TextBlockDeltaEvent` 时 `print(event.delta, end="", flush=True)`。`Msg` 存为 `response`。循环结束后再 `print()`。
- 其他 `mode` 抛 `ValueError`。
- `response is None` 或 `structured_output is None` 时抛 `RuntimeError`。
- 成功则 `AgentResponse.model_validate(response.structured_output)`。
- 异常时返回 `success=False` 的 `AgentResponse`，`error` 只含异常类型名。
- 这个函数不处理 `RequireUserConfirmEvent` / `RequireExternalExecutionEvent`，也不打印工具事件。

`commands/mode_commands.py` 的 `handle_mode`：

- 无参数：打印 `当前调用模式：` 加上 `流式` 或 `非流式`，返回原模式。
- `/mode stream`、`/mode normal`：切换并打印 `调用模式已切换为：...`。
- 重复切换：打印 `当前已经是...模式。`
- 参数个数或取值不对：`ValueError`。

当时交互里出现过提示 `当前调用模式：流式` 和 `【临时会话 | 流式】请输入问题：`。这是那次运行输出。当时交互提示来自那次运行。全部对话结束时，`main.py` 只保留了 `CustomAgent` 实验类，不再包含这条提示。流式调用的最后实现在 `agents/assistant.py`，模式切换在 `commands/mode_commands.py`。

当前 `prompts/system_prompt.txt` 仍保留「根据工具返回结果组织自然语言回答」，并且在「行为规范」第 7 条写入了上面的 `GenerateStructuredOutput` 顺序。对话里助手曾把该条写成职责列表的第 7 条；磁盘上它在「行为规范」下，条文内容一致。原先整节「结构化输出规范」在该文件里已经不在。

---

## 6. 测试源码

上面第 2 节的两种 API 对比是实际跑过的。下面是后来实际跑过、且和流式结论直接相关的源码。启动命令不写。

不使用 `structured_schema` 的流式测试。第一次把 `Msg.content` 写成字符串，与 2.0.13 要求的 list 不符，该次报错按版本接口误用不收录。改正后实际运行的构造是：

```python
import asyncio

from agentscope.message import Msg
from agentscope.event._event import (
    TextBlockDeltaEvent,
    ToolCallStartEvent,
)

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit


async def main():
    agent = await create_assistant()

    try:
        user_msg = Msg(
            name="user",
            content=[
                {
                    "type": "text",
                    "text": "你好，请用两句话介绍一下你自己。",
                }
            ],
            role="user",
        )

        print("========== 不使用结构化输出的流式测试 ==========")

        async for event in agent.reply_stream(
            user_msg,
            yield_final_msg=True,
        ):
            if isinstance(event, TextBlockDeltaEvent):
                print(event.delta, end="", flush=True)

            elif isinstance(event, ToolCallStartEvent):
                print(
                    f"\n[工具调用] {event.tool_call_name}",
                    flush=True,
                )

            elif isinstance(event, Msg):
                print("\n\n[最终消息已收到]")
                print(event)

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
```

MCP 查询、先不传 `structured_schema`：

```python
import asyncio

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit
from agentscope.message import Msg
from agentscope.event._event import TextBlockDeltaEvent


async def main():
    try:
        agent = await create_assistant()

        user_msg = Msg(
            name="user",
            content=[
                {
                    "type": "text",
                    "text": "告诉我故宫的经纬度",
                }
            ],
            role="user",
        )

        text_count = 0
        tool_count = 0
        final_msg = None

        print("\n========== MCP 流式事件测试 ==========")

        async for event in agent.reply_stream(
            user_msg,
            yield_final_msg=True,
        ):
            event_name = type(event).__name__

            if isinstance(event, TextBlockDeltaEvent):
                text_count += 1
                print(event.delta, end="", flush=True)

            elif "ToolCallStartEvent" in event_name:
                tool_count += 1
                print(f"\n[工具调用事件] {event_name}")

            elif isinstance(event, Msg):
                final_msg = event

        print("\n\n========== 测试统计 ==========")
        print(f"文本增量事件数：{text_count}")
        print(f"工具调用事件数：{tool_count}")
        print(f"是否获得最终消息：{final_msg is not None}")

        if final_msg:
            print("最终回答：", final_msg.get_text_content())

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
```

对照时只改调用为传入 schema，其余按助手要求不动：

```python
async for event in agent.reply_stream(
    user_msg,
    structured_schema=AgentResponse,
    yield_final_msg=True,
):
```

并增加 `from schemas.response import AgentResponse`。

`/mode` 测试源码与最终 `handle_mode` 配套，实际跑过：

```python
from commands.mode_commands import handle_mode


def test_mode_commands():
    mode = "stream"

    print("========== 查看当前模式 ==========")
    mode = handle_mode([], mode)

    print("\n========== 切换为非流式 ==========")
    mode = handle_mode(["normal"], mode)

    print("\n========== 查看当前模式 ==========")
    mode = handle_mode([], mode)

    print("\n========== 切换为流式 ==========")
    mode = handle_mode(["stream"], mode)

    print("\n========== 重复切换 ==========")
    mode = handle_mode(["stream"], mode)

    print("\n最终模式：", mode)


if __name__ == "__main__":
    test_mode_commands()
```

助手给出的预期输出：

```text
========== 查看当前模式 ==========
当前调用模式：流式

========== 切换为非流式 ==========
调用模式已切换为：非流式

========== 查看当前模式 ==========
当前调用模式：非流式

========== 切换为流式 ==========
调用模式已切换为：流式

========== 重复切换 ==========
当前已经是流式模式。

最终模式： stream
```

带 `structured_schema` 的流式回归：

```python
import asyncio

from agentscope.message import Msg
from agentscope.event._event import TextBlockDeltaEvent

from agents.assistant import create_assistant
from schemas.response import AgentResponse
from tools.toolkit import close_toolkit


async def main():
    agent = None

    try:
        agent = await create_assistant()

        print("\n========== 流式事件回归测试 ==========")

        user_msg = Msg(
            name="user",
            content=[
                {
                    "type": "text",
                    "text": "你好，请用两句话介绍一下你自己。",
                }
            ],
            role="user",
        )

        event_count = 0
        delta_count = 0
        final_response = None

        async for event in agent.reply_stream(
            user_msg,
            structured_schema=AgentResponse,
            yield_final_msg=True,
        ):
            event_count += 1

            print(
                f"\n[DEBUG] 事件类型：{type(event).__name__}"
            )

            if isinstance(event, TextBlockDeltaEvent):
                delta_count += 1
                print(
                    event.delta,
                    end="",
                    flush=True,
                )

            elif isinstance(event, Msg):
                final_response = event

        print("\n\n========== 测试统计 ==========")
        print("事件总数：", event_count)
        print("文本增量事件数：", delta_count)
        print("是否获得最终消息：", final_response is not None)

        if final_response is not None:
            print(
                "结构化结果：",
                final_response.structured_output,
            )

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
```

`run_assistant` 流式包装测试：

```python
import asyncio

from agents.assistant import create_assistant, run_assistant
from tools.toolkit import close_toolkit


async def main():
    try:
        agent = await create_assistant()

        print("\n========== run_assistant 流式测试 ==========")

        result = await run_assistant(
            agent,
            "你好，请用两句话介绍一下你自己。",
            mode="stream",
        )

        print("\n========== 最终结构化结果 ==========")
        print(result.model_dump_json(indent=2))

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
```

正式入口上的调试循环（计算题那次实际跑过）是在 `reply_stream(..., structured_schema=AgentResponse, yield_final_msg=True)` 里对每个事件打印 `type(event).__name__`，若是 `TextBlockDeltaEvent` 再打印 `event.delta`。

---

## 7. 测试输出

### 7.1 两种 API，权限上下文没传入 Agent

```text
高德 MCP 连接成功！
MCP 工具权限配置完成！
Toolkit 创建成功！
DeepSeek 模型创建成功！
两个独立 Agent 创建成功！

========== 非流式 reply() 测试 ==========

========== 非流式执行结果 ==========
返回类型: <class 'agentscope.message._base.Msg'>
返回是否为 Msg: True
最终回答: [TextBlock(type='text', text="I'm waiting for your permission or the external execution to finish.", continues_text=False, id='f46c5ddf67b8420cafc8f1222bcec181', created_at='2026-12-17T14:58:47.022388', finished_at=None)]
执行耗时: 2.56 秒

========== 流式 reply_stream() 测试 ==========
I'll query the coordinates of Tiananmen Square first, then use those coordinates to get the administrative district information.

[工具调用]
工具名称: mcp__amap_maps__maps_geo

========== 流式执行结果 ==========
最终消息类型: <class 'agentscope.message._base.Msg'>
是否获取到最终 Msg: True
最终回答: [TextBlock(type='text', text="I'm waiting for your permission or the external execution to finish.", continues_text=False, id='1c5571ae318b4617a2742ef5bb83cf65', created_at='2026-12-17T14:58:50.776569', finished_at=None)]

事件统计:
ReplyStartEvent: 1
HintBlockEvent: 1
ModelCallStartEvent: 1
TextBlockStartEvent: 1
TextBlockDeltaEvent: 23
ToolCallStartEvent: 1
ToolCallDeltaEvent: 16
TextBlockEndEvent: 1
ToolCallEndEvent: 1
ModelCallEndEvent: 1
RequireUserConfirmEvent: 1
Msg: 1
执行耗时: 3.75 秒

========== 两种 API 对比 ==========
reply() 返回类型: <class 'agentscope.message._base.Msg'>
reply_stream() 最终结果类型: <class 'agentscope.message._base.Msg'>
reply() 耗时: 2.56 秒
reply_stream() 耗时: 3.75 秒

MCP Client 已关闭！
```

### 7.2 权限已传入，只授权 `maps_geo`，第二次工具被确认拦住

```text
========== 非流式执行结果 ==========
返回类型: <class 'agentscope.message._base.Msg'>
返回是否为 Msg: True
最终回答: [TextBlock(type='text', text="I'm waiting for your permission or the external execution to finish.", continues_text=False, id='3710ffad99ad47ddb24996a6738ad9f6', created_at='2026-12-17T15:00:28.928247', finished_at=None)]
执行耗时: 5.49 秒

========== 流式 reply_stream() 测试 ==========
我来查询天安门广场的地理信息。

[工具调用]
工具名称: mcp__amap_maps__maps_geo

[工具执行开始]
工具名称: mcp__amap_maps__maps_geo

[工具结果] {"results":[{"country":"中国","province":"北京市","city":"北京市","citycode":"010","district":"东城区","street":[],"number":[],"adcode":"110101","location":"116.397755,39.903182","level":"兴趣点"}]}

[工具执行结束]
执行状态: success
我再用经纬度反查一次，以核对所属行政区信息。

[工具调用]
工具名称: mcp__amap_maps__maps_regeocode

========== 流式执行结果 ==========
...
最终回答: [TextBlock(type='text', text="I'm waiting for your permission or the external execution to finish.", continues_text=False, id='abff33cce9954795a5571474822a5b1e', created_at='2026-12-17T15:00:33.796828', finished_at=None)]

事件统计:
ReplyStartEvent: 1
HintBlockEvent: 1
ModelCallStartEvent: 2
TextBlockStartEvent: 2
TextBlockDeltaEvent: 22
ToolCallStartEvent: 2
ToolCallDeltaEvent: 32
TextBlockEndEvent: 2
ToolCallEndEvent: 2
ModelCallEndEvent: 2
ToolResultStartEvent: 1
ToolResultTextDeltaEvent: 1
ToolResultEndEvent: 1
RequireUserConfirmEvent: 1
Msg: 1
执行耗时: 4.87 秒
```

非流式耗时 5.49 秒，流式 4.87 秒。连接成功等开头行与 7.1 同类，不重复贴。

### 7.3 用户称为已保存文件的成功对比

两种 API 都没有 `RequireUserConfirmEvent`。非流式最终文本含经纬度 `116.397755, 39.903182`、东城区、adcode `110101`，耗时 4.77 秒。流式关键原文：

```text
========== 流式 reply_stream() 测试 ==========
I'll look up the coordinates for 天安门广场 first, then get the administrative division.

[工具调用]
工具名称: mcp__amap_maps__maps_geo

[工具执行开始]
工具名称: mcp__amap_maps__maps_geo

[工具结果] {"results":[{"country":"中国","province":"北京市","city":"北京市","citycode":"010","district":"东城区","street":[],"number":[],"adcode":"110101","location":"116.397755,39.903182","level":"兴趣点"}]}

[工具执行结束]
执行状态: success


[工具调用]
工具名称: mcp__amap_maps__maps_regeocode

[工具执行开始]
工具名称: mcp__amap_maps__maps_regeocode

[工具结果] {"country":"中国","province":"北京市","city":[],"district":"东城区"}

[工具执行结束]
执行状态: success
查询结果如下：

**天安门广场**
- **经纬度**：116.397755, 39.903182（经度 116.397755，纬度 39.903182）
- **所属行政区**：中国 北京市 东城区（adcode：110101）
- 位置级别：兴趣点（POI）

以上数据来自高德地图的地理编码查询与逆地理编码查询，两项结果一致。
[回复结束]
结束原因: completed

事件统计:
ReplyStartEvent: 1
HintBlockEvent: 1
ModelCallStartEvent: 3
TextBlockStartEvent: 2
TextBlockDeltaEvent: 109
ToolCallStartEvent: 2
ToolCallDeltaEvent: 32
TextBlockEndEvent: 2
ToolCallEndEvent: 2
ModelCallEndEvent: 3
ToolResultStartEvent: 2
ToolResultTextDeltaEvent: 2
ToolResultEndEvent: 2
ReplyEndEvent: 1
Msg: 1
执行耗时: 7.23 秒
```

`reply()` 耗时 4.77 秒，`reply_stream()` 7.23 秒。助手：「`reply()` 和 `reply_stream()` 两种 API 都已经成功完成了 MCP 工具调用，并拿到了最终 Msg。」这次源码路径没有 `structured_schema`。

### 7.4 正式入口计算题：有事件，没有文本增量

`/mode stream` 后输入「请计算 128 乘以 256。」事件顺序是三轮模型调用，每轮都是 `ToolCallStartEvent`、若干 `ToolCallDeltaEvent`、`ToolCallEndEvent`、`ModelCallEndEvent`、`ToolResultStartEvent`、`ToolResultTextDeltaEvent`、`ToolResultEndEvent`，然后：

```text
[DEBUG] 事件类型：ReplyEndEvent

[DEBUG] 事件类型：Msg


AI 返回的 JSON：
{
  "success": true,
  "intent": "calculation",
  "result": "128 乘以 256 等于 32768。",
  "error": null
}
```

全程没有 `[DEBUG] 事件类型：TextBlockDeltaEvent`。连续的 `ToolCallDeltaEvent` 行这里合并成「若干」，顺序与用户原文一致。

同一轮更早的非调试运行：流式问天安门得到 JSON（经度 116.397755，纬度 39.903182，行政区划代码 110101），终端没有逐字文本；`/mode normal` 与再次 `/mode stream` 计算 `128 * 256` 都得到 `32768`，同样没有逐字文本。那一版切换提示是「已切换为非流式调用。」「已切换为流式调用。」，和后来 `mode_commands.py` 的「调用模式已切换为：非流式」不是同一句。

### 7.5 不传 schema 的自我介绍，以及 MCP 对照

改正 `Msg.content` 之后：

```text
高德 MCP 连接成功！
Toolkit 创建成功！
========== 不使用结构化输出的流式测试 ==========
我是 AI Agent Assistant，一个能帮你查信息、查日期、做计算、规划路线的智能助手。我可以调用地图、日期、计算等工具来完成任务，把结果用清晰简洁的方式呈现给你。

{
  "success": true,
  "intent": "general",
  "result": "我是 AI Agent Assistant，一个能帮你查信息、查日期、做计算、规划路线的智能助手。我可以调用地图、日期、计算等工具来完成任务，把结果用清晰简洁的方式呈现给你。",
  "error": ""
}

[最终消息已收到]
... structured_output=None ... finished_reason=<ReplyFinishedReason.COMPLETED: 'completed'>
```

`Msg` 的 `name`、`id`、`usage` 等长字段在用户原文里有，与「有没有文本增量」重复，不整行收录。`structured_output=None` 是原文。

不传 schema 的故宫 MCP：

```text
========== MCP 流式事件测试 ==========

[工具调用事件] ToolCallStartEvent
北京故宫（故宫博物院）的位置信息如下：

- **经度**：116.397029
- **纬度**：39.917839
- **所属行政区**：北京市东城区

========== 测试统计 ==========
文本增量事件数：40
工具调用事件数：1
是否获得最终消息：True
```

加上 `structured_schema=AgentResponse` 的同题对照：

```text
========== MCP 流式事件测试 ==========

[工具调用事件] ToolCallStartEvent

[工具调用事件] ToolCallStartEvent


========== 测试统计 ==========
文本增量事件数：0
工具调用事件数：2
是否获得最终消息：True
最终回答： The required structured output is generated.
```

助手表：普通 MCP 流式、结构化关闭、文本增量 40、工具 1 次；MCP 加结构化、文本增量 0、工具 2 次。

### 7.6 改提示词之后的 DEBUG 与后续查询

普通问答 DEBUG 有成串 `TextBlockDeltaEvent`（「你好！我是 AI Agent Assistant……」），然后工具调用事件、`ReplyEndEvent`、`Msg`。结构化结果 `success: true`，`intent: general`。逐字增量太长，不逐行收录；事件顺序以助手归纳为准，且与用户贴出的 DEBUG 开头一致：`ReplyStartEvent`、`HintBlockEvent`、`ModelCallStartEvent`、`TextBlockStartEvent`、多条 `TextBlockDeltaEvent`。

故宫（提示词已改，仍开着 DEBUG）。用户原文里的关键顺序：

```text
【临时会话 | 流式】请输入问题：告诉我故宫的经纬度

[DEBUG] ReplyStartEvent
[DEBUG] ModelCallStartEvent
[DEBUG] TextBlockStartEvent
[DEBUG] TextBlockDeltaEvent
我来
...（增量拼成「我来帮你查询故宫的经纬度。」）
[DEBUG] ToolCallStartEvent
...（多条 ToolCallDeltaEvent）
[DEBUG] TextBlockEndEvent
[DEBUG] ToolCallEndEvent
[DEBUG] ModelCallEndEvent
[DEBUG] ToolResultStartEvent
[DEBUG] ToolResultTextDeltaEvent
[DEBUG] ToolResultEndEvent
[DEBUG] ModelCallStartEvent
[DEBUG] TextBlockStartEvent
[DEBUG] TextBlockDeltaEvent
故宫
...（增量含「（北京）的经纬度信息如下」、经度 116.397029、纬度 39.917839、「中国北京市东城区」）
[DEBUG] ToolCallStartEvent
...（多条 ToolCallDeltaEvent）
[DEBUG] TextBlockEndEvent
[DEBUG] ToolCallEndEvent
[DEBUG] ModelCallEndEvent
[DEBUG] ToolResultStartEvent
[DEBUG] ToolResultTextDeltaEvent
[DEBUG] ToolResultEndEvent
[DEBUG] ReplyEndEvent
[DEBUG] Msg

========== 结构化结果 ==========
{
  "success": true,
  "intent": "general",
  "result": "故宫位于中国北京市东城区，经纬度为：经度 116.397029，纬度 39.917839。",
  "error": null
}
```

助手说第二次工具「很可能是 `GenerateStructuredOutput`，但严格来说还需要进一步验证」，因为没有打印 `tool_call_name`。（对话未留下可核对记录）

南京（DEBUG 已去掉）：

```text
【临时会话 | 流式】请输入问题：告诉我南京的经纬度
南京的经纬度约为：**东经 118.796624°，北纬 32.059344°**（位于江苏省南京市）。

========== 结构化结果 ==========
{
  "success": true,
  "intent": "general",
  "result": "南京（江苏省南京市）的经纬度约为：东经118.796624°，北纬32.059344°。",
  "error": null
}
```

助手：「这次没有 DEBUG 事件记录，因此只能确认最终输出正常，不能确认每个中间事件的具体顺序。」（对话未留下可核对记录）

八达岭（用户把问题改成了高铁站，不是助手示例里的天安门）：

```text
请查询八达岭长城高铁站的经纬度，然后根据经纬度查询它所属的详细行政区信息，最后总结查询结果。
查询结果如下：

**1. 经纬度**
八达岭长城站（八达岭长城高铁站）的坐标为：**东经 116.011135°，北纬 40.359328°**。

**2. 行政区信息（根据经纬度反查）**
- 国家：中国
- 省：北京市
- 市：北京市
- 区：延庆区

**总结**：八达岭长城高铁站位于北京市延庆区，经纬度约为东经 116.011135°、北纬 40.359328°，行政区划代码为 110119。
```

结构化 `result` 与上面一致，`success: true`，`intent: general`。没有事件日志，不能从这段输出证明调用了哪两个工具名。

### 7.7 `/mode` 与回归

`/mode` 测试输出与第 6 节预期逐字一致，最终模式 `stream`。助手：「调用模式模块测试完全符合预期」。

回归（普通问候 + `structured_schema`）：事件总数 132，文本增量 50，最终消息 True。文本增量拼成自我介绍（计算、日期时间、地图出行、任务拆解）。其后是大量 `ToolCallDeltaEvent`（此处不逐条列出），然后：

```text
[DEBUG] 事件类型：TextBlockEndEvent
[DEBUG] 事件类型：ToolCallEndEvent
[DEBUG] 事件类型：ModelCallEndEvent
[DEBUG] 事件类型：ToolResultStartEvent
[DEBUG] 事件类型：ToolResultTextDeltaEvent
[DEBUG] 事件类型：ToolResultEndEvent
[DEBUG] 事件类型：ReplyEndEvent
[DEBUG] 事件类型：Msg

========== 测试统计 ==========
事件总数： 132
文本增量事件数： 50
是否获得最终消息： True
结构化结果： {'success': True, 'intent': 'general', 'result': '我是 AI Agent Assistant，一个可以帮你处理计算、日期时间查询、地图出行和任务拆解等任务的智能助手。遇到任务时，我会先判断该用哪些工具，再按规范执行，并给你清晰、准确的答复。', 'error': None}
```

`run_assistant(..., mode="stream")`：

```text
========== run_assistant 流式测试 ==========
你好！我是 AI Agent Assistant，一个智能助手，擅长理解你的问题并调用合适的工具完成任务。我可以帮你进行计算、日期查询、地点搜索、路线规划等，也可以帮你拆解和分析复杂任务。

========== 最终结构化结果 ==========
{
  "success": true,
  "intent": "general",
  "result": "你好！我是 AI Agent Assistant，一个智能助手，擅长理解你的问题并调用合适的工具完成任务。我可以帮你进行计算、日期查询、地点搜索、路线规划等，也可以帮你拆解和分析复杂任务。",
  "error": null
}
```

随后主程序同句问候：

```text
当前调用模式：流式
【临时会话 | 流式】请输入问题：你好，请用两句话介绍一下你自己。
你好！我是 AI Agent Assistant，一名可以帮你处理问答、计算、日期查询和地图出行等任务的智能助手。遇到复杂任务时，我也会按需拆解步骤，让结果更清晰、更可靠。

========== 结构化结果 ==========
{
  "success": true,
  "intent": "general",
  "result": "你好！我是 AI Agent Assistant，一名可以帮你处理问答、计算、日期查询和地图出行等任务的智能助手。遇到复杂任务时，我也会按需拆解步骤，让结果更清晰、更可靠。",
  "error": null
}
```

助手：「这次 `main.py` 的流式输出已经恢复正常了。」又说：「至于之前为什么偶尔没有显示流式增量，目前还没有找到明确原因」。（对话未留下可核对记录）

### 7.8 西安与连续加法（提示词已改之后）

```text
当前调用模式：流式

【临时会话 | 流式】请输入问题：告诉我西安的经纬度，并将当地所属的行政划分找出来
  最后整理给我
我现在为西安市查询经纬度和行政区划。

========== 结构化结果 ==========
{
  "success": true,
  "intent": "general",
  "result": "西安市经纬度为 108.939645, 34.343207（东经108.939645°，北纬34.343207°）；所属行政区划：中国 陕西省 西安市（行政代码 610100，市级）。",
  "error": null
}

【20261217_174200 | 流式】请输入问题：1+1+2+4+5+6+4+5+7
这是一个数学计算任务，我先读取计算器技能文档。我已读取计算器技能文档，现在按顺序进行加法运算。

========== 结构化结果 ==========
{
  "success": true,
  "intent": "calculation",
  "result": "1+1+2+4+5+6+4+5+7 = 35",
  "error": null
}
```

助手写的核对表：

| 项目 | 结果 |
|---|---|
| 修改 Prompt 后普通问答能够流式输出 | 已测试 |
| 修改 Prompt 后 MCP 查询能够得到自然语言和 JSON | 已测试 |
| 修改 Prompt 后计算任务能够得到正确 JSON | 已测试 |
| 最新计算任务展示了完整的逐步计算过程 | 尚未实现或验证 |

并写明：这组测试没有记录全部事件，「尚不能确认计算任务具体调用了哪些工具、调用了几次，以及每次工具返回了什么。」建议下一步单独看 `add` 的次数、参数和返回值。对话里没有这一步的控制台。（对话未留下可核对记录）

---

## 8. 结论

助手最终结论，按原意：

- `reply_stream()` 只转发 `_reply()` / `_reply_impl()` 的事件，没有主动关掉文本流。`yield_final_msg=True` 才会把最终 `Msg` 交给调用方。
- `reply()` 与 `reply_stream()` 走同一套推理和行动。区别是调用方看不看中间事件。权限通过时，两种都能完成已授权的 MCP 并得到 `Msg`。未授权时，流式会出现 `RequireUserConfirmEvent`，最终文本可以是 `I'm waiting for your permission or the external execution to finish.` 非流式把事件吃掉后，也可能只返回这句 waiting，而不是业务结果。
- 启用 `structured_schema` 时，`_reply_impl` 注册工具 `GenerateStructuredOutput`。它用 `schema.model_validate` 校验，成功则写入 `reply_context.structured_output`。工具说明要求用这次调用结束当前回复。校验失败时源码返回带 `ValidationError` 的错误 `ToolChunk`。这不是适配器把 `stream` 设成 false：`DeepSeekChatModel.stream` 默认 `True`，流式解析同时处理 `delta.content` 和工具调用增量。
- 对照：MCP 且不传 schema 时故宫查询有 40 次 `TextBlockDeltaEvent`；加上 `AgentResponse` 后变为 0 次，最终句是 `The required structured output is generated.` 普通问答在启用 schema 时仍然可以有文本增量。所以不能说 `structured_schema` 一律关闭流式。
- 定位：「之前 MCP 查询没有自然语言增量，并不是 `structured_schema` 必然导致的。」「Prompt 对模型的输出行为有明显影响。」缺的是「工具完成之后先写自然语言，再调用 `GenerateStructuredOutput`」这条顺序。只改了系统提示词。
- 助手对根因的限定原文：「根因属于基于排查结果得出的行为层面判断，并非已经通过底层模型日志完全证明的唯一原因。」又：「不代表它是所有模型、所有请求中流式行为的唯一根因」。
- 改提示词之后，故宫查询在 MCP 工具结果之后再次出现 `TextBlockDeltaEvent`，然后才是下一次工具调用和 `AgentResponse`。南京、八达岭、西安能看到自然语言再看到 JSON。自然语言 MCP 流式是靠 Prompt 改善的，这一点对话认为已测到。
- 仍未完成的部分，助手原文级别的状态是：「最新计算任务展示了完整的逐步计算过程｜尚未实现或验证」。`1+1+2+4+5+6+4+5+7` 的可见文本只有读技能和「按顺序进行加法运算」，JSON 结果为 35。没有事件日志证明 `add` 调用了几次。正式循环只打印 `TextBlockDeltaEvent`，工具过程本来就不会出现在终端。
- 故宫 DEBUG 里第二次 `ToolCallStartEvent` 的工具名没有打印出来。南京那次没有 DEBUG。主程序曾有一次问候看不到增量，重跑又有了，原因助手称未找到。
- 最终代码仍是 `structured_schema=AgentResponse` 加 `yield_final_msg=True`，流式只打印 `TextBlockDeltaEvent`。`/mode stream|normal` 由 `handle_mode` 切换 `run_assistant` 的 `mode`。

（对话未留下可核对记录）汇总：

1. 用户以「下一步」接受的 Toolkit 列表检查，对话记录里没有控制台原文。
2. 收录的运行里没有 `RequireExternalExecutionEvent`。该类存在，但是否会在某些 MCP 工具上出现，没有实测。
3. `GenerateStructuredOutput` 校验失败后会不会再开一轮模型，没有控制台；源码只返回错误 `ToolChunk`。
4. `DeepSeekChatModel` 文档里的 “structured-output, and stream retry limits” 没有展开到基类。
5. 故宫查询第二次工具调用的 `tool_call_name` 未打印，不能凭事件字段确认就是 `GenerateStructuredOutput`。
6. 南京查询没有 DEBUG，中间事件顺序未记录。
7. 主程序偶发不显示流式增量的原因，助手写明没有找到。
8. 连续加法的逐步过程「尚未实现或验证」；`add` 的次数、参数、返回值没有日志。
9. 交互提示 `【会话名 | 流式】` 来自当时运行输出。当前 `main.py` 已不是那段循环，不能当作流式最终入口；最终实现以 `agents/assistant.py` 和 `commands/mode_commands.py` 为准。
