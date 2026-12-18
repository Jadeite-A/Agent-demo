from typing import Any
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
    agent_class: type[Agent] = Agent,
    middlewares: list[Any] | None = None,
) -> Agent:
    """创建 Agent，支持传入已有会话状态。"""

    # 创建模型、Prompt 和 Toolkit
    model = create_model()
    system_prompt = load_system_prompt()
    toolkit = await create_toolkit()

    # 获取 MCP Client
    client = get_mcp_client()

    # 获取需要授权的 MCP 工具
    authorized_tools = [
        await client.get_tool("maps_geo"),
        await client.get_tool("maps_regeocode"),
        await client.get_tool("maps_search_detail"),
        await client.get_tool("maps_around_search"),
    ]

    # 创建或复用 AgentState
    if state is None:
        state = AgentState()

    # 保留原有权限配置，只追加明确授权的 MCP 工具
    for tool in authorized_tools:
        if tool is None:
            continue

        state.permission_context.allow_rules[tool.name] = [
            PermissionRule(
                tool_name=tool.name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="userSettings",
            )
        ]

    # agent = Agent(
    agent = agent_class(
        name=AGENT_NAME,
        system_prompt=system_prompt,
        model=model,
        toolkit=toolkit,
        state=state,
        middlewares=middlewares,
        react_config=ReActConfig(max_iters=10),
    )

    return agent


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

        # 非流式调用
        if mode == "normal":
            response = await agent.reply(
                user_msg,
                structured_schema=AgentResponse,
            )

        # 流式调用
        elif mode == "stream":
            async for event in agent.reply_stream(
                user_msg,
                structured_schema=AgentResponse,
                yield_final_msg=True,
            ):
                # 只展示模型生成的普通文本增量
                if isinstance(event, TextBlockDeltaEvent):
                    print(event.delta, end="", flush=True)

                # 获取最终消息
                elif isinstance(event, Msg):
                    response = event

            # 流式输出结束后换行
            print()

        else:
            raise ValueError(
                f"不支持的调用模式：{mode}"
            )

        # 检查最终消息
        if response is None:
            raise RuntimeError("Agent 没有返回最终消息。")

        # 获取结构化输出
        if response.structured_output is None:
            raise RuntimeError("Agent 没有返回结构化结果。")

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
                f"Agent 执行失败，异常类型："
                f"{type(exc).__name__}"
            ),
        )
