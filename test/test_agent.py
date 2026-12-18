# 测试目的：验证助手处理正常乘法、除数为零的工具失败，以及任务分析 Skill 时，都能返回通过 AgentResponse 校验的结构化结果。

import asyncio

from agents.assistant import create_assistant, run_assistant


async def test_case(agent, title: str, question: str):
    print(f"\n========== {title} ==========")
    print("\n用户：", question)

    result = await run_assistant(agent, question)

    print("\nAI 返回的 JSON：")
    print(result.model_dump_json(indent=2))

    print("\nPydantic 校验：通过")


async def main():
    agent = create_assistant()

    print("========== AI Agent Assistant ==========")
    print("Agent 创建成功！")

    # 测试一：正常计算
    await test_case(
        agent,
        "测试一：正常计算",
        "请计算 128 乘以 256，并告诉我计算结果。"
    )

    # 测试二：除数为零
    await test_case(
        agent,
        "测试二：工具执行失败",
        "请计算 128 除以 0，并告诉我计算结果。"
    )

    # 测试三：任务分析 Skill
    await test_case(
        agent,
        "测试三：任务分析 Skill",
        "我想开发一个个人博客网站，请帮我分析这个任务，拆解开发步骤，并说明各阶段的依赖关系。"
    )


if __name__ == "__main__":
    asyncio.run(main())
