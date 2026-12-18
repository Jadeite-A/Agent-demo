# 测试目的：对照不传 structured_schema 时，reply_stream 是否逐段产出文本增量并给出最终消息。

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
