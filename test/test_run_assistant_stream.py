# 测试目的：验证 run_assistant 的流式入口能跑完一次提问，并得到最终的 AgentResponse。

import asyncio

from agents.assistant import create_assistant, run_assistant
from tools.toolkit import close_toolkit


async def main():
    try:
        agent = await create_assistant()

        print("\n========== run_assistant 流式测试 ==========")

        result = await run_assistant(
            agent,
            "你好，请用两句话介绍一下你自己。",
            mode="stream",
        )

        print("\n========== 最终结构化结果 ==========")
        print(result.model_dump_json(indent=2))

    finally:
        await close_toolkit()


if __name__ == "__main__":
    asyncio.run(main())
