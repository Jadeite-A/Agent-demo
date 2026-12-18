# 05. 自定义智能体

> 项目版本：AgentScope 2.0.13
> 最后实现：`agents/custom_agent.py`
> 创建方式：`create_assistant(agent_class=CustomAgent)`

## 一、模块概述

这一阶段要做两件事：继承 AgentScope 的 Agent，自己控制回复前后的处理；再给 DeepSeek 配上推理模型和温度。对话结束时，第一件已经跑通，第二件只查了参数字段，没有写进模型工厂，也没有测试输出。

最后跑通的回复流程：

```text
用户 Msg（文本可以带首尾空格）
   │
   ▼
CustomAgent.reply
   │
   ├── _preprocess_msg
   │      model_copy(deep=True)
   │      文本块 text.strip()
   │      打印去掉空格后的文本和字符数
   │
   ├── await super().reply(inputs, structured_schema)
   │      模型推理、工具、ReAct 循环、结构化输出仍走父类
   │
   └── _postprocess_response
          优先看 structured_output["result"]
          否则看 get_text_content()
          空内容打印警告
          有内容则打印字符数
          返回原来的 Msg，不改写回复正文
```

搭建顺序：

1. 先打印本地 2.0.13 的 `agentscope.agent` 导出和 `DeepSeekChatModel` 构造参数，不改项目。
2. `agentscope.agent` 的公开类里有 `Agent`。`AgentBase`、`ReActAgentBase` 不在这版公开类里，继承目标定为 `Agent`。
3. `DeepSeekChatModel.Parameters` 上能看到 `thinking_enable`、`reasoning_effort`、`temperature`、`top_p`、`max_tokens`。这些字段没有配进 `create_model()`。
4. 打印过 `_reasoning`、`_acting` 等内部方法之后，决定先只继承，不重写 ReAct 内部循环。
5. `create_assistant()` 增加 `agent_class`，默认仍是 `Agent`。第一版 `CustomAgent` 只改 `__init__`，非流式测试能创建并完成一次回复。
6. 按打印出的 `Agent.reply` 签名重写 `reply`，内部调用 `super().reply()`。用户要求正式代码和测试优先非流式。`run_assistant()` 的默认 `mode` 仍是 `"stream"`，这两次实验是直接调用 `reply()`。
7. 接着读取回复文本并统计字符。再确认 `Msg.model_copy(deep=True)` 得到的是另一个对象，`TextBlock.text` 可以修改。
8. 输入预处理去掉文本首尾空格。回复后处理检查结构化结果里的 `result`，并统计字符。空回复只警告，不改父类返回的 `Msg`。

`agents/custom_agent.py` 是上面第 8 步的实现。`main.py` 里还有一份更早的 `CustomAgent`：只有初始化日志和 `reply` 前后日志，没有预处理和后处理。对话没有记录后来再改 `main.py`。

推理模型和温度停在参数探查。助手写过一组 `Parameters(thinking_enable=True, reasoning_effort="high", temperature=0.7, ...)` 的例子，并写明服务端是否接受、实际效果都还没测。`models/model_factory.py` 最后仍是 `DeepSeekChatModel(credential, model=MODEL_NAME, stream=True)`。

## 二、实现与排查记录


## 步骤

### 步骤 1：先查本地 2.0.13，不改项目

助手提出的路线是四段，当时都还没做：自定义智能体；接入推理模型；温度及其他参数；再把自定义智能体、推理模型和 MCP 合在一起。原则是留在 2.0.13，继续用 DeepSeek，不把 API Key 写进代码，保留高德 MCP、计算器、Skill、Prompt、会话和结构化输出。助手先让用户打印 `agentscope.agent` 里的 Agent 类和 `DeepSeekChatModel` / `OpenAIChatModel` 的构造签名。

### 步骤 2：确认暴露的类，放弃 AgentBase / ReActAgentBase

打印结果（对话记录里中文标题变成问号，签名完整）：

```text
2.0.13

A2AAgent:
(agent_card: 'AgentCard', *, client: 'Client | None' = None, state: 'A2AAgentState | None' = None) -> 'None'

Agent:
(name: str, system_prompt: str, model: agentscope.model._base.ChatModelBase, toolkit: agentscope.tool._toolkit.Toolkit | None = None, middlewares: list[Any] | None = None, state: agentscope.state._state.AgentState | None = None, offloader: agentscope.workspace._offload_protocol.Offloader | None = None, model_config: agentscope.agent._config.ModelConfig | None = None, context_config: agentscope.agent._config.ContextConfig | None = None, react_config: agentscope.agent._config.ReActConfig | None = None, injection_config: agentscope.agent._config.InjectionConfig | None = None) -> None

RealtimeAgent:
(name: str, system_prompt: str, model: agentscope.realtime._base.RealtimeModelBase, toolkit: agentscope.tool._toolkit.Toolkit | None = None, state: agentscope.state._state.AgentState | None = None, vad: agentscope.realtime._vad.VADBase | None = None, aggregator: agentscope.agent._realtime._aggregator.TurnAggregator | None = None, delegation_agent_factory: collections.abc.Callable[[agentscope.state._state.AgentState], 'Agent'] | None = None) -> None

DeepSeekChatModel:
(credential: agentscope.credential._deepseek.DeepSeekCredential, model: str, parameters: 'DeepSeekChatModel.Parameters | None' = None, stream: bool = True, max_retries: int = 3, retry_delay: float = 1.0, context_size: int = 65536, formatter: agentscope.formatter._formatter_base.FormatterBase | None = None, client_kwargs: dict[str, Any] | None = None, raise_on_content_filter: bool = False, *, max_continuations: int = 0) -> None

OpenAIChatModel:
(credential: agentscope.credential._openai.OpenAICredential, model: str, parameters: 'OpenAIChatModel.Parameters | None' = None, stream: bool = True, max_retries: int = 3, retry_delay: float = 1.0, context_size: int = 128000, formatter: agentscope.formatter._formatter_base.FormatterBase | None = None, client_kwargs: dict[str, Any] | None = None, extra_body: dict[str, Any] | None = None, raise_on_refusal: bool = False, raise_on_content_filter: bool = False, *, max_continuations: int = 0) -> None
```

