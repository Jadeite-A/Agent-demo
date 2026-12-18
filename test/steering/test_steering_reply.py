# 测试目的：验证回复出现第一段文本时，经 SteeringQueue 提交的补充消息会进入当前任务并影响最终回答。

import asyncio

from agentscope.event._event import (
    ReplyStartEvent,
    ReplyEndEvent,
    ModelCallStartEvent,
    TextBlockDeltaEvent,
)
from agentscope.message import Msg
from agentscope.middleware import (
    SteeringMiddleware,
    SteeringQueue,
)

from agents.assistant import create_assistant


async def main():
    print("========== Steering 回复过程中补充输入测试 ==========")

    # 1. 创建 Steering 队列和 Middleware
    queue = SteeringQueue()
    middleware = SteeringMiddleware(queue)

    print("SteeringQueue 创建成功！")
    print("SteeringMiddleware 创建成功！")

    # 2. 创建带有 Steering Middleware 的 Agent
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
                "text": "请详细介绍一下 Python 的发展历史，分阶段说明。",
            }
        ],
    )

    # 4. 监听当前回复事件
    submitted = False
    receipt = None
    final_msg = None

    print("\n========== 启动 Agent 回复 ==========")

    async for event in agent.reply_stream(
        user_msg,
        yield_final_msg=True,
    ):
        if isinstance(event, ReplyStartEvent):
            print(f"\nReply 开始，reply_id: {event.reply_id}")
            print(f"session_id: {event.session_id}")

        elif isinstance(event, ModelCallStartEvent):
            print(f"\n模型开始调用：{event.model_name}")

        elif isinstance(event, TextBlockDeltaEvent):
            # 收到第一个文本增量时，提交补充输入
            if not submitted:
                print("\n\n========== 提交补充输入 ==========")

                supplement_msg = Msg(
                    name="user",
                    role="user",
                    content=[
                        {
                            "type": "text",
                            "text": (
                                "补充要求：请在回答中增加 Python "
                                "在人工智能领域的应用和发展趋势。"
                            ),
                        }
                    ],
                )

                receipt = queue.submit(
                    supplement_msg,
                    session_id=event.metadata.get(
                        "session_id",
                        agent.state.session_id,
                    ),
                    reply_id=event.reply_id,
                )

                submitted = True

                print(f"补充输入已提交，receipt ID: {receipt.id}")

            # 不逐字打印，避免干扰测试观察

        elif isinstance(event, ReplyEndEvent):
            print(f"\nReply 结束，原因：{event.finished_reason}")

        elif isinstance(event, Msg):
            final_msg = event

    # 5. 检查补充输入处理结果
    print("\n========== Steering 处理结果 ==========")

    if receipt is None:
        print("没有提交补充输入！")
    else:
        status = await asyncio.wait_for(
            receipt.wait(),
            timeout=10,
        )

        print(f"Receipt 状态：{status}")
        print(f"Receipt 错误：{receipt.error}")

    # 6. 查看最终回复
    print("\n========== Agent 最终回复 ==========")

    if final_msg is not None:
        print(final_msg.get_text_content())
    else:
        print("没有获取到最终回复消息！")

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
