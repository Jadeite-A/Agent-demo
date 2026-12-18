# 测试目的：验证连续两轮对话后，AgentState.context 会保留用户消息、模型回复以及工具调用过程。

import asyncio

from agents.assistant import create_assistant, run_assistant


async def main():
    agent = create_assistant()

    print("========== Agent 上下文管理测试 ==========")

    # 第一轮对话
    result1 = await run_assistant(agent, "我叫张三。")
    print("\n第一轮 AI：")
    print(result1.model_dump_json(indent=2))

    # 第二轮对话
    result2 = await run_assistant(
        agent,
        "我刚才告诉你我叫什么名字？"
    )
    print("\n第二轮 AI：")
    print(result2.model_dump_json(indent=2))

    # 查看 Agent 内部上下文
    print("\n========== 当前会话上下文 ==========")

    context = agent.state.context

    print("消息数量：", len(context))

    for index, msg in enumerate(context, start=1):
        print(f"\n第 {index} 条消息")
        print("角色：", msg.role)
        print("名称：", msg.name)

        for block in msg.content:
            text = getattr(block, "text", None)

            if text is not None:
                print("内容：", text)
            else:
                print("内容类型：", block.type)


if __name__ == "__main__":
    asyncio.run(main())