助手结论：`agentscope.agent` 里只有 `Agent`、`A2AAgent`、`RealtimeAgent`。没有 `AgentBase`、`ReActAgentBase`，所以不继承 `ReActAgentBase`。`temperature` 不是构造函数上的直接参数，而是 `Parameters` 对象。

### 步骤 3：确认可以继承 Agent，并打印 Parameters 字段

```text
Agent.__mro__
(<class 'agentscope.agent._agent.Agent'>, <class 'object'>)
```

定义位置按包内路径记为 `agentscope/agent/_agent.py`。

`__init__` 源码要点（打印全文在粘贴里）：保存 `name`、`_system_prompt`、`model`、`state`；缺省时新建 `ModelConfig`、`ContextConfig`、`ReActConfig`、`InjectionConfig`；`injection_config.context_buffer_ratio` 已弃用，会拷到 `context_config`；创建 `PermissionEngine`；`toolkit or Toolkit()`；按钩子把 middleware 分成 `on_reply`、`on_reasoning`、`on_check_permission`、`on_acting`、`on_model_call`、`on_system_prompt`、`on_compress_context`。

`DeepSeekChatModel.Parameters` 定义位置按包内路径记为 `agentscope/model/_deepseek/_model.py`。构造签名：

```text
(*, max_tokens: Annotated[int | None, Gt(gt=0)] = None, thinking_enable: bool | None = None, reasoning_effort: Literal['none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'] | None = None, temperature: Annotated[float | None, Ge(ge=0), Le(le=2)] = None, top_p: Annotated[float | None, Gt(gt=0), Le(le=1)] = None) -> None
```

字段打印（「默认值」三字在对话记录里是问号，值都是 None）：

```text
max_tokens: int | None, ???=None
thinking_enable: bool | None, ???=None
reasoning_effort: typing.Literal['none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'] | None, ???=None
temperature: float | None, ???=None
top_p: float | None, ???=None
```

助手据此列出：`max_tokens` 大于 0；`thinking_enable` 是 bool；`reasoning_effort` 从 `none` 到 `max`；`temperature` 在 0 到 2；`top_p` 大于 0 且不超过 1。`thinking_enable` 与 `reasoning_effort` 是推理参数，`temperature` 与 `top_p` 是采样参数。

同一轮打印了 `reply`、`reply_stream`、`_reply`。对话正文里 `_reply` 在 `if not self._reply_middlew` 处被截断；粘贴文件里的全文继续到方法结束。`reply` 的完整源码在步骤 6 按用户后来再次打印的版本收录。

助手对四个方法的分工：

| 方法 | 助手的说法 |
|---|---|
| `reply()` | 对外接口。接收消息，消费内部事件，返回完整 `Msg` |
| `reply_stream()` | 对外接口。异步生成器，可流出文本、Thinking、工具调用等事件 |
| `_reply()` | 内部入口。处理中间件链，再交给 `_reply_impl()` |
| `_reply_impl()` | 核心执行。这一步还要求继续打印它 |

`reply()` 和 `reply_stream()` 都走 `_reply()`。只在执行前后加逻辑时，不必重写整个推理循环。

### 步骤 4：打印 ReAct 内部方法，决定先只继承

粘贴里的可调用方法名（签名里的事件联合类型很长，这里保留名字；完整一行签名在粘贴中）：

`_acting`、`_acting_impl`、`_batch_tool_calls`、`_call_model`、`_compress_context_impl`、`_compress_context_tool`、`_convert_tool_chunk_to_event`、`_execute_concurrent_tool_calls`、`_execute_sequential_tool_calls`、`_execute_tool_call`、`_get_repeated_tool_error`、`_get_reply_usage`、`_handle_error_tool_call`、`_interrupted_tool_events`、`_limit_context_images`、`_next_action`、`_observe_model_stream`、`_prepare_model_input`、`_reasoning`、`_reasoning_impl`、`_reply`、`_reply_impl`、`_save_to_context`、`_split_context_for_compression`、`_split_tool_result_for_compression`、`_update_tool_call_state`、`compress_context`、`interrupt_reply`、`reply`、`reply_stream`。

对话正文的工具日志在 `interrupt_reply` 签名中途截断。粘贴继续打印了 `_reply_impl`、`_acting`、`_acting_impl`、`_next_action`、`_reasoning`、`_reasoning_impl`，并回到 shell 提示符。

