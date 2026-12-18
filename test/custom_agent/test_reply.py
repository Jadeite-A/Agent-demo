# 测试目的：验证 CustomAgent.reply 会去掉用户文本首尾空格、保留原始消息不变，并在父类回复后做结果检查。

import asyncio

from agents.assistant import create_assistant
from agents.custom_agent import CustomAgent
from agentscope.message import Msg
from schemas.response import AgentResponse


async def main():
    print("========== CustomAgent.reply 测试 ==========")

    # 创建自定义 Agent
    agent = await create_assistant(
        agent_class=CustomAgent,
    )

    # 检查 Agent 类型和 reply 方法
    print("\n========== Agent 方法检查 ==========")
    print(f"Agent 实际类型：{type(agent)}")
    print(f"reply 所属类：{agent.reply.__func__.__qualname__}")

    # 创建带有首尾空格的用户消息
    question = "  你好，请用两句话介绍一下你自己。  "

    user_msg = Msg(
        name="user",
        content=[{"type": "text", "text": question}],
        role="user",
    )

    print("\n========== 原始消息 ==========")
    print(repr(user_msg.get_text_content()))

    # 直接调用 CustomAgent.reply()
    response = await agent.reply(
        inputs=user_msg,
        structured_schema=AgentResponse,
    )

    # 检查原始消息是否被修改
    print("\n========== 原始消息检查 ==========")
    print(repr(user_msg.get_text_content()))

    # 输出最终回复
    print("\n========== Agent 最终回复 ==========")
    print(response.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())
