# 测试目的：查看 reply_stream、ReplyStartEvent 和 create_assistant，确认补充输入要接在一次回复的生命周期上。

import inspect
from pathlib import Path

import agentscope
from agentscope.agent import Agent


def print_source(title, obj):
    print(f"\n========== {title} ==========")

    try:
        print(inspect.getsource(obj))
    except (TypeError, OSError) as exc:
        print(f"源码读取失败: {exc}")


def main():
    print("========== Reply Stream 检查 ==========")
    print(f"AgentScope 版本: {agentscope.__version__}")

    # 1. 检查 reply_stream 的签名
    print("\nreply_stream 签名:")
    print(inspect.signature(Agent.reply_stream))

    # 2. 检查 reply_stream 的实现
    print_source("Agent.reply_stream", Agent.reply_stream)

    # 3. 搜索 ReplyStartEvent 的定义
    package_dir = Path(inspect.getfile(Agent)).parent.parent

    print("\n========== ReplyStartEvent 定义 ==========")

    for file in package_dir.rglob("*.py"):
        try:
            lines = file.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue

        for index, line in enumerate(lines):
            if "class ReplyStartEvent" in line:
                start = max(0, index - 5)
                end = min(len(lines), index + 45)

                print(f"\n文件: {file}")

                for line_number in range(start, end):
                    print(
                        f"{line_number + 1:4}: "
                        f"{lines[line_number]}"
                    )

    # 4. 检查项目中的 CustomAgent
    project_dir = Path.cwd()

    print("\n========== CustomAgent 检查 ==========")

    custom_agent_file = project_dir / "agents" / "custom_agent.py"

    if custom_agent_file.exists():
        source = custom_agent_file.read_text(encoding="utf-8")
        print(source)
    else:
        print("未找到 agents/custom_agent.py")

    # 5. 搜索 create_assistant 的定义和调用
    print("\n========== create_assistant 搜索 ==========")

    for file in project_dir.rglob("*.py"):
        if ".venv" in file.parts or "__pycache__" in file.parts:
            continue

        try:
            lines = file.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue

        for index, line in enumerate(lines):
            if "create_assistant" in line:
                print(
                    f"{file.relative_to(project_dir)}:"
                    f"{index + 1}: {line.strip()}"
                )

    print("\n========== 检查完成 ==========")


if __name__ == "__main__":
    main()