助手从 `_reply_impl` 归纳的流程：接收用户消息（`reply` / `reply_stream`）→ `_handle_incoming_messages()` → `_next_action()` → `Reasoning` 走 `_reasoning()`，或 `Acting` 走 `_acting()` → 更新上下文 → 循环，直到 `Exit`（`ReplyEndEvent` + AssistantMsg）。

打印出的 `_next_action` 签名：

```python
def _next_action(
    self,
    final_msg: Msg | None = None,
) -> Reasoning | Acting | Exit:
    """Decide the next action from the current state. Read-only: all
    side effects are performed by the caller ``_reply_impl``."""
```

助手对三种返回值的说法：`Reasoning` 继续调用模型；`Acting` 执行模型生成的工具调用；`Exit` 结束本轮，或者等待外部交互。源码里能看到 `return Acting(tool_calls=executable_tool_calls)`、`return Exit(...)`、`return Reasoning()`。

`_reasoning` 在没有推理中间件时直接迭代 `_reasoning_impl`。`_reasoning_impl` 里打印出的调用是：

```python
kwargs = await self._prepare_model_input()

res = await self._call_model(
    tool_choice=tool_choice,
    **kwargs,
)
```

`_acting_impl` 的文档写明它包装 `Toolkit.call_tool`，不做权限检查，也不写上下文。方法体：

```python
async for chunk in self.toolkit.call_tool(tool_call, self.state):
    yield chunk
```

助手给出的扩展位置：`__init__` 优先学；`reply` 适合入门；`_reasoning`、`_acting` 以后再研究；`_reply_impl` 暂不建议改。也可以用 Middleware，不改 Agent 源码。决定先做只继承、不改核心推理的 CustomAgent。

助手当时给过一版带前后日志的 `reply`，随后改口：先看现有 `create_assistant`，测试前先不重写 `reply`。

### 步骤 5：agent_class 工厂 + 只自定义 __init__，非流式测试通过

用户贴出的 `create_assistant` 做这些事：`create_model()`、`load_system_prompt()`、`await create_toolkit()`，取 MCP client，对 `maps_geo`、`maps_regeocode` 追加 `PermissionBehavior.ALLOW`，`AgentState` 可复用，然后：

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

`run_assistant` 的 `mode` 默认 `"stream"`。`"normal"` 调用 `agent.reply(user_msg, structured_schema=AgentResponse)`；`"stream"` 调用 `reply_stream(..., yield_final_msg=True)`，对 `TextBlockDeltaEvent` 打印 `event.delta`，对 `Msg` 取最终消息。结构化结果用 `AgentResponse.model_validate(response.structured_output)`。

这一步落地的 CustomAgent 只有 `__init__`：`super().__init__(...)`，设置 `self.custom_agent_type = "CustomAgent"`，打印 `[CustomAgent] {name} 初始化完成`。不重写 `reply` / `reply_stream`。

`create_assistant` 增加参数 `agent_class: type[Agent] = Agent`，构造改为 `agent = agent_class(...)`。模型、Prompt、Toolkit、MCP 授权、`AgentState` 仍走原流程。

测试源码：

```python
import asyncio

from agents.assistant import (
    create_assistant,
    run_assistant,
)
from agents.custom_agent import CustomAgent


async def main():
    print("========== 自定义 Agent 测试 ==========")

    agent = await create_assistant(
        agent_class=CustomAgent,
    )

    print(f"Agent 类型：{type(agent).__name__}")
    print(f"Agent 名称：{agent.name}")
    print(f"自定义属性：{agent.custom_agent_type}")

    print("\n========== 开始对话 ==========")

    result = await run_assistant(
        agent=agent,
        question="你好，请用两句话介绍一下你自己。",
        mode="normal",
    )

    print("\n========== 执行结果 ==========")
    print(result.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())
```

控制台输出：

```text
========== 自定义 Agent 测试 ==========
高德 MCP 连接成功！
Toolkit 创建成功！
[CustomAgent] AI Agent Assistant 初始化完成
Agent 类型：CustomAgent
Agent 名称：AI Agent Assistant
自定义属性：CustomAgent

========== 开始对话 ==========

========== 执行结果 ==========
{
    "success": true,
    "intent": "general",
    "result": "我是 AI Agent Assistant 智能助手，可以帮你解答问题、分析任务，并调用计算、日期时间、地图查询等工具完成任务。需要时我会先读取相应的技能文档，再给出准确、清晰、简洁的回答。",
    "error": null
}
```

助手判定：继承成功；DeepSeek、Prompt、Toolkit、高德 MCP、权限都从原来的 `create_assistant()` 来；没有重写 `reply()` 也能返回 `AgentResponse`。

### 步骤 6：约定非流式，并按打印出的 Agent.reply 重写

用户两条约定，助手接受：

1. 流式先不做重点。写测试和正式代码都优先非流式 `reply()`。功能差不多后再测流式。
2. 以后的测试在 `test/` 下再套一层模块目录。旧测试不动。

用户再次打印的 `Agent.reply` 签名与源码（这一份在对话里是完整的）：

