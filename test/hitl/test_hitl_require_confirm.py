# 测试目的：验证未授权的步行规划会暂停并发出人工确认事件，提交允许结果后 Agent 能继续执行该工具。
import asyncio

from agentscope.event import (
    RequireUserConfirmEvent,
    ConfirmResult,
    UserConfirmResultEvent,
    ToolResultEndEvent,
    ReplyEndEvent,
)
from agentscope.message import Msg

from agents.assistant import create_assistant
from tools.toolkit import close_toolkit
from agentscope.event import ToolResultTextDeltaEvent

async def main():
    print("========== HITL 人工确认与恢复执行测试 ==========")

    agent = None
    pending_event = None

    try:
        agent = await create_assistant()

        message = Msg(
            name="user",
            role="user",
            content=[
                {
                    "type": "text",
                    "text": (
                        "请使用高德地图步行路径规划工具，"
                        "查询从西安钟楼（108.947740,34.259968）"
                        "到大雁塔（108.964203,34.218530）的步行路线。"
                        "必须调用 maps_direction_walking 工具。"
                    ),
                },
            ],
        )

        print("\n========== 第一阶段：等待人工确认 ==========")

        async for event in agent.reply_stream(message):
            print(f"事件类型：{type(event).__name__}")

            if isinstance(event, RequireUserConfirmEvent):
                pending_event = event

                print("\n捕获人工确认事件！")

                for tool_call in event.tool_calls:
                    print("工具名称：", tool_call.name)
                    print("工具参数：", tool_call.input)
                    print("工具状态：", tool_call.state)

                break

        if pending_event is None:
            print("没有捕获到 RequireUserConfirmEvent")
            return

        print("\n========== 第二阶段：模拟人工确认 ==========")

        results = [
            ConfirmResult(
                confirmed=True,
                tool_call=tool_call,
            )
            for tool_call in pending_event.tool_calls
        ]

        confirm_event = UserConfirmResultEvent(
            reply_id=pending_event.reply_id,
            confirm_results=results,
        )

        print("人工确认结果：允许执行")
        print("确认事件 Reply ID：", confirm_event.reply_id)

        print("\n========== 第三阶段：恢复 Agent 执行 ==========")

        async for event in agent.reply_stream(confirm_event):
            print(f"事件类型：{type(event).__name__}")

            if isinstance(event, ToolResultTextDeltaEvent):
                print("工具返回内容：", event.delta)

            if isinstance(event, ToolResultEndEvent):
                print("工具执行结果状态：", event.state)

            if isinstance(event, ReplyEndEvent):
                print("Agent 回复结束状态：", event.finished_reason)


        print("\n========== 测试结束 ==========")

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())