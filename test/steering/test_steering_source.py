# 测试目的：阅读 Steering 中间件、队列和回执的实现，以及 Agent 构造参数里挂载 middleware 的位置。

import inspect
from pathlib import Path

from agentscope.agent import Agent
from agentscope.middleware import (
    SteeringMiddleware,
    SteeringQueue,
    SteeringReceipt,
    SteeringSource,
    SteeringInput,
)


def print_source(title, obj):
    print(f"\n{'=' * 20} {title} {'=' * 20}")

    try:
        print(inspect.getsource(obj))
    except (TypeError, OSError) as exc:
        print(f"无法读取源码: {exc}")


def main():
    print("========== Steering 源码分析 ==========")

    # 1. 查看 SteeringMiddleware 的完整实现
    print_source("SteeringMiddleware", SteeringMiddleware)

    # 2. 查看 SteeringQueue 抽象基类
    print_source("SteeringQueue", SteeringQueue)

    print("\nSteeringQueue 抽象方法:")
    print(getattr(SteeringQueue, "__abstractmethods__", None))

    # 3. 查看其他数据结构和接口
    print_source("SteeringSource", SteeringSource)
    print_source("SteeringInput", SteeringInput)
    print_source("SteeringReceipt", SteeringReceipt)

    # 4. 查看 Agent 的构造参数
    print("\n========== Agent 构造签名 ==========")
    print(inspect.signature(Agent))

    # 5. 检查 Agent 源码中与 middleware 有关的内容
    print("\n========== Agent Middleware 相关源码 ==========")

    agent_source = inspect.getsource(Agent)
    lines = agent_source.splitlines()

    matched_lines = set()

    for index, line in enumerate(lines):
        if "middleware" in line.lower():
            start = max(0, index - 5)
            end = min(len(lines), index + 9)
            matched_lines.update(range(start, end))

    if matched_lines:
        last_index = -2

        for index in sorted(matched_lines):
            if index > last_index + 1:
                print("\n...")

            print(f"{index + 1:4}: {lines[index]}")
            last_index = index
    else:
        print("Agent 类源码中没有找到 middleware 相关内容")

    # 6. 搜索安装包中 SteeringQueue 的实际使用位置
    print("\n========== SteeringQueue 使用位置 ==========")

    package_dir = Path(inspect.getfile(Agent)).parent.parent

    for file in package_dir.rglob("*.py"):
        try:
            source = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        for line_number, line in enumerate(source.splitlines(), start=1):
            if "SteeringQueue" in line or "SteeringMiddleware" in line:
                print(f"{file}:{line_number}: {line.strip()}")

    print("\n========== 源码检查完成 ==========")


if __name__ == "__main__":
    main()