```text
========== Agent.reply ==========
(self, inputs: agentscope.message._base.Msg | list[agentscope.message._base.Msg] | agentscope.event._event.UserConfirmResultEvent | agentscope.event._event.UserInterruptEvent | agentscope.event._event.ExternalExecutionResultEvent | None = None, structured_schema: Type[pydantic.main.BaseModel] | None = None) -> agentscope.message._base.Msg

========== Agent.reply 源码 ==========
    async def reply(
        self,
        inputs: Msg
        | list[Msg]
        | UserConfirmResultEvent
        | UserInterruptEvent
        | ExternalExecutionResultEvent
        | None = None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """Reply to the given inputs, consuming all streamed events.

        Args:
            inputs (`Msg | list[Msg] | UserConfirmResultEvent | \
            UserInterruptEvent | ExternalExecutionResultEvent | None`, \
            optional):
                The inputs that trigger this reply. It can be:

                - a single `Msg` or a list of `Msg` objects to start a new
                  reply,
                - a `UserConfirmResultEvent` or
                  `ExternalExecutionResultEvent` to continue from the
                  outside interaction required by the previous reply,
                - a `UserInterruptEvent` to abort a parked reply — the
                  agent closes all pending tool calls with an interrupted
                  tool result and ends the reply without entering the
                  reasoning-acting loop,
                - `None` if there is nothing new to feed in (e.g. just
                  continue from the current state).
            structured_schema (`Type[BaseModel] | None`, optional):
                The Pydantic model class that the reply's structured output
                must conform to, with the validated result carried on the
                final message's ``structured_output`` attribute as a dict.

        Returns:
            `Msg`:
                A final reply message.
        """
        final_msg: Msg | None = None
        async for evt_or_msg in self._reply(
            inputs=inputs,
            structured_schema=structured_schema,
        ):
            if isinstance(evt_or_msg, Msg):
                final_msg = evt_or_msg
        if final_msg is None:
            raise RuntimeError("Agent did not produce a final message.")
        return final_msg
```

按这个签名重写的 `reply` 只加前后日志，再 `await super().reply(inputs=inputs, structured_schema=structured_schema)`。助手说明：只重写了非流式 `reply()`，没有改 `reply_stream()`。

### 步骤 7：第一次 reply 重写测试通过

运行中的 `reply` 源码出现在输出里，与下面一致：

```python
async def reply(
    self,
    inputs=None,
    structured_schema: Type[BaseModel] | None = None,
) -> Msg:
    """重写父类 reply 方法"""

    print("[CustomAgent] 开始执行自定义逻辑")

    response = await super().reply(
        inputs=inputs,
        structured_schema=structured_schema,
    )

    print("[CustomAgent] 父类回复执行完成")

    return response
```

控制台输出：

```text
========== CustomAgent.reply 测试 ==========
高德 MCP 连接成功！
Toolkit 创建成功！
[CustomAgent] AI Agent Assistant 初始化完成

========== Agent 方法检查 ==========
Agent 实际类型：<class 'agents.custom_agent.CustomAgent'>
reply 所属类：CustomAgent.reply
reply 方法源码：
    async def reply(
        self,
        inputs=None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """重写父类 reply 方法"""

        print("[CustomAgent] 开始执行自定义逻辑")

        response = await super().reply(
            inputs=inputs,
            structured_schema=structured_schema,
        )

        print("[CustomAgent] 父类回复执行完成")

        return response

[CustomAgent] 开始执行自定义逻辑
[CustomAgent] 父类回复执行完成

========== 最终结果 ==========
{
    "success": true,
    "intent": "general",
    "result": "我是 AI Agent Assistant，一个智能助手，能理解你的问题并借助工具完成任务。我可以帮你做数学计算、日期查询、地图地点搜索和路线规划等事情，有需要随时找我。",
    "error": null
}
```

助手判定：初始化、方法重写、`super().reply()`、前置日志、后置日志、结构化输出都通过。`self.reply()` 走子类，`super().reply()` 走父类，`response` 是父类返回的最终消息。继承 Agent 不必重写全部方法。

当时的测试仍通过 `run_assistant(..., question="你好，请用两句话介绍一下你自己。", mode="normal")`，并打印 `type(agent)`、`agent.reply.__func__.__qualname__` 和 `inspect.getsource(agent.reply)`。用户后来把这份测试全文贴出，见步骤 10。

### 步骤 8：读取 Msg 文本并统计字符，测试通过

先打印 `Msg`。构造签名：

```text
(*, name: str, content: list[agentscope.message._block.TextBlock | agentscope.message._block.ThinkingBlock | agentscope.message._block.HintBlock | agentscope.message._block.ToolCallBlock | agentscope.message._block.ToolResultBlock | agentscope.message._block.DataBlock], role: Literal['user', 'assistant', 'system'], id: str = <factory>, metadata: dict = <factory>, created_at: str = <factory>, usage: agentscope.message._base.Usage | None = None, finished_at: str | None = None, finished_reason: agentscope.types._reply.ReplyFinishedReason | None = None, structured_output: dict | None = None, error: agentscope.types._reply.ErrorInfo | None = None) -> None
```

类字段（打印全文在粘贴里，对话正文在 `TOOL_CALL_DELTA` 附近截断，粘贴一直到 `append_usage` 结束）：`content: list[ContentBlock]`；`role` 为 `user` / `assistant` / `system`；`structured_output` 只在 `reply(..., structured_schema=...)` 成功生成时有值。`get_text_content`：

