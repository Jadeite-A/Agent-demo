# 测试目的：用同一次高德地图查询对照 reply() 只返回最终 Msg，以及 reply_stream() 逐步交出文本和工具事件。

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

        # Agent 文本增量
        if isinstance(event, TextBlockDeltaEvent):
            print(event.delta, end="", flush=True)

        # 工具调用开始
        elif isinstance(event, ToolCallStartEvent):
            print("\n\n[工具调用]")
            print("工具名称:", event.tool_call_name)

        # 工具执行开始
        elif isinstance(event, ToolResultStartEvent):
            print("\n[工具执行开始]")
            print("工具名称:", event.tool_call_name)

        # 工具执行结果
        elif isinstance(event, ToolResultTextDeltaEvent):
            print("\n[工具结果]", event.delta)

        # 工具执行结束
        elif isinstance(event, ToolResultEndEvent):
            print("\n[工具执行结束]")
            print("执行状态:", event.state)

        # Agent 回复结束
        elif isinstance(event, ReplyEndEvent):
            print("\n[回复结束]")
            print("结束原因:", event.finished_reason)

        # 最终完整消息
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

        # 配置 MCP 工具权限
        geo_tool = await client.get_tool("maps_geo")
        regeocode_tool = await client.get_tool("maps_regeocode")

        permission_context = PermissionContext(
            allow_rules={
                geo_tool.name: [
                    PermissionRule(
                        tool_name=geo_tool.name,
                        rule_content=None,
                        behavior=PermissionBehavior.ALLOW,
                        source="userSettings",
                    )
                ],
                regeocode_tool.name: [
                    PermissionRule(
                        tool_name=regeocode_tool.name,
                        rule_content=None,
                        behavior=PermissionBehavior.ALLOW,
                        source="userSettings",
                    )
                ],
            }
        )

        # Toolkit 接入 MCP
        toolkit = Toolkit(mcps=[client])

        print("MCP 工具权限配置完成！")
        print("Toolkit 创建成功！")

        # 创建模型
        model = create_model()

        print("DeepSeek 模型创建成功！")

        # 创建两个独立 Agent，避免对话上下文相互影响
        reply_agent = create_agent(
            toolkit,
            model,
            permission_context,
        )

        stream_agent = create_agent(
            toolkit,
            model,
            permission_context,
        )

        print("两个独立 Agent 创建成功！")

        # 分别测试两种 API
        reply_result, reply_time = await test_reply(
            reply_agent
        )

        stream_result, stream_time = await test_reply_stream(
            stream_agent
        )

        # 汇总对比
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
