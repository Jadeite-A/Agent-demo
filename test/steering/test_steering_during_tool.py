# 测试目的：验证工具结果阶段开始时提交的补充输入会进入当前这次回复的上下文。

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
    TextBlockDeltaEvent,
)
from agentscope.message import Msg
from agentscope.middleware import (
    SteeringMiddleware,
    SteeringQueue,
)

from agents.assistant import create_assistant


async def main():
    print("========== 工具调用期间补充输入测试 ==========")

    # 1. 创建 Steering 组件
    queue = SteeringQueue()
    middleware = SteeringMiddleware(queue)

    print("SteeringQueue 创建成功！")
    print("SteeringMiddleware 创建成功！")

    # 2. 创建 Agent
    agent = await create_assistant(
        middlewares=[middleware],
    )

    print("Agent 创建成功！")

    # 3. 准备原始问题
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

    session_id = None
    submitted = False
    receipt = None
    final_msg = None

    model_call_count = 0
    tool_call_count = 0
    tool_result_count = 0

    # 记录工具调用 ID 与名称的对应关系
    tool_calls = {}

    print("\n========== 启动 Agent 回复 ==========")

    async for event in agent.reply_stream(
        user_msg,
        yield_final_msg=True,
    ):
        if isinstance(event, ReplyStartEvent):
            session_id = event.session_id

            print(f"\nReply 开始：{event.reply_id}")
            print(f"Session ID：{session_id}")

        elif isinstance(event, ModelCallStartEvent):
            model_call_count += 1

            print(
                f"\n========== 模型第 {model_call_count} 次调用开始 =========="
            )
            print(f"模型名称：{event.model_name}")

        elif isinstance(event, ModelCallEndEvent):
            print("\n========== 模型调用结束 ==========")
            print(f"Reply ID：{event.reply_id}")
            print(f"结束原因：{event.finished_reason}")

        elif isinstance(event, ToolCallStartEvent):
            tool_call_count += 1

            tool_calls[event.tool_call_id] = event.tool_call_name

            print("\n========== 工具调用开始 ==========")
            print(f"工具名称：{event.tool_call_name}")
            print(f"工具调用 ID：{event.tool_call_id}")

        elif isinstance(event, ToolCallEndEvent):
            tool_name = tool_calls.get(
                event.tool_call_id,
                "未知工具",
            )

            print("\n========== 工具调用请求结束 ==========")
            print(f"工具名称：{tool_name}")
            print(f"工具调用 ID：{event.tool_call_id}")

        elif isinstance(event, ToolResultStartEvent):
            tool_result_count += 1

            print("\n========== 工具结果阶段开始 ==========")
            print(f"工具名称：{event.tool_call_name}")
            print(f"工具调用 ID：{event.tool_call_id}")

            # 在第一次工具结果阶段开始时提交补充输入
            if not submitted:
                supplement_msg = Msg(
                    name="user",
                    role="user",
                    content=[
                        {
                            "type": "text",
                            "text": (
                                "补充要求：请额外说明西安市钟楼"
                                "所属的行政区，并简要介绍该区域。"
                            ),
                        }
                    ],
                )

                receipt = queue.submit(
                    supplement_msg,
                    session_id=session_id,
                    reply_id=event.reply_id,
                )

                submitted = True

                print("\n========== 提交补充输入 ==========")
                print("提交时机：工具结果阶段开始")
                print(f"Receipt ID：{receipt.id}")

        elif isinstance(event, ToolResultEndEvent):
            tool_name = tool_calls.get(
                event.tool_call_id,
                "未知工具",
            )

            print("\n========== 工具结果阶段结束 ==========")
            print(f"工具名称：{tool_name}")
            print(f"工具调用 ID：{event.tool_call_id}")
            print(f"执行状态：{event.state}")

        elif isinstance(event, TextBlockDeltaEvent):
            # 本次重点观察工具调用生命周期，不打印文本增量
            pass

        elif isinstance(event, ReplyEndEvent):
            print("\n========== Reply 结束 ==========")
            print(f"结束原因：{event.finished_reason}")

        elif isinstance(event, Msg):
            final_msg = event

    # 4. 检查 Receipt
    print("\n========== Steering 处理结果 ==========")

    if receipt is not None:
        status = await asyncio.wait_for(
            receipt.wait(),
            timeout=10,
        )

        print(f"Receipt 状态：{status}")
        print(f"Receipt 错误：{receipt.error}")
    else:
        print("没有提交补充输入！")

    # 5. 执行统计
    print("\n========== 执行统计 ==========")
    print(f"模型调用次数：{model_call_count}")
    print(f"工具调用次数：{tool_call_count}")
    print(f"工具结果开始次数：{tool_result_count}")
    print(f"已观察到的工具调用 ID 数量：{len(tool_calls)}")
    print(f"是否提交补充输入：{submitted}")

    # 6. 最终回复
    print("\n========== Agent 最终回复 ==========")

    if final_msg is not None:
        print(final_msg.get_text_content())
    else:
        print("没有获取到最终回复！")

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
