# 测试目的：验证临时为周边搜索工具写入 ALLOW 后，Agent 能真正执行该 MCP 工具并给出最终回复。

import asyncio

from agentscope.permission import (
    PermissionBehavior,
    PermissionRule,
)

from agents.assistant import create_assistant
from agentscope.event._event import (
    ReplyStartEvent,
    ReplyEndEvent,
    ModelCallStartEvent,
    ToolCallStartEvent,
    ToolResultStartEvent,
    ToolResultEndEvent,
)
from agentscope.message import Msg


async def main():
    print("========== MCP 工具授权对照测试 ==========")

    agent = await create_assistant()

    # 临时授权 maps_around_search
    authorized_tool_names = [
        "mcp__amap_maps__maps_search_detail",
        "mcp__amap_maps__maps_around_search",
    ]

    for tool_name in authorized_tool_names:
        agent.state.permission_context.allow_rules[tool_name] = [
            PermissionRule(
                tool_name=tool_name,
                rule_content=None,
                behavior=PermissionBehavior.ALLOW,
                source="userSettings",
            )
        ]

        print(f"已临时授权：{tool_name}")

    user_msg = Msg(
        name="user",
        role="user",
        content=[
            {
                "type": "text",
                "text": "请查询西安市钟楼的经纬度，并介绍它所在的位置。",
            }
        ],
    )

    model_count = 0
    tool_count = 0
    result_count = 0
    final_msg = None

    async for event in agent.reply_stream(
        user_msg,
        yield_final_msg=True,
    ):
        if isinstance(event, ReplyStartEvent):
            print(f"\nReply 开始：{event.reply_id}")

        elif isinstance(event, ModelCallStartEvent):
            model_count += 1
            print(f"\n模型调用次数：{model_count}")

        elif isinstance(event, ToolCallStartEvent):
            tool_count += 1
            print(f"\n工具调用：{event.tool_call_name}")
            print(f"工具 ID：{event.tool_call_id}")

        elif isinstance(event, ToolResultStartEvent):
            result_count += 1
            print(f"\n工具结果开始：{event.tool_call_name}")

        elif isinstance(event, ToolResultEndEvent):
            print(f"工具结果结束：{event.tool_call_id}")
            print(f"执行状态：{event.state}")

        elif isinstance(event, ReplyEndEvent):
            print(f"\nReply 结束：{event.finished_reason}")

        elif isinstance(event, Msg):
            final_msg = event

    print("\n========== 执行统计 ==========")
    print(f"模型调用次数：{model_count}")
    print(f"工具调用次数：{tool_count}")
    print(f"工具结果次数：{result_count}")

    print("\n========== 最终回复 ==========")

    if final_msg is not None:
        print(final_msg.get_text_content())
    else:
        print("没有获取到最终回复！")


if __name__ == "__main__":
    asyncio.run(main())
