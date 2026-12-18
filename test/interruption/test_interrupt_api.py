# 测试目的：检查 Agent 和 CustomAgent 是否提供 interrupt、handle_interrupt，并核对现有 reply 接口。

import inspect

from agentscope.agent import Agent
from agents.custom_agent import CustomAgent


def inspect_method(cls, method_name):
    print(f"\n========== {cls.__name__}.{method_name} ==========")

    method = getattr(cls, method_name, None)

    if method is None:
        print("不存在")
        return

    print("签名:", inspect.signature(method))

    try:
        print("定义位置:", inspect.getfile(method))
        print(inspect.getsource(method))
    except (OSError, TypeError):
        print("无法获取源码")


def main():
    print("========== AgentScope Agent ==========")

    for name in [
        "interrupt",
        "handle_interrupt",
        "__call__",
        "reply",
    ]:
        inspect_method(Agent, name)

    print("\n========== CustomAgent ==========")

    for name in [
        "interrupt",
        "handle_interrupt",
        "__call__",
        "reply",
    ]:
        inspect_method(CustomAgent, name)


if __name__ == "__main__":
    main()
