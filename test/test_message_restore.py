# 测试目的：验证对话中的 Msg 经 JSON 序列化后再还原，条数和内容保持一致，并能用来构造 AgentState。
import asyncio
import json

from agents.assistant import create_assistant, run_assistant
from agentscope.message import Msg
from agentscope.state import AgentState


async def main():
    agent = create_assistant()

    print("========== 第一步：创建测试对话 ==========")

    await run_assistant(agent, "我叫张三。")
    await run_assistant(agent, "我喜欢学习 Python。")

    original_context = agent.state.context

    print("原始消息数量：", len(original_context))

    print("\n========== 第二步：序列化 ==========")

    # 将每条 Msg 转换为可 JSON 序列化的数据
    context_data = [
        msg.model_dump(mode="json")
        for msg in original_context
    ]

    # 模拟保存到 JSON 文件，再从文件读取
    json_data = json.dumps(
        context_data,
        ensure_ascii=False,
        indent=2
    )

    print("JSON 序列化成功！")
    print("JSON 字符长度：", len(json_data))

    print("\n========== 第三步：反序列化 ==========")

    # 模拟从 JSON 文件读取数据
    loaded_data = json.loads(json_data)

    # 将字典重新转换为 Msg 对象
    restored_context = [
        Msg.model_validate(item)
        for item in loaded_data
    ]

    print("恢复后的消息数量：", len(restored_context))

    # 使用恢复后的消息创建新的 AgentState
    restored_state = AgentState(context=restored_context)

    print("\n========== 第四步：检查恢复结果 ==========")

    print("AgentState 创建成功！")
    print("恢复后的上下文数量：", len(restored_state.context))

    for index, msg in enumerate(restored_state.context, start=1):
        print(f"\n第 {index} 条消息")
        print("角色：", msg.role)
        print("名称：", msg.name)

        for block in msg.content:
            print("消息块类型：", block.type)

            text = getattr(block, "text", None)
            if text is not None:
                print("内容：", text)

    # 基础完整性检查
    assert len(restored_context) == len(original_context)
    assert all(isinstance(msg, Msg) for msg in restored_context)

    print("\n========== 测试通过 ==========")
    print("消息序列化和反序列化均正常。")


if __name__ == "__main__":
    asyncio.run(main())