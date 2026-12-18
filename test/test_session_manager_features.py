# 测试目的：验证会话列表、删除指定会话、重复删除返回失败，以及删除一个文件时其他会话仍可恢复。
import asyncio

from agents.assistant import create_assistant, run_assistant
from session_manager import (
    save_session,
    list_sessions,
    delete_session,
    load_session,
)


async def main():
    print("========== 测试一：创建并保存会话 ==========")

    agent = create_assistant()

    await run_assistant(agent, "我叫张三。")

    save_session(agent, "feature_test_1.json")
    save_session(agent, "feature_test_2.json")

    print("两个测试会话保存成功！")

    print("\n========== 测试二：查看会话列表 ==========")

    sessions = list_sessions()

    for index, session in enumerate(sessions, start=1):
        print(f"\n会话 {index}")
        print("文件名：", session["filename"])
        print("Session ID：", session["session_id"])
        print("消息数量：", session["message_count"])

    filenames = [item["filename"] for item in sessions]

    assert "feature_test_1.json" in filenames
    assert "feature_test_2.json" in filenames

    print("\n会话列表测试通过！")

    print("\n========== 测试三：删除指定会话 ==========")

    deleted = delete_session("feature_test_1.json")

    assert deleted is True
    print("feature_test_1.json 删除成功！")

    # 再次删除同一个文件，应该返回 False
    deleted_again = delete_session("feature_test_1.json")

    assert deleted_again is False
    print("重复删除不存在的文件，正确返回 False！")

    print("\n========== 测试四：确认其他会话不受影响 ==========")

    restored_state = load_session("feature_test_2.json")

    print("剩余会话恢复成功！")
    print("恢复消息数量：", len(restored_state.context))

    assert len(restored_state.context) == len(agent.state.context)

    print("\n========== 全部测试通过 ==========")

    # 清理本次测试产生的文件
    delete_session("feature_test_2.json")

    print("测试文件已清理。")


if __name__ == "__main__":
    asyncio.run(main())