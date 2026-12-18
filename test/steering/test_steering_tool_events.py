# 测试目的：查看工具调用和工具结果各阶段事件的字段，确定工具执行期间可以提交补充输入的时机。

import inspect

from agentscope.event._event import (
    ToolCallStartEvent,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolResultStartEvent,
    ToolResultTextDeltaEvent,
    ToolResultDataDeltaEvent,
    ToolResultEndEvent,
)


def inspect_event(event_class):
    print(f"\n========== {event_class.__name__} ==========")

    print("构造签名：")
    print(inspect.signature(event_class))

    print("\n源码：")
    print(inspect.getsource(event_class))


def main():
    events = [
        ToolCallStartEvent,
        ToolCallDeltaEvent,
        ToolCallEndEvent,
        ToolResultStartEvent,
        ToolResultTextDeltaEvent,
        ToolResultDataDeltaEvent,
        ToolResultEndEvent,
    ]

    for event_class in events:
        inspect_event(event_class)


if __name__ == "__main__":
    main()