```python
def get_text_content(self, separator: str = "\n") -> str:
    """Join all top-level TextBlocks, returning "" if none are present.

    Use ``has_content_blocks("text")`` to distinguish missing text
    blocks from text blocks containing empty strings.
    """
    return _join_text_blocks(self.content, separator)
```

助手决定用 `get_text_content()`，不自己遍历底层块。`reply` 在 `super().reply()` 之前：若 `inputs` 是 `Msg`，打印文本和 `len(user_text)`；若是 `list`，对其中的 `Msg` 同样处理。其他类型原样交给父类。不改消息，不改 ReAct。

助手草案里的问题是 `"帮我计算 128 × 256"`，预期字符数 14。用户实际输出仍是自我介绍，字符数 16。输出里的运行源码：

```python
async def reply(
    self,
    inputs=None,
    structured_schema: Type[BaseModel] | None = None,
) -> Msg:
    """重写父类 reply 方法"""

    print("[CustomAgent] 开始执行自定义逻辑")

    # 提取用户输入文本
    if isinstance(inputs, Msg):
        user_text = inputs.get_text_content()
        print(f"[CustomAgent] 收到用户消息：{user_text}")
        print(f"[CustomAgent] 输入字符数：{len(user_text)}")

    elif isinstance(inputs, list):
        for msg in inputs:
            if isinstance(msg, Msg):
                user_text = msg.get_text_content()
                print(f"[CustomAgent] 收到用户消息：{user_text}")
                print(f"[CustomAgent] 输入字符数：{len(user_text)}")

    # 调用父类原有回复机制
    response = await super().reply(
        inputs=inputs,
        structured_schema=structured_schema,
    )

    print("[CustomAgent] 父类回复执行完成")

    return response
```

控制台输出：

```text
========== CustomAgent.reply 测试 ==========
高德 MCP 连接成功！
Toolkit 创建成功！
[CustomAgent] AI Agent Assistant 初始化完成

========== Agent 方法检查 ==========
Agent 实际类型：<class 'agents.custom_agent.CustomAgent'>
reply 所属类：CustomAgent.reply
reply 方法源码：
    async def reply(
        self,
        inputs=None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """重写父类 reply 方法"""

        print("[CustomAgent] 开始执行自定义逻辑")

        # 提取用户输入文本
        if isinstance(inputs, Msg):
            user_text = inputs.get_text_content()
            print(f"[CustomAgent] 收到用户消息：{user_text}")
            print(f"[CustomAgent] 输入字符数：{len(user_text)}")

        elif isinstance(inputs, list):
            for msg in inputs:
                if isinstance(msg, Msg):
                    user_text = msg.get_text_content()
                    print(f"[CustomAgent] 收到用户消息：{user_text}")
                    print(f"[CustomAgent] 输入字符数：{len(user_text)}")

        # 调用父类原有回复机制
        response = await super().reply(
            inputs=inputs,
            structured_schema=structured_schema,
        )

        print("[CustomAgent] 父类回复执行完成")

        return response

[CustomAgent] 开始执行自定义逻辑
[CustomAgent] 收到用户消息：你好，请用两句话介绍一下你自己。
[CustomAgent] 输入字符数：16
[CustomAgent] 父类回复执行完成

========== 最终结果 ==========
{
    "success": true,
    "intent": "general",
    "result": "我是 AI Agent Assistant，一个智能助手，可以帮你完成信息查询、数学计算、日期时间处理、地点与路线规划以及复杂任务的拆解分析。遇到计算或日期时间类问题时，我会通过工具确保结果准确，并用清晰简洁的方式回答。",
    "error": null
}
```

助手说明字符数按 Python `len()`，中文、数字、空格和符号都算。这一次只读取，不改输入。

### 步骤 9：确认 Msg.model_copy(deep=True) 和 TextBlock 可改

检查脚本构造 `Msg(name="user", content=[{"type": "text", "text": "  你好  "}], role="user")`，再 `model_copy(deep=True)`，对副本 `text = text.strip()`，对比 `get_text_content()`。

用户贴出的控制台（中文标题和中文文本在对话记录里变成问号）：

```text
========== Msg.model_copy ==========
(*, update: 'Mapping[str, Any] | None' = None, deep: 'bool' = False) -> 'Self'

========== TextBlock ?? ==========
<class 'agentscope.message._block.TextBlock'>
??? {'type': FieldInfo(annotation=Literal['text'], required=False, default='text'), 'text': FieldInfo(annotation=str, required=True), 'continues_text': FieldInfo(annotation=bool, required=False, default=False, exclude_if=<function TextBlock.<lambda> at 0x0000027494F18670>), 'id': FieldInfo(annotation=str, required=False, default_factory=_generate_id), 'created_at': FieldInfo(annotation=str, required=False, default_factory=_generate_timestamp), 'finished_at': FieldInfo(annotation=Union[str, NoneType], required=False, default=None)}
????? False

========== ????? ==========
?????????? False
??????????? False

========== ???? ==========
????? '  ??  '
????? '??'
```

助手判定与预期一致，并写成：

- `Msg.model_copy(deep=True)` 可以深拷贝。
- 消息和其中的 `TextBlock` 都是独立对象。
- 修改副本的 `text` 不影响原始消息。
- `TextBlock.text` 可以直接赋值。
- 因此不必重新构造 `Msg`，也不会丢掉 ID、metadata。

