# 测试目的：验证地图问题走 reply_stream 且要求 AgentResponse 时，文本增量、工具事件和最终消息的出现情况。
from schemas.response import AgentResponse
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
            structured_schema=AgentResponse,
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

