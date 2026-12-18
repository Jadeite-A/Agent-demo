# 测试目的：验证命令解析器能从 /new、/load、/rename、/delete、/mode 等输入中拆出命令和参数，并把普通句子识别为非命令。

from commands.parser import parse_command


def test_parse_command():
    test_cases = [
        "/new",
        '/load "我的工作 会话"',
        '/rename "旧名称" "新名称"',
        "/delete",
        '/delete "测试会话"',
        "/deleteAll",
        "/mode stream",
        "/help",
        "你好，请介绍一下自己",
    ]

    for value in test_cases:
        print(f"\n输入：{value}")

        try:
            command, args = parse_command(value)

            print("命令：", command)
            print("参数：", args)

        except ValueError as exc:
            print("解析失败：", exc)


if __name__ == "__main__":
    test_parse_command()
