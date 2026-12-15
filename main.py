import asyncio

from agents.assistant import create_assistant, run_assistant

from session_manager import (
    save_session,
    load_session,
    clear_session,
    list_sessions,
    delete_session,
)


def show_help():
    """显示命令帮助。"""
    print("""
========== 命令帮助 ==========

/new                  创建新的会话
/save                 保存当前会话到 default.json
/save 文件名           保存到指定文件
/load 文件名           加载指定会话
/sessions             查看已保存的会话
/delete 文件名         删除指定会话
/clear                清空当前会话
/help                 查看帮助
/exit                 退出程序

==============================
""")


def handle_sessions():
    """显示已保存的会话列表。"""
    sessions = list_sessions()

    if not sessions:
        print("当前没有已保存的会话。")
        return

    print("\n========== 已保存的会话 ==========")

    for index, session in enumerate(sessions, start=1):
        print(f"\n{index}. {session['filename']}")
        print("   Session ID：", session["session_id"])
        print("   消息数量：", session["message_count"])

    print("\n==================================")


async def main():
    print("=" * 40)
    print("       AI Agent Assistant")
    print("=" * 40)

    agent = create_assistant()

    print("\nAgent 创建成功！")
    print("输入 /help 查看支持的命令。")

    while True:
        try:
            user_input = input("\n请输入问题：").strip()

            if not user_input:
                print("请输入有效内容。")
                continue

            # 解析命令和参数
            parts = user_input.split(maxsplit=1)
            command = parts[0].lower()
            argument = parts[1].strip() if len(parts) > 1 else ""

            # 退出
            if command in ("/exit", "/quit", "exit", "quit"):
                print("\nAI Agent Assistant 已退出。")
                break

            # 帮助
            elif command == "/help":
                show_help()

            # 创建新会话
            elif command == "/new":
                agent = create_assistant()
                print("已创建新的会话。")

            # 保存会话
            elif command == "/save":
                filename = argument or "default.json"
                file_path = save_session(agent, filename)
                print("会话保存成功：", file_path)

            # 加载会话
            elif command == "/load":
                if not argument:
                    print("请提供要加载的文件名。")
                    continue

                state = load_session(argument)
                new_agent = create_assistant(state=state)
                agent = new_agent

                print("会话恢复成功！")

            # 删除会话
            elif command == "/delete":
                if not argument:
                    print("请提供要删除的文件名。")
                    continue

                deleted = delete_session(argument)

                if deleted:
                    print(f"会话 {argument} 删除成功！")
                else:
                    print(f"会话 {argument} 不存在。")

            # 查看会话列表
            elif command == "/sessions":
                handle_sessions()

            # 清空当前会话
            elif command == "/clear":
                clear_session(agent)
                print("当前会话已清空。")

            # 普通聊天
            elif command.startswith("/"):
                print("未知命令，请输入 /help 查看帮助。")

            else:
                result = await run_assistant(agent, user_input)

                print("\nAI 返回的 JSON：")
                print(result.model_dump_json(indent=2))

        except KeyboardInterrupt:
            print("\n\n检测到退出操作，程序已退出。")
            break

        except EOFError:
            print("\n\n输入流已关闭，程序已退出。")
            break

        except Exception as exc:
            print("\n操作失败：", type(exc).__name__)
            print("错误信息：", exc)


if __name__ == "__main__":
    asyncio.run(main())