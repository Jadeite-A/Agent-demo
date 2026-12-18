# 测试目的：查看 RequireUserConfirmEvent、ConfirmResult、UserConfirmResultEvent 的结构，以及 Agent 校验和处理确认结果的实现。

import inspect

from agentscope.agent import Agent
from agentscope.event import (
    RequireUserConfirmEvent,
    ConfirmResult,
    UserConfirmResultEvent,
)


def show_class(cls):
    print(f"\n{'=' * 60}")
    print(f"类：{cls.__name__}")
    print("=" * 60)

    print("构造签名：")
    print(inspect.signature(cls))

    print("\n源码：")
    print(inspect.getsource(cls))


def show_method(method):
    print(f"\n{'=' * 60}")
    print(f"方法：{method.__qualname__}")
    print("=" * 60)

    print("签名：")
    print(inspect.signature(method))

    print("\n源码：")
    print(inspect.getsource(method))


if __name__ == "__main__":
    # 1. 确认请求事件
    show_class(RequireUserConfirmEvent)

    # 2. 人工确认结果
    show_class(ConfirmResult)

    # 3. 确认结果事件
    show_class(UserConfirmResultEvent)

    # 4. Agent 校验确认结果
    show_method(Agent._check_incoming_event)

    # 5. Agent 处理确认结果
    show_method(Agent._handle_incoming_event)
