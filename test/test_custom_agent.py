# 测试目的：验证 create_assistant(agent_class=CustomAgent) 能创建自定义 Agent，并完成一次带结构化输出的回复。
import asyncio

from agents.assistant import (
    create_assistant,
    run_assistant,
)
from agents.custom_agent import CustomAgent


async def main():
    print("========== 自定义 Agent 测试 ==========")

    # 创建自定义 Agent
    agent = await create_assistant(
        agent_class=CustomAgent,
    )

    print(f"Agent 类型：{type(agent).__name__}")
    print(f"Agent 名称：{agent.name}")
    print(f"自定义属性：{agent.custom_agent_type}")

    print("\n========== 开始对话 ==========")

    result = await run_assistant(
        agent=agent,
        question="你好，请用两句话介绍一下你自己。",
        mode="normal",
    )

    print("\n========== 执行结果 ==========")
    print(result.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())