脚本预期（助手写的，不是用户输出里能逐字读出的中文）：

```text
消息是否为同一对象：False
内容块是否为同一对象：False

原始消息： '  你好  '
复制消息： '你好'
```

`????? False` 对应脚本里的「是否冻结」，即 `model_config` 的 `frozen` 为 False。

### 步骤 10：用户贴出测试源码，改为直接调用 reply；实现 strip 预处理

用户贴出当时的测试并问如何修改。原文（markdown 转义已还原）：

```python
import asyncio

from agents.assistant import (
    create_assistant,
    run_assistant,
)
from agents.custom_agent import CustomAgent


async def main():
    print("========== CustomAgent.reply 测试 ==========")

    agent = await create_assistant(
        agent_class=CustomAgent,
    )
    print("\n========== Agent 方法检查 ==========")

    print(f"Agent 实际类型：{type(agent)}")
    print(f"reply 所属类：{agent.reply.__func__.__qualname__}")
    print(f"reply 方法源码：")
    import inspect
    print(inspect.getsource(agent.reply))

    result = await run_assistant(
        agent=agent,
        question="你好，请用两句话介绍一下你自己。",
        mode="normal",
    )

    print("\n========== 最终结果 ==========")
    print(result.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())
```

助手的改法：不再经过 `run_assistant()`，直接 `agent.reply()`，以便看预处理，并检查原始消息有没有被改。替换后的测试：

```python
import asyncio

from agents.assistant import create_assistant
from agents.custom_agent import CustomAgent
from agentscope.message import Msg
from schemas.response import AgentResponse


async def main():
    print("========== CustomAgent.reply 测试 ==========")

    # 创建自定义 Agent
    agent = await create_assistant(
        agent_class=CustomAgent,
    )

    # 检查 Agent 类型和 reply 方法
    print("\n========== Agent 方法检查 ==========")
    print(f"Agent 实际类型：{type(agent)}")
    print(f"reply 所属类：{agent.reply.__func__.__qualname__}")

    # 创建带有首尾空格的用户消息
    question = "  你好，请用两句话介绍一下你自己。  "

    user_msg = Msg(
        name="user",
        content=[{"type": "text", "text": question}],
        role="user",
    )

    print("\n========== 原始消息 ==========")
    print(repr(user_msg.get_text_content()))

    # 直接调用 CustomAgent.reply()
    response = await agent.reply(
        inputs=user_msg,
        structured_schema=AgentResponse,
    )

    # 检查原始消息是否被修改
    print("\n========== 原始消息检查 ==========")
    print(repr(user_msg.get_text_content()))

    # 输出最终回复
    print("\n========== Agent 最终回复 ==========")
    print(response.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())
```

助手对照：去掉 `run_assistant`；自己建 `Msg`；调用前后都 `repr` 原始文本；不再打印方法源码，只打印 `reply` 所属类。预期日志里的消息已去空格，字符数为 16，原始消息始终带首尾空格，并返回结构化 `AgentResponse`。

同一阶段写入的预处理：

```python
def _preprocess_msg(self, msg: Msg) -> Msg:
    """预处理单条消息，不修改原始消息"""

    processed_msg = msg.model_copy(deep=True)

    for block in processed_msg.content:
        if block.type == "text":
            block.text = block.text.strip()

    return processed_msg
```

`reply` 里：单条 `Msg` 换成预处理结果再打印；`list` 里的 `Msg` 逐条预处理，非 `Msg` 原样放回；然后 `super().reply`。

### 步骤 11：预处理测试通过

控制台输出：

```text
========== CustomAgent.reply 测试 ==========
高德 MCP 连接成功！
Toolkit 创建成功！
[CustomAgent] AI Agent Assistant 初始化完成

========== Agent 方法检查 ==========
Agent 实际类型：<class 'agents.custom_agent.CustomAgent'>
reply 所属类：CustomAgent.reply

========== 原始消息 ==========
'  你好，请用两句话介绍一下你自己。  '
[CustomAgent] 开始执行自定义逻辑
[CustomAgent] 收到用户消息：你好，请用两句话介绍一下你自己。
[CustomAgent] 输入字符数：16
[CustomAgent] 父类回复执行完成

========== 原始消息检查 ==========
'  你好，请用两句话介绍一下你自己。  '

========== Agent 最终回复 ==========
{
    "name": "AI Agent Assistant",
    "content": [
        {
            "type": "text",
            "text": "The required structured output is generated.",
            "id": "81846d6014b040fc9656e3874a85c83a",
            "created_at": "2026-12-18T10:05:50.220059",
            "finished_at": null
        }
    ],
    "role": "assistant",
    "id": "deff1ab69fcc4017b81e8c0ba87e8c09",
    "metadata": {},
    "created_at": "2026-12-18T10:05:50.220064",
    "usage": {
        "input_tokens": 3698,
        "output_tokens": 167,
        "cache_input_tokens": 3456,
        "cache_creation_input_tokens": 0
    },
    "finished_at": null,
    "finished_reason": "completed",
    "structured_output": {
        "success": true,
        "intent": "general",
        "result": "你好！我是 AI Agent Assistant，一个能理解你的问题、调用合适工具来完成任务的智能助手。我可以帮你做数学计算、查询日期时间、规划地图路线，还能拆解复杂的任务。",
        "error": null
    },
    "error": null
}
```

