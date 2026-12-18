# 测试目的：回归检查带 AgentResponse 的 reply_stream 是否仍产生文本增量事件和最终消息。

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
