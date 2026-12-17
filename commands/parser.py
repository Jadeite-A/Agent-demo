
import shlex


def parse_command(user_input: str) -> tuple[str | None, list[str]]:
    """
    解析用户输入的命令。

    示例：
        /new
        /load "我的工作 会话"
        /rename "旧名称" "新名称"
        /deleteAll

    返回：
        (命令名称, 参数列表)

    普通聊天内容返回：
        (None, [])
    """

    user_input = user_input.strip()

    if not user_input.startswith("/"):
        return None, []

    try:
        parts = shlex.split(user_input)
    except ValueError as exc:
        raise ValueError(f"命令参数解析失败：{exc}") from exc

    if not parts:
        return None, []

    command = parts[0][1:].casefold()
    args = parts[1:]

    return command, args
