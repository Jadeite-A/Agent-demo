# 测试目的：验证取消正在执行的 reply 任务能中断当前回复，中断之后 Agent 仍能接收并回答下一条消息。

import asyncio

from agents.assistant import create_assistant
from agentscope.message import Msg


async def main():
    print("========== Agent 中断测试 ==========")

    # 1. 创建 Agent
    agent = await create_assistant()

    print("\nAgent 创建成功！")

    # 2. 创建一个较长的任务
    user_msg = Msg(
        name="user",
        role="user",
        content=[
            {
                "type": "text",
                "text": (
                    "请详细介绍 Python asyncio 的工作原理，"
                    "包括事件循环、协程、Task、Future、"
                    "异步 IO 和任务调度机制，尽可能详细地解释。"
                ),
            },
        ],
    )

    # 3. 创建异步任务
    print("\n========== 启动 Agent ==========")

    task = asyncio.create_task(
        agent.reply(user_msg),
    )

    print("Agent 任务已启动！")

    # 4. 等待 Agent 开始执行
    await asyncio.sleep(0.5)

    # 5. 发送中断信号
    print("\n========== 发送中断信号 ==========")

    if task.done():
        print("Agent 已经执行完成，未能触发中断。")
        return

    cancel_result = task.cancel()

    print("cancel() 返回结果:", cancel_result)

    # 6. 等待中断处理结果
    print("\n========== 等待中断处理 ==========")

    try:
        response = await asyncio.wait_for(
            task,
            timeout=30,
        )

        print("\nAgent 返回结果:")
        print("消息类型:", type(response))
        print("回复内容:", response.get_text_content())
        print("结束原因:", response.finished_reason)

    except asyncio.CancelledError:
        print("任务抛出了 CancelledError")

    except asyncio.TimeoutError:
        print("等待中断处理超时！")

    except Exception as exc:
        print("执行异常:", repr(exc))

    # 7. 检查 Agent 是否可以继续使用
    print("\n========== 测试中断后的 Agent ==========")

    try:
        print("\n========== 中断后的 Agent 状态 ==========")

        state = agent.state

        print(f"上下文消息数量: {len(state.context)}")

        for index, msg in enumerate(state.context, start=1):
            print(
                f"{index}. role={msg.role}, "
                f"name={msg.name}, "
                f"content={msg.content}"
            )

        print(
            f"未完成工具调用: "
            f"{state.get_unfinished_tool_calls(agent.name)}"
        )

        next_response = await agent.reply(
            Msg(
                name="user",
                role="user",
                content=[
                    {
                        "type": "text",
                        "text": "你好，请用两句话介绍一下自己。",
                    },
                ],
            ),
        )

        print("后续回复:", next_response.get_text_content())
        print("Agent 可以继续正常工作！")

    except Exception as exc:
        print("后续回复失败:", repr(exc))


if __name__ == "__main__":
    asyncio.run(main())