助手判定：去首尾空格、原始消息未改、父类回复、结构化输出都通过。`content` 里的文本是 `"The required structured output is generated."`，业务回答在 `structured_output`。

### 步骤 12：回复后处理测试通过，对话停在这里

助手说明：有 `AgentResponse` 时，业务内容在 `response.structured_output`，`get_text_content()` 拿到的是提示文本。后处理要分开统计，不能把提示文本当成回答。`_postprocess_response` 不修改回复对象。

逻辑：有 `structured_output` 时取其中的 `result`，且仅当它是 `str`；否则用 `get_text_content()`。空或只有空白则打印 `[CustomAgent] 警告：Agent 回复内容为空`，否则打印 `[CustomAgent] 回复内容检查通过`，再打印 `len(reply_text)`，返回原来的 `response`。调用顺序是预处理 → `super().reply()` → 打印父类完成 → `_postprocess_response`。

测试沿用步骤 10 的那份直接调用 `reply` 的代码。控制台输出：

```text
========== CustomAgent.reply 测试 ==========
高德 MCP 连接成功！
Toolkit 创建成功！
[CustomAgent] AI Agent Assistant 初始化完成

========== Agent 方法检查 ==========
Agent 实际类型：<class 'agents.custom_agent.CustomAgent'>
reply 所属类：CustomAgent.reply

========== 原始消息 ==========
'  你好，请用两句话介绍一下你自己。  '
[CustomAgent] 开始执行自定义逻辑
[CustomAgent] 收到用户消息：你好，请用两句话介绍一下你自己。
[CustomAgent] 输入字符数：16
[CustomAgent] 父类回复执行完成

[CustomAgent] 开始执行回复后处理
[CustomAgent] 回复内容检查通过
[CustomAgent] 回复字符数：71

========== 原始消息检查 ==========
'  你好，请用两句话介绍一下你自己。  '

========== Agent 最终回复 ==========
{
    "name": "AI Agent Assistant",
    "content": [
        {
            "type": "text",
            "text": "The required structured output is generated.",
            "id": "c4ecc568245a40d8a8a8530aa197d31f",
            "created_at": "2026-12-18T11:37:21.470696",
            "finished_at": null
        }
    ],
    "role": "assistant",
    "id": "f01996b85fa64de6929a09d31b499c03",
    "metadata": {},
    "created_at": "2026-12-18T11:37:21.470706",
    "usage": {
        "input_tokens": 3698,
        "output_tokens": 141,
        "cache_input_tokens": 3456,
        "cache_creation_input_tokens": 0
    },
    "finished_at": null,
    "finished_reason": "completed",
    "structured_output": {
        "success": true,
        "intent": "general",
        "result": "已用两句话完成自我介绍：说明我是 AI Agent Assistant，能理解任务、调用工具完成计算与查询规划，并可读取技能文档处理复杂任务。",
        "error": null
    },
    "error": null
}
```

助手判定：去空格、原消息未改、父类推理、后处理、内容检查、71 个字符、结构化输出都通过。71 统计的是 `structured_output["result"]`。`Msg.content` 仍是 `The required structured output is generated.`

助手接着建议增加 `request_count`：每次 `reply()` 加一，并提供查询方法，用多次调用测试。对话在这里结束，没有实现，也没有对应输出。

粘贴过的测试都是单条 `Msg`。`list[Msg]` 分支在代码里，没有测试输出。空回复警告分支也没有出现在输出里。

---

## 最终方案

最后一轮实现并测过的流程：

```text
用户 Msg（可带首尾空格）
    → CustomAgent.reply
        → _preprocess_msg：model_copy(deep=True)，type=="text" 的 block.text.strip()
        → 打印去空格后的文本和字符数
        → await super().reply(inputs, structured_schema)
        → 打印父类完成
        → _postprocess_response：优先 structured_output["result"]，否则 get_text_content()
           空则警告，否则检查通过，并打印字符数
        → 返回原来的 Msg，不改回复正文
```

仍交给父类的部分：模型推理、工具调用、结构化输出、ReAct 循环。没有重写 `reply_stream`、`_reply_impl`、`_reasoning`、`_acting`。没有把 `thinking_enable`、`reasoning_effort`、`temperature`、`top_p` 配进模型。

用户要求正式代码和测试优先非流式。对话里没有把 `run_assistant` 的默认 `mode` 从 `"stream"` 改成 `"normal"`。后两次测试是直接 `agent.reply(..., structured_schema=AgentResponse)`。

---

## 最终实现

### agents/custom_agent.py

与最后一轮后处理版本一致：

```python
from typing import Type

from pydantic import BaseModel

from agentscope.agent import Agent
from agentscope.message import Msg


class CustomAgent(Agent):
    """自定义智能体实验类"""

    def __init__(
        self,
        name,
        system_prompt,
        model,
        toolkit=None,
        **kwargs,
    ):
        super().__init__(
            name=name,
            system_prompt=system_prompt,
            model=model,
            toolkit=toolkit,
            **kwargs,
        )

        self.custom_agent_type = "CustomAgent"

        print(f"[CustomAgent] {self.name} 初始化完成")

    def _preprocess_msg(self, msg: Msg) -> Msg:
        """预处理输入消息"""

        processed_msg = msg.model_copy(deep=True)

        for block in processed_msg.content:
            if block.type == "text":
                block.text = block.text.strip()

        return processed_msg

    def _postprocess_response(self, response: Msg) -> Msg:
        """后处理 Agent 回复"""

        print("\n[CustomAgent] 开始执行回复后处理")

        # 优先获取结构化输出中的业务结果
        structured_output = response.structured_output

        if structured_output is not None:
            result = structured_output.get("result")
            reply_text = result if isinstance(result, str) else ""
        else:
            # 没有结构化输出时，使用普通文本回复
            reply_text = response.get_text_content()

        # 检查回复是否为空
        if not reply_text or not reply_text.strip():
            print("[CustomAgent] 警告：Agent 回复内容为空")
        else:
            print("[CustomAgent] 回复内容检查通过")

        # 统计回复字符数
        print(f"[CustomAgent] 回复字符数：{len(reply_text)}")

        # 返回原始回复对象，不修改回复内容
        return response

    async def reply(
        self,
        inputs=None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """自定义回复执行流程"""

        print("[CustomAgent] 开始执行自定义逻辑")

        # 输入预处理
        if isinstance(inputs, Msg):
            inputs = self._preprocess_msg(inputs)

            user_text = inputs.get_text_content()

            print(f"[CustomAgent] 收到用户消息：{user_text}")
            print(f"[CustomAgent] 输入字符数：{len(user_text)}")

        elif isinstance(inputs, list):
            processed_inputs = []

            for msg in inputs:
                if isinstance(msg, Msg):
                    processed_msg = self._preprocess_msg(msg)
                    processed_inputs.append(processed_msg)

                    user_text = processed_msg.get_text_content()

                    print(f"[CustomAgent] 收到用户消息：{user_text}")
                    print(f"[CustomAgent] 输入字符数：{len(user_text)}")
                else:
                    processed_inputs.append(msg)

            inputs = processed_inputs

        # 调用父类回复机制
        response = await super().reply(
            inputs=inputs,
            structured_schema=structured_schema,
        )

        print("[CustomAgent] 父类回复执行完成")

        # 回复后处理
        response = self._postprocess_response(response)

        return response
```

### agents/assistant.py 里的 agent_class

```python
async def create_assistant(
    state: AgentState | None = None,
    agent_class: type[Agent] = Agent,
) -> Agent:
    ...
    # agent = Agent(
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

`run_assistant` 仍保留 `mode: str = "stream"`，以及 `normal` → `reply`、`stream` → `reply_stream` 两个分支。对话没有再改这个函数。

### main.py

对话没有记录修改 `main.py`。磁盘上的全文是较早的 CustomAgent：只有初始化日志，以及 `reply` 前后日志，没有 `_preprocess_msg` / `_postprocess_response`。

```python
from agentscope.agent import Agent
from agentscope.message import Msg
from pydantic import BaseModel
from typing import Type


class CustomAgent(Agent):
    """自定义智能体实验类"""

    def __init__(
        self,
        name,
        system_prompt,
        model,
        toolkit=None,
        **kwargs,
    ):
        super().__init__(
            name=name,
            system_prompt=system_prompt,
            model=model,
            toolkit=toolkit,
            **kwargs,
        )

        self.custom_agent_type = "CustomAgent"

        print(f"[CustomAgent] {self.name} 初始化完成")

    async def reply(
        self,
        inputs=None,
        structured_schema: Type[BaseModel] | None = None,
    ) -> Msg:
        """自定义非流式回复流程"""

        print("[CustomAgent] 开始执行自定义逻辑")

        # 调用父类原有的 Agent 回复机制
        response = await super().reply(
            inputs=inputs,
            structured_schema=structured_schema,
        )

        print("[CustomAgent] 父类回复执行完成")

        return response
```

### models/model_factory.py 与 config/settings.py

对话没有把推理模型或温度写进这两个文件。磁盘上的创建函数：

```python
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

```python
MODEL_NAME = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
```

---

## 对话里没有留下记录的部分

1. 多次控制台中文标题在对话记录里变成 `?`。`model_copy` 那次的「是否同一对象」和原文/副本两行中文无法逐字还原。助手把结果读成：两个对象都不同；原文 `'  你好  '`；副本 `'你好'`；`TextBlock` 未冻结。
2. 第一次 API 打印的中文栏目标题同样是问号。版本号 `2.0.13` 和英文签名是完整的。
3. `list[Msg]` 预处理写进了 `reply`，粘贴的测试都是单条 `Msg`，没有列表输入的输出。
4. 空回复警告分支没有出现在任何粘贴输出里。
5. 助手关于 DeepSeek 旧模型名停用、思考模式下 `temperature` 不生效的说法，本对话没有运行结果。
6. `thinking_enable` 与 `temperature` 等组合没有在服务端验证。助手写明了这一点。
7. 对话 markdown 里，第一次 `_reply` 工具日志停在 `if not self._reply_middlew`；内部方法列表停在 `interrupt_reply` 签名中途；`Msg` 类源码停在 `TOOL_CALL_DELTA` 附近。对应粘贴文件一直印到命令结束。以粘贴为准，这三份源码打印本身不缺。`_reasoning_impl` 的粘贴在最后一个 `yield AssistantMsg(...)` 后回到 shell 提示符。
