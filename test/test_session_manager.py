# 测试目的：验证会话保存到 JSON、加载到新 Agent 后仍记得此前对话，以及清空后上下文变为空。
import asyncio

from agents.assistant import create_assistant, run_assistant
from session_manager import (
    save_session,
    load_session,
    clear_session,
)


async def main():
    print("========== 测试一：创建并保存会话 ==========")

    agent = create_assistant()

    await run_assistant(agent, "我叫张三。")
    await run_assistant(agent, "我喜欢学习 Python。")

    file_path = save_session(agent, "test_session.json")

    print("会话保存成功：", file_path)
    print("保存的消息数量：", len(agent.state.context))

    print("\n========== 测试二：恢复会话 ==========")

    restored_state = load_session("test_session.json")

    print("会话恢复成功！")
    print("恢复的消息数量：", len(restored_state.context))
    print("原 session_id：", agent.state.session_id)
    print("恢复 session_id：", restored_state.session_id)

    # 创建一个全新的 Agent，但注入之前恢复的状态
    new_agent = create_assistant(state=restored_state)

    print("\n========== 测试三：验证历史记忆 ==========")

    result = await run_assistant(
        new_agent,
        "我叫什么名字？我喜欢学习什么？"
    )

    print(result.model_dump_json(indent=2))

    assert result.success is True
    assert "张三" in result.result
    assert "Python" in result.result

    print("\n历史记忆验证通过！")

    print("\n========== 测试四：清空会话 ==========")

    clear_session(new_agent)

    print("清空后的消息数量：", len(new_agent.state.context))

    assert len(new_agent.state.context) == 0

    print("\n会话清空测试通过！")
    print("\n========== 全部测试完成 ==========")


if __name__ == "__main__":
    asyncio.run(main())