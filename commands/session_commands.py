from agents.assistant import create_assistant

from session_manager import (
    clear_session,
    delete_session,
    delete_all_sessions,
    generate_session_name,
    list_sessions,
    load_session,
    rename_session,
    save_session,
)


def check_no_args(command: str, args: list[str]) -> None:
    if args:
        raise ValueError(f"/{command} 不需要参数。")


async def handle_new(agent, current_session_name, args):
    """创建一个新的临时会话。"""
    check_no_args("new", args)

    new_agent = await create_assistant()

    print("已创建新的临时会话。")

    return new_agent, None


async def handle_load(agent, current_session_name, args):
    """切换到指定会话。"""
    if len(args) != 1:
        raise ValueError('用法：/load "会话名称"')

    target_name = args[0].removesuffix(".json")

    if (
        current_session_name is not None
        and target_name.casefold() == current_session_name.casefold()
    ):
        raise ValueError("当前已经处于该会话，无需重复加载。")

    state = load_session(args[0])

    # 先创建新 Agent，成功后才替换当前 Agent。
    new_agent = await create_assistant(state=state)

    print(f"已切换到会话：{target_name}")

    return new_agent, target_name


def handle_sessions(args):
    """显示所有已保存的会话。"""
    check_no_args("sessions", args)

    sessions = list_sessions()

    if not sessions:
        print("当前没有已保存的会话。")
        return

    print("\n========== 已保存的会话 ==========")

    for index, session in enumerate(sessions, start=1):
        print(
            f"{index}. {session['filename']} "
            f"| 消息数：{session['message_count']} "
            f"| Session ID：{session['session_id']}"
        )

    print("==================================")


def handle_rename(current_session_name, args):
    """重命名当前会话或指定会话。"""
    if len(args) == 1:
        if current_session_name is None:
            raise ValueError("当前是临时会话，尚未保存，无法重命名。")

        old_name = current_session_name
        new_name = args[0]

    elif len(args) == 2:
        old_name, new_name = args

    else:
        raise ValueError(
            '用法：/rename "新名称" '
            '或 /rename "旧名称" "新名称"'
        )

    rename_session(old_name, new_name)

    if (
        current_session_name is not None
        and old_name.casefold() == current_session_name.casefold()
    ):
        current_session_name = new_name.removesuffix(".json")

    print(f"会话重命名成功：{old_name} -> {new_name}")

    return current_session_name


async def handle_delete(agent, current_session_name, args):
    """删除指定会话，或删除全部已保存会话。"""

    # 不带参数：删除全部会话
    if len(args) == 0:
        confirm = input(
            "\n警告：即将删除所有已保存的会话记录！\n"
            "包括当前会话的历史记录，删除后无法恢复。\n"
            "确定继续吗？请输入 y 或 n："
        ).strip().casefold()

        if confirm == "n":
            print("已取消删除。")
            return agent, current_session_name

        if confirm != "y":
            print("输入无效，已取消删除。")
            return agent, current_session_name

        # 先创建新 Agent，避免创建失败后已经删除所有记录。
        new_agent = await create_assistant()

        deleted_count = delete_all_sessions()

        # 切换到全新的临时会话。
        agent = new_agent
        current_session_name = None

        print(f"\n已删除全部会话，共删除 {deleted_count} 个 JSON 文件。")
        print("当前会话历史已清空，已进入新的临时会话。")

        return agent, current_session_name

    # 传入一个参数：只删除指定会话
    if len(args) == 1:
        target_name = args[0].removesuffix(".json")
    else:
        raise ValueError('用法：/delete 或 /delete "会话名称"')

    is_current = (
        current_session_name is not None
        and target_name.casefold() == current_session_name.casefold()
    )

    confirm = input(
        f'\n确定删除会话 "{target_name}" 吗？请输入 y 或 n：'
    ).strip().casefold()

    if confirm == "n":
        print("已取消删除。")
        return agent, current_session_name

    if confirm != "y":
        print("输入无效，已取消删除。")
        return agent, current_session_name

    # 如果删除的是当前会话，提前创建新的 Agent。
    new_agent = None

    if is_current:
        new_agent = await create_assistant()

    if not delete_session(target_name):
        raise FileNotFoundError(f"会话不存在：{target_name}")

    if is_current:
        agent = new_agent
        current_session_name = None
        print("当前会话已删除，已切换到新的临时会话。")
    else:
        print(f"会话已删除：{target_name}")

    return agent, current_session_name

async def handle_clear(agent, current_session_name, args):
    """清空当前 Agent 的对话上下文。"""
    check_no_args("clear", args)

    clear_session(agent)

    # 如果当前会话已经保存，立即同步清空后的状态。
    if current_session_name is not None:
        save_session(agent, current_session_name)

    print("当前会话上下文已清空。")

    return agent, current_session_name
