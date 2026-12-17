
import asyncio

from agents.assistant import create_assistant, run_assistant
from commands.parser import parse_command
from commands.mode_commands import handle_mode
from commands.session_commands import (
    handle_new,
    handle_load,
    handle_sessions,
    handle_rename,
    handle_delete,
    handle_clear,
)
from session_manager import generate_session_name, save_session
from tools.toolkit import close_toolkit


def show_help():
    """显示命令帮助。"""

    print("""
========== 支持的命令 ==========

会话管理：
  /new                         创建新的临时会话
  /load "会话名称"              切换到指定会话
  /sessions                    查看所有已保存会话
  /rename "新名称"              重命名当前会话
  /rename "旧名称" "新名称"     重命名指定会话
  /delete                      删除全部已保存会话
  /delete "会话名称"            删除指定会话
  /clear                       清空当前会话上下文

调用模式：
  /mode                        查看当前调用模式
  /mode stream                 切换为流式调用
  /mode normal                 切换为非流式调用

其他：
  /help                        查看帮助
  /exit                        退出程序

说明：
  会话在首次成功对话后自动保存。
  后续成功对话会自动更新会话文件。
  会话名称包含空格时，请使用双引号。
================================
""")


def get_mode_name(mode: str) -> str:
    """获取调用模式的中文名称。"""
    return {
        "stream": "流式",
        "normal": "非流式",
    }.get(mode, mode)


async def main():
    reply_mode = "stream"
    current_session_name = None
    agent = None

    try:
        print("=" * 40)
        print("       AI Agent Assistant")
        print("=" * 40)

        agent = await create_assistant()

        print("\nAgent 创建成功！")
        print("当前会话：临时会话")
        print(f"当前调用模式：{get_mode_name(reply_mode)}")
        print("输入 /help 查看支持的命令。\n")

        while True:
            session_display = current_session_name or "临时会话"
            mode_display = get_mode_name(reply_mode)

            user_input = input(
                f"【{session_display} | {mode_display}】请输入问题："
            ).strip()

            if not user_input:
                continue

            # 解析命令
            try:
                command, args = parse_command(user_input)
            except ValueError as exc:
                print(f"命令解析失败：{exc}")
                continue

            # ==============================
            # 命令处理
            # ==============================

            if command is not None:
                try:
                    if command == "exit":
                        if args:
                            raise ValueError("/exit 不需要参数。")

                        print("正在退出...")
                        break

                    elif command == "help":
                        if args:
                            raise ValueError("/help 不需要参数。")

                        show_help()

                    elif command == "new":
                        agent, current_session_name = await handle_new(
                            agent,
                            current_session_name,
                            args,
                        )

                    elif command == "load":
                        agent, current_session_name = await handle_load(
                            agent,
                            current_session_name,
                            args,
                        )

                    elif command == "sessions":
                        handle_sessions(args)

                    elif command == "rename":
                        current_session_name = handle_rename(
                            current_session_name,
                            args,
                        )

                    elif command == "delete":
                        agent, current_session_name = await handle_delete(
                            agent,
                            current_session_name,
                            args,
                        )

                    elif command == "clear":
                        agent, current_session_name = await handle_clear(
                            agent,
                            current_session_name,
                            args,
                        )

                    elif command == "mode":
                        reply_mode = handle_mode(args, reply_mode)

                    else:
                        print(f"未知命令：/{command}")
                        print("输入 /help 查看支持的命令。")

                except Exception as exc:
                    print(f"命令执行失败：{exc}")

                continue

            # ==============================
            # 普通对话
            # ==============================

            try:
                result = await run_assistant(
                    agent,
                    user_input,
                    mode=reply_mode,
                )

                print("\n========== 结构化结果 ==========")
                print(result.model_dump_json(indent=2))
                print("================================\n")

                # 只有成功的对话才自动保存。
                if result.success:
                    try:
                        # 首次成功对话：创建时间戳名称。
                        if current_session_name is None:
                            new_session_name = generate_session_name()

                            save_session(agent, new_session_name)

                            current_session_name = new_session_name

                        else:
                            # 已有会话：更新原 JSON 文件。
                            save_session(agent, current_session_name)

                    except Exception as exc:
                        print(f"会话自动保存失败：{exc}")

            except Exception as exc:
                print(f"对话执行失败：{exc}")

    finally:
        await close_toolkit()
        print("MCP 连接已关闭。")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n程序已被用户中断。")
