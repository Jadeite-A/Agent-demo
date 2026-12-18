# 测试目的：追踪一次完整回复中的模型调用、工具参数增量、工具返回内容和最终消息。

import asyncio

from agentscope.event._event import (
    ReplyStartEvent,
    ReplyEndEvent,
    ModelCallStartEvent,
    ModelCallEndEvent,
    ToolCallStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolResultStartEvent,
    ToolResultEndEvent,
    ToolResultTextDeltaEvent,
    ToolResultDataDeltaEvent,
)
from agentscope.message import Msg

from agents.assistant import create_assistant


async def main():
    print("========== MCP 工具调用完整追踪 ==========")

    agent = await create_assistant()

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
            print(f"\n========== 模型调用 {model_count} 开始 ==========")

        elif isinstance(event, ToolCallStartEvent):
            tool_count += 1
            print(f"\n========== 工具调用 {tool_count} 开始 ==========")
            print(f"工具名称：{event.tool_call_name}")
            print(f"工具 ID：{event.tool_call_id}")

        elif isinstance(event, ToolCallDeltaEvent):
            print("\n[工具调用参数增量]")
            print(repr(event.delta))

        elif isinstance(event, ToolCallEndEvent):
            print("\n[工具调用请求结束]")
            print(f"工具 ID：{event.tool_call_id}")

        elif isinstance(event, ModelCallEndEvent):
            print("\n[模型调用结束]")
            print(f"结束原因：{event.finished_reason}")

        elif isinstance(event, ToolResultStartEvent):
            result_count += 1
            print(f"\n========== 工具结果 {result_count} 开始 ==========")
            print(f"工具名称：{event.tool_call_name}")
            print(f"工具 ID：{event.tool_call_id}")

        elif isinstance(event, ToolResultTextDeltaEvent):
            print("\n[工具返回文本]")
            print(repr(event.delta))

        elif isinstance(event, ToolResultDataDeltaEvent):
            print("\n[工具返回数据]")
            print(f"媒体类型：{event.media_type}")
            print(f"数据名称：{event.name}")
            print(f"数据内容：{repr(event.data)}")
            print(f"数据 URL：{repr(event.url)}")

        elif isinstance(event, ToolResultEndEvent):
            print("\n[工具结果结束]")
            print(f"工具 ID：{event.tool_call_id}")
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
