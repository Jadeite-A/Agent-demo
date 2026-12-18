# 测试目的：记录不挂载 SteeringMiddleware 时，同一次工具调用的模型次数、工具事件和最终回复，作为补充输入实验的对照。

import asyncio

from agentscope.event._event import (
    ReplyStartEvent,
    ReplyEndEvent,
    ModelCallStartEvent,
    ModelCallEndEvent,
    ToolCallStartEvent,
    ToolCallEndEvent,
    ToolResultStartEvent,
    ToolResultEndEvent,
)
from agentscope.message import Msg

from agents.assistant import create_assistant


async def main():
    print("========== 无 SteeringMiddleware 对照测试 ==========")

    # 不传入 middlewares
    agent = await create_assistant()

    print("Agent 创建成功！")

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

    model_call_count = 0
    tool_call_count = 0
    tool_result_count = 0
    final_msg = None

    print("\n========== 启动 Agent 回复 ==========")

    async for event in agent.reply_stream(
        user_msg,
        yield_final_msg=True,
    ):
        if isinstance(event, ReplyStartEvent):
            print(f"\nReply 开始：{event.reply_id}")

        elif isinstance(event, ModelCallStartEvent):
            model_call_count += 1
            print(f"\n模型第 {model_call_count} 次调用开始")
            print(f"模型名称：{event.model_name}")

        elif isinstance(event, ModelCallEndEvent):
            print("\n模型调用结束")
            print(f"结束原因：{event.finished_reason}")

        elif isinstance(event, ToolCallStartEvent):
            tool_call_count += 1
            print("\n工具调用开始")
            print(f"工具名称：{event.tool_call_name}")
            print(f"工具调用 ID：{event.tool_call_id}")

        elif isinstance(event, ToolCallEndEvent):
            print("\n工具调用请求结束")
            print(f"工具调用 ID：{event.tool_call_id}")

        elif isinstance(event, ToolResultStartEvent):
            print("\n工具结果阶段开始")
            print(f"工具名称：{event.tool_call_name}")
            print(f"工具调用 ID：{event.tool_call_id}")

        elif isinstance(event, ToolResultEndEvent):
            tool_result_count += 1
            print("\n工具结果阶段结束")
            print(f"工具调用 ID：{event.tool_call_id}")
            print(f"执行状态：{event.state}")

        elif isinstance(event, ReplyEndEvent):
            print("\nReply 结束")
            print(f"结束原因：{event.finished_reason}")

        elif isinstance(event, Msg):
            final_msg = event

    print("\n========== 执行统计 ==========")
    print(f"模型调用次数：{model_call_count}")
    print(f"工具调用次数：{tool_call_count}")
    print(f"工具结果次数：{tool_result_count}")

    print("\n========== Agent 最终回复 ==========")

    if final_msg is not None:
        print(final_msg.get_text_content())
    else:
        print("没有获取到最终回复！")

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
