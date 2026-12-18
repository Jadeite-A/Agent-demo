# 测试目的：验证高德 MCP 接入 Agent 后，在 maps_geo 的 ALLOW 规则下，流式查询地理信息并观察工具调用事件。

import asyncio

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
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolResultStartEvent,
    ToolResultTextDeltaEvent,
    ToolResultDataDeltaEvent,
    ToolResultEndEvent,
    RequireUserConfirmEvent,
    RequireExternalExecutionEvent,
    ReplyEndEvent,
)


async def main():
    # 1. 创建高德 MCP Client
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

        # 2. 获取需要授权的 MCP 工具
        geo_tool = await client.get_tool("maps_geo")

        # 3. 创建权限上下文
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

        agent_state = AgentState(
            permission_context=permission_context,
        )

        print("MCP 工具权限配置完成！")
        print("已授权工具:", geo_tool.name)

        # 4. 创建 Toolkit
        toolkit = Toolkit(mcps=[client])
        print("Toolkit 创建成功！")

        # 5. 创建模型
        model = create_model()
        print("DeepSeek 模型创建成功！")

        # 6. 设置 Agent 提示词
        system_prompt = """
你是一个地图助手，可以使用高德地图 MCP 工具查询地理信息。

工作要求：
1. 当用户询问地点、地址、地理位置等信息时，
   优先使用高德地图工具获取真实数据。
2. 根据工具返回的结果回答用户。
3. 不要编造经纬度、行政区划等地理信息。
4. 如果工具没有返回相关信息，应如实说明。
5. 使用中文回答。
"""

        # 7. 创建 Agent
        agent = Agent(
            name="地图助手",
            system_prompt=system_prompt,
            model=model,
            toolkit=toolkit,
            state=agent_state,
            react_config=ReActConfig(
                max_iters=10,
            ),
        )

        print("Agent 创建成功！")

        # 8. 创建用户消息
        user_msg = Msg(
            name="user",
            role="user",
            content=[
                {
                    "type": "text",
                    "text": "请查询天安门广场的经纬度、所属行政区，"
                            "并告诉我查询结果。",
                }
            ],
        )

        print("\n========== 用户问题 ==========")
        print(user_msg.content)

        # 9. 流式处理 Agent 事件
        print("\n========== Agent 开始处理 ==========")

        final_msg = None

        async for event in agent.reply_stream(
            user_msg,
            yield_final_msg=True,
        ):

            # Agent 文本增量
            if isinstance(event, TextBlockDeltaEvent):
                print(event.delta, end="", flush=True)

            # 工具调用开始
            elif isinstance(event, ToolCallStartEvent):
                print("\n\n========== 工具调用开始 ==========")
                print("工具名称:", event.tool_call_name)
                print("调用 ID:", event.tool_call_id)

            # 工具调用参数增量
            elif isinstance(event, ToolCallDeltaEvent):
                print(
                    event.delta,
                    end="",
                    flush=True,
                )

            # 工具调用结束
            elif isinstance(event, ToolCallEndEvent):
                print("\n========== 工具调用请求结束 ==========")
                print("调用 ID:", event.tool_call_id)

            # 工具开始执行
            elif isinstance(event, ToolResultStartEvent):
                print("\n========== 工具执行开始 ==========")
                print("工具名称:", event.tool_call_name)
                print("调用 ID:", event.tool_call_id)

            # 工具文本结果增量
            elif isinstance(event, ToolResultTextDeltaEvent):
                print(
                    "\n[工具结果增量]",
                    event.delta,
                    end="",
                    flush=True,
                )

            # 工具二进制数据结果
            elif isinstance(event, ToolResultDataDeltaEvent):
                print("\n========== 工具数据结果 ==========")
                print("媒体类型:", event.media_type)
                print("数据名称:", event.name)
                print("数据 URL:", event.url)
                print("是否包含 Base64 数据:", event.data is not None)

            # 工具执行结束
            elif isinstance(event, ToolResultEndEvent):
                print("\n========== 工具执行结束 ==========")
                print("调用 ID:", event.tool_call_id)
                print("执行状态:", event.state)

            # 需要用户确认
            elif isinstance(event, RequireUserConfirmEvent):
                print("\n========== 需要用户确认 ==========")
                for tool_call in event.tool_calls:
                    print("工具名称:", tool_call.name)
                    print("工具参数:", tool_call.input)

            # 需要外部执行
            elif isinstance(event, RequireExternalExecutionEvent):
                print("\n========== 需要外部执行 ==========")
                for tool_call in event.tool_calls:
                    print("工具名称:", tool_call.name)
                    print("工具参数:", tool_call.input)

            # Agent 回复结束
            elif isinstance(event, ReplyEndEvent):
                print("\n========== Agent 回复结束 ==========")
                print("结束原因:", event.finished_reason)

            # 最终完整消息
            elif isinstance(event, Msg):
                final_msg = event

        # 10. 输出最终结果
        print("\n\n========== Agent 最终回答 ==========")

        if final_msg is not None:
            print(final_msg.content)
        else:
            print("没有收到最终 Msg！")

    finally:
        await client.close()
        print("\nMCP Client 已关闭！")


if __name__ == "__main__":
    asyncio.run(main())
