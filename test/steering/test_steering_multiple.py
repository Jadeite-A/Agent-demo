# 测试目的：验证同一次回复里可以连续提交两条补充输入，并在后续推理边界被依次消费。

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
    print("========== 连续补充输入测试 ==========")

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
                "text": "请介绍 Python 的主要应用领域。",
            }
        ],
    )

    # 4. 准备两条补充要求
    supplements = {
        1: (
            "第一条补充要求：请增加 Python "
            "在 Web 后端开发中的应用，介绍 FastAPI 和 Django。"
        ),
        2: (
            "第二条补充要求：请增加 Python 与 JavaScript "
            "的对比，说明两者的主要区别和适用场景。"
        ),
    }

    model_call_count = 0
    submitted_calls = set()
    receipts = []
    session_id = None
    final_msg = None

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
                f"\n模型第 {model_call_count} 次调用："
                f"{event.model_name}"
            )

        elif isinstance(event, TextBlockDeltaEvent):
            # 只在前两次模型调用中各提交一次
            if (
                model_call_count in supplements
                and model_call_count not in submitted_calls
            ):
                supplement_msg = Msg(
                    name="user",
                    role="user",
                    content=[
                        {
                            "type": "text",
                            "text": supplements[model_call_count],
                        }
                    ],
                )

                receipt = queue.submit(
                    supplement_msg,
                    session_id=session_id,
                    reply_id=event.reply_id,
                )

                receipts.append(receipt)
                submitted_calls.add(model_call_count)

                print(
                    f"\n========== 提交第 "
                    f"{model_call_count} 条补充输入 =========="
                )
                print(supplements[model_call_count])
                print(f"Receipt ID：{receipt.id}")

        elif isinstance(event, ReplyEndEvent):
            print(
                f"\nReply 结束，原因："
                f"{event.finished_reason}"
            )

        elif isinstance(event, Msg):
            final_msg = event

    # 5. 检查 Receipt 状态
    print("\n========== 补充输入处理结果 ==========")

    for index, receipt in enumerate(receipts, start=1):
        status = await asyncio.wait_for(
            receipt.wait(),
            timeout=10,
        )

        print(f"第 {index} 条输入状态：{status}")
        print(f"第 {index} 条输入错误：{receipt.error}")

    # 6. 输出统计结果
    print("\n========== 执行统计 ==========")
    print(f"模型调用次数：{model_call_count}")
    print(f"成功提交数量：{len(receipts)}")

    # 7. 输出最终回答
    print("\n========== Agent 最终回复 ==========")

    if final_msg is not None:
        print(final_msg.get_text_content())
    else:
        print("没有获取到最终回复！")

    print("\n========== 测试结束 ==========")


if __name__ == "__main__":
    asyncio.run(main())
