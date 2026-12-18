# 测试目的：验证模式命令能查看当前回复模式，并在流式与非流式之间切换。

from commands.mode_commands import handle_mode


def test_mode_commands():
    mode = "stream"

    print("========== 查看当前模式 ==========")
    mode = handle_mode([], mode)

    print("\n========== 切换为非流式 ==========")
    mode = handle_mode(["normal"], mode)

    print("\n========== 查看当前模式 ==========")
    mode = handle_mode([], mode)

    print("\n========== 切换为流式 ==========")
    mode = handle_mode(["stream"], mode)

    print("\n========== 重复切换 ==========")
    mode = handle_mode(["stream"], mode)

    print("\n最终模式：", mode)


if __name__ == "__main__":
    test_mode_commands()
