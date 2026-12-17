
MODE_NAMES = {
    "stream": "流式",
    "normal": "非流式",
}


def handle_mode(args: list[str], current_mode: str) -> str:
    """
    查看或切换 Agent 调用模式。

    /mode          查看当前模式
    /mode stream   切换为流式
    /mode normal   切换为非流式
    """

    if len(args) == 0:
        print(f"当前调用模式：{MODE_NAMES[current_mode]}")
        return current_mode

    if len(args) != 1:
        raise ValueError("用法：/mode 或 /mode stream 或 /mode normal")

    new_mode = args[0].lower()

    if new_mode not in MODE_NAMES:
        raise ValueError("不支持的调用模式，请使用 stream 或 normal。")

    if new_mode == current_mode:
        print(f"当前已经是{MODE_NAMES[new_mode]}模式。")
        return current_mode

    print(f"调用模式已切换为：{MODE_NAMES[new_mode]}")

    return new_mode